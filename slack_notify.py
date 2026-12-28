"""Post finished audit reports to Slack."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AUDIT_RESULT_RE = re.compile(
    r"Audit Result:\s*`?(NOT SAFE|INCONCLUSIVE|SAFE)`?",
    re.I,
)
SLACK_SKIP_RESULTS = {"SAFE", "INCONCLUSIVE"}

SLACK_API = "https://slack.com/api/chat.postMessage"
MAX_TEXT_CHARS = 35000


class SlackNotifyError(RuntimeError):
    """Raised when Slack rejects or cannot receive the audit message."""


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def slack_token() -> str:
    return (os.getenv("SLACK_BOT_TOKEN") or "").strip()


def slack_channel() -> str:
    return (os.getenv("SLACK_CHANNEL_ID") or "").strip()


def _clip(text: str) -> str:
    if len(text) <= MAX_TEXT_CHARS:
        return text
    omitted = len(text) - MAX_TEXT_CHARS
    return text[:MAX_TEXT_CHARS] + f"\n\n...[truncated {omitted} characters]"


def extract_audit_result(audit_text: str) -> str:
    matches = AUDIT_RESULT_RE.findall(audit_text or "")
    if not matches:
        return ""
    return matches[-1].upper()


def should_post_audit_to_slack(audit_text: str) -> bool:
    return extract_audit_result(audit_text) not in SLACK_SKIP_RESULTS


def build_audit_message(chain_id: int, address: str, report_path: Path, audit_text: str) -> str:
    header = (
        f"*Audit report saved*\n"
        f"chain_id: `{chain_id}`\n"
        f"address: `{address}`\n"
        f"file: `{report_path}`\n"
    )
    body = (audit_text or "").strip() or "(empty report)"
    return _clip(f"{header}\n{body}")


def post_audit_report(
    chain_id: int,
    address: str,
    report_path: Path,
    audit_text: str,
    timeout: float = 30.0,
) -> dict:
    token = slack_token()
    channel = slack_channel()
    if not token or not channel:
        raise SlackNotifyError("SLACK_BOT_TOKEN or SLACK_CHANNEL_ID is missing")

    payload = urllib.parse.urlencode(
        {
            "channel": channel,
            "text": build_audit_message(chain_id, address, report_path, audit_text),
            "unfurl_links": "false",
            "unfurl_media": "false",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        SLACK_API,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SlackNotifyError(f"HTTP {exc.code} from Slack: {detail}") from exc
    except urllib.error.URLError as exc:
        raise SlackNotifyError(f"Failed to call Slack: {exc}") from exc

    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SlackNotifyError("Slack did not return JSON") from exc
    if not result.get("ok"):
        raise SlackNotifyError(str(result.get("error") or result))
    return result
