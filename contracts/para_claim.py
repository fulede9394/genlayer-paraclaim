# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import typing


@gl.evm.contract_interface
class _Wallet:
    class View:
        pass

    class Write:
        pass


def _pay(recipient: Address, amount: u256) -> None:
    # An account lives on the chain layer, so paying it is an
    # external message: it goes through this contract's ghost
    # contract and is delivered when the transaction finalizes.
    if int(amount) > 0:
        _Wallet(recipient).emit_transfer(value=amount)


def _extract_date(page: str, marker: str) -> str:
    # Pull a YYYY-MM-DD date out of a JSON page, right after the
    # given marker. Returns "" when the marker or a well-formed
    # date is not there.
    if page == "":
        return ""
    parts = page.split(marker)
    if len(parts) < 2:
        return ""
    cand = parts[1][:10]
    if len(cand) != 10:
        return ""
    if cand[4] != "-" or cand[7] != "-":
        return ""
    digits = cand[:4] + cand[5:7] + cand[8:10]
    if not digits.isdigit():
        return ""
    return cand


def fetch_today() -> str:
    # The current UTC date, read from public time sources. Two
    # independent sources are tried in order; the caller agrees
    # the result under strict_eq, so every validator must land
    # on the same date. Returns "" when neither source answers
    # readably - callers treat that as a safe, retryable failure,
    # never as a licence to skip the date rules.
    try:
        page = gl.nondet.web.render(
            "https://api.open-meteo.com/v1/forecast?latitude=51.50&longitude=0.00&current=temperature_2m&timezone=UTC",
            mode="text",
        )
    except Exception:
        page = ""
    found = _extract_date(page, '"current":{"time":"')
    if found == "":
        found = _extract_date(page, '"time": "')
    if found != "":
        return found
    try:
        page = gl.nondet.web.render(
            "https://worldtime.timezone.io/api/timezone/Etc/UTC",
            mode="text",
        )
    except Exception:
        page = ""
    found = _extract_date(page, '"utc_datetime": "')
    if found == "":
        found = _extract_date(page, '"datetime": "')
    return found


