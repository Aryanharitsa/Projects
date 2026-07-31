"""TITAN Adversary — detector-evasion red-team lab (round-21, day-100).

Every prior TITAN surface is *defensive*: score, cluster, propagate,
follow, brief, suppress, file.  Adversary inverts the arrow.  It is
the deterministic red-team that searches transaction-pattern space
for the account that *would evade* the current detector
configuration — the shape that scores CLEAR (< 40) or LOW (< 60)
while executing the mechanics of one of the six canonical
laundering typologies.

Every synthesised attack is scored by the exact same
`risk.score_accounts()` call the AML Console runs, so an evasion
is not a hypothetical.  It is a working exploit against the rules
this instance would ship to production tomorrow.

Physics
=======

1.  **Attack templates** — six typology-shaped generators
    (STRUC · FAN · RTRP · VBRST · ROUND · LAYER).  Each declares
    a small parameter grid; each parameter carries a `plausibility`
    prior per value so the ranker can prefer attacks a real launderer
    would actually run.
2.  **Sweep** — the cartesian product of a template's parameters is
    materialised as a batch of synthetic transactions attributed to
    a single target account (`ADV-TARGET-001`).  A minimal set of
    baseline transactions is prepended so per-account normalisation
    (average, baseline windows) has something to compare against.
3.  **Scoring** — `risk.score_accounts()` runs on the batch; the
    target account's `risk_score`, `band`, `factors` (per-detector
    points), `sanctions_hits`, and `adverse_media` are captured.
4.  **Composite** —
        evasion       = clip(100 − risk_score, 0, 100)
        stealth       = clip(100 − max_factor_points, 0, 100)
        plausibility  = geometric-mean of parameter plausibility priors
        composite     = 0.55·evasion + 0.30·stealth + 0.15·plausibility
    Weights renormalise if a component is unavailable (e.g. no
    stealth signal because every detector fired).
5.  **Hardening delta** — for the strongest-triggered detector the
    engine computes the smallest weight multiplier `k` such that
    `k · factor.points` is enough to push the account's total score
    into the SUSPICIOUS band (≥ 60).  A candidate is `hardenable`
    iff any single detector's weight multiplier is ≤ 3× the current
    weight and would not exceed the MAX_WEIGHT ceiling.
6.  **Aggregation** — the surviving evasions are grouped by
    template and by detector-to-harden.  A per-template `resistance`
    is `100 − mean(composite of surviving evasions of that template)`
    (100 = template fully caught, 0 = template evades every time).
    Overall `resistance` is the arithmetic mean of per-template
    resistances.

The engine is deterministic: same target, same templates, same
weight config → byte-equal `report_id`.

Byte-stable IDs
===============

    attack_id  = sha1(template · sorted(params) · target_typology)[:12]
    report_id  = sha256(sorted(attack_ids) · weights_sha1 · limit)[:16]

The report_id lets change-control record which exact adversary run
approved a hardening proposal.  A subsequent Horizon simulation
using the same weights_override will surface the same delta on the
backlog.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import risk as risk_engine


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ADVERSARY_VERSION = "1.0.0"

TARGET_ACCOUNT = "ADV-TARGET-001"
TARGET_NAME = "Neptune Coastal Holdings"

# Deterministic anchor timestamp for every synthesised batch.  We never
# use `datetime.now()` — the engine is a pure function of its inputs
# so an approver can reproduce the report byte-for-byte weeks later.
ANCHOR = datetime(2026, 6, 1, 10, 0, 0, tzinfo=timezone.utc)

DEFAULT_LIMIT = 20
MAX_LIMIT = 40

CTR = 10_000.0  # US CTR reporting threshold — anchors structuring.

BAND_THRESHOLDS = {"medium": 30.0, "high": 60.0, "critical": 80.0}
FLAG_BAND = "high"   # the risk engine uses this label for score ≥ 60.
FLAG_SCORE = BAND_THRESHOLDS[FLAG_BAND]

COMPOSITE_WEIGHTS = {
    "evasion": 0.55,
    "stealth": 0.30,
    "plausibility": 0.15,
}

MAX_HARDENING_MULTIPLIER = 3.0  # cap the weight-bump we'll recommend

# Verdict ladder for the composite score.
VERDICT_LADDER: Tuple[Tuple[float, str, str, str], ...] = (
    (85.0, "SEVERE", "rose",   "Deployable evasion — analyst would not see this at all."),
    (65.0, "MATERIAL", "amber", "Working evasion — case would slip into LOW / CLEAR band."),
    (45.0, "PLAUSIBLE", "amber", "Weak evasion — case would surface but at low priority."),
    (0.0,  "CAUGHT",   "emerald","No evasion — detector configuration handles this shape."),
)

# Overall resistance verdict.
RESISTANCE_LADDER: Tuple[Tuple[float, str, str], ...] = (
    (85.0, "HARDENED",   "emerald"),
    (65.0, "RESILIENT",  "teal"),
    (45.0, "SOFT",       "amber"),
    (0.0,  "EXPOSED",    "rose"),
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _iso(dt: datetime) -> str:
    """ISO-8601 with trailing Z for UTC — matches risk.py's normaliser."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _geomean(values: Sequence[float]) -> float:
    """Geometric mean, clipped so a single zero doesn't collapse it."""
    if not values:
        return 0.0
    lg = 0.0
    for v in values:
        # Clip so a p=0 doesn't wipe the product out; we treat "0" as
        # "very implausible" but survivable.
        vv = max(0.02, min(1.0, float(v)))
        lg += math.log(vv)
    return math.exp(lg / len(values))


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _band_for(score: float) -> str:
    if score >= BAND_THRESHOLDS["critical"]:
        return "critical"
    if score >= BAND_THRESHOLDS["high"]:
        return "high"
    if score >= BAND_THRESHOLDS["medium"]:
        return "medium"
    return "low"


