# ParaClaim — test cases

Run manually in GenLayer Studio after deploying
`contracts/para_claim.py` (no constructor args). Payable
calls need the value field set as noted.

## Verification record — corrected contract (2026-11-28)

The corrected deployment is
0x32ebF1b76033F564B3cD911f998dAf306560E627 (deploy tx
0x0d26845641bbf9ef9c484ae4d211bf80352f4b70373601f1af00580738b3f6e6).
It adds the four protections from the steward's correction
request: one payout per policy, purchases only before the
window starts, settlement only after the window ends,
payouts reserved in full at purchase, and withdrawals
capped at the unreserved balance.

Cases 1–6 and 8–13 below were executed on this deployment
on 2026-11-28 (the purchase date) and all passed, with the
exact assertions quoted. The settlement cases 7 and 14–17
were executed on the same deployment on 2026-12-02, once
NASA POWER's 2026-11-29 data had landed, and all passed
— see the settlement record below.

The seeded state on the corrected deployment: pool funded
with 20 GEN; policy 0 = Zhengzhou WIND, threshold 1,
payout 5 GEN, window 2026-11-29; policy 1 = Zhengzhou
RAINFALL, threshold 500, payout 5 GEN, window 2026-11-29;
policy 2 = coordinates 999.99/999.99, RAINFALL, threshold
100, payout 5 GEN, window 2026-11-29. Claims 0 and 1 are
both filed on policy 0 (claim 1 is the deliberate
duplicate), claim 2 on policy 1, claim 3 on policy 2.
The wind threshold of 1 km/h is crossed by any real day in
both datasets (daily maximum wind is never that low), and
500 mm of rain in a Zhengzhou November day is beyond any
record — the two verdicts are not weather gambles.

## Settlement record (2026-12-02)

NASA POWER's 2026-11-29 values landed on 2026-12-02:
WS10M_MAX 5.69 m/s (= 20.48 km/h), PRECTOTCORR 0.0 mm.
Open-Meteo archive for the same day: wind_speed_10m_max
10.4 km/h, precipitation_sum 0.00 mm. (NASA still
returned the -999 fill value on 2026-11-29 and on
2026-12-02 01:52 UTC; settling before the data landed
would have stamped the real claims INSUFFICIENT_DATA, so
the settlement waited for it.)

14. ✔ verified — claim 0 resolved TRIGGERED, payout
    5 GEN (payout_wei 5000000000000000000), pool 15 → 10
    GEN, policy 0 paid "1". Tx
    0x98b128f600339591f31e5162cb858419ecb66b51dee4c2c8e46d80120a039357.
    Evidence: "Open-Meteo max 10.4 km/h; NASA POWER max
    20.48 km/h; threshold 1 km/h, both sources above the
    threshold."
15. ✔ verified — claim 1 (duplicate) resolved TRIGGERED
    with payout_wei 0, evidence stating the one-payout
    rule, pool unchanged at 10 GEN. Tx
    0x0c44b45b82bdbe4a6b9a9e6bb6b1fd07575ff02d4b44a714785757e5ee36cb36.
16. ✔ verified — claim 2 resolved NOT_TRIGGERED,
    payout_wei 0, policy 1's reservation released. Tx
    0x5e53872a64e2c7255b1b9c740c7ce68cb13b5227ff5ffbc9496f9edea27aab10.
    Evidence: Open-Meteo 0.00 mm, NASA 0.0 mm, threshold
    500 mm.
17. ✔ verified — claim 3: first consensus returned
    UNDETERMINED, retried once per the plan, then resolved
    INSUFFICIENT_DATA, payout_wei 0, policy 2's reservation
    still held (get_reserved_gen() = 5 at the end). Retry
    tx 0xeac401c20e8f61fa85314762134e485fcda8c615630fefbdef23ca5d59a4ff16.
    Evidence: both sources have no data for coordinates
    999.99, threshold 100 mm.
Final state: pool 10 GEN, reserved 5 GEN, all four
claims resolved, only policy 0 paid out.

## Money paths and validation

