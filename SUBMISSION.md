# ParaClaim — portal submission draft (Projects, type 41)

Form: https://portal.genlayer.foundation/submit-contribution/?type=41
Submit with the account that owns this repo. Character counts
verified against the form limits.

## Project name
ParaClaim

## Primary tag
DeFi

## One-liner (limit 180)
Parametric weather insurance on GenLayer: buy a policy, and validators settle the claim against two independent weather datasets — the payout moves in the same resolution.

## What is this project? (limit 1000)
ParaClaim is parametric weather insurance that settles itself. A cover pool holds GEN. A policy is stored on-chain as data — location, hazard (rainfall, wind or heat), threshold, payout, cover window — and is bought, before its window starts, with a premium of 10% of the payout. Each policy's payout is reserved in the pool at purchase, withdrawals cannot touch reserved cover, and each policy pays at most once, regardless of claim count. Claims settle only after the window ends: validators fetch the same location and window from two independent datasets, Open-Meteo (ERA5) and NASA POWER (MERRA-2), and take each source's maximum daily value. The claim triggers only when both sources agree the threshold was crossed; if they disagree, or a source cannot be read, the claim ends INSUFFICIENT_DATA. On a trigger the payout moves to the holder in the same resolution; both sources' maxima are stored with the claim. The web app drives the full lifecycle — fund, buy, claim, resolve.

## How-to steps
1. Open the live demo (Website link below). The pool balance, the reserved amount, policies and claims load from the contract with no wallet connected.
2. Read claims 0 and 1 — two claims on policy 0 (Zhengzhou, WIND, threshold 1, payout 5 GEN, window 2026-11-29): both are TRIGGERED, but only claim 0 was paid. Claim 1 records payout 0 under the one-payout-per-policy rule.
3. Read claim 2 (RAINFALL, threshold 500): NOT_TRIGGERED. Read claim 3 (invalid coordinates): INSUFFICIENT_DATA.
4. Check the protections in the contract's history: purchases for a started window, a 25 GEN overbooked policy, a premature resolution, and a withdrawal above the unreserved balance were all rejected; the owner withdrew only the unreserved 8 GEN and the triggered claim still paid in full.
5. Or run your own cycle: fund the pool, buy a policy for a future window in the app, file a claim, and resolve it after the window ends.

## Expected verification outcome (limit 500, stewards only)
Claims 0 and 1 (policy 0: Zhengzhou WIND, threshold 1, window 2026-11-29) both resolve TRIGGERED, but only claim 0 pays 5 GEN; claim 1 records payout 0 (one payout per policy). Claim 2 (RAINFALL, threshold 500) resolves NOT_TRIGGERED; claim 3 (invalid coordinates) resolves INSUFFICIENT_DATA. The pool ends at 10 GEN with 5 GEN reserved for policy 2. Started-window purchases, an overbooked 25 GEN policy, premature resolution and over-limit withdrawal are all rejected on the same contract.

## Website (required)
https://genlayer-paraclaim.vercel.app/

## GitHub
https://github.com/fulede9394/genlayer-paraclaim

## Contract link (optional field)
https://explorer-studio.genlayer.com/address/0x32ebF1b76033F564B3cD911f998dAf306560E627

## Evidence
- GitHub Repository (required): https://github.com/fulede9394/genlayer-paraclaim
- GenLayer Explorer Contract: https://explorer-studio.genlayer.com/address/0x32ebF1b76033F564B3cD911f998dAf306560E627

## Resubmission reply — "What changes did you make?" (limit 1000)
All four requested protections are implemented in the corrected contract (linked above) and were executed on it. (1) One payout per policy: claims 0 and 1 on policy 0 both resolved TRIGGERED, but only claim 0 was paid (5 GEN); claim 1's record shows payout 0 and its evidence states the one-payout rule. (2) Timing: create_policy rejects a window that has already started (verified with 2021 and same-day windows), and resolve_claim rejects settlement before the window ends (claim 0 stayed PENDING when resolved early, then settled after 2026-11-29). The current date is agreed by validators from public time sources under strict_eq. (3) Reservations: a policy's payout is reserved at purchase — a 25 GEN policy against a 23 GEN pool was rejected as overbooking — and the owner could withdraw only the unreserved 8 GEN; the triggered claim still paid in full afterwards. Repository test cases document each sequence end to end.

## Logo
Optional in the form — none yet; one can be generated before submitting.
