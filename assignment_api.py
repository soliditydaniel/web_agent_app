"""Assignment API helpers for claiming contracts and saving audits."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class AssignmentError(RuntimeError):
    """Raised when the assignment API cannot provide a usable contract."""


def fetch_assignment(api_url: str, timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(api_url, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise AssignmentError(f"HTTP {exc.code} from {api_url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise AssignmentError(f"Failed to call {api_url}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise AssignmentError(f"{api_url} did not return JSON") from exc

    if not isinstance(payload, dict):
        raise AssignmentError(f"{api_url} returned unexpected payload: {payload!r}")
    if payload.get("error"):
        raise AssignmentError(str(payload.get("error")))

    chain_id = payload.get("chain_id")
    address = str(payload.get("address") or "").strip()
    chain_name = str(payload.get("chain_name") or "").strip()
    callback = str(payload.get("callback") or "").strip()
    if chain_id is None or not address:
        raise AssignmentError(f"Assignment is missing chain_id or address: {payload}")

    payload["chain_id"] = int(chain_id)
    payload["address"] = address
    payload["chain_name"] = chain_name
    payload["callback"] = callback
    return payload


def save_audit(
    callback_url: str,
    chain_id: int,
    address: str,
    audit: str,
    success: bool,
    timeout: float,
) -> dict[str, Any]:
    if not callback_url:
        raise AssignmentError("callback URL is empty")

    body = json.dumps(
        {
            "chain_id": chain_id,
            "address": address,
            "audit": audit,
            "success": bool(success),
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        callback_url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise AssignmentError(f"HTTP {exc.code} from {callback_url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise AssignmentError(f"Failed to call {callback_url}: {exc}") from exc

    if not raw.strip():
        return {}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}
    return payload if isinstance(payload, dict) else {"raw": payload}
