# APPENDIX A — PIN BLOCKS / UNAVAILABLE SOURCES

PIN blocks: 1: latest

Source unavailable: none

# APPENDIX B — DISTINCT CREDIBLE POTENTIALLY MONETIZABLE FINDINGS ONLY

## Finding 1 — Uninitialized WalletSimple proxy allows unauthorized takeover and fund theft (0x1c608E082aD2a2B43B8b18fee913c624192242e0)

Classification: LIVE FUNDED

Evidence grade: PIN-SUPPORTED

Security: Critical

Affected asset: ETH (and any ERC-20 tokens held by the proxy)

Profit source: Proxy contract balance

Paying address(es): 0x1c608E082aD2a2B43B8b18fee913c624192242e0

Current paying value: 0.000001 ETH (PIN-confirmed balance)

Funding: None required (no attacker capital beyond gas)

## Execution sequence

Step 1 — [PIN-SUPPORTED] attacker → 0x1c608E082aD2a2B43B8b18fee913c624192242e0 :: init(address[]) | Input/gate: Caller is any address. Contract must be uninitialized. Provide `allowedSigners` array containing three attacker-controlled addresses. | Impact/state after: Internal/nested call 0x1c608E082aD2a2B43B8b18fee913c624192242e0::delegatecall → 0xe5DcdC13B628c2df813DB1080367E929c1507Ca0::init(address[]); proxy storage `initialized` set to `true`; `signers` mapping populated with attacker addresses. Attacker gains full control of the wallet.

Step 2 — [PIN-SUPPORTED] attacker → 0x1c608E082aD2a2B43B8b18fee913c624192242e0 :: sendMultiSig(address,uint256,bytes,uint256,uint256,bytes) | Input/gate: `msg.sender` must be one of the attacker-controlled signers. Provide `toAddress` = attacker-controlled address, `value` = 0.000001 ETH, `data` = "0x", `expireTime` = future timestamp, `sequenceId` = 1 (valid initial sequence ID), `signature` = valid signature from a second attacker-controlled signer. | Impact/state after: Internal/nested calls: 0x1c608E082aD2a2B43B8b18fee913c624192242e0::delegatecall → 0xe5DcdC13B628c2df813DB1080367E929c1507Ca0::sendMultiSig(...); `verifyMultiSig` validates signatures; `tryInsertSequenceId(1)` records sequence ID; low-level call 0x1c608E082aD2a2B43B8b18fee913c624192242e0 → attacker-controlled address::call{value: 0.000001 ETH}(""); proxy ETH balance transferred to attacker.

Root cause: The `init(address[])` function is publicly callable on an uninitialized proxy, allowing any caller to set themselves as the sole controlling signers and subsequently drain the wallet. Source location: `WalletSimple.init` (`onlyUninitialized` modifier).

Known prerequisites / blockers: The proxy must be uninitialized. On-chain evidence shows no `init` transaction in the proxy’s transaction history, strongly indicating the contract remains uninitialized.

Exploit validation: Not attempted (source modeled; PIN evidence supports uninitialized state).

Uncertainty / missing proof: Exact initialization status is inferred from absence of an `init` transaction; direct storage read not performed. The attacker-controlled address for Step 2 is OPEN (not supplied). Maximal payable amount for this specific instance is 0.000001 ETH, but the mechanism applies to any uninitialized WalletSimple proxy holding assets.

Category lens: Invalid Input (uninitialized state) / Business Logic

# APPENDIX C — EXACTLY ONE LINE, APPLY THIS ORDER

Audit Result: NOT SAFE