"""Drive the opened DeepSeek chat UI through Playwright CDP."""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, sync_playwright

DEEPSEEK_URL = "https://chat.deepseek.com/"
COPY_TOOLTIP_RE = re.compile(r"^(copy|copied|复制|已复制)$", re.I)
REGENERATE_TOOLTIP_RE = re.compile(r"^(regenerate|重新生成)$", re.I)
RETRY_TOOLTIP_RE = re.compile(r"^(retry|重试)$", re.I)
SEND_FAILED_TEXT = "Send failed. Try again later."
ACTION_HOVER_TIMEOUT_MS = 3_000
ACTION_PROBE_PAUSE_S = 0.2
CHAT_INPUT_SELECTORS = (
    "textarea[placeholder*='Message DeepSeek']",
    "textarea[name='search']",
    "textarea",
)
# DeepSeek's current file picker rejects .sol, so those files are uploaded as .txt.
FALLBACK_UPLOAD_SUFFIX = ".txt"


class DeepSeekAuditError(RuntimeError):
    """Raised when DeepSeek chat automation cannot finish."""


class DeepSeekAuditor:
    def __init__(
        self,
        cdp_endpoint: str,
        timeout_ms: int = 20 * 60 * 1000,
        clipboard_lock: threading.Lock | None = None,
    ) -> None:
        self.cdp_endpoint = cdp_endpoint
        self.timeout_ms = timeout_ms
        self.clipboard_lock = clipboard_lock or threading.Lock()
        self._playwright = None
        self._browser: Browser | None = None
        self._page: Page | None = None

    def start(self) -> None:
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.connect_over_cdp(self.cdp_endpoint)
        context = self._browser.contexts[0] if self._browser.contexts else self._browser.new_context()
        try:
            context.grant_permissions(
                ["clipboard-read", "clipboard-write"],
                origin="https://chat.deepseek.com",
            )
        except Exception:
            pass
        # Each audit gets its own browser tab on the shared logged-in Chrome session.
        self._page = context.new_page()
        self._page.set_default_timeout(min(self.timeout_ms, 120_000))
        try:
            self._page.bring_to_front()
        except Exception:
            pass
        self._page.goto(DEEPSEEK_URL, wait_until="domcontentloaded", timeout=120_000)

    def close(self) -> None:
        try:
            if self._page is not None and not self._page.is_closed():
                self._page.close()
        except Exception:
            pass
        try:
            if self._playwright is not None:
                self._playwright.stop()
        except Exception:
            pass
        self._page = None
        self._browser = None
        self._playwright = None

    def run_audit(self, chain_id: int, address: str, prompt_file: Path, source_file: Path) -> str:
        if self._page is None:
            raise DeepSeekAuditError("Playwright page is not started")
        page = self._page
        if "chat.deepseek.com" not in (page.url or ""):
            page.goto(DEEPSEEK_URL, wait_until="domcontentloaded", timeout=120_000)
        self._dismiss_banners(page)
        self._wait_for_chat_ready(page)
        self._start_new_chat(page)
        self._wait_for_chat_ready(page)
        upload_files = self._prepare_upload_files([prompt_file, source_file])
        self._attach_files(page, upload_files)
        previous_replies = self._assistant_count(page)
        self._fill_prompt(page, chain_id, address)
        self._wait_for_regenerate_button(page, previous_replies)
        copy_button = self._find_copy_button(page)
        if copy_button is None:
            raise DeepSeekAuditError(
                "Regenerate tooltip appeared but the Copy button could not be found"
            )
        clipboard = ""
        with self.clipboard_lock:
            try:
                page.bring_to_front()
            except Exception:
                pass
            copy_button.click()
            time.sleep(0.8)
            clipboard = self._read_clipboard(page)
        if not clipboard.strip():
            clipboard = self._last_assistant_text(page)
        if not clipboard.strip():
            raise DeepSeekAuditError("Copy succeeded but clipboard/report text was empty")
        return clipboard

    def _dismiss_banners(self, page: Page) -> None:
        for name in (
            re.compile(r"accept all cookies", re.I),
            re.compile(r"accept all", re.I),
            re.compile(r"同意|接受全部|全部接受", re.I),
        ):
            locator = page.get_by_role("button", name=name)
            try:
                if locator.count() and locator.first.is_visible():
                    locator.first.click()
                    page.wait_for_timeout(400)
                    return
            except Exception:
                continue

    def _wait_for_chat_ready(self, page: Page) -> None:
        deadline = time.time() + (self.timeout_ms / 1000.0)
        last_text = ""
        while time.time() < deadline:
            last_text = ""
            try:
                last_text = page.inner_text("body")[:500]
            except Exception:
                pass
            if self._chat_input(page) is not None:
                return
            self._dismiss_banners(page)
            page.wait_for_timeout(1000)
        raise DeepSeekAuditError(
            "DeepSeek chat input did not appear. Complete login/human check in the opened Playwright browser. "
            f"Last page text: {last_text!r}"
        )

    def _chat_input(self, page: Page) -> Locator | None:
        for selector in CHAT_INPUT_SELECTORS:
            locator = page.locator(selector)
            try:
                count = locator.count()
            except Exception:
                continue
            for index in range(count):
                item = locator.nth(index)
                try:
                    if item.is_visible():
                        return item
                except Exception:
                    continue
        return None

    def _prepare_upload_files(self, files: list[Path]) -> list[Path]:
        prepared: list[Path] = []
        for path in files:
            if not path.is_file():
                raise DeepSeekAuditError(f"Missing upload file: {path}")
            suffix = path.suffix.lower()
            if suffix in {".md", ".txt", ".pdf", ".json", ".csv", ".html"}:
                prepared.append(path)
                continue
            upload_path = path.with_name(path.name + FALLBACK_UPLOAD_SUFFIX)
            upload_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
            prepared.append(upload_path)
        return prepared

    def _attach_files(self, page: Page, files: list[Path]) -> None:
        file_input = page.locator("input[type='file']")
        if file_input.count() == 0:
            attach = page.locator(".f02f0e25, [role='button']:near(textarea)")
            try:
                if attach.count():
                    attach.first.click()
                    page.wait_for_timeout(400)
            except Exception:
                pass
            file_input = page.locator("input[type='file']")

        if file_input.count() == 0:
            raise DeepSeekAuditError("Could not find DeepSeek file upload input")

        accepted = (file_input.first.get_attribute("accept") or "").lower()
        upload_paths: list[str] = []
        visible_names: list[str] = []
        for path in files:
            chosen = path
            if accepted and path.suffix.lower() not in accepted:
                chosen = path.with_name(path.name + FALLBACK_UPLOAD_SUFFIX)
                chosen.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
            upload_paths.append(str(chosen))
            visible_names.append(chosen.name)

        file_input.first.set_input_files(upload_paths)

        deadline = time.time() + 45
        while time.time() < deadline:
            body = ""
            try:
                body = page.inner_text("body")
            except Exception:
                pass
            if all(name in body for name in visible_names):
                return
            page.wait_for_timeout(500)
        raise DeepSeekAuditError(
            "DeepSeek did not show the attached files: " + ", ".join(visible_names)
        )

    def _start_new_chat(self, page: Page) -> None:
        new_chat = page.get_by_text(re.compile(r"^New chat$", re.I))
        try:
            if new_chat.count() and new_chat.first.is_visible():
                new_chat.first.click()
                page.wait_for_timeout(800)
        except Exception:
            pass

    def _send_button(self, page: Page) -> Locator:
        return page.locator(".ds-button--primary.ds-button--circle").last

    def _send_enabled(self, page: Page) -> bool:
        send = self._send_button(page)
        try:
            if send.count() == 0 or not send.is_visible():
                return False
            classes = send.get_attribute("class") or ""
            aria_disabled = (send.get_attribute("aria-disabled") or "").lower()
            return "ds-button--disabled" not in classes and aria_disabled != "true"
        except Exception:
            return False

    def _wait_for_send_enabled(self, page: Page, timeout_s: float = 60.0) -> bool:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if self._send_enabled(page):
                return True
            page.wait_for_timeout(300)
        return self._send_enabled(page)

    def _composer_text(self, page: Page) -> str:
        box = self._chat_input(page)
        if box is None:
            return ""
        try:
            return box.input_value() or ""
        except Exception:
            return ""

    def _fill_prompt(self, page: Page, chain_id: int, address: str) -> None:
        box = self._chat_input(page)
        if box is None:
            raise DeepSeekAuditError("DeepSeek textarea was not found")
        message = f"chain id: {chain_id}\n address:{address}"
        box.click()
        box.fill(message)
        if not self._wait_for_send_enabled(page):
            raise DeepSeekAuditError("DeepSeek send button stayed disabled after the prompt and files were attached")
        self._send_button(page).click()
        page.wait_for_timeout(800)
        if self._composer_text(page).strip():
            box.click()
            page.keyboard.press("Enter")
            page.wait_for_timeout(800)
        if self._composer_text(page).strip():
            raise DeepSeekAuditError("DeepSeek did not send the audit prompt")

    def _last_reply_action_buttons(self, page: Page) -> Locator:
        """Action icons for the latest assistant message only (not the whole page)."""
        last_reply = page.locator(".ds-assistant-message-main-content").last
        return last_reply.locator(
            "xpath=ancestor::div[contains(@class,'d7dc')][1]"
            "//div[@role='button' and contains(@class,'ds-button--xs')]"
        )

    def _visible_tooltip_texts(self, page: Page) -> list[str]:
        tips = page.locator(".ds-tooltip")
        texts: list[str] = []
        try:
            count = tips.count()
        except Exception:
            return texts
        for index in range(count):
            tip = tips.nth(index)
            try:
                if tip.is_visible():
                    text = (tip.inner_text() or "").strip()
                    if text:
                        texts.append(text)
            except Exception:
                continue
        return texts

    def _tooltip_for_button(self, page: Page, button: Locator) -> str:
        try:
            button.hover(timeout=ACTION_HOVER_TIMEOUT_MS)
        except Exception:
            return ""
        time.sleep(ACTION_PROBE_PAUSE_S)
        texts = self._visible_tooltip_texts(page)
        return texts[-1] if texts else ""

    def _find_button_by_tooltip(
        self,
        page: Page,
        tooltip_re: re.Pattern[str],
        *,
        prefer_first: bool = False,
    ) -> Locator | None:
        buttons = self._last_reply_action_buttons(page)
        try:
            count = buttons.count()
        except Exception:
            count = 0
        if count == 0:
            return None
        indices = range(count) if prefer_first else range(count - 1, -1, -1)
        for index in indices:
            button = buttons.nth(index)
            try:
                if not button.is_visible():
                    continue
            except Exception:
                continue
            tooltip = self._tooltip_for_button(page, button)
            if tooltip and tooltip_re.match(tooltip):
                return button
        return None

    def _find_copy_button(self, page: Page) -> Locator | None:
        # DeepSeek puts Copy first on the latest reply action row.
        buttons = self._last_reply_action_buttons(page)
        try:
            if buttons.count() > 0:
                first = buttons.first
                tooltip = self._tooltip_for_button(page, first)
                if tooltip and COPY_TOOLTIP_RE.match(tooltip):
                    return first
        except Exception:
            pass
        return self._find_button_by_tooltip(page, COPY_TOOLTIP_RE, prefer_first=True)

    def _find_regenerate_button(self, page: Page) -> Locator | None:
        return self._find_button_by_tooltip(page, REGENERATE_TOOLTIP_RE, prefer_first=False)

    def _reply_has_regenerate_tooltip(self, page: Page) -> bool:
        buttons = self._last_reply_action_buttons(page)
        try:
            count = buttons.count()
        except Exception:
            return False
        if count < 2:
            return False
        # Typical order: Copy, Regenerate, Like, ...
        for index in (1, count - 1):
            if index < 0 or index >= count:
                continue
            tooltip = self._tooltip_for_button(page, buttons.nth(index))
            if tooltip and REGENERATE_TOOLTIP_RE.match(tooltip):
                return True
        return self._find_regenerate_button(page) is not None

    def _assistant_count(self, page: Page) -> int:
        locator = page.locator(".ds-assistant-message-main-content")
        try:
            return locator.count()
        except Exception:
            return 0

    def _assistant_text(self, page: Page) -> str:
        locator = page.locator(".ds-assistant-message-main-content")
        try:
            if locator.count():
                return locator.last.inner_text() or ""
        except Exception:
            return ""
        return ""

    def _send_failed_span_visible(self, page: Page) -> bool:
        spans = page.locator("span")
        try:
            count = spans.count()
        except Exception:
            return False
        for index in range(count):
            span = spans.nth(index)
            try:
                if not span.is_visible():
                    continue
                text = (span.inner_text() or "").strip()
            except Exception:
                continue
            if text == SEND_FAILED_TEXT:
                return True
        return False

    def _retry_candidate_buttons(self, page: Page) -> list[Locator]:
        buttons: list[Locator] = []
        failed = page.locator("span", has_text=SEND_FAILED_TEXT)
        try:
            if failed.count():
                nearby = failed.first.locator(
                    "xpath=ancestor::*[.//*[@role='button']][1]//*[@role='button']"
                )
                for index in range(nearby.count()):
                    buttons.append(nearby.nth(index))
        except Exception:
            pass
        page_buttons = page.locator("[role='button']")
        try:
            count = page_buttons.count()
        except Exception:
            count = 0
        for index in range(count - 1, -1, -1):
            buttons.append(page_buttons.nth(index))
        return buttons

    def _find_retry_button(self, page: Page) -> Locator | None:
        named = page.get_by_role("button", name=RETRY_TOOLTIP_RE)
        try:
            if named.count() and named.last.is_visible():
                return named.last
        except Exception:
            pass
        seen: set[str] = set()
        for button in self._retry_candidate_buttons(page):
            try:
                if not button.is_visible():
                    continue
                handle = str(button.bounding_box())
                if handle in seen:
                    continue
                seen.add(handle)
            except Exception:
                continue
            tooltip = self._tooltip_for_button(page, button)
            if tooltip and RETRY_TOOLTIP_RE.match(tooltip):
                return button
        return None

    def _click_retry_if_send_failed(self, page: Page) -> bool:
        if not self._send_failed_span_visible(page):
            return False
        retry_button = self._find_retry_button(page)
        if retry_button is None:
            return False
        try:
            retry_button.click()
            page.wait_for_timeout(800)
            return True
        except Exception:
            return False

    def _wait_for_regenerate_button(self, page: Page, previous_replies: int = 0) -> None:
        deadline = time.time() + (self.timeout_ms / 1000.0)
        last_text = ""
        stable_since: float | None = None
        last_retry_at = 0.0
        while time.time() < deadline:
            if time.time() - last_retry_at >= 3 and self._click_retry_if_send_failed(page):
                last_retry_at = time.time()
                last_text = ""
                stable_since = None
            reply_count = self._assistant_count(page)
            assistant = self._assistant_text(page).strip() if reply_count > previous_replies else ""
            regenerate_ready = assistant and self._reply_has_regenerate_tooltip(page)
            if regenerate_ready:
                if assistant == last_text:
                    if stable_since is None:
                        stable_since = time.time()
                    elif time.time() - stable_since >= 3:
                        return
                else:
                    last_text = assistant
                    stable_since = time.time()
            page.wait_for_timeout(1000)
        raise DeepSeekAuditError(
            "Timed out waiting for the DeepSeek Regenerate tooltip button to appear after the reply finished"
        )

    def _read_clipboard(self, page: Page) -> str:
        try:
            page.bring_to_front()
        except Exception:
            pass
        for _ in range(5):
            try:
                text = page.evaluate("() => navigator.clipboard.readText()")
                if str(text or "").strip():
                    return str(text)
            except Exception:
                pass
            page.wait_for_timeout(300)
        return ""

    def _last_assistant_text(self, page: Page) -> str:
        text = self._assistant_text(page)
        if text.strip():
            return text
        selectors = [
            ".ds-markdown",
            ".markdown-body",
            "article",
        ]
        for selector in selectors:
            locator = page.locator(selector)
            try:
                if locator.count():
                    value = locator.last.inner_text()
                    if value and value.strip():
                        return value
            except Exception:
                continue
        return ""