class ParaClaim(gl.Contract):
    """
    ParaClaim - parametric weather cover that settles itself.

    Parametric insurance pays out when a measured quantity
    crosses an agreed threshold - rainfall above 100 mm in a
    day, wind above 120 km/h, heat above 40 C - instead of
    when an adjuster agrees a loss happened. The product only
    works if the measurement itself cannot be argued with:
    one weather website's number, screenshotted by the
    claimant, is not a settlement layer.

    This contract is the whole product on-chain. A cover pool
    holds GEN, funded by whoever underwrites the cover.
    Policies are bought with a premium of 10% of the payout,
    paid into the pool at purchase. And the policy itself is
    data, not prose: the location (name, latitude, longitude),
    the hazard (RAINFALL, WIND or HEAT), the numeric
    threshold, the payout and the cover window (start and end
    dates) are all stored as structured fields. Nothing about
    the trigger lives in a prompt; the prompt only reads
    measurements against the stored numbers.

    When a claim is filed, validators fetch the same location
    and window from two independent public datasets -
    Open-Meteo's archive (ERA5-based) and NASA POWER
    (MERRA-2-based) - and take each source's maximum daily
    value inside the window. The verdict follows a two-source
    agreement rule, and only that rule:

      TRIGGERED        - both sources measured at or above
                         the threshold; the payout is
                         transferred to the policy holder in
                         the same resolution
      NOT_TRIGGERED    - both sources measured below it; the
                         premium stays in the pool
      INSUFFICIENT_DATA - a source could not be read, lacks
                         the variable, or the two sources
                         land on opposite sides of the
                         threshold

    One enthusiastic dataset cannot trigger a payout, and one
    silent dataset cannot block one: disagreement is its own
    terminal state, never a forced yes or no. The verdict
    word is agreed under strict_eq; the evidence - both
    sources' measured maxima and the dates they came from -
    is agreed under prompt_comparative and stored with the
    claim, so anyone can re-check the numbers the payout
    rests on.

    Four protections sit around that core, because a pool
    that can be drained or double-spent is not insurance:

      One payout per policy. A policy carries a paid flag;
      however many claims are filed against it, at most one
      resolution ever transfers its payout. A later claim
      that also triggers records the verdict with a zero
      payout and says why in its evidence.

      Cover is bought before the risk, settled after it. A
      policy can only be created while the current date -
      agreed by the validators from public time sources -
      is still before the window starts, and a claim can
      only be resolved once the current date is past the
      window end. Buying cover for a window that has begun,
      or for one in the past, is rejected, and so is an
      early settlement; a rejected settlement leaves the
      claim pending and retryable.

      Payouts are reserved, never overbooked. Creating a
      policy reserves its full payout inside the pool: the
      reservation is refused when the pool, net of existing
      reservations, cannot cover it. The reservation is held
      until the policy pays out or a claim settles
      NOT_TRIGGERED, so an accepted policy's money is
      always actually there.

      Withdrawals cannot touch reserved cover. The owner
      may only withdraw the part of the balance that is not
      reserved for active policies, so a triggered claim can
      never end up resolved with a zero payment because the
      pool was emptied first.
    """

    owner: Address

    policy_count: u256
    loc_names: TreeMap[u256, str]
    latitudes: TreeMap[u256, str]
    longitudes: TreeMap[u256, str]
    hazards: TreeMap[u256, str]
    thresholds: TreeMap[u256, str]
    payouts: TreeMap[u256, str]
    start_dates: TreeMap[u256, str]
    end_dates: TreeMap[u256, str]
    holders: TreeMap[u256, Address]
    policy_paid: TreeMap[u256, str]
    policy_reserved: TreeMap[u256, str]
    reserved_gen: u256

    claim_count: u256
    claim_policies: TreeMap[u256, u256]
    claim_statuses: TreeMap[u256, str]
    claim_evidence: TreeMap[u256, str]
    claim_payouts: TreeMap[u256, str]

    RAINFALL = "RAINFALL"
    WIND = "WIND"
    HEAT = "HEAT"

    PENDING = "PENDING"
    TRIGGERED = "TRIGGERED"
    NOT_TRIGGERED = "NOT_TRIGGERED"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"

    def __init__(self):
        self.owner = gl.message.sender_address
        self.policy_count = u256(0)
        self.claim_count = u256(0)
        self.reserved_gen = u256(0)

    @gl.public.write.payable
    def fund_pool(self) -> int:
        # Anyone can underwrite the pool; the GEN sent with the
        # call is the funding. Returns the pool balance after.
        assert gl.message.value > u256(0), "funding must send GEN"
        return int(self.balance)

    @gl.public.write.payable
    def create_policy(
        self,
        location_name: str,
        latitude: str,
        longitude: str,
        hazard: str,
        threshold: int,
        payout_gen: int,
        start_date: str,
        end_date: str,
    ) -> int:
        location_name = location_name.strip()
        latitude = latitude.strip()
        longitude = longitude.strip()
        hazard = hazard.strip().upper()
        start_date = start_date.strip()
        end_date = end_date.strip()

        assert len(location_name) >= 2, "location name too short"
        assert len(location_name) <= 80, "location name too long"
        assert len(latitude) >= 3, "latitude too short"
        assert len(latitude) <= 12, "latitude too long"
        assert len(longitude) >= 3, "longitude too short"
        assert len(longitude) <= 12, "longitude too long"
        assert (
            hazard == self.RAINFALL or hazard == self.WIND or hazard == self.HEAT
        ), "hazard must be RAINFALL, WIND or HEAT"
        assert threshold > 0, "threshold must be positive"
        assert threshold <= 100000, "threshold too large"
        assert payout_gen >= 1, "payout must be at least 1 GEN"
        assert payout_gen <= 100000, "payout too large"
        assert len(start_date) == 10, "start date must be YYYY-MM-DD"
        assert len(end_date) == 10, "end date must be YYYY-MM-DD"
        assert start_date <= end_date, "start date must not be after end date"

        # The premium is 10% of the payout, paid into the pool
        # with the purchase. Overpayment stays in the pool.
        payout_wei = u256(payout_gen) * u256(10**18)
        premium_wei = payout_wei // u256(10)
        assert gl.message.value >= premium_wei, "premium underpaid: the premium is 10 percent of the payout"

        # Overbooking guard: the new payout is reserved in
        # full, and the pool - net of what earlier policies
        # already reserved - must be able to carry it.
        reserved_wei = self.reserved_gen * u256(10**18)
        assert (
            reserved_wei + payout_wei <= self.balance
        ), "pool cannot cover this payout on top of the cover already reserved"

        # Cover is bought before the risk window starts. The
        # current date is agreed under strict_eq; when no date
        # can be confirmed the purchase fails safely and can
        # simply be retried.
        today = gl.eq_principle.strict_eq(fetch_today)
        assert today != "", "current date could not be confirmed"
        assert (
            start_date > today
        ), "cover window has already started: buy cover before the window starts"

        pid = self.policy_count
        self.loc_names[pid] = location_name
        self.latitudes[pid] = latitude
        self.longitudes[pid] = longitude
        self.hazards[pid] = hazard
        self.thresholds[pid] = str(threshold)
        self.payouts[pid] = str(payout_gen)
        self.start_dates[pid] = start_date
        self.end_dates[pid] = end_date
        self.holders[pid] = gl.message.sender_address
        self.policy_paid[pid] = "0"
        self.policy_reserved[pid] = "1"
        self.reserved_gen = self.reserved_gen + u256(payout_gen)
        self.policy_count = pid + u256(1)
        return int(pid)

    @gl.public.write
    def file_claim(self, policy_id: int) -> int:
        pid = u256(policy_id)
        assert pid in self.loc_names, "unknown policy"

        cid = self.claim_count
        self.claim_policies[cid] = pid
        self.claim_statuses[cid] = self.PENDING
        self.claim_evidence[cid] = ""
        self.claim_payouts[cid] = "0"
        self.claim_count = cid + u256(1)
        return int(cid)

    @gl.public.write
    def resolve_claim(self, claim_id: int) -> str:
        cid = u256(claim_id)
        assert cid in self.claim_statuses, "unknown claim"
        assert self.claim_statuses[cid] == self.PENDING, "claim already resolved"

        # Copy storage into locals: non-deterministic blocks may not
        # touch contract storage, they may only capture local values.
        pid = self.claim_policies[cid]
        latitude = self.latitudes[pid]
        longitude = self.longitudes[pid]
        hazard = self.hazards[pid]
        threshold = self.thresholds[pid]
        start_date = self.start_dates[pid]
        end_date = self.end_dates[pid]

        # Settlement happens only after the cover window has
        # ended. A premature resolution is rejected and the
        # claim stays pending, so it can be settled later.
        today = gl.eq_principle.strict_eq(fetch_today)
        assert today != "", "current date could not be confirmed"
        assert (
            today > end_date
        ), "cover window has not ended yet: claims settle after the window ends"

        # Deterministic source selection: the hazard stored in the
        # policy picks the measured variable in both datasets, and
        # the two URLs are built from the stored policy fields only.
        if hazard == self.RAINFALL:
            om_variable = "precipitation_sum"
            nasa_parameter = "PRECTOTCORR"
            unit = "mm of rain per day"
            om_unit = "mm"
            nasa_unit = "mm/day"
        elif hazard == self.WIND:
            om_variable = "wind_speed_10m_max"
            nasa_parameter = "WS10M_MAX"
            unit = "km/h maximum wind speed"
            om_unit = "km/h"
            nasa_unit = "m/s (multiply by 3.6 to get km/h)"
        else:
            om_variable = "temperature_2m_max"
            nasa_parameter = "T2M_MAX"
            unit = "degrees C maximum temperature"
            om_unit = "degrees C"
            nasa_unit = "degrees C"

        start_compact = start_date[:4] + start_date[5:7] + start_date[8:10]
        end_compact = end_date[:4] + end_date[5:7] + end_date[8:10]
        om_url = (
            "https://archive-api.open-meteo.com/v1/archive?latitude="
            + latitude
            + "&longitude="
            + longitude
            + "&start_date="
            + start_date
            + "&end_date="
            + end_date
            + "&daily="
            + om_variable
            + "&timezone=UTC"
        )
        nasa_url = (
            "https://power.larc.nasa.gov/api/temporal/daily/point?parameters="
            + nasa_parameter
            + "&community=RE&longitude="
            + longitude
            + "&latitude="
            + latitude
            + "&start="
            + start_compact
            + "&end="
            + end_compact
            + "&format=JSON"
        )

        def judge_trigger() -> str:
            try:
                om_page = gl.nondet.web.render(om_url, mode="text")
            except Exception:
                om_page = ""
            try:
                nasa_page = gl.nondet.web.render(nasa_url, mode="text")
            except Exception:
                nasa_page = ""
            prompt = f"""Decide whether a parametric weather policy triggered, using only the two datasets below.

Policy: hazard {hazard}, threshold {threshold} ({unit}), window {start_date} to {end_date}, location latitude {latitude}, longitude {longitude}.

From each dataset, take the MAXIMUM daily value of the measured variable inside the window (for a one-day window, that day's value). Open-Meteo reports in {om_unit}; NASA POWER reports in {nasa_unit} - convert NASA's value into {om_unit} before comparing.

--- Open-Meteo archive ---
{om_page[:2000]}

--- NASA POWER ---
{nasa_page[:2000]}

Reply with exactly one word, nothing else:
TRIGGERED - both datasets' maximum values are at or above the threshold
NOT_TRIGGERED - both datasets' maximum values are below the threshold
INSUFFICIENT_DATA - either dataset could not be read or lacks the variable, or the two datasets land on opposite sides of the threshold"""
            # Only an exact verdict word is accepted. Anything
            # else the model produces - extra words, negations,
            # partial matches - falls back to INSUFFICIENT_DATA
            # instead of being substring-matched into a verdict.
            raw = gl.nondet.exec_prompt(prompt).strip().upper()
            if raw == "TRIGGERED":
                return "TRIGGERED"
            if raw == "NOT_TRIGGERED":
                return "NOT_TRIGGERED"
            return "INSUFFICIENT_DATA"

        verdict = gl.eq_principle.strict_eq(judge_trigger)

        def summarize_evidence() -> str:
            try:
                om_page = gl.nondet.web.render(om_url, mode="text")
            except Exception:
                om_page = ""
            try:
                nasa_page = gl.nondet.web.render(nasa_url, mode="text")
            except Exception:
                nasa_page = ""
            prompt = f"""Summarize the measured evidence for a parametric weather claim in one or two short sentences, using only the two datasets below.

Policy: hazard {hazard}, threshold {threshold} ({unit}), window {start_date} to {end_date}. Open-Meteo reports in {om_unit}; NASA POWER reports in {nasa_unit} - convert NASA's value into {om_unit} in your summary.

--- Open-Meteo archive ---
{om_page[:2000]}

--- NASA POWER ---
{nasa_page[:2000]}

Name each source, its maximum daily value inside the window and the date of that maximum, and the threshold - for example: "Open-Meteo max 164.2 mm on 2021-07-20; NASA POWER max 306.96 mm on 2021-07-20; threshold 100 mm." If a source could not be read or lacks the variable, say so for that source."""
            return gl.nondet.exec_prompt(prompt).strip()

        evidence = gl.eq_principle.prompt_comparative(
            summarize_evidence,
            principle="Two summaries are equivalent when they name the same maximum value (allowing small rounding differences) from each of the two sources and the same threshold. Different wording does not make them different.",
        )

        # Settlement. The reservation taken at purchase time
        # guarantees the money is in the pool for an unpaid
        # policy, so a triggered first claim always pays in
        # full. The paid flag enforces one payout per policy
        # across every claim filed against it.
        paid = u256(0)
        if verdict == self.TRIGGERED:
            if self.policy_paid[pid] == "1":
                evidence = (
                    evidence
                    + " This policy already paid out on an earlier claim; the one-payout-per-policy rule means no second payment was made."
                )
            else:
                payout_wei = u256(int(self.payouts[pid])) * u256(10**18)
                if self.balance >= payout_wei:
                    _pay(self.holders[pid], payout_wei)
                    paid = payout_wei
                self.policy_paid[pid] = "1"
                if self.policy_reserved[pid] == "1":
                    self.policy_reserved[pid] = "0"
                    self.reserved_gen = self.reserved_gen - u256(
                        int(self.payouts[pid])
                    )
        elif verdict == self.NOT_TRIGGERED:
            # The window's weather is settled below the
            # threshold; this policy can never pay for this
            # window, so its reservation is released.
            if self.policy_reserved[pid] == "1":
                self.policy_reserved[pid] = "0"
                self.reserved_gen = self.reserved_gen - u256(int(self.payouts[pid]))

        self.claim_statuses[cid] = verdict
        self.claim_evidence[cid] = evidence
        self.claim_payouts[cid] = str(int(paid))
        return verdict

    @gl.public.write
    def withdraw(self, amount_wei: int) -> int:
        # The contract owner (whoever deployed it) can take GEN
        # back out of the pool - but only the part that is not
        # reserved for active cover. Reserved payouts stay in
        # the pool until their policies settle.
        assert gl.message.sender_address == self.owner, "only the owner can withdraw"
        amount = u256(amount_wei)
        assert amount > u256(0), "amount must be positive"
        free_wei = self.balance - self.reserved_gen * u256(10**18)
        assert (
            amount <= free_wei
        ), "amount exceeds the pool balance that is not reserved for active cover"
        _pay(self.owner, amount)
        return int(self.balance)

    @gl.public.view
    def get_policy(self, policy_id: int) -> typing.Any:
        pid = u256(policy_id)
        assert pid in self.loc_names, "unknown policy"
        return {
            "id": policy_id,
            "location_name": self.loc_names[pid],
            "latitude": self.latitudes[pid],
            "longitude": self.longitudes[pid],
            "hazard": self.hazards[pid],
            "threshold": self.thresholds[pid],
            "payout_gen": self.payouts[pid],
            "start_date": self.start_dates[pid],
            "end_date": self.end_dates[pid],
            "holder": str(self.holders[pid]),
            "paid": self.policy_paid[pid],
            "reserved": self.policy_reserved[pid],
        }

    @gl.public.view
    def get_claim(self, claim_id: int) -> typing.Any:
        cid = u256(claim_id)
        assert cid in self.claim_statuses, "unknown claim"
        return {
            "id": claim_id,
            "policy_id": int(self.claim_policies[cid]),
            "status": self.claim_statuses[cid],
            "evidence": self.claim_evidence[cid],
            "payout_wei": self.claim_payouts[cid],
        }

    @gl.public.view
    def get_claim_status(self, claim_id: int) -> str:
        cid = u256(claim_id)
        assert cid in self.claim_statuses, "unknown claim"
        return self.claim_statuses[cid]

    @gl.public.view
    def get_pool_balance(self) -> int:
        return int(self.balance)

    @gl.public.view
    def get_reserved_gen(self) -> int:
        return int(self.reserved_gen)

    @gl.public.view
    def get_policy_count(self) -> int:
        return int(self.policy_count)

    @gl.public.view
    def get_claim_count(self) -> int:
        return int(self.claim_count)