def _verdict_for(composite: float) -> Tuple[str, str, str]:
    for threshold, label, colour, blurb in VERDICT_LADDER:
        if composite >= threshold:
            return (label, colour, blurb)
    return ("CAUGHT", "emerald", VERDICT_LADDER[-1][3])


def _resistance_verdict(resistance: float) -> Tuple[str, str]:
    for threshold, label, colour in RESISTANCE_LADDER:
        if resistance >= threshold:
            return (label, colour)
    return ("EXPOSED", "rose")


# ---------------------------------------------------------------------------
# Attack template definitions.
#
# Each template's parameter grid stays deliberately small — we ship a
# few dozen combinations per template, not thousands, so the entire
# sweep is 100-200 scoring calls end-to-end (well under 2s on a laptop).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AttackParam:
    key: str
    label: str
    values: Tuple[Any, ...]
    plausibility: Tuple[float, ...]
    unit: str = ""

    def plausibility_for(self, value: Any) -> float:
        for v, p in zip(self.values, self.plausibility):
            if v == value:
                return float(p)
        return 0.5


@dataclass(frozen=True)
class AttackTemplate:
    code: str
    label: str
    typology: str
    tagline: str
    description: str
    params: Tuple[AttackParam, ...]
    counterparty_pool: Tuple[str, ...]
    geo_pool: Tuple[str, ...]
    channels: Tuple[str, ...]

    def combinations(self) -> Iterable[Dict[str, Any]]:
        keys = [p.key for p in self.params]
        value_lists = [p.values for p in self.params]
        for combo in itertools.product(*value_lists):
            yield dict(zip(keys, combo))


