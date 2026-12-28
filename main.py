#!/usr/bin/env python3
"""Run audit worker thread(s) against the assignment API and DeepSeek chat."""

from __future__ import annotations

import argparse
import signal
import threading
from pathlib import Path

from browser_session import ensure_opened_playwright
from slack_notify import load_env_file
from worker import log, run_worker

DEFAULT_CONTRACT_API = "http://65.109.83.154:5000/api/get_contract"
DEFAULT_MCP_URL = "https://api.cowboy.center/newmcp"
THREAD_COUNT = 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DeepSeek contract audit worker")
    parser.add_argument(
        "--threads",
        type=int,
        default=THREAD_COUNT,
        help="Number of parallel audit worker threads (default: 1)",
    )
    parser.add_argument("--api-url", default=DEFAULT_CONTRACT_API)
    parser.add_argument("--mcp-url", default=DEFAULT_MCP_URL)
    parser.add_argument("--output-root", default=".")
    parser.add_argument("--api-timeout", type=float, default=30.0)
    parser.add_argument("--mcp-timeout", type=float, default=180.0)
    parser.add_argument("--deepseek-timeout-ms", type=int, default=20 * 60 * 1000)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    project_root = Path(args.output_root).resolve()
    project_root.mkdir(parents=True, exist_ok=True)
    load_env_file(project_root / ".env")
    prompt_path = project_root / "prompt.md"
    if not prompt_path.is_file():
        raise SystemExit(f"prompt.md is missing: {prompt_path}")

    cdp_endpoint, browser_process = ensure_opened_playwright(project_root)
    log("main", f"using Playwright CDP {cdp_endpoint}")

    stop_event = threading.Event()
    clipboard_lock = threading.Lock()

    def handle_stop(signum, _frame) -> None:
        log("main", f"received signal {signum}, stopping workers")
        stop_event.set()

    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    thread_count = max(1, args.threads)
    threads = []
    for index in range(thread_count):
        thread = threading.Thread(
            target=run_worker,
            name=f"worker-{index + 1}",
            kwargs={
                "thread_name": f"worker-{index + 1}",
                "stop_event": stop_event,
                "clipboard_lock": clipboard_lock,
                "cdp_endpoint": cdp_endpoint,
                "project_root": project_root,
                "contract_api": args.api_url,
                "mcp_url": args.mcp_url,
                "api_timeout": args.api_timeout,
                "mcp_timeout": args.mcp_timeout,
                "deepseek_timeout_ms": args.deepseek_timeout_ms,
            },
            daemon=True,
        )
        thread.start()
        threads.append(thread)

    try:
        while any(thread.is_alive() for thread in threads):
            for thread in threads:
                thread.join(timeout=0.5)
            if stop_event.is_set():
                break
    finally:
        stop_event.set()
        for thread in threads:
            thread.join(timeout=5)
        if browser_process is not None and browser_process.poll() is None:
            browser_process.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
