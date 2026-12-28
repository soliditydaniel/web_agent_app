**Appendix A — PIN BLOCKS / UNAVAILABLE SOURCES**

`PIN blocks: 1: latest`

`Source unavailable: none`

**Appendix B — DISTINCT CREDIBLE POTENTIALLY MONETIZABLE FINDINGS ONLY**

Finding 1 — **RC-01: Uninitialized GnosisSafeProxy allows public takeover via `setup()` at 0x06Ec984d35E893585172a6749fA0c408ECEF66ff**

Classification: STATE UNVERIFIED

Evidence grade: CONDITIONAL

Security: High (potential)

Affected asset: None currently held at the proxy (ETH balance 0; no token holdings per Etherscan) . Future deposits to the Safe address would be at risk.

Profit source: Any assets subsequently transferred to 0x06Ec984d35E893585172a6749fA0c408ECEF66ff by third parties.

Paying address(es): OPEN (future depositors to the Safe)

Current paying value: UNVERIFIED (0 ETH currently; no token balance)

Funding: No attacker capital required beyond gas; the attacker needs only to call `setup()` before any legitimate initialization.

**Execution sequence**

Step 1 — [CONDITIONAL] attacker → **0x06Ec984d35E893585172a6749fA0c408ECEF66ff** :: `setup(address[],uint256,address,bytes,address,address,uint256,address)` (selector: `0xb63e800d`) | Input/gate: attacker supplies `_owners = [attacker]`, `_threshold = 1`, `to = address(0)`, `data = "0x"`, `fallbackHandler = address(0)`, `paymentToken = address(0)`, `payment = 0`, `paymentReceiver = address(0)`. The call succeeds only if the proxy’s storage slot for `threshold` is 0. | Impact/state after: the proxy delegatecalls to its singleton implementation (OPEN: implementation address for 0x06Ec… is not verified in the provided source; Etherscan lists a similar match at 0xdab5dc22350f9a6aff03cf3d9341aad0ba42d2a6 but the proxy’s actual singleton is not confirmed) . The singleton executes `setupOwners` (internal), `internalSetFallbackHandler` (internal, handler = 0x0), and `setupModules` (internal, to = 0x0). No external token transfers occur. The attacker becomes the sole owner with threshold 1. Future calls to `execTransaction` from the attacker’s address will pass signature checks and can drain any assets later sent to the Safe.

Root cause: The singleton constructor sets `threshold = 1` only in the implementation’s own storage; a freshly deployed proxy has `threshold = 0` in its storage until `setup()` is called. The source code requires `threshold == 0` in `setupOwners` but does not prevent public invocation of `setup()` when the proxy is uninitialized.

Known prerequisites / blockers: The proxy must not have been initialized (no prior `setup()` call). Etherscan shows no transactions and no `SafeSetup` event for 0x06Ec…, supporting the uninitialized state . The actual singleton address and the proxy’s storage slot 0 value are OPEN; direct on-chain verification (e.g., calling `getThreshold()`) is required to confirm.

Exploit validation: source modeled (based on the provided Gnosis Safe v1.3.0 source and Etherscan metadata).

Uncertainty / missing proof: The proxy’s initialization status is not directly verified; the singleton implementation address is OPEN; no current assets are present, so monetary benefit is contingent on future deposits.

Category lens: Business Logic

**Appendix C — EXACTLY ONE LINE, APPLY THIS ORDER**

`Audit Result: NOT SAFE`