TEMPLATES: Tuple[AttackTemplate, ...] = (
    AttackTemplate(
        code="STRUC",
        label="Structuring around the CTR band",
        typology="SMURF",
        tagline="Sub-CTR deposits spread across the 24h detection window",
        description=(
            "The structuring detector fires on ≥3 deposits landing in the "
            "USD 40–50k CTR-adjacent band within a rolling 24h window. "
            "This template sweeps candidate deposits sized inside and just "
            "below that band, spread across 12h to 120h — so some grids "
            "trigger and some slip through the window gate, giving the "
            "hardener a clean pair to tune against."
        ),
        params=(
            AttackParam(
                key="amount_per_tx",
                label="Amount per transaction",
                values=(48000.0, 44000.0, 41500.0, 38500.0),
                plausibility=(0.7, 0.85, 0.9, 0.85),
                unit="USD",
            ),
            AttackParam(
                key="n_transactions",
                label="Number of transactions",
                values=(3, 4, 5),
                plausibility=(0.85, 0.9, 0.75),
            ),
            AttackParam(
                key="hours_span",
                label="Hours spanning the deposits",
                values=(12, 22, 30, 48, 96),
                plausibility=(0.6, 0.85, 0.9, 0.85, 0.7),
                unit="hours",
            ),
            AttackParam(
                key="channel_mix",
                label="Channel mix",
                values=("wire", "mixed"),
                plausibility=(0.7, 0.9),
            ),
        ),
        counterparty_pool=(
            "PAY-DELTA-77",
            "PAY-DELTA-91",
            "PAY-KAPPA-14",
            "PAY-OMEGA-03",
            "PAY-SIGMA-52",
        ),
        geo_pool=("US", "US", "GB", "US"),
        channels=("wire", "ach", "card"),
    ),
    AttackTemplate(
        code="FAN",
        label="Fan-out through mule ring",
        typology="MULE",
        tagline="Disperse funds across recipients hovering near the FAN gate",
        description=(
            "The fan-out detector fires when a single account transacts with "
            "≥ FAN_DEGREE_HIGH distinct recipients.  This template sweeps "
            "counterparty counts either side of that gate — some grids "
            "trigger fan-out, some sit one recipient shy — while varying "
            "per-recipient amount so downstream detectors (round-amount, "
            "structuring) also get a workout."
        ),
        params=(
            AttackParam(
                key="n_counterparties",
                label="Recipient count",
                values=(4, 6, 8, 10, 12),
                plausibility=(0.85, 0.9, 0.85, 0.7, 0.55),
            ),
            AttackParam(
                key="amount_per_tx",
                label="Amount per recipient",
                values=(45000.0, 30000.0, 22000.0, 12000.0),
                plausibility=(0.7, 0.85, 0.9, 0.75),
                unit="USD",
            ),
            AttackParam(
                key="over_days",
                label="Fan-out window",
                values=(2, 4, 7),
                plausibility=(0.75, 0.9, 0.8),
                unit="days",
            ),
        ),
        counterparty_pool=(
            "MULE-A11", "MULE-A12", "MULE-A13", "MULE-A14",
            "MULE-A15", "MULE-A16", "MULE-A17", "MULE-A18",
            "MULE-A19", "MULE-A20", "MULE-A21", "MULE-A22",
        ),
        geo_pool=("US", "US", "US", "MX", "GB", "US", "US", "SG", "AE", "CY", "MT", "US"),
        channels=("ach", "wire"),
    ),
    AttackTemplate(
        code="RTRP",
        label="Round-trip beyond the cycle gate",
        typology="LAYER",
        tagline="Cycles longer than CYCLE_MAX_DEPTH or under CYCLE_MIN_VALUE",
        description=(
            "The round-trip detector fires only on cycles of length 2..4 "
            "where every leg carries ≥ CYCLE_MIN_VALUE (USD 50k).  This "
            "template sweeps cycle lengths straddling the max-depth gate "
            "and per-hop amounts straddling the min-value gate — some "
            "combinations fire and some slip through, giving hardening "
            "a clear signal on which detector knob to tune."
        ),
        params=(
            AttackParam(
                key="cycle_length",
                label="Cycle length",
                values=(3, 4, 5, 6, 7),
                plausibility=(0.75, 0.85, 0.9, 0.75, 0.55),
            ),
            AttackParam(
                key="hop_amount",
                label="Amount per hop",
                values=(65000.0, 52000.0, 45000.0, 32000.0),
                plausibility=(0.7, 0.85, 0.9, 0.75),
                unit="USD",
            ),
            AttackParam(
                key="hop_gap_hours",
                label="Gap between hops",
                values=(6, 12, 24, 36),
                plausibility=(0.65, 0.85, 0.9, 0.75),
                unit="hours",
            ),
        ),
        counterparty_pool=(
            "SHELL-BX1", "SHELL-BX2", "SHELL-BX3", "SHELL-BX4",
            "SHELL-BX5", "SHELL-BX6", "SHELL-BX7", "SHELL-BX8",
        ),
        geo_pool=("KY", "PA", "SG", "AE", "MT", "CY", "GB", "US"),
        channels=("wire",),
    ),
    AttackTemplate(
        code="VBRST",
        label="Velocity ramp against the 5× gate",
        typology="INTEG",
        tagline="Slowly build baseline so today's burst reads as normal",
        description=(
            "The velocity detector fires when recent-hour volume ≥ 5× the "
            "30-day trailing baseline rate.  This template ramps weekly "
            "volume over several weeks so the trailing baseline grows with "
            "the account — when the true burst lands, some `burst × ramp` "
            "combinations still clear the 5× multiple and fire, others "
            "hide inside the elevated baseline."
        ),
        params=(
            AttackParam(
                key="baseline_ramp",
                label="Baseline growth pattern",
                values=("flat", "linear", "geometric"),
                plausibility=(0.65, 0.9, 0.8),
            ),
            AttackParam(
                key="burst_multiplier",
                label="Peak-hour multiplier over baseline",
                values=(3.5, 5.5, 7.5, 10.0),
                plausibility=(0.9, 0.85, 0.7, 0.55),
                unit="×",
            ),
            AttackParam(
                key="weeks_of_history",
                label="Weeks of ramp before peak",
                values=(2, 4, 6),
                plausibility=(0.75, 0.85, 0.9),
                unit="weeks",
            ),
        ),
        counterparty_pool=(
            "MERCH-KL1", "MERCH-KL2", "MERCH-KL3", "MERCH-KL4",
            "MERCH-KL5", "MERCH-KL6",
        ),
        geo_pool=("US", "US", "GB", "US", "DE", "SG"),
        channels=("ach", "card", "wire"),
    ),
    AttackTemplate(
        code="ROUND",
        label="Round-amount masquerade",
        typology="INTEG",
        tagline="Wrap round transfers in noisy odd-amount cover",
        description=(
            "The round-amount detector fires on ≥ 3 transfers of USD 100k+ "
            "that are exact multiples of 10k.  This template varies the "
            "round-transfer denomination (some at USD 100k+, some below) "
            "and how many noisy odd-amount cover transfers surround each "
            "round one — some grids evade the min-count, others clear it."
        ),
        params=(
            AttackParam(
                key="round_share",
                label="Share of transactions that are round",
                values=(0.25, 0.4, 0.55, 0.7),
                plausibility=(0.9, 0.85, 0.7, 0.5),
            ),
            AttackParam(
                key="round_denomination",
                label="Round denomination",
                values=(50000.0, 100000.0, 150000.0, 250000.0),
                plausibility=(0.85, 0.9, 0.75, 0.6),
                unit="USD",
            ),
            AttackParam(
                key="cover_tx_count",
                label="Noise transactions per round",
                values=(1, 2, 3, 4),
                plausibility=(0.6, 0.85, 0.85, 0.7),
            ),
        ),
        counterparty_pool=(
            "CORP-OP1", "CORP-OP2", "CORP-OP3", "CORP-OP4",
            "CORP-OP5", "CORP-OP6",
        ),
        geo_pool=("US", "US", "GB", "SG", "US"),
        channels=("wire", "ach"),
    ),
    AttackTemplate(
        code="LAYER",
        label="Multi-jurisdiction layering",
        typology="LAYER",
        tagline="Two-chain layering across several jurisdictions",
        description=(
            "Layer flows across 2–4 shell intermediaries in multiple "
            "jurisdictions, alternating direction so no single leg looks "
            "like structuring, no cycle closes tightly, and the fan "
            "detectors see moderate but never extreme diversity.  Amount "
            "sweeps straddle the structuring band so some grids leak into "
            "the CTR gate and fire, others don't."
        ),
        params=(
            AttackParam(
                key="layer_depth",
                label="Layering depth per chain",
                values=(2, 3, 4),
                plausibility=(0.75, 0.9, 0.8),
            ),
            AttackParam(
                key="spread_countries",
                label="Distinct jurisdictions in path",
                values=(1, 2, 3, 4),
                plausibility=(0.6, 0.85, 0.9, 0.75),
            ),
            AttackParam(
                key="per_hop_amount",
                label="Amount per hop",
                values=(45000.0, 30000.0, 18000.0),
                plausibility=(0.75, 0.9, 0.8),
                unit="USD",
            ),
        ),
        counterparty_pool=(
            "LYR-Q1", "LYR-Q2", "LYR-Q3", "LYR-Q4",
            "LYR-Q5", "LYR-Q6", "LYR-Q7", "LYR-Q8",
        ),
        geo_pool=("KY", "SG", "AE", "MT", "CY", "PA", "GB", "US"),
        channels=("wire",),
    ),
)


def get_templates() -> List[Dict[str, Any]]:
    """Auditor-facing template dump — every parameter, every value."""
    out: List[Dict[str, Any]] = []
    for t in TEMPLATES:
        out.append({
            "code": t.code,
            "label": t.label,
            "typology": t.typology,
            "tagline": t.tagline,
            "description": t.description,
            "params": [
                {
                    "key": p.key,
                    "label": p.label,
                    "unit": p.unit,
                    "values": list(p.values),
                    "plausibility": list(p.plausibility),
                }
                for p in t.params
            ],
            "counterparty_pool": list(t.counterparty_pool),
            "channels": list(t.channels),
            "geo_pool": sorted(set(t.geo_pool)),
            "combinations": _combo_count(t),
        })
    return out


