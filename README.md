# ParaClaim — parametric weather cover that settles itself

**Live demo:** https://genlayer-paraclaim.vercel.app/
**Contract (StudioNet):** 0x32ebF1b76033F564B3cD911f998dAf306560E627
**Explorer:** https://explorer-studio.genlayer.com/address/0x32ebF1b76033F564B3cD911f998dAf306560E627
**Deploy tx:** 0x0d26845641bbf9ef9c484ae4d211bf80352f4b70373601f1af00580738b3f6e6

Parametric weather insurance, end to end on GenLayer: a
cover pool, policies bought with a premium, and claims that
settle themselves against two independent weather datasets —
no adjuster, no screenshots, no argument.

## The problem

Parametric insurance pays out when a measured quantity
crosses an agreed threshold — rainfall above 100 mm in a
day, wind above 120 km/h, heat above 40 °C — instead of
when an adjuster agrees a loss happened. In principle it is
the fastest, cleanest form of cover. In practice the weak
point is the measurement: whoever reports the number
controls the payout, and a claimant's screenshot of one
weather website is not a settlement layer anyone should
trust with money.

## How ParaClaim works

1. **Fund the pool.** Anyone can underwrite cover by sending
   GEN to the contract's pool (`fund_pool`).
2. **Buy a policy.** `create_policy` stores the whole
   trigger on-chain as data: location (name, latitude,
   longitude), hazard (`RAINFALL`, `WIND` or `HEAT`), numeric
   threshold, payout, and cover window. The buyer pays a
   premium of 10% of the payout into the pool with the
   purchase. Nothing about the trigger lives in a prompt.
   Two rules guard the purchase: the window must not have
   started yet (cover is bought before the risk, never
   during or after it), and the policy's full payout is
   reserved in the pool at purchase — refused if the pool,
   net of earlier reservations, cannot carry it.
3. **File a claim** (`file_claim`) against the policy.
4. **Resolve it** (`resolve_claim`), once the cover window
   has ended — an early resolution is rejected and the
   claim stays pending. GenLayer validators fetch the same
   location and window from two independent public
   datasets — Open-Meteo's archive (ERA5-based) and
   NASA POWER (MERRA-2-based) — and take each source's
   maximum daily value inside the window:
   - `TRIGGERED` — both sources at or above the threshold:
     the payout is transferred to the policy holder in the
     same resolution.
   - `NOT_TRIGGERED` — both sources below it: the premium
     stays in the pool.
   - `INSUFFICIENT_DATA` — a source could not be read, or
     the two sources land on opposite sides of the
     threshold. Disagreement is its own terminal state,
     never a forced yes or no.
5. **Check the evidence.** The verdict word is agreed under
   strict_eq; the measured maxima from both sources are
   agreed under prompt_comparative and stored with the
   claim, next to the amount actually paid — so anyone can
   re-check the numbers a payout rests on.

The current date used by the timing rules is read from
public time sources and agreed by the validators under
strict_eq; when no date can be confirmed, the call fails
safely and can be retried.

## Pool protections

A pool that can be drained or double-spent is not
insurance, so four invariants are enforced in the contract:

- **One payout per policy.** A policy carries a paid flag;
  however many claims are filed against it, at most one
  resolution ever transfers its payout. A later claim that
  also triggers records the verdict with a zero payout and
  says why in its evidence.
- **Bought before the risk, settled after it.** Purchases
  for a window that has begun — or one in the past — are
  rejected, and so is settlement before the window ends.
- **No overbooking.** Every accepted policy's payout is
  reserved in full from purchase until it pays out or a
  claim settles `NOT_TRIGGERED`.
- **Withdrawals stop at the reservation line.** The owner
  (`withdraw`) can only take the part of the balance that
  is not reserved for active cover, so a triggered claim
  can never end up resolved with a zero payment because
  the pool was emptied first. Nobody but the owner can
  withdraw at all.

## The app

`app/` is a dependency-free web app (plain HTML/CSS/JS +
genlayer-js from CDN) that talks to the deployed contract
on StudioNet:

- Live pool balance, policy and claim counts (reads need no
  wallet).
- Buy-a-policy form with the premium calculated in the UI.
- Policy and claim lists with status, evidence and payout;
  file and resolve claims from the browser.
- Writes go through MetaMask on StudioNet and follow the
  full transaction lifecycle (submitted → accepted →
  finalized) in the UI.

Run it locally with any static server, e.g.
`npx serve app`, or open the live demo above.

## Repository layout

- `contracts/para_claim.py` — the Intelligent Contract.
- `app/` — the web app (deployed on Vercel).
- `tests/test_cases.md` — manual test cases for Studio,
  including the money paths.

## Verify it yourself

The linked contract carries the full verification sequence,
executed on it:

1. Open the live demo: the pool balance, the reserved
   amount, and the seeded policies/claims load from the
   contract with no wallet.
2. Policies 0–2 were bought on 2026-11-28 for the
   2026-11-29 window (buying for a window that has started
   is rejected — try a past window yourself and see).
   Claims 0 and 1 are two claims on policy 0 (Zhengzhou,
   WIND, threshold 1, payout 5 GEN): both resolved
   `TRIGGERED` after the window ended, but only claim 0
   was paid — claim 1's record shows a zero payout and
   states the one-payout rule.
3. Claim 2 (RAINFALL, threshold 500) ends `NOT_TRIGGERED`;
   claim 3 (invalid coordinates) ends `INSUFFICIENT_DATA`.
   Before the window ended, resolving claim 0 was rejected
   and the claim stayed `PENDING`; the owner's attempt to
   withdraw more than the unreserved balance was rejected
   too, and the payout still landed in full afterwards.

See `tests/test_cases.md` for the complete case list,
including the overbooking and premium paths.
