"""One audit worker thread: claim, download, DeepSeek audit, callback, repeat."""

from __future__ import annotations

import threading
import time
import traceback
from pathlib import Path

from assignment_api import AssignmentError, fetch_assignment, save_audit
from deepseek_audit import DeepSeekAuditor
from slack_notify import SlackNotifyError, extract_audit_result, post_audit_report, should_post_audit_to_slack
from source_download import download_assignment_source, source_file_for_audit

RETRY_WAIT_SECONDS = 5 * 60


def log(thread_name: str, message: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] [{thread_name}] {message}", flush=True)


def run_worker(
    thread_name: str,
    stop_event: threading.Event,
    clipboard_lock: threading.Lock,
    cdp_endpoint: str,
    project_root: Path,
    contract_api: str,
    mcp_url: str,
    api_timeout: float,
    mcp_timeout: float,
    deepseek_timeout_ms: int,
) -> None:
    prompt_path = project_root / "prompt.md"
    while not stop_event.is_set():
        try:
            assignment = fetch_assignment(contract_api, timeout=api_timeout)
        except (AssignmentError, ValueError) as exc:
            log(thread_name, f"get_contract failed: {exc}; waiting 5 minutes")
            stop_event.wait(RETRY_WAIT_SECONDS)
            continue

        chain_id = int(assignment["chain_id"])
        address = str(assignment["address"])
        callback = str(assignment.get("callback") or "").strip()
        if not callback:
            callback = contract_api.rsplit("/api/get_contract", 1)[0] + "/api/save_audit"
        log(thread_name, f"claimed chain_id={chain_id} address={address}")

        audit_text = ""
        success = False
        try:
            job_dir = project_root / f"{chain_id}_{address}"
            job_dir.mkdir(parents=True, exist_ok=True)
            log(thread_name, f"created folder {job_dir}")

            download_assignment_source(
                assignment=assignment,
                output_root=project_root,
                prompt_path=prompt_path,
                mcp_url=mcp_url,
                timeout=mcp_timeout,
            )
            source_file = source_file_for_audit(job_dir)
            prompt_file = job_dir / "prompt.md"
            log(thread_name, f"downloaded source; attaching {prompt_file.name} and {source_file}")

            auditor = DeepSeekAuditor(
                cdp_endpoint,
                timeout_ms=deepseek_timeout_ms,
                clipboard_lock=clipboard_lock,
            )
            try:
                log(thread_name, "opening DeepSeek tab https://chat.deepseek.com/")
                auditor.start()
                audit_text = auditor.run_audit(
                    chain_id=chain_id,
                    address=address,
                    prompt_file=prompt_file,
                    source_file=source_file,
                )
            finally:
                auditor.close()
                log(thread_name, "closed DeepSeek tab")

            report_path = job_dir / "AUDIT_REPORT.md"
            report_path.write_text(audit_text, encoding="utf-8")
            success = True
            log(thread_name, f"saved {report_path}")
            if should_post_audit_to_slack(audit_text):
                try:
                    post_audit_report(
                        chain_id=chain_id,
                        address=address,
                        report_path=report_path,
                        audit_text=audit_text,
                        timeout=api_timeout,
                    )
                    log(thread_name, "posted audit report to Slack")
                except SlackNotifyError as exc:
                    log(thread_name, f"Slack post failed: {exc}")
            else:
                result = extract_audit_result(audit_text) or "UNKNOWN"
                log(thread_name, f"skipped Slack post for Audit Result: {result}")
        except Exception as exc:
            success = False
            audit_text = audit_text or f"{type(exc).__name__}: {exc}"
            log(thread_name, f"job failed: {exc}")
            traceback.print_exc()

        try:
            save_audit(
                callback_url=callback,
                chain_id=chain_id,
                address=address,
                audit=audit_text,
                success=success,
                timeout=api_timeout,
            )
            log(thread_name, f"callback success={success}")
        except AssignmentError as exc:
            log(thread_name, f"callback failed: {exc}")