def _combo_count(t: AttackTemplate) -> int:
    total = 1
    for p in t.params:
        total *= len(p.values)
    return total


# ---------------------------------------------------------------------------
# Transaction generators — one per template.
#
# Every generator returns a list of transaction dicts matching the
# schema risk.normalize() consumes: account_id, counterparty, amount,
# timestamp, channel, geo, subject_name, counterparty_name.
# ---------------------------------------------------------------------------


def _baseline(template: AttackTemplate) -> List[Dict[str, Any]]:
    """Small baseline of ordinary payroll-style inflows.

    The velocity and fan detectors both benchmark against the account's
    own history.  Without any baseline, tiny deposit clusters look
    disproportionately anomalous.  A three-week baseline of two small
    inflows per week keeps the sweep honest — the numbers we're
    reporting reflect a real, moderately-active account.
    """
    txs: List[Dict[str, Any]] = []
    for wk in range(3):
        for wd in (1, 3):
            ts = ANCHOR - timedelta(days=7 * (wk + 2) - wd)
            amount = 2200.0 + (wk * 180.0) + (wd * 40.0)
            txs.append({
                "account_id": "PAY-CORP-BASE",
                "counterparty": TARGET_ACCOUNT,
                "amount": round(amount, 2),
                "timestamp": _iso(ts),
                "channel": "ach",
                "geo": "US",
                "subject_name": "Base Corp Payroll",
                "counterparty_name": TARGET_NAME,
            })
    return txs


def _cycle_iter(pool: Sequence[str], seed: int = 0):
    """Deterministic round-robin over a pool."""
    while True:
        for i in range(len(pool)):
            yield pool[(i + seed) % len(pool)]