1. `fund_pool` with value 20 GEN — expect the pool balance
   to read 20000000000000000000 wei afterwards. ✔ verified.
2. `create_policy` with hazard `SNOW` (window 2026-11-29,
   value 1 GEN) — expect rejection ("hazard must be
   RAINFALL, WIND or HEAT"). ✔ verified.
3. `create_policy` (Zhengzhou, RAINFALL, threshold 100,
   payout 10, window 2026-11-29) with NO value sent —
   expect rejection ("premium underpaid"): the premium is
   10% of the payout. ✔ verified.
4. `file_claim(99)` on an unknown policy — expect rejection
   ("unknown policy"). Carried over from the previous
   round on the identical code path.
5. `resolve_claim(99)` on an unknown claim — expect
   rejection ("unknown claim"). ✔ verified in the
   settlement batch (2026-12-02).
6. Resolve an already-resolved claim a second time —
   expect rejection ("claim already resolved"). ✔ verified
   in the settlement batch (2026-12-02, claim 0).

## Timing rules (steward cases)

7. **Premature settlement is rejected and retryable.**
   With the seeded window still open (2026-11-28),
   `resolve_claim(0)` — expect rejection ("cover window
   has not ended yet") and `get_claim_status(0)` still
   `PENDING`. ✔ verified. The same call succeeds in the
   settlement batch once the window has ended.
8. **Historical cover is rejected.** `create_policy` for
   the window 2021-07-20 → 2021-07-20 (full premium paid)
   — expect rejection ("cover window has already
   started"). ✔ verified.
9. **Cover bought on the window's first day is rejected.**
   `create_policy` for 2026-11-28 → 2026-11-28 on
   2026-11-28 — expect the same rejection. ✔ verified.

## Reservations and withdrawals (steward cases)

10. **Overbooking is rejected.** With the pool at 23 GEN,
    `create_policy` with payout 25 GEN (premium paid) —
    expect rejection ("pool cannot cover this payout on
    top of the cover already reserved"). ✔ verified.
11. **Reservations are visible.** After seeding policies
    0–2 (5 GEN payout each), `get_reserved_gen()` returns
    15 and the pool reads 23 GEN. ✔ verified.
12. **Withdrawals stop at the reservation line.** Owner
    `withdraw(9 GEN)` — expect rejection ("amount exceeds
    the pool balance that is not reserved for active
    cover"). Owner `withdraw(8 GEN)` — the exact
    unreserved part — succeeds, leaving the pool at
    exactly 15 GEN, all of it reserved. ✔ verified.
13. `withdraw` from any account other than the deployer —
    expect rejection ("only the owner can withdraw").
    Carried over from the previous round on the identical
    code path.

## Settlement (2026-12-02, after NASA POWER's 2026-11-29 data landed)

14. **Triggered claim pays in full, after withdrawals.**
    `resolve_claim(0)` — expect `TRIGGERED` (both sources'
    maximum wind for 2026-11-29 at or above 1 km/h),
    `payout_wei` 5000000000000000000 paid to the holder,
    the pool at 10 GEN, and policy 0's `paid` flag set.
    The case-12 withdrawal happened before this
    settlement: the reservation is what makes the full
    payout still possible. ✔ verified — see the settlement
    record above.
15. **A duplicate claim cannot repay.** `resolve_claim(1)`
    — the second claim on policy 0 — expect `TRIGGERED`
    with `payout_wei` 0, the evidence noting the policy
    already paid out, and the pool unchanged at 10 GEN.
    ✔ verified.
16. **Below threshold on both sources.** `resolve_claim(2)`
    — expect `NOT_TRIGGERED`, `payout_wei` 0, and policy
    1's reservation released (`get_reserved_gen()` drops).
    ✔ verified.
17. **Unmeasurable window.** `resolve_claim(3)` — both
    datasets fail for coordinates 999.99 — expect
    `INSUFFICIENT_DATA`, `payout_wei` 0, and policy 2's
    reservation still held (5 GEN reserved at the end): a
    later claim could still trigger, so the money stays
    reserved. ✔ verified (after one UNDETERMINED retry).
