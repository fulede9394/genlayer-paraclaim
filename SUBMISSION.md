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
ParaClaim is parametric weather insurance that settles itself. A cover pool holds GEN, funded by its underwriters. A policy is stored on-chain as data — location, hazard (rainfall, wind or heat), numeric threshold, payout and cover window — and is bought with a premium of 10% of the payout. When a claim is filed, GenLayer validators fetch the same location and window from two independent datasets, Open-Meteo (ERA5) and NASA POWER (MERRA-2), and take each source's maximum daily value in the window. The claim triggers only when both sources agree the threshold was crossed; if they disagree, or a source cannot be read, the claim ends INSUFFICIENT_DATA instead of forcing a verdict. On a trigger, the payout is transferred to the policy holder in the same resolution. The measured maxima from both sources are stored with the claim, so anyone can re-check the numbers a payout rests on. The web app drives the full lifecycle — fund, buy, claim, resolve — against the deployed contract.

## How-to steps
1. Open the live demo (Website link below). The pool balance, policies and claims load from the contract with no wallet connected.
2. Connect MetaMask on GenLayer StudioNet and fund the pool with 20 GEN.
3. Buy the seeded policy: Zhengzhou, latitude 34.76, longitude 113.68, RAINFALL, threshold 100, payout 10 GEN, window 2021-07-20 to 2021-07-20. The premium is 1 GEN.
4. File a claim on that policy and resolve it.
5. Read the claim: it ends TRIGGERED, the evidence names both sources' maxima, and 10 GEN has been paid to the holder. The dry-day policy (2021-01-15) ends NOT_TRIGGERED; the invalid-coordinates policy ends INSUFFICIENT_DATA.

## Expected verification outcome (limit 500, stewards only)
Resolving the claim on the seeded Zhengzhou policy (RAINFALL, threshold 100, 2021-07-20) ends TRIGGERED: Open-Meteo measured 164.2 mm and NASA POWER 306.96 mm, and 10 GEN is paid from the pool to the holder (pool goes 20 + 1 premium − 10 payout = 11 GEN). The 2021-01-15 policy ends NOT_TRIGGERED (both sources 0 mm); the latitude-999.99 policy ends INSUFFICIENT_DATA. All three are already executed on the linked contract — read claims 0, 1 and 2.

## Website (required)
https://genlayer-paraclaim.vercel.app/

## GitHub
https://github.com/fulede9394/genlayer-paraclaim

## Contract link (optional field)
https://explorer-studio.genlayer.com/address/0x2F6B5a19084B20C20d28B8CC37E3eAD2519B4602

## Evidence
- GitHub Repository (required): https://github.com/fulede9394/genlayer-paraclaim
- GenLayer Explorer Contract: https://explorer-studio.genlayer.com/address/0x2F6B5a19084B20C20d28B8CC37E3eAD2519B4602

## Logo
Optional in the form — none yet; one can be generated before submitting.
