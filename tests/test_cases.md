# ParaClaim — test cases

Run manually in GenLayer Studio after deploying
`contracts/para_claim.py` (no constructor args). Payable
calls need the value field set as noted.

## Verification record (2026-11-26)

All 11 cases pass. Cases 1, 4, 7, 8 and 9 were verified on
the shipped deployment
(0x2F6B5a19084B20C20d28B8CC37E3eAD2519B4602): pool funded
with 20 GEN, flood-day claim TRIGGERED with the 10 GEN
payout paid out, dry-day claim NOT_TRIGGERED, invalid
coordinates INSUFFICIENT_DATA, final pool 13 GEN.

Cases 2, 3, 5, 6, 10 and 11 were verified on a fresh
instance of this exact source
(0xa7f43ECA6E7a0E7073bB8A74401A9398d748b79e), seeded the
same way (its claim also resolved TRIGGERED): GenLayer
Studio cannot re-attach its Run panel to an existing
deployment by address, so the rejection paths were run
where the panel can send calls. Every rejection carried
the exact assertion quoted in the case, the owner's 1 GEN
withdrawal succeeded, and a second account's withdrawal
was rejected.

All expected weather values were checked against both
datasets beforehand (Open-Meteo archive and NASA POWER,
fetched 2026-11-26):

- Zhengzhou (34.76, 113.68), 2021-07-20, rainfall:
  Open-Meteo precipitation_sum 164.20 mm; NASA POWER
  PRECTOTCORR 306.96 mm/day. Both far above a 100 mm
  threshold (the July 2021 Henan flood day).
- Zhengzhou, 2021-01-15, rainfall: Open-Meteo 0.00 mm;
  NASA POWER 0.0 mm/day. Both below any positive threshold.

## Money paths and validation

1. `fund_pool` with value 20 GEN — expect it to return the
   pool balance in wei, and `get_pool_balance()` to return
   20000000000000000000.
2. `create_policy` with hazard `SNOW` — expect rejection
   ("hazard must be RAINFALL, WIND or HEAT").
3. `create_policy("Zhengzhou", "34.76", "113.68", "RAINFALL", 100, 10, "2021-07-20", "2021-07-20")`
   with NO value sent — expect rejection ("premium
   underpaid"): the premium is 10% of the 10 GEN payout,
   i.e. 1 GEN.
4. The same call with value 1 GEN — expect policy id `0`,
   `get_policy_count()` returns `1`, and the pool balance
   is now 21 GEN.
5. `file_claim(99)` on an unknown policy — expect rejection
   ("unknown policy").
6. `resolve_claim(99)` on an unknown claim — expect rejection
   ("unknown claim").

## Non-deterministic verdict paths

7. File a claim on policy 0 (case 4) and resolve it. Both
   datasets measured extreme rainfall on 2021-07-20, well
   above the 100 mm threshold. Expect `TRIGGERED`; the
   claim's `payout_wei` is 10000000000000000000 (10 GEN,
   paid to the holder) and the pool balance drops to 11 GEN.
   The evidence names both maxima (about 164 mm and about
   307 mm).
8. Create the same policy with the window moved to the dry
   day — `create_policy("Zhengzhou", "34.76", "113.68", "RAINFALL", 100, 10, "2021-01-15", "2021-01-15")`
   with value 1 GEN — file a claim and resolve it. Both
   datasets measured 0 mm. Expect `NOT_TRIGGERED` and
   `payout_wei` 0.
9. Create a policy with coordinates no dataset can serve —
   `create_policy("Nowhere", "999.99", "113.68", "RAINFALL", 100, 10, "2021-07-20", "2021-07-20")`
   with value 1 GEN — file a claim and resolve it. Both
   source requests fail, so there is nothing to measure.
   Expect `INSUFFICIENT_DATA` and `payout_wei` 0.
10. Resolve an already-resolved claim a second time —
    expect rejection ("claim already resolved").
11. `withdraw` from any account other than the deployer —
    expect rejection ("only the owner can withdraw"). The
    owner can withdraw up to the pool balance.
