"""Download contract source through the cowboy MCP into {chain_id}_{address}."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from mcp_client import McpError, McpHttpClient

ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
EIP1967_IMPLEMENTATION_SLOT = (
    "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
)
EIP1822_PROXIABLE_SLOT = (
    "0xc5f16f0fcc639fa48a6947836d9850f504798523bf8c9a3a87d5876cf622bcf7"
)

CHAIN_ID_TO_MCP_NAME = {
    1: "ethereum",
    10: "optimism",
    56: "bsc",
    100: "gnosis",
    130: "unichain",
    137: "polygon",
    143: "monad",
    360: "shape",
    999: "hyperevm",
    1329: "sei",
    8453: "base",
    42161: "arbitrum",
    43114: "avalanche",
    4663: "robinhood",
    57073: "ink",
    80094: "bera",
    5042: "arc",
}

CHAIN_NAME_ALIASES = {
    "eth": "ethereum",
    "ethereum": "ethereum",
    "ethereum mainnet": "ethereum",
    "bnb": "bsc",
    "bsc": "bsc",
    "bnb smart chain": "bsc",
    "binance": "bsc",
    "binance smart chain": "bsc",
    "matic": "polygon",
    "polygon": "polygon",
    "polygon pos": "polygon",
    "arbitrum": "arbitrum",
    "arbitrum one": "arbitrum",
    "optimism": "optimism",
    "op": "optimism",
    "op mainnet": "optimism",
    "base": "base",
    "avalanche": "avalanche",
    "avax": "avalanche",
    "gnosis": "gnosis",
    "xdai": "gnosis",
    "unichain": "unichain",
    "uni": "unichain",
    "bera": "bera",
    "berachain": "bera",
    "hyperevm": "hyperevm",
    "hyperliquid": "hyperevm",
    "hyper": "hyperevm",
    "monad": "monad",
    "sei": "sei",
    "shape": "shape",
    "ink": "ink",
    "robinhood": "robinhood",
    "robinhood chain": "robinhood",
    "arc": "arc",
}

PUBLIC_RPCS = {
    1: [
        "https://ethereum.publicnode.com",
        "https://cloudflare-eth.com",
    ],
    10: ["https://optimism.publicnode.com"],
    56: ["https://bsc.publicnode.com"],
    100: ["https://gnosis.publicnode.com"],
    137: ["https://polygon-bor.publicnode.com"],
    8453: ["https://base.publicnode.com"],
    42161: ["https://arbitrum-one.publicnode.com"],
    43114: ["https://avalanche-c-chain.publicnode.com"],
    130: ["https://unichain.publicnode.com"],
    143: ["https://monad.publicnode.com"],
    999: ["https://hyperliquid.publicnode.com"],
    80094: ["https://berachain.publicnode.com"],
}


def folder_name(chain_id: int, address: str) -> str:
    return f"{chain_id}_{address}"


def mcp_chain_name(chain_id: int, chain_name: str) -> str:
    raw = (chain_name or "").strip().lower().replace("_", " ")
    raw = re.sub(r"\s+", " ", raw)
    if raw in CHAIN_NAME_ALIASES:
        return CHAIN_NAME_ALIASES[raw]
    compact = raw.replace(" ", "")
    if compact in CHAIN_NAME_ALIASES:
        return CHAIN_NAME_ALIASES[compact]
    if chain_id in CHAIN_ID_TO_MCP_NAME:
        return CHAIN_ID_TO_MCP_NAME[chain_id]
    if raw:
        return raw.replace(" ", "_")
    raise RuntimeError(f"Unable to map chain_id={chain_id} chain_name={chain_name!r} to MCP chain_name")


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def extract_source_and_meta(tool_result: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    structured = tool_result.get("structuredContent")
    if isinstance(structured, dict):
        source = structured.get("source")
        meta = structured.get("meta")
        if isinstance(source, str) and source.strip():
            return source, meta if isinstance(meta, dict) else {}

    source = ""
    meta: dict[str, Any] = {}
    for item in tool_result.get("content") or []:
        if not isinstance(item, dict) or item.get("type") != "text":
            continue
        text = str(item.get("text") or "")
        stripped = text.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, dict) and ("status" in parsed or "address" in parsed):
                meta = parsed
                continue
        if stripped and not source:
            source = text
    if not source.strip():
        raise RuntimeError(f"MCP get_contract_source returned no source: {tool_result}")
    return source, meta


def download_source(client: McpHttpClient, chain_name: str, address: str) -> tuple[str, dict[str, Any]]:
    result = client.call_tool(
        "get_contract_source",
        {"chain_name": chain_name, "address": address},
    )
    if result.get("isError"):
        raise RuntimeError(f"get_contract_source failed for {address}: {result}")
    source, meta = extract_source_and_meta(result)
    found = meta.get("found")
    if found is False:
        raise RuntimeError(f"MCP did not find source for {chain_name} {address}: {meta}")
    return source, meta


def _rpc_storage(rpc_url: str, address: str, slot: str, timeout: float) -> str | None:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_getStorageAt",
        "params": [address, slot, "latest"],
    }
    request = urllib.request.Request(
        rpc_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 web-exp-audit-worker",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError, ValueError):
        return None
    value = str((body or {}).get("result") or "")
    if not value.startswith("0x"):
        return None
    hex_value = value[2:].rjust(64, "0")
    addr = "0x" + hex_value[-40:]
    if addr.lower() == "0x" + ("0" * 40):
        return None
    if not ADDRESS_RE.match(addr):
        return None
    return addr


def resolve_implementation_address(
    chain_id: int,
    address: str,
    source: str,
    meta: dict[str, Any],
    timeout: float,
) -> str | None:
    for key in ("implementation_address", "implementation", "singleton"):
        candidate = str(meta.get(key) or "").strip()
        if ADDRESS_RE.match(candidate) and candidate.lower() != address.lower():
            return candidate

    looks_like_proxy = bool(
        meta.get("contract_role") == "proxy"
        or re.search(r"\b(SafeProxy|ERC1967|UUPS|TransparentUpgradeableProxy|delegatecall)\b", source)
        or "masterCopy()" in source
        or "function implementation(" in source
    )
    if not looks_like_proxy:
        return None

    slots = [EIP1967_IMPLEMENTATION_SLOT, EIP1822_PROXIABLE_SLOT]
    if "SafeProxy" in source or "masterCopy()" in source or "address internal singleton" in source:
        slots.append("0x0")

    rpc_urls = PUBLIC_RPCS.get(chain_id) or []
    if not rpc_urls:
        return None

    for rpc_url in rpc_urls:
        for slot in slots:
            impl = _rpc_storage(rpc_url, address, slot, timeout=timeout)
            if impl and impl.lower() != address.lower():
                return impl
    return None


def save_contract_bundle(
    output_dir: Path,
    assignment: dict[str, Any],
    source: str,
    meta: dict[str, Any],
    implementation: tuple[str, dict[str, Any], str] | None,
    prompt_text: str,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "assignment.json", assignment)
    write_json(output_dir / "metadata.json", meta)
    (output_dir / "source.sol").write_text(source, encoding="utf-8")
    (output_dir / "prompt.md").write_text(prompt_text, encoding="utf-8")

    if implementation is None:
        return output_dir / "source.sol"

    impl_source, impl_meta, impl_address = implementation
    impl_dir = output_dir / "implementation"
    impl_dir.mkdir(parents=True, exist_ok=True)
    write_json(impl_dir / "metadata.json", {**impl_meta, "address": impl_address})
    (impl_dir / "source.sol").write_text(impl_source, encoding="utf-8")
    return impl_dir / "source.sol"


def download_assignment_source(
    assignment: dict[str, Any],
    output_root: Path,
    prompt_path: Path,
    mcp_url: str,
    timeout: float,
) -> Path:
    chain_id = int(assignment["chain_id"])
    address = str(assignment["address"])
    chain_name = mcp_chain_name(chain_id, str(assignment.get("chain_name") or ""))
    output_dir = output_root / folder_name(chain_id, address)
    prompt_text = prompt_path.read_text(encoding="utf-8")

    client = McpHttpClient(mcp_url, timeout=timeout)
    client.initialize()
    source, meta = download_source(client, chain_name, address)

    implementation = None
    impl_address = resolve_implementation_address(chain_id, address, source, meta, timeout=min(timeout, 30.0))
    if impl_address:
        try:
            impl_source, impl_meta = download_source(client, chain_name, impl_address)
            implementation = (impl_source, impl_meta, impl_address)
        except (McpError, RuntimeError):
            implementation = None

    save_contract_bundle(output_dir, assignment, source, meta, implementation, prompt_text)
    return output_dir


def source_file_for_audit(job_dir: Path) -> Path:
    impl_dir = job_dir / "implementation"
    impl_source = impl_dir / "source.sol"
    if impl_dir.is_dir() and impl_source.is_file():
        return impl_source
    source = job_dir / "source.sol"
    if not source.is_file():
        raise RuntimeError(f"source.sol is missing in {job_dir}")
    return source
