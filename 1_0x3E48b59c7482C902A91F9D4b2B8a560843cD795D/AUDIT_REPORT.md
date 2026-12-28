# APPENDIX A — PIN BLOCKS / UNAVAILABLE SOURCES

`PIN blocks: Ethereum: latest`

`Source unavailable: OPEN-ADDRESS: MintingHub (address not established); OPEN-ADDRESS: Frankencoin (ZCHF) token (address not established); OPEN-ADDRESS: Reserve (address not established); OPEN-ADDRESS: PositionFactory (address not established)`

# APPENDIX B — DISTINCT CREDIBLE POTENTIALLY MONETIZABLE FINDINGS ONLY

## Finding 1 — RC-1: Unbounded challenge period permits immediate liquidation and collateral discount capture

Classification: STATE UNVERIFIED

Evidence grade: CONDITIONAL

Security: High (potential)

Affected asset: Collateral token held by the Position contract (address OPEN; not independently verified)

Profit source: Position owner’s collateral inventory

Paying address(es): Position owner (address OPEN)

Current paying value: UNVERIFIED (depends on the specific position’s collateral balance and minted debt)

Funding: Attacker requires ZCHF to bid in the challenge auction; amount depends on position size and bid price (UNVERIFIED)

## Execution sequence

Step 1 — [CONDITIONAL] attacker → OPEN-ADDRESS: MintingHub :: `challenge(address position, uint256 size)` (selector OPEN) | Input/gate: Position contract must exist with `challengePeriod = 0`; attacker calls the hub to start a challenge on the position, supplying `size` collateral amount. | Impact/state after: Hub calls `Position.notifyChallengeStarted(size)`, increasing `challengedAmount`; the challenge becomes immediately active with zero duration.

Step 2 — [CONDITIONAL] attacker → OPEN-ADDRESS: MintingHub :: `bid(address position, uint256 size, uint256 amount)` (selector OPEN) | Input/gate: Attacker holds sufficient ZCHF and approves the hub; `amount` must meet the current bid price (which can be very low because the challenge period has elapsed instantly). | Impact/state after: Hub transfers ZCHF from attacker to the position (or to the hub) and records the bid; the challenge can be ended immediately.

Step 3 — [CONDITIONAL] attacker → OPEN-ADDRESS: MintingHub :: `end(address position)` (selector OPEN) | Input/gate: Challenge period is zero, so `end` is callable immediately after the bid. | Impact/state after: Hub calls `Position.notifyChallengeSucceeded(attacker, size)`, which reduces `minted` by `(minted * size) / collateralBalance` and transfers `size` collateral tokens to the attacker. The attacker receives the collateral at a discount, and the position owner bears the loss.

Root cause: The `Position` constructor (source.sol, constructor) accepts any `uint40 _challengePeriod` without enforcing a minimum value, allowing a position to be created with `challengePeriod = 0`. This removes the owner’s ability to avert a challenge, enabling an outsider to immediately liquidate the position and acquire collateral at an auction price.

Known prerequisites / blockers: (1) A position with `challengePeriod = 0` must exist. (2) The MintingHub source is unavailable; the exact function signatures, bid mechanics, and ZCHF flow cannot be verified. (3) The attacker must hold ZCHF to bid.

Exploit validation: not attempted (source modeled only; hub source unavailable)

Uncertainty / missing proof: The exact ZCHF amount required, the bid price formula, and whether the hub enforces any minimum challenge period outside the Position constructor are OPEN. The net profit depends on the discount between the auction price and the collateral market value, which is not established.

Category lens: Business Logic

# APPENDIX C — EXACTLY ONE LINE, APPLY THIS ORDER

Audit Result: INCONCLUSIVE