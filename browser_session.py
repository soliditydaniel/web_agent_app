"""Connect to an opened Playwright/Chromium session, launching one if needed."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path


DEFAULT_CDP_URL = "http://127.0.0.1:9222"


def cdp_url() -> str:
    return (os.getenv("PLAYWRIGHT_CDP_URL") or DEFAULT_CDP_URL).rstrip("/")


def cdp_ready(url: str, timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/json/version", timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return bool(payload.get("webSocketDebuggerUrl") or payload.get("Browser"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return False


def find_chromium_executable() -> str:
    configured = (os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or "").strip()
    if configured and Path(configured).is_file():
        return configured

    candidates: list[Path] = []
    browsers_root = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache" / "ms-playwright")
    if browsers_root.is_dir():
        candidates.extend(sorted(browsers_root.glob("chromium-*/chrome-linux/chrome"), reverse=True))
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    fallback = Path("/root/.cache/ms-playwright/chromium-1148/chrome-linux/chrome")
    candidates.append(fallback)

    for path in candidates:
        if path.is_file():
            return str(path)
    raise RuntimeError("No Chromium/Chrome executable found for Playwright")


def launch_debug_browser(project_root: Path, url: str) -> subprocess.Popen[str]:
    port = url.rsplit(":", 1)[-1]
    profile = project_root / ".browser-profile"
    profile.mkdir(parents=True, exist_ok=True)
    executable = find_chromium_executable()
    args = [
        executable,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-dev-shm-usage",
        "--no-sandbox",
        "--disable-blink-features=AutomationControlled",
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "https://chat.deepseek.com/",
    ]
    if not os.getenv("DISPLAY"):
        # Keep Chromium available without a desktop. DeepSeek blocks some
        # headless fingerprints, so launch with a normal browser user-agent.
        args.insert(1, "--headless=new")

    log_path = project_root / "browser.log"
    log_file = log_path.open("a", encoding="utf-8")
    process = subprocess.Popen(
        args,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    deadline = time.time() + 30
    while time.time() < deadline:
        if cdp_ready(url):
            return process
        if process.poll() is not None:
            raise RuntimeError(f"Chromium exited before CDP became ready; see {log_path}")
        time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for Playwright CDP at {url}")


def ensure_opened_playwright(project_root: Path) -> tuple[str, subprocess.Popen[str] | None]:
    url = cdp_url()
    if cdp_ready(url):
        return url, None
    process = launch_debug_browser(project_root, url)
    return url, process