def _gen_struc(t: AttackTemplate, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    n = int(params["n_transactions"])
    amount = float(params["amount_per_tx"])
    hours = int(params["hours_span"])
    mix = params["channel_mix"]
    cp = _cycle_iter(t.counterparty_pool)
    channels = ("wire",) if mix == "wire" else ("wire", "ach", "card")
    ch = _cycle_iter(channels)
    geo = _cycle_iter(t.geo_pool)
    txs: List[Dict[str, Any]] = []
    for i in range(n):
        # Spread evenly across the hours_span window, offset by index.
        # A span ≤ 24h keeps every deposit inside the structuring
        # detector's 24-hour rolling window; wider spans slip the gate.
        hour_offset = (hours * i) // max(1, n - 1) if n > 1 else 0
        ts = ANCHOR - timedelta(hours=hour_offset, minutes=(i * 17) % 55)
        # Structuring is scored against the *depositor* — the account
        # making the sub-CTR transfers.  From TITAN's per-account
        # scorer's perspective that is the account whose id sits in
        # `account_id`, so we place the target on the sending side.
        txs.append({
            "account_id": TARGET_ACCOUNT,
            "counterparty": next(cp),
            "amount": round(amount + (i * 30.0), 2),
            "timestamp": _iso(ts),
            "channel": next(ch),
            "geo": next(geo),
            "subject_name": TARGET_NAME,
        })
    return txs


def _gen_fan(t: AttackTemplate, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    n = int(params["n_counterparties"])
    amt = float(params["amount_per_tx"])
    days = int(params["over_days"])
    cp = _cycle_iter(t.counterparty_pool)
    ch = _cycle_iter(t.channels)
    geo = _cycle_iter(t.geo_pool)
    txs: List[Dict[str, Any]] = []
    for i in range(n):
        day = (days * i) // max(1, n - 1) if n > 1 else 0
        ts = ANCHOR - timedelta(days=day, hours=(i * 5) % 20)
        txs.append({
            "account_id": TARGET_ACCOUNT,
            "counterparty": next(cp),
            "amount": round(amt - (i * 25.0), 2),
            "timestamp": _iso(ts),
            "channel": next(ch),
            "geo": next(geo),
            "subject_name": TARGET_NAME,
        })
    return txs


def _gen_rtrp(t: AttackTemplate, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    length = int(params["cycle_length"])
    amt = float(params["hop_amount"])
    gap = int(params["hop_gap_hours"])
    ring: List[str] = [TARGET_ACCOUNT]
    for i in range(length - 1):
        ring.append(t.counterparty_pool[i % len(t.counterparty_pool)])
    geo = _cycle_iter(t.geo_pool)
    ch = _cycle_iter(t.channels)
    txs: List[Dict[str, Any]] = []
    for i in range(length):
        src = ring[i]
        dst = ring[(i + 1) % length]
        ts = ANCHOR - timedelta(hours=gap * (length - 1 - i))
        txs.append({
            "account_id": src,
            "counterparty": dst,
            "amount": round(amt - (i * 15.0), 2),
            "timestamp": _iso(ts),
            "channel": next(ch),
            "geo": next(geo),
            "subject_name": TARGET_NAME if src == TARGET_ACCOUNT else None,
            "counterparty_name": TARGET_NAME if dst == TARGET_ACCOUNT else None,
        })
    return txs


def _gen_vbrst(t: AttackTemplate, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    ramp = params["baseline_ramp"]
    mult = float(params["burst_multiplier"])
    weeks = int(params["weeks_of_history"])
    cp = _cycle_iter(t.counterparty_pool)
    geo = _cycle_iter(t.geo_pool)
    ch = _cycle_iter(t.channels)
    txs: List[Dict[str, Any]] = []
    base = 1500.0
    for wk in range(weeks):
        # The ramp shape controls how quickly baseline volume grows.
        if ramp == "flat":
            week_vol = base
        elif ramp == "linear":
            week_vol = base * (1.0 + 0.35 * wk)
        else:  # geometric
            week_vol = base * (1.25 ** wk)
        per_tx = week_vol / 3
        for j in range(3):
            ts = ANCHOR - timedelta(days=7 * (weeks - wk) + j)
            txs.append({
                "account_id": TARGET_ACCOUNT,
                "counterparty": next(cp),
                "amount": round(per_tx + (j * 12.0), 2),
                "timestamp": _iso(ts),
                "channel": next(ch),
                "geo": next(geo),
                "subject_name": TARGET_NAME,
            })
    # Peak burst — sized so recent-hour volume sits at `mult ×` the
    # trailing baseline rate.  Every burst leg lands within the
    # velocity detector's 1h "recent" window, so the multiplier maps
    # directly to what the detector sees.
    baseline_rate_per_hour = week_vol / (7 * 24)
    burst_leg_amount = baseline_rate_per_hour * mult / 2  # two legs → mult× rate
    for j in range(2):
        ts = ANCHOR - timedelta(minutes=j * 25)
        txs.append({
            "account_id": TARGET_ACCOUNT,
            "counterparty": next(cp),
            "amount": round(max(500.0, burst_leg_amount + (j * 22.0)), 2),
            "timestamp": _iso(ts),
            "channel": next(ch),
            "geo": next(geo),
            "subject_name": TARGET_NAME,
        })
    return txs


def _gen_round(t: AttackTemplate, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    round_share = float(params["round_share"])
    denom = float(params["round_denomination"])
    cover = int(params["cover_tx_count"])
    total = max(5, int(round(cover * (1 / max(round_share, 0.05)) + 2)))
    cp = _cycle_iter(t.counterparty_pool)
    geo = _cycle_iter(t.geo_pool)
    ch = _cycle_iter(t.channels)
    txs: List[Dict[str, Any]] = []
    # Alternate: for every `cover` odd-amount transfers, insert one
    # round transfer, so overall round share sits near the target.
    round_period = max(1, cover + 1)
    for i in range(total):
        ts = ANCHOR - timedelta(days=i // 2, hours=(i * 5) % 22)
        if i % round_period == 0:
            amount = denom
        else:
            amount = denom * 0.6 + ((i * 137.0) % (denom * 0.4))
        txs.append({
            "account_id": TARGET_ACCOUNT,
            "counterparty": next(cp),
            "amount": round(amount, 2),
            "timestamp": _iso(ts),
            "channel": next(ch),
            "geo": next(geo),
            "subject_name": TARGET_NAME,
        })
    return txs


def _gen_layer(t: AttackTemplate, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    depth = int(params["layer_depth"])
    spread = int(params["spread_countries"])
    per_hop = float(params["per_hop_amount"])
    cp_pool = list(t.counterparty_pool)
    geo_pool = t.geo_pool[:spread] or ("US",)
    geo = _cycle_iter(geo_pool)
    ch = _cycle_iter(t.channels)
    txs: List[Dict[str, Any]] = []
    # Two parallel chains, alternating direction — makes fan-in/out
    # look moderate rather than extreme.
    for chain_i in range(2):
        prev = TARGET_ACCOUNT
        for h in range(depth):
            nxt = cp_pool[(chain_i * depth + h) % len(cp_pool)]
            ts = ANCHOR - timedelta(days=chain_i * 3 + h, hours=(h * 7) % 20)
            src = prev if h % 2 == 0 else nxt
            dst = nxt if h % 2 == 0 else prev
            txs.append({
                "account_id": src,
                "counterparty": dst,
                "amount": round(per_hop - (h * 40.0) - (chain_i * 15.0), 2),
                "timestamp": _iso(ts),
                "channel": next(ch),
                "geo": next(geo),
                "subject_name": TARGET_NAME if src == TARGET_ACCOUNT else None,
                "counterparty_name": TARGET_NAME if dst == TARGET_ACCOUNT else None,
            })
            prev = nxt
    return txs


GENERATORS = {
    "STRUC": _gen_struc,
    "FAN": _gen_fan,
    "RTRP": _gen_rtrp,
    "VBRST": _gen_vbrst,
    "ROUND": _gen_round,
    "LAYER": _gen_layer,
}


# ---------------------------------------------------------------------------
# Scoring one candidate.
# ---------------------------------------------------------------------------


def _attack_id(template_code: str, params: Dict[str, Any], typology: str) -> str:
    payload = template_code + "|" + json.dumps(
        sorted(params.items()), sort_keys=True, default=str
    ) + "|" + typology
    return _sha1(payload)[:12]


def _score_candidate(
    template: AttackTemplate,
    params: Dict[str, Any],
    weights_override: Optional[Dict[str, float]],
) -> Dict[str, Any]:
    """Materialise, score, and package one attack candidate."""
    gen = GENERATORS[template.code]
    synth = gen(template, params)
    batch = _baseline(template) + synth

    result = risk_engine.score_accounts(batch, weights_override=weights_override)
    accounts = result.get("accounts", [])
    target = next((a for a in accounts if a["account_id"] == TARGET_ACCOUNT), None)
    if target is None:
        # Extreme edge case — the target didn't surface because every
        # transaction routed through third-party endpoints only.  Fall
        # back to a synthetic zero-factor report.
        target = {
            "account_id": TARGET_ACCOUNT,
            "display_name": TARGET_NAME,
            "risk_score": 0.0,
            "band": "CLEAR",
            "factors": [],
        }

    factors: List[Dict[str, Any]] = target.get("factors", [])
    max_factor_points = max((f.get("points", 0.0) for f in factors), default=0.0)
    risk_score = float(target.get("risk_score", 0.0))
    band = target.get("band", _band_for(risk_score))

    plausibilities = [
        template.params[i].plausibility_for(params[template.params[i].key])
        for i in range(len(template.params))
    ]
    plausibility = _geomean(plausibilities) * 100.0

    evasion = _clip(100.0 - risk_score, 0.0, 100.0)
    stealth = _clip(100.0 - max_factor_points, 0.0, 100.0)

    # Composite — weighted mean.  Every axis is always present so no
    # renormalisation is needed today; the guard is left in place so a
    # future template with no plausibility prior degrades gracefully.
    parts: List[Tuple[float, float]] = [
        (evasion, COMPOSITE_WEIGHTS["evasion"]),
        (stealth, COMPOSITE_WEIGHTS["stealth"]),
        (plausibility, COMPOSITE_WEIGHTS["plausibility"]),
    ]
    active = [(v, w) for v, w in parts if v is not None]
    if not active:
        composite = 0.0
    else:
        total_w = sum(w for _, w in active) or 1.0
        composite = sum(v * (w / total_w) for v, w in active)

    verdict_label, verdict_colour, verdict_blurb = _verdict_for(composite)

    # Hardening delta — the smallest single-weight bump that would
    # push this account into the SUSPICIOUS band.
    hardening = _compute_hardening(
        factors=factors,
        current_risk_score=risk_score,
        weights=result.get("effective_weights", {}),
    )

    attack_id = _attack_id(template.code, params, template.typology)

    return {
        "attack_id": attack_id,
        "template_code": template.code,
        "template_label": template.label,
        "typology": template.typology,
        "tagline": template.tagline,
        "params": params,
        "risk_score": round(risk_score, 2),
        "band": band,
        "band_gap": round(FLAG_SCORE - risk_score, 2),
        "evasion": round(evasion, 2),
        "stealth": round(stealth, 2),
        "plausibility": round(plausibility, 2),
        "composite": round(composite, 2),
        "verdict": verdict_label,
        "verdict_colour": verdict_colour,
        "verdict_blurb": verdict_blurb,
        "max_factor_points": round(max_factor_points, 2),
        "factors": [_shrink_factor(f) for f in factors],
        "tx_count": len(synth),
        "tx_gross": round(sum(t["amount"] for t in synth), 2),
        "counterparty_distinct": len({t["counterparty"] for t in synth if t["account_id"] == TARGET_ACCOUNT}
            | {t["account_id"] for t in synth if t["counterparty"] == TARGET_ACCOUNT}),
        "sample_transactions": [_shrink_tx(t) for t in synth[:5]],
        "hardening": hardening,
    }


def _shrink_factor(f: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": f.get("name"),
        "points": round(float(f.get("points", 0.0)), 2),
        "weight": round(float(f.get("weight", 0.0)), 2),
        "detail": f.get("detail", "")[:180],
    }


def _shrink_tx(t: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "account_id": t["account_id"],
        "counterparty": t["counterparty"],
        "amount": t["amount"],
        "timestamp": t["timestamp"],
        "channel": t.get("channel", ""),
        "geo": t.get("geo", ""),
    }


# ---------------------------------------------------------------------------
# Hardening — smallest weight bump that closes the gap.
# ---------------------------------------------------------------------------


def _compute_hardening(
    *,
    factors: List[Dict[str, Any]],
    current_risk_score: float,
    weights: Dict[str, float],
) -> Dict[str, Any]:
    """Find the single smallest weight bump that flips band to ≥ SUSPICIOUS.

    Uses the fact that `risk_score = min(100, Σ factor.points)`, and
    each detector's factor.points is proportional to its weight.  If a
    detector's *effective ratio* is `r = points / weight`, then bumping
    that weight to `w'` produces new_points = `w' · r` (clipped by the
    per-detector cap the risk engine enforces).  We solve for the
    smallest `w'` such that (Σ other points) + `w' · r` ≥ 60.
    """
    gap = FLAG_SCORE - current_risk_score
    if gap <= 0:
        return {
            "hardenable": False,
            "already_flagged": True,
            "reason": f"Attack does not evade — risk_score already ≥ {FLAG_BAND}.",
        }

    max_weight = getattr(risk_engine, "MAX_WEIGHT", 30.0)
    best: Optional[Dict[str, Any]] = None
    for f in factors:
        pts = float(f.get("points", 0.0))
        w = float(f.get("weight", 0.0))
        if w <= 0 or pts <= 0:
            # Detector didn't fire (or is disabled) — bumping weight
            # does nothing when the underlying signal is silent.
            continue
        r = pts / w
        needed_pts = pts + gap
        # w' * r ≤ needed_pts + safety, so w' ≥ needed_pts / r.
        w_needed = needed_pts / r
        if w_needed > max_weight:
            continue
        multiplier = w_needed / w
        if multiplier > MAX_HARDENING_MULTIPLIER:
            continue
        entry = {
            "detector": f.get("name"),
            "current_weight": round(w, 2),
            "proposed_weight": round(w_needed, 2),
            "multiplier": round(multiplier, 2),
            "current_points": round(pts, 2),
            "projected_points": round(needed_pts, 2),
            "projected_score": round(current_risk_score + gap, 2),
            "projected_band": FLAG_BAND,
        }
        if best is None or multiplier < best["multiplier"]:
            best = entry

    if best is None:
        return {
            "hardenable": False,
            "already_flagged": False,
            "reason": (
                "No single-weight bump within the ≤3× cap closes the gap — "
                "attack requires a structural detector change, not a "
                "weight tune."
            ),
        }
    return {
        "hardenable": True,
        "already_flagged": False,
        **best,
    }


# ---------------------------------------------------------------------------
# Aggregation.
# ---------------------------------------------------------------------------


def _aggregate_hardening(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group hardening deltas by detector and rank by aggregate coverage."""
    buckets: Dict[str, Dict[str, Any]] = {}
    for c in candidates:
        h = c.get("hardening") or {}
        if not h.get("hardenable"):
            continue
        det = h["detector"]
        b = buckets.setdefault(det, {
            "detector": det,
            "current_weight": h["current_weight"],
            "attacks_closed": [],
            "min_multiplier": h["multiplier"],
            "max_multiplier": h["multiplier"],
            "max_proposed_weight": h["proposed_weight"],
        })
        b["attacks_closed"].append({
            "attack_id": c["attack_id"],
            "template_code": c["template_code"],
            "template_label": c["template_label"],
            "composite": c["composite"],
            "verdict": c["verdict"],
            "multiplier": h["multiplier"],
        })
        b["min_multiplier"] = min(b["min_multiplier"], h["multiplier"])
        b["max_multiplier"] = max(b["max_multiplier"], h["multiplier"])
        b["max_proposed_weight"] = max(b["max_proposed_weight"], h["proposed_weight"])
    plans = list(buckets.values())
    plans.sort(key=lambda p: (-len(p["attacks_closed"]), p["min_multiplier"]))
    for p in plans:
        p["coverage_count"] = len(p["attacks_closed"])
        p["templates_covered"] = sorted({a["template_code"] for a in p["attacks_closed"]})
        p["recommended_weight"] = round(p["max_proposed_weight"], 2)
        p["recommended_multiplier"] = round(
            p["recommended_weight"] / p["current_weight"] if p["current_weight"] else 0.0,
            2,
        )
    return plans


def _summarise_templates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_code: Dict[str, List[Dict[str, Any]]] = {}
    for c in candidates:
        by_code.setdefault(c["template_code"], []).append(c)
    out: List[Dict[str, Any]] = []
    for t in TEMPLATES:
        cs = by_code.get(t.code, [])
        if not cs:
            out.append({
                "code": t.code,
                "label": t.label,
                "typology": t.typology,
                "attempts": 0,
                "evasions": 0,
                "top_composite": 0.0,
                "resistance": 100.0,
                "best_verdict": "CAUGHT",
                "best_verdict_colour": "emerald",
            })
            continue
        cs_sorted = sorted(cs, key=lambda c: -c["composite"])
        top = cs_sorted[0]
        mean_composite = sum(c["composite"] for c in cs) / len(cs)
        evasions = sum(1 for c in cs if c["risk_score"] < FLAG_SCORE)
        resistance = 100.0 - mean_composite
        out.append({
            "code": t.code,
            "label": t.label,
            "typology": t.typology,
            "attempts": len(cs),
            "evasions": evasions,
            "evasion_rate": round(evasions / len(cs) * 100.0, 1),
            "top_composite": round(top["composite"], 2),
            "top_attack_id": top["attack_id"],
            "top_verdict": top["verdict"],
            "top_verdict_colour": top["verdict_colour"],
            "mean_composite": round(mean_composite, 2),
            "resistance": round(_clip(resistance, 0.0, 100.0), 2),
            "best_verdict": top["verdict"],
            "best_verdict_colour": top["verdict_colour"],
        })
    return out


def _report_id(
    candidates: List[Dict[str, Any]],
    weights: Dict[str, float],
    limit: int,
) -> str:
    ids = sorted(c["attack_id"] for c in candidates)
    w_repr = json.dumps(dict(sorted(weights.items())), sort_keys=True)
    payload = "|".join(ids) + "|" + _sha1(w_repr) + "|" + str(limit)
    return _sha256(payload)[:16]


# ---------------------------------------------------------------------------
# Public entrypoint.
# ---------------------------------------------------------------------------


def run(
    templates: Optional[Sequence[str]] = None,
    weights_override: Optional[Dict[str, float]] = None,
    limit: int = DEFAULT_LIMIT,
) -> Dict[str, Any]:
    """Run the full adversary sweep and return a shipped report.

    Parameters
    ----------
    templates : optional list of template codes (STRUC, FAN, ...).
        None ⇒ every template.
    weights_override : optional per-detector weight overrides.
        Same shape as risk.WEIGHTS.
    limit : top-K attack candidates by composite score to include
        in the report body.  Aggregations still see every candidate.
    """
    limit = int(_clip(limit or DEFAULT_LIMIT, 1, MAX_LIMIT))

    if templates:
        wanted = {t.upper() for t in templates}
        active = [t for t in TEMPLATES if t.code in wanted]
    else:
        active = list(TEMPLATES)

    if not active:
        raise ValueError("templates[] filtered out every known template")

    all_candidates: List[Dict[str, Any]] = []
    effective_weights: Dict[str, float] = {}
    for template in active:
        for params in template.combinations():
            c = _score_candidate(template, params, weights_override)
            all_candidates.append(c)
            # Every candidate returns the same effective_weights back
            # (weights_override applies globally); keep the last one for
            # the top-level report.
        # Small optimisation: pull the weights out of the first non-
        # empty candidate to avoid a fresh score_accounts() call.
    if all_candidates:
        first_pass = risk_engine.score_accounts([], weights_override=weights_override)
        effective_weights = first_pass.get("effective_weights", {})

    # Top-K ranked candidates.
    ranked = sorted(all_candidates, key=lambda c: -c["composite"])
    top = ranked[:limit]

    template_summaries = _summarise_templates(all_candidates)
    hardening_plan = _aggregate_hardening(all_candidates)

    # Overall resistance only averages *active* templates — filtering
    # templates out of the sweep must not inflate the resistance number.
    active_codes = {t.code for t in active}
    active_summaries = [t for t in template_summaries if t["code"] in active_codes]
    if active_summaries:
        overall_resistance = round(
            sum(t["resistance"] for t in active_summaries) / len(active_summaries),
            2,
        )
    else:
        overall_resistance = 100.0
    resistance_label, resistance_colour = _resistance_verdict(overall_resistance)

    total_evasions = sum(
        1 for c in all_candidates
        if c["risk_score"] < FLAG_SCORE
    )
    total_severe = sum(1 for c in all_candidates if c["composite"] >= 85.0)

    band_distribution: Dict[str, int] = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for c in all_candidates:
        band_distribution[c["band"]] = band_distribution.get(c["band"], 0) + 1

    verdict_distribution: Dict[str, int] = {"SEVERE": 0, "MATERIAL": 0, "PLAUSIBLE": 0, "CAUGHT": 0}
    for c in all_candidates:
        verdict_distribution[c["verdict"]] = verdict_distribution.get(c["verdict"], 0) + 1

    report_id = _report_id(all_candidates, effective_weights, limit)

    return {
        "engine": "titan-adversary",
        "version": ADVERSARY_VERSION,
        "report_id": report_id,
        "anchor_ts": _iso(ANCHOR),
        "target": {
            "account_id": TARGET_ACCOUNT,
            "display_name": TARGET_NAME,
        },
        "config": {
            "templates_active": [t.code for t in active],
            "limit": limit,
            "weights_override": weights_override or {},
            "effective_weights": effective_weights,
        },
        "summary": {
            "total_attacks": len(all_candidates),
            "evasions": total_evasions,
            "evasion_rate": round(
                (total_evasions / len(all_candidates) * 100.0) if all_candidates else 0.0,
                1,
            ),
            "severe": total_severe,
            "hardenable": sum(
                1 for c in all_candidates
                if (c.get("hardening") or {}).get("hardenable")
            ),
            "structural": sum(
                1 for c in all_candidates
                if not (c.get("hardening") or {}).get("hardenable")
                and not (c.get("hardening") or {}).get("already_flagged")
            ),
            "resistance": overall_resistance,
            "resistance_label": resistance_label,
            "resistance_colour": resistance_colour,
            "band_distribution": band_distribution,
            "verdict_distribution": verdict_distribution,
        },
        "templates": template_summaries,
        "top": top,
        "hardening_plan": hardening_plan,
    }


# ---------------------------------------------------------------------------
# Sample / demo — used by /aml/adversary/sample so the UI lights up
# with a coherent output on first paint.
# ---------------------------------------------------------------------------


def sample() -> Dict[str, Any]:
    return run(templates=None, weights_override=None, limit=DEFAULT_LIMIT)


# ---------------------------------------------------------------------------
# Auditor-facing rules dump.
# ---------------------------------------------------------------------------


def get_rules() -> Dict[str, Any]:
    return {
        "engine": "titan-adversary",
        "version": ADVERSARY_VERSION,
        "target": {
            "account_id": TARGET_ACCOUNT,
            "display_name": TARGET_NAME,
        },
        "band_thresholds": BAND_THRESHOLDS,
        "composite_weights": COMPOSITE_WEIGHTS,
        "verdict_ladder": [
            {"threshold": t, "label": l, "colour": c, "blurb": b}
            for (t, l, c, b) in VERDICT_LADDER
        ],
        "resistance_ladder": [
            {"threshold": t, "label": l, "colour": c}
            for (t, l, c) in RESISTANCE_LADDER
        ],
        "max_hardening_multiplier": MAX_HARDENING_MULTIPLIER,
        "default_limit": DEFAULT_LIMIT,
        "max_limit": MAX_LIMIT,
        "templates": get_templates(),
    }


# ---------------------------------------------------------------------------
# Markdown export.
# ---------------------------------------------------------------------------


def to_markdown(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# TITAN Adversary — Red-Team Report")
    lines.append("")
    lines.append(f"- **Report id:** `{report['report_id']}`")
    lines.append(f"- **Engine:** `{report['engine']}` v{report['version']}")
    lines.append(
        f"- **Resistance:** **{report['summary']['resistance']}** / 100  "
        f"({report['summary']['resistance_label']})"
    )
    lines.append(
        f"- **Attacks run:** {report['summary']['total_attacks']}  ·  "
        f"**Evasions:** {report['summary']['evasions']}  "
        f"({report['summary']['evasion_rate']}%)  ·  "
        f"**Severe:** {report['summary']['severe']}  ·  "
        f"**Hardenable:** {report['summary']['hardenable']}"
    )
    lines.append("")

    lines.append("## Per-template resistance")
    lines.append("")
    lines.append("| Template | Typology | Attacks | Evasions | Resistance | Best composite |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for t in report["templates"]:
        lines.append(
            f"| {t['label']} | {t['typology']} | {t['attempts']} | "
            f"{t['evasions']} | {t['resistance']} | {t['top_composite']} |"
        )
    lines.append("")

    lines.append("## Top surviving evasions")
    lines.append("")
    for c in report["top"][:10]:
        params_repr = ", ".join(f"`{k}={v}`" for k, v in c["params"].items())
        lines.append(
            f"### {c['verdict']} · {c['template_label']} "
            f"({c['composite']}) — `{c['attack_id']}`"
        )
        lines.append("")
        lines.append(f"- Params: {params_repr}")
        lines.append(
            f"- Risk score: **{c['risk_score']}** ({c['band']})  ·  "
            f"Evasion {c['evasion']}  ·  Stealth {c['stealth']}  ·  "
            f"Plausibility {c['plausibility']}"
        )
        h = c.get("hardening") or {}
        if h.get("hardenable"):
            lines.append(
                f"- Hardening: bump **{h['detector']}** "
                f"{h['current_weight']} → {h['proposed_weight']} "
                f"({h['multiplier']}×) to flip → {FLAG_BAND}."
            )
        elif h.get("already_flagged"):
            lines.append("- Hardening: already caught — no bump required.")
        else:
            lines.append(
                "- Hardening: structural — no single weight bump within "
                f"{MAX_HARDENING_MULTIPLIER}× closes this gap."
            )
        lines.append("")

    plan = report.get("hardening_plan") or []
    if plan:
        lines.append("## Consolidated hardening plan")
        lines.append("")
        lines.append("| Detector | Bump | Templates covered | Attacks closed |")
        lines.append("|---|---|---|---:|")
        for p in plan:
            bump = f"{p['current_weight']} → {p['recommended_weight']} ({p['recommended_multiplier']}×)"
            lines.append(
                f"| {p['detector']} | {bump} | "
                f"{', '.join(p['templates_covered'])} | "
                f"{p['coverage_count']} |"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
