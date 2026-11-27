# ParaClaim — parametric weather cover that settles itself

**Live demo:** https://genlayer-paraclaim.vercel.app/
**Contract (StudioNet):** 0x2F6B5a19084B20C20d28B8CC37E3eAD2519B4602
**Explorer:** https://explorer-studio.genlayer.com/address/0x2F6B5a19084B20C20d28B8CC37E3eAD2519B4602
**Deploy tx:** 0xe423ed89e222e7c8b78eeb6e42d912769c96ec9e2266e6b749a61d0c1bab2aa3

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
3. **File a claim** (`file_claim`) against the policy.
4. **Resolve it** (`resolve_claim`). GenLayer validators
   fetch the same location and window from two independent
   public datasets — Open-Meteo's archive (ERA5-based) and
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

The contract owner can withdraw from the pool (`withdraw`);
nobody else can touch it.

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

1. Open the live demo: the pool balance and the seeded
   policies/claims load from the contract with no wallet.
2. Connect MetaMask (StudioNet), fund the pool with 20 GEN,
   and buy the Zhengzhou flood policy (RAINFALL, threshold
   100, payout 10 GEN, 2021-07-20): the premium is 1 GEN.
3. File a claim and resolve it: both datasets measured that
   day far above 100 mm (Open-Meteo 164.2 mm, NASA POWER
   306.96 mm), so the claim ends `TRIGGERED` and 10 GEN
   lands with the holder — the claim record shows the
   evidence and the payout.

See `tests/test_cases.md` for the dry-day (`NOT_TRIGGERED`)
and unreachable-coordinates (`INSUFFICIENT_DATA`) paths.
