"""Minimal Streamable HTTP MCP client for contract source downloads."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class McpError(RuntimeError):
    """Raised when the MCP server returns an error or an unexpected payload."""


class McpHttpClient:
    def __init__(self, url: str, timeout: float = 180.0) -> None:
        self.url = url
        self.timeout = timeout
        self._next_id = 1
        self._session_id: str | None = None

    def initialize(self) -> dict[str, Any]:
        result = self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "web-exp-audit-worker", "version": "1.0.0"},
            },
        )
        try:
            self._notify("notifications/initialized")
        except McpError:
            # Some Streamable HTTP servers accept initialize without this notice.
            pass
        return result

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self._rpc("tools/call", {"name": name, "arguments": arguments})

    def _notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._post(payload, expect_response=False)

    def _rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        request_id = self._next_id
        self._next_id += 1
        message = self._post(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params,
            },
            expect_response=True,
        )
        if message.get("id") not in (request_id, str(request_id), None):
            raise McpError(f"MCP response id mismatch: {message!r}")
        if "error" in message:
            raise McpError(f"MCP {method} failed: {message['error']}")
        result = message.get("result")
        if not isinstance(result, dict):
            raise McpError(f"MCP {method} returned unexpected result: {message!r}")
        return result

    def _post(self, payload: dict[str, Any], expect_response: bool) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id

        request = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                session_id = response.headers.get("Mcp-Session-Id")
                if session_id:
                    self._session_id = session_id
                raw = response.read().decode("utf-8")
                content_type = response.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise McpError(f"HTTP {exc.code} from MCP server: {detail}") from exc
        except urllib.error.URLError as exc:
            raise McpError(f"Failed to reach MCP server: {exc}") from exc

        if not expect_response:
            return {}
        return _parse_mcp_response(raw, content_type)


def _parse_mcp_response(raw: str, content_type: str) -> dict[str, Any]:
    text = raw.strip()
    if not text:
        raise McpError("MCP server returned an empty response")

    if "text/event-stream" in content_type or text.startswith("event:") or text.startswith("data:"):
        data_lines: list[str] = []
        parsed: dict[str, Any] | None = None
        for line in text.splitlines():
            if line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
                chunk = line[5:].lstrip()
                if not chunk:
                    continue
                try:
                    candidate = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                if isinstance(candidate, dict):
                    parsed = candidate
        if parsed is not None:
            return parsed
        if not data_lines:
            raise McpError(f"SSE response contained no data: {raw!r}")
        text = "\n".join(data_lines)

    try:
        message = json.loads(text)
    except json.JSONDecodeError as exc:
        raise McpError(f"MCP response was not JSON: {raw!r}") from exc
    if not isinstance(message, dict):
        raise McpError(f"MCP response was not an object: {message!r}")
    return message
