"""Vantage — Multi-Destination Head-to-Head Advisor for WaySafe (Day 101).

The question no other WaySafe surface answers
---------------------------------------------
Every prior WaySafe surface prices *one* corridor:

  * `safety.compute_safety`      → score at (lat, lon) right now.
  * `sentinel.cluster_incidents` → what's hot around a point.
  * `refuge.find_refuge`         → best shelter from (lat, lon).
  * `almanac.compose_almanac_report` → seasonal fit for the window at
    a single destination.

None of them answer the actual choose-between question a trip-planner
asks weeks before departure:

    "For the same 4 nights around May 24, should we go to Baga, or to
    Aguada Cliff, or to Panjim Old Quarter?  Which is the safer bet
    for our specific group?"

That's a *head-to-head* question, not a single-point one — and it is
where the leverage lives.  Almanac (Day 96) picks the *week*.  Vantage
picks the *destination for a given week*.  The two together close the
weeks-before decision.

What Vantage does
-----------------
Vantage takes N candidate destinations (2..6), a planned window
(start-date + days), the app's incident + POI data, and produces a
`VantageReport` with:

  1. **Per-candidate SubScores across five dimensions** — every
     candidate gets a fresh 0..100 score on each axis:

       * `seasonal_fit`  — quieter-is-better, derived from Almanac SII
         (SII 50 = annual mean → fit 50; SII 20 → fit 80; SII 80 → fit 20).
       * `baseline_safety` — `safety.compute_safety` at a normalised
         14:00 UTC daytime midpoint against the same corpus everyone
         else uses.  This is the "how does this corner *usually* feel?"
         signal.
       * `refuge_density` — help-POI presence within corridor radius,
         weighted by tier (hospital > police > clinic > fire >
         tourist-help).  Capped at 5-equivalent because more help
         beyond that has diminishing returns.
       * `cluster_calm` — inverse of Sentinel cluster pressure inside
         the corridor: how many active clusters, weighted by their
         status (Critical=1.0, Emerging=0.7, Steady=0.4, Cooling=0.15).
         100 = no clusters; 0 = the corridor is saturated with active
         emerging clusters.
       * `predictability` — 100 × (1 − H/H_max) where H is Shannon
         entropy over the distribution of incident categories inside
         the corridor.  A corridor whose incidents are 90% one
         category is easier to plan for than one whose incidents are
         evenly split across landslide / flooding / accident.

  2. **OverallScore** = Σ (weight × sub_score), with the canonical
     `DEFAULT_WEIGHTS` = {seasonal_fit: 0.30, baseline_safety: 0.25,
     cluster_calm: 0.20, refuge_density: 0.15, predictability: 0.10}.
     Weights sum to 1.0 and are user-overrideable at call time — the
     app surface exposes them as sliders so a tour lead who cares
     more about refuge access can dial that up and re-rank.

  3. **Per-dimension ranking table** — every candidate ranked by every
     sub-score.  This is the "who wins on what?" panel: the overall
     winner might rank #3 on refuge density and the reader deserves to
     see that trade-off explicitly rather than have it hidden inside
     the composite.

  4. **Winner + runner-up with margin & verdict** — a three-way ladder:
       * `STRONG_WINNER` — margin ≥ 10  → book it.
       * `SLIGHT_LEAD`   — 3 ≤ margin < 10 → lean toward it, watch the
         runner-up's dimensions.
       * `TOO_CLOSE_TO_CALL` — margin < 3 → the head-to-head is a coin
         flip; recompute with your own weights or add more candidates.

  5. **Trade-off narratives** — for every non-winner candidate, one
     honest sentence naming the top-2 dimensions where it *beats* the
     winner ("Aguada Cliff loses overall by 6, but wins on refuge
     density (85 vs 55) and predictability (78 vs 62) — pick it if
     you have a medically-vulnerable member").  Nothing wags the tail
     harder than a real trade-off surfaced instead of buried.

  6. **Confidence per candidate** — LOW / MEDIUM / HIGH — inherited
     from the underlying Almanac's effective-sample-size and floored
     by any dimension that fell back to a neutral 50.  A candidate
     with 0 supporting incidents ships LOW even if the composite says
     something.

  7. **Global confidence** — the min of per-candidate confidences —
     because a head-to-head is only as good as its weakest input.

Everything round-trips through `to_dict / to_json / to_markdown` under
the `waysafe.vantage.v1` envelope so a tour lead can send the JSON to
their operator, diff against last week's run, or reproduce the
verdict byte-for-byte.

Pure-stdlib.  Zero new deps.  Deterministic — same
(candidates, window, incidents, weights, generated_date) always yields
the same VantageReport bytes.

CLI smoke-check:
    python -m vantage                # prints the markdown for the demo
    python -m vantage --json         # prints the JSON envelope

Design invariants
-----------------
* Every sub-score is on the same 0..100 scale before weighting.
* Weights validate to sum ≈ 1.0 (tolerance 1e-6).
* Candidates are deduplicated by (lat, lon) rounded to 4 dp before
  compute — accidental doubles don't skew the ranking.
* The `vantage_id` is a stable hash of the *inputs* — not the outputs
  — so two identical calls in different sessions produce the same id.
* All floats in the report are rounded to at most 2 decimal places
  in `to_dict` so the JSON diffs cleanly between runs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import date as _date
from datetime import datetime, timedelta
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# Vantage composes engines already in the app; each is pure-stdlib itself.
import almanac as alm
import safety as sfy
import sentinel as sn
import refuge as rfg
from utils import haversine_km


# ================================================== configuration knobs ==

SCHEMA = "waysafe.vantage.v1"

# Weights must sum to 1.0 (tolerance 1e-6).  The defaults are tuned so
# seasonal fit — the single dimension no other point-in-time surface
# gives you — carries the most weight, followed by the corridor's
# baseline safety.  Refuge density and predictability are the tie-
# breakers that separate two otherwise-similar corridors.
DEFAULT_WEIGHTS: Dict[str, float] = {
    "seasonal_fit":     0.30,
    "baseline_safety":  0.25,
    "cluster_calm":     0.20,
    "refuge_density":   0.15,
    "predictability":   0.10,
}

# Verdict thresholds on the winner-minus-runner-up margin in overall
# score points.
STRONG_WINNER_MARGIN = 10.0
SLIGHT_LEAD_MARGIN = 3.0

# Cluster-pressure knobs — a saturated corridor (many clusters,
# heavy tilt to Critical/Emerging) should read as ~0 calm.
_CLUSTER_STATUS_WEIGHT: Dict[str, float] = {
    "Critical": 1.00,
    "Emerging": 0.70,
    "Steady":   0.40,
    "Cooling":  0.15,
}
CLUSTER_PRESSURE_UNIT = 15.0        # 1 emerging cluster ≈ −10.5 pts of calm

# Refuge-density knobs.  Weighted so a hospital in-corridor eclipses
# multiple tourist-help desks — matches the tiering `refuge.py`
# already uses for its own trust bands.
_REFUGE_TIER_WEIGHT: Dict[str, float] = {
    "hospital":          1.00,
    "police":            0.85,
    "clinic":            0.55,
    "fire":              0.60,
    "tourist_help_desk": 0.30,
}
REFUGE_SATURATION_UNITS = 5.0       # ≥ 5 tier-1 equivalents → 100 score

# Seasonal-fit curve knobs.  The mapping SII → fit is designed so a
# corridor sitting at the annual-average density (SII=50) reads as a
# neutral 50; corridors well below the mean reward, well above the
# mean penalise, and the tails saturate rather than run off the end.
SEASONAL_FIT_PIVOT = 50.0
SEASONAL_FIT_SLOPE = 1.0            # 1 SII pt = 1 fit pt (before saturation)

# Predictability — how concentrated the corridor's incident mix is.
PREDICTABILITY_MIN_SAMPLES = 3      # < 3 incidents → predictability neutral 50

# Confidence gates — inherit the weaker of Almanac's confidence and a
# floor based on the number of neutral/fallback dimensions this
# candidate had to use.
_CONFIDENCE_ORDER = ("LOW", "MEDIUM", "HIGH")

# Normalisation clock — every candidate's baseline safety score is
# taken at the same normalised UTC daytime midpoint so time-of-day
# swings don't distort the comparison.
_BASELINE_HOUR_UTC = 14

# Rounding budget for all report floats.
_ROUND = 2

# Corridor-search default — Vantage passes each candidate's own
# `radius_km` through to the underlying engines, but the diversity
# and cluster calcs need an explicit cap so a candidate that ships
# `radius_km=15` doesn't drag in incidents from three corridors over.
_DIVERSITY_RADIUS_CAP_KM = 6.0


# ======================================================= data structures ==


@dataclass(frozen=True)
class Candidate:
    """A single destination in the head-to-head.

    `label` is traveller-facing ("Baga Corridor"); `radius_km` mirrors
    Almanac's `Location.radius_km` and is the search radius Vantage
    uses when filtering incidents / POIs / clusters to this corridor.
    """
    label: str
    lat: float
    lon: float
    radius_km: float = alm.DEFAULT_RADIUS_KM

    def key(self) -> str:
        """Stable de-dup key at 4 dp of coordinate precision."""
        return f"{round(self.lat, 4):.4f},{round(self.lon, 4):.4f}"


@dataclass(frozen=True)
class SubScore:
    """One dimension's score for one candidate."""
    dimension: str
    score: float           # 0..100
    detail: str            # one-line explainer for the surface
    fallback: bool         # True if the dimension had to punt to neutral
    raw: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CandidateReport:
    """The full head-to-head record for one candidate."""
    candidate: Candidate

    # Per-dimension results, keyed by dimension name.
    sub_scores: Mapping[str, SubScore]
    overall_score: float
    confidence: str        # LOW | MEDIUM | HIGH

    # Almanac hooks — kept so the surface can drill through.
    almanac_sii: float
    almanac_band: str
    incidents_supporting: int
    effective_sample_size: float

    # Rank across the field, 1 = best.  Filled in during compose.
    rank: int = 0
    rank_by_dim: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class TradeOff:
    """Where the runner-up (or any non-winner) beats the winner."""
    against: str                         # candidate label
    beats_winner_on: Tuple[Tuple[str, float, float], ...]  # (dim, this, winner)
    sentence: str


@dataclass
class VantageReport:
    vantage_id: str
    schema: str
    generated_at: str

    planned_start: str        # ISO YYYY-MM-DD
    planned_end: str          # ISO YYYY-MM-DD (exclusive)
    days: int

    weights: Mapping[str, float]

    candidates: Tuple[CandidateReport, ...]

    winner_label: str
    runner_up_label: Optional[str]
    margin: float
    verdict: str               # STRONG_WINNER | SLIGHT_LEAD | TOO_CLOSE_TO_CALL

    global_confidence: str     # LOW | MEDIUM | HIGH
    trade_offs: Tuple[TradeOff, ...]

    headline: str
    summary_lines: Tuple[str, ...]


# ============================================================ arithmetic ==


def _clip01(x: float) -> float:
    return 0.0 if x < 0.0 else (100.0 if x > 100.0 else x)


def _round(x: float) -> float:
    return round(float(x), _ROUND)


def _dedup_preserving_order(cands: Sequence[Candidate]) -> List[Candidate]:
    seen: set[str] = set()
    kept: List[Candidate] = []
    for c in cands:
        k = c.key()
        if k in seen:
            continue
        seen.add(k)
        kept.append(c)
    return kept


def _validate_weights(weights: Mapping[str, float]) -> Dict[str, float]:
    """Fill in missing dims with defaults, drop unknowns, renormalise
    to sum 1.0.  A caller who only overrides two dims still gets a
    proper five-dim weight vector back.
    """
    out: Dict[str, float] = {}
    for k in DEFAULT_WEIGHTS:
        v = weights.get(k, DEFAULT_WEIGHTS[k])
        if v < 0.0:
            raise ValueError(f"weight for {k!r} must be non-negative, got {v}")
        out[k] = float(v)
    total = sum(out.values())
    if total <= 0:
        raise ValueError("weights must have positive sum")
    # Renormalise so a caller who passes {"seasonal_fit": 2, "baseline_safety": 1}
    # ends up with a valid distribution instead of a >1.0 total.
    return {k: v / total for k, v in out.items()}


def _confidence_floor(a: str, b: str) -> str:
    ia = _CONFIDENCE_ORDER.index(a)
    ib = _CONFIDENCE_ORDER.index(b)
    return _CONFIDENCE_ORDER[min(ia, ib)]


def _confidence_max(a: str, b: str) -> str:
    ia = _CONFIDENCE_ORDER.index(a)
    ib = _CONFIDENCE_ORDER.index(b)
    return _CONFIDENCE_ORDER[max(ia, ib)]


def _stable_vantage_id(
    candidates: Sequence[Candidate],
    planned_start: _date,
    days: int,
    weights: Mapping[str, float],
    generated_on: _date,
) -> str:
    """Deterministic id derived from inputs only.

    Two Vantage runs with the same candidates + window + weights on the
    same calendar day (in UTC) produce byte-identical ids — this is
    what lets the report cache in the app be safe.
    """
    payload = {
        "cands": [
            {"label": c.label, "lat": round(c.lat, 6), "lon": round(c.lon, 6),
             "radius_km": round(c.radius_km, 3)}
            for c in candidates
        ],
        "start": planned_start.isoformat(),
        "days": int(days),
        "weights": {k: round(float(v), 6) for k, v in weights.items()},
        "generated_on": generated_on.isoformat(),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "van-" + hashlib.sha256(blob).hexdigest()[:14]


# ================================================ per-dimension scorers ==


def _filter_incidents_to_corridor(
    incidents: Sequence[Mapping],
    lat: float,
    lon: float,
    radius_km: float,
) -> List[Mapping]:
    """Return only the incident records within `radius_km` of the point."""
    out: List[Mapping] = []
    for r in incidents:
        try:
            ilat = float(r["lat"])
            ilon = float(r["lon"])
        except (TypeError, ValueError, KeyError):
            continue
        if haversine_km(lat, lon, ilat, ilon) <= radius_km:
            out.append(dict(r))
    return out


def _score_seasonal_fit(sii: float) -> Tuple[float, str]:
    """Map SII 0..100 → fit 0..100 with a symmetric penalty around
    the annual mean.  SII 50 → fit 50; SII 20 → fit 80; SII 80 → fit
    20; extremes saturate.
    """
    delta = float(sii) - SEASONAL_FIT_PIVOT
    fit = _clip01(50.0 - SEASONAL_FIT_SLOPE * delta)
    if sii < 30:
        detail = f"Seasonally quiet week — SII {sii:.0f} sits well below the annual mean."
    elif sii < 50:
        detail = f"Modestly quieter than average — SII {sii:.0f}."
    elif sii < 65:
        detail = f"Near the annual mean — SII {sii:.0f}."
    elif sii < 80:
        detail = f"Elevated seasonal load — SII {sii:.0f}."
    else:
        detail = f"Peak-season load — SII {sii:.0f}."
    return fit, detail


def _score_baseline_safety(
    cand: Candidate,
    incidents: Sequence[Mapping],
    pois: Sequence[Mapping],
    geofences: Mapping,
    now: datetime,
) -> Tuple[float, str, int]:
    """Fresh `compute_safety` call at the normalised UTC midpoint.

    We evaluate every candidate at the *same* clock so nobody wins or
    loses on time-of-day quirks (a candidate scored at 03:00 UTC
    would inherit the "late-night" penalty).
    """
    normalised = now.replace(hour=_BASELINE_HOUR_UTC, minute=0, second=0, microsecond=0)
    res = sfy.compute_safety(
        cand.lat, cand.lon,
        incidents=incidents,
        geofences=geofences,
        pois=pois,
        now=normalised,
    )
    detail = f"Baseline safety {res.score}/100 · band {res.band} · {res.incidents_nearby} incident(s) in 3 km."
    return float(res.score), detail, int(res.incidents_nearby)


def _score_refuge_density(
    cand: Candidate,
    pois: Sequence[Mapping],
) -> Tuple[float, str, Dict[str, int]]:
    """Weighted count of help-POIs inside the corridor.

    Counts saturate at REFUGE_SATURATION_UNITS tier-1 equivalents so a
    corridor with 8 tourist-help desks does not eclipse one with 4
    hospitals.
    """
    tally: Dict[str, int] = {}
    weighted = 0.0
    for p in pois:
        try:
            plat = float(p.get("lat")); plon = float(p.get("lon"))
        except (TypeError, ValueError):
            continue
        ptype = str(p.get("ptype", "")).lower()
        w = _REFUGE_TIER_WEIGHT.get(ptype)
        if w is None:
            continue
        if haversine_km(cand.lat, cand.lon, plat, plon) <= cand.radius_km:
            weighted += w
            tally[ptype] = tally.get(ptype, 0) + 1
    saturated = min(weighted, REFUGE_SATURATION_UNITS)
    score = (saturated / REFUGE_SATURATION_UNITS) * 100.0
    tally_desc = ", ".join(f"{k} ×{v}" for k, v in sorted(tally.items())) or "none"
    detail = f"Weighted help-POI presence {weighted:.2f} (cap {REFUGE_SATURATION_UNITS:.0f}) · {tally_desc}."
    return score, detail, tally


def _score_cluster_calm(
    cand: Candidate,
    incidents_all: Sequence[Mapping],
    now: datetime,
) -> Tuple[float, str, int, Dict[str, int]]:
    """Sentinel-style clusters over the corridor's incidents.

    We run the shared clustering pipeline over the corpus (not just the
    corridor subset — clusters can straddle the radius edge) and count
    the ones whose centroid falls inside the corridor.
    """
    clusters, _noise = sn.cluster_incidents(
        [dict(r) for r in incidents_all],
        eps_km=sn.DEFAULT_EPS_KM,
        min_samples=sn.DEFAULT_MIN_SAMPLES,
        recent_days=30,
        baseline_days=60,
        now=now,
    )
    weighted = 0.0
    tally: Dict[str, int] = {}
    hits = 0
    for c in clusters:
        try:
            clat = float(c.center_lat); clon = float(c.center_lon)
        except AttributeError:
            continue
        if haversine_km(cand.lat, cand.lon, clat, clon) > cand.radius_km:
            continue
        hits += 1
        status = str(getattr(c, "status", "Steady"))
        w = _CLUSTER_STATUS_WEIGHT.get(status, 0.4)
        weighted += w
        tally[status] = tally.get(status, 0) + 1
    calm = _clip01(100.0 - CLUSTER_PRESSURE_UNIT * weighted)
    if hits == 0:
        detail = "No active Sentinel clusters inside the corridor."
    else:
        tally_desc = " · ".join(f"{k} ×{v}" for k, v in sorted(tally.items()))
        detail = f"{hits} cluster(s) in corridor · {tally_desc} · pressure {weighted:.2f}."
    return calm, detail, hits, tally


def _score_predictability(
    corridor_incidents: Sequence[Mapping],
) -> Tuple[float, str, Dict[str, int], bool]:
    """Higher score = more concentrated category mix = easier to plan.

    Score is the *dominance share* of the top category, adjusted so a
    single-category corridor reads 100 and a perfectly balanced 5-way
    corridor reads 20.  We use dominance rather than raw Shannon
    entropy because a small-K corridor (say two categories at 2:1)
    should still register as "you can plan for this" — Shannon
    normalisation over the present K punishes small-K corridors
    unintuitively.  We also fold in a light Shannon term as a
    tie-breaker across corridors with identical top shares so a 60/40
    beats a 60/20/20.
    """
    if len(corridor_incidents) < PREDICTABILITY_MIN_SAMPLES:
        return 50.0, (
            f"Too few incidents ({len(corridor_incidents)}) to characterise the mix — "
            "predictability defaults to a neutral 50."
        ), {}, True
    counts: Dict[str, int] = {}
    for r in corridor_incidents:
        cat = str(r.get("category", "other")).lower()
        counts[cat] = counts.get(cat, 0) + 1
    total = sum(counts.values())
    top_cat, top_n = max(counts.items(), key=lambda kv: kv[1])
    top_share = top_n / total
    if len(counts) <= 1:
        return 100.0, (
            f"All {total} corridor incidents are {next(iter(counts))!r} — "
            "the corridor's risk is entirely predictable."
        ), counts, False
    # Shannon entropy (over base-e) — used only as a tie-break tail.
    h = 0.0
    for _k, n in counts.items():
        p = n / total
        h -= p * math.log(p)
    h_max_full = math.log(5)  # WaySafe's category alphabet: landslide+flooding+accident+roadblock+other
    tail = 10.0 * (1.0 - min(1.0, h / h_max_full))   # up to +10 pts for concentrated mixes
    predictability = _clip01(100.0 * top_share + tail - 10.0 * (1.0 - top_share))
    detail = (
        f"Category mix over {total} incidents · dominant {top_cat} "
        f"({top_share * 100:.0f}%) · entropy {h:.2f} (max {h_max_full:.2f})."
    )
    return predictability, detail, counts, False


# ============================================================= compose ==


def compose_vantage_report(
    candidates: Sequence[Candidate],
    planned_start: _date,
    days: int,
    *,
    incidents: Sequence[Mapping],
    pois: Sequence[Mapping],
    geofences: Optional[Mapping] = None,
    weights: Optional[Mapping[str, float]] = None,
    seasonal_calendar: Sequence[alm.SeasonalEvent] = alm.SEASONAL_CALENDAR,
    include_pending: bool = True,
    now: Optional[datetime] = None,
) -> VantageReport:
    """Score N candidates against each other for a fixed planned window.

    Order of operations per candidate:

      1. Fresh Almanac for the candidate + window (SII, confidence,
         effective sample size).
      2. Baseline safety at the normalised UTC daytime midpoint.
      3. Refuge density inside the corridor.
      4. Cluster calm from a full-corpus Sentinel run, keeping only
         clusters whose centroids fall inside the corridor.
      5. Predictability from the corridor-restricted category mix.

    Then rank across the field, compute margin + verdict, generate
    per-runner-up trade-off sentences, roll up global confidence.
    """
    if not candidates:
        raise ValueError("at least one candidate is required")
    if days <= 0:
        raise ValueError("days must be positive")
    now = now or datetime.utcnow()
    geofences = geofences or {"features": []}

    weights_use = _validate_weights(weights or DEFAULT_WEIGHTS)
    cands = _dedup_preserving_order(list(candidates))
    if not cands:
        raise ValueError("all candidates collapsed to duplicates")

    # Per-candidate scoring.
    per_cand: List[CandidateReport] = []
    for c in cands:
        # 1. Almanac (seasonal fit backbone)
        alm_report = alm.compose_almanac_report(
            destination=alm.Location(
                label=c.label, lat=c.lat, lon=c.lon, radius_km=c.radius_km,
            ),
            planned_start=planned_start,
            days=days,
            incidents=incidents,
            seasonal_calendar=seasonal_calendar,
            include_pending=include_pending,
            now=now,
        )
        fit_score, fit_detail = _score_seasonal_fit(alm_report.planned_sii)

        # 2. Baseline safety
        safe_score, safe_detail, inc_nearby = _score_baseline_safety(
            c, incidents=incidents, pois=pois, geofences=geofences, now=now,
        )

        # 3. Refuge density
        ref_score, ref_detail, ref_tally = _score_refuge_density(c, pois=pois)

        # 4. Cluster calm
        clm_score, clm_detail, clm_hits, clm_tally = _score_cluster_calm(
            c, incidents_all=incidents, now=now,
        )

        # 5. Predictability from corridor slice
        corr_slice = _filter_incidents_to_corridor(
            incidents, c.lat, c.lon, min(c.radius_km, _DIVERSITY_RADIUS_CAP_KM),
        )
        pred_score, pred_detail, pred_counts, pred_fallback = _score_predictability(corr_slice)

        subs: Dict[str, SubScore] = {
            "seasonal_fit": SubScore(
                dimension="seasonal_fit",
                score=_round(fit_score),
                detail=fit_detail,
                fallback=False,
                raw={"sii": _round(alm_report.planned_sii),
                     "band": alm_report.planned_band},
            ),
            "baseline_safety": SubScore(
                dimension="baseline_safety",
                score=_round(safe_score),
                detail=safe_detail,
                fallback=False,
                raw={"incidents_nearby": inc_nearby},
            ),
            "refuge_density": SubScore(
                dimension="refuge_density",
                score=_round(ref_score),
                detail=ref_detail,
                fallback=(sum(ref_tally.values()) == 0),
                raw={"tally": dict(ref_tally)},
            ),
            "cluster_calm": SubScore(
                dimension="cluster_calm",
                score=_round(clm_score),
                detail=clm_detail,
                fallback=False,
                raw={"clusters_in_corridor": clm_hits,
                     "status_tally": dict(clm_tally)},
            ),
            "predictability": SubScore(
                dimension="predictability",
                score=_round(pred_score),
                detail=pred_detail,
                fallback=pred_fallback,
                raw={"category_counts": dict(pred_counts)},
            ),
        }

        overall = sum(weights_use[k] * subs[k].score for k in weights_use)

        # Per-candidate confidence: start from Almanac's own confidence,
        # floor by number of fallback dims (2+ → LOW, 1 → floor at MEDIUM).
        fallback_dims = sum(1 for s in subs.values() if s.fallback)
        conf = alm_report.confidence
        if fallback_dims >= 2:
            conf = "LOW"
        elif fallback_dims == 1:
            conf = _confidence_floor(conf, "MEDIUM")

        per_cand.append(CandidateReport(
            candidate=c,
            sub_scores=subs,
            overall_score=_round(overall),
            confidence=conf,
            almanac_sii=_round(alm_report.planned_sii),
            almanac_band=alm_report.planned_band,
            incidents_supporting=int(alm_report.incidents_supporting),
            effective_sample_size=_round(alm_report.effective_sample_size),
        ))

    # Overall + per-dim ranking.
    per_cand_sorted = sorted(per_cand, key=lambda r: -r.overall_score)
    dim_ranks: Dict[str, Dict[str, int]] = {}
    for dim in DEFAULT_WEIGHTS:
        ordered = sorted(per_cand, key=lambda r: -r.sub_scores[dim].score)
        dim_ranks[dim] = {r.candidate.label: i + 1 for i, r in enumerate(ordered)}
    for i, r in enumerate(per_cand_sorted):
        r_rank = {d: dim_ranks[d][r.candidate.label] for d in DEFAULT_WEIGHTS}
        per_cand_sorted[i] = CandidateReport(
            candidate=r.candidate,
            sub_scores=r.sub_scores,
            overall_score=r.overall_score,
            confidence=r.confidence,
            almanac_sii=r.almanac_sii,
            almanac_band=r.almanac_band,
            incidents_supporting=r.incidents_supporting,
            effective_sample_size=r.effective_sample_size,
            rank=i + 1,
            rank_by_dim=r_rank,
        )

    # Winner + verdict.
    winner = per_cand_sorted[0]
    runner_up = per_cand_sorted[1] if len(per_cand_sorted) > 1 else None
    if runner_up is None:
        margin = float("inf")
        verdict = "STRONG_WINNER"
    else:
        margin = _round(winner.overall_score - runner_up.overall_score)
        if margin >= STRONG_WINNER_MARGIN:
            verdict = "STRONG_WINNER"
        elif margin >= SLIGHT_LEAD_MARGIN:
            verdict = "SLIGHT_LEAD"
        else:
            verdict = "TOO_CLOSE_TO_CALL"

    # Global confidence — the weakest link.
    global_conf = winner.confidence
    for r in per_cand_sorted[1:]:
        global_conf = _confidence_floor(global_conf, r.confidence)

    # Trade-off narratives — for every non-winner, name the top-2 dims
    # they beat the winner on.
    trade_offs: List[TradeOff] = []
    for r in per_cand_sorted[1:]:
        wins = []
        for dim in DEFAULT_WEIGHTS:
            delta = r.sub_scores[dim].score - winner.sub_scores[dim].score
            if delta > 0.5:  # a rounding-noise floor
                wins.append((dim, r.sub_scores[dim].score, winner.sub_scores[dim].score, delta))
        wins.sort(key=lambda t: -t[3])
        top2 = tuple((d, this, wnr) for d, this, wnr, _ in wins[:2])
        if not top2:
            sentence = (
                f"{r.candidate.label} loses overall by {_round(winner.overall_score - r.overall_score):.1f} "
                "and does not beat the winner on any single dimension."
            )
        else:
            frags = [
                f"{_pretty_dim(d)} ({this:.0f} vs {wnr:.0f})"
                for d, this, wnr in top2
            ]
            gap = _round(winner.overall_score - r.overall_score)
            sentence = (
                f"{r.candidate.label} loses overall by {gap:.1f}, but wins on "
                f"{' and '.join(frags)}."
            )
        trade_offs.append(TradeOff(
            against=r.candidate.label,
            beats_winner_on=top2,
            sentence=sentence,
        ))

    # Headline + summary lines.
    headline = _compose_headline(verdict, winner, runner_up, margin)
    summary_lines = tuple(_compose_summary_lines(
        per_cand_sorted, winner, runner_up, verdict, margin, weights_use, global_conf,
    ))

    generated_on = now.date()
    van_id = _stable_vantage_id(cands, planned_start, days, weights_use, generated_on)
    end_date = (planned_start + timedelta(days=int(days))).isoformat()

    return VantageReport(
        vantage_id=van_id,
        schema=SCHEMA,
        generated_at=now.isoformat(timespec="seconds"),
        planned_start=planned_start.isoformat(),
        planned_end=end_date,
        days=int(days),
        weights=dict(weights_use),
        candidates=tuple(per_cand_sorted),
        winner_label=winner.candidate.label,
        runner_up_label=runner_up.candidate.label if runner_up else None,
        margin=margin if runner_up else 0.0,
        verdict=verdict,
        global_confidence=global_conf,
        trade_offs=tuple(trade_offs),
        headline=headline,
        summary_lines=summary_lines,
    )


# ================================================ human-readable helpers ==


_DIMENSION_LABELS = {
    "seasonal_fit":    "seasonal fit",
    "baseline_safety": "baseline safety",
    "refuge_density":  "refuge density",
    "cluster_calm":    "cluster calm",
    "predictability":  "predictability",
}


def _pretty_dim(dim: str) -> str:
    return _DIMENSION_LABELS.get(dim, dim.replace("_", " "))


def _compose_headline(
    verdict: str,
    winner: CandidateReport,
    runner_up: Optional[CandidateReport],
    margin: float,
) -> str:
    if verdict == "STRONG_WINNER":
        if runner_up is None:
            return (
                f"{winner.candidate.label} scores {winner.overall_score:.1f}/100 — "
                "the only candidate in the head-to-head."
            )
        return (
            f"{winner.candidate.label} wins by {margin:.1f} points "
            f"({winner.overall_score:.1f} vs {runner_up.overall_score:.1f}) — book it."
        )
    if verdict == "SLIGHT_LEAD":
        return (
            f"{winner.candidate.label} leads {runner_up.candidate.label if runner_up else '—'} "
            f"by {margin:.1f} — lean toward it, but check the trade-offs below."
        )
    return (
        f"{winner.candidate.label} and {runner_up.candidate.label if runner_up else '—'} "
        f"are within {margin:.1f} points — this head-to-head is too close to call."
    )


def _compose_summary_lines(
    ranked: Sequence[CandidateReport],
    winner: CandidateReport,
    runner_up: Optional[CandidateReport],
    verdict: str,
    margin: float,
    weights: Mapping[str, float],
    global_conf: str,
) -> List[str]:
    lines: List[str] = []
    lines.append(
        f"Verdict — {verdict.replace('_', ' ').lower()} "
        f"(global confidence {global_conf})."
    )
    if runner_up:
        lines.append(
            f"Field of {len(ranked)}: {winner.candidate.label} "
            f"({winner.overall_score:.1f}) leads {runner_up.candidate.label} "
            f"({runner_up.overall_score:.1f}) by {margin:.1f} points."
        )
    else:
        lines.append(
            f"Only one candidate: {winner.candidate.label} at {winner.overall_score:.1f}."
        )
    # Which dimensions moved the needle?  Weighted contribution ordering
    # for the winner is a good tour-lead one-liner.
    winner_contribs = sorted(
        ((d, weights[d] * winner.sub_scores[d].score) for d in weights),
        key=lambda kv: -kv[1],
    )
    top_dim, top_val = winner_contribs[0]
    lines.append(
        f"{winner.candidate.label}'s biggest contributor: {_pretty_dim(top_dim)} "
        f"({winner.sub_scores[top_dim].score:.0f}/100, weighted {top_val:.1f} pts)."
    )
    lows = [d for d in weights if winner.sub_scores[d].score < 40.0]
    if lows:
        lines.append(
            f"Watch-outs on the winner: below 40 on "
            f"{', '.join(_pretty_dim(d) for d in lows)}."
        )
    return lines


# ============================================================= export ==


def _sub_to_dict(s: SubScore) -> Dict[str, Any]:
    return {
        "dimension": s.dimension,
        "score": _round(s.score),
        "detail": s.detail,
        "fallback": bool(s.fallback),
        "raw": dict(s.raw) if s.raw else {},
    }


def _cand_to_dict(r: CandidateReport) -> Dict[str, Any]:
    return {
        "label": r.candidate.label,
        "lat": round(r.candidate.lat, 6),
        "lon": round(r.candidate.lon, 6),
        "radius_km": round(r.candidate.radius_km, 3),
        "rank": int(r.rank),
        "overall_score": _round(r.overall_score),
        "confidence": r.confidence,
        "almanac_sii": _round(r.almanac_sii),
        "almanac_band": r.almanac_band,
        "incidents_supporting": int(r.incidents_supporting),
        "effective_sample_size": _round(r.effective_sample_size),
        "sub_scores": {k: _sub_to_dict(v) for k, v in r.sub_scores.items()},
        "rank_by_dim": dict(r.rank_by_dim),
    }


def _tradeoff_to_dict(t: TradeOff) -> Dict[str, Any]:
    return {
        "against": t.against,
        "beats_winner_on": [
            {"dimension": d, "this": _round(this), "winner": _round(wnr)}
            for d, this, wnr in t.beats_winner_on
        ],
        "sentence": t.sentence,
    }


def to_dict(report: VantageReport) -> Dict[str, Any]:
    return {
        "vantage_id": report.vantage_id,
        "schema": report.schema,
        "generated_at": report.generated_at,
        "planned_start": report.planned_start,
        "planned_end": report.planned_end,
        "days": report.days,
        "weights": {k: _round(v) for k, v in report.weights.items()},
        "candidates": [_cand_to_dict(r) for r in report.candidates],
        "winner_label": report.winner_label,
        "runner_up_label": report.runner_up_label,
        "margin": _round(report.margin),
        "verdict": report.verdict,
        "global_confidence": report.global_confidence,
        "trade_offs": [_tradeoff_to_dict(t) for t in report.trade_offs],
        "headline": report.headline,
        "summary_lines": list(report.summary_lines),
    }


def to_json(report: VantageReport, *, indent: Optional[int] = None) -> str:
    return json.dumps(to_dict(report), indent=indent, sort_keys=False)


def to_markdown(report: VantageReport) -> str:
    """Traveller / tour-lead facing brief."""
    lines: List[str] = []
    lines.append(f"# Vantage — Multi-Destination Head-to-Head")
    lines.append("")
    lines.append(f"- **Verdict:** {report.verdict.replace('_', ' ')}")
    lines.append(f"- **Global confidence:** {report.global_confidence}")
    lines.append(f"- **Window:** {report.planned_start} → {report.planned_end} ({report.days} days)")
    lines.append(f"- **Vantage id:** `{report.vantage_id}`")
    lines.append("")
    lines.append(f"> {report.headline}")
    lines.append("")

    lines.append("## Weights")
    lines.append("")
    lines.append("| dimension | weight |")
    lines.append("|---|---:|")
    for d, w in report.weights.items():
        lines.append(f"| {_pretty_dim(d)} | {w:.2f} |")
    lines.append("")

    lines.append("## Ranking")
    lines.append("")
    lines.append("| # | candidate | overall | seasonal fit | baseline safety | cluster calm | refuge density | predictability | conf |")
    lines.append("|---:|---|---:|---:|---:|---:|---:|---:|:---:|")
    for r in report.candidates:
        s = r.sub_scores
        lines.append(
            f"| {r.rank} | {r.candidate.label} | {r.overall_score:.1f} | "
            f"{s['seasonal_fit'].score:.0f} | {s['baseline_safety'].score:.0f} | "
            f"{s['cluster_calm'].score:.0f} | {s['refuge_density'].score:.0f} | "
            f"{s['predictability'].score:.0f} | {r.confidence} |"
        )
    lines.append("")

    lines.append("## Trade-offs")
    lines.append("")
    if not report.trade_offs:
        lines.append("_The winner is uncontested on every dimension in the field._")
    else:
        for t in report.trade_offs:
            lines.append(f"- {t.sentence}")
    lines.append("")

    lines.append("## Notes")
    lines.append("")
    for line in report.summary_lines:
        lines.append(f"- {line}")
    lines.append("")

    lines.append("## Per-candidate dimension detail")
    lines.append("")
    for r in report.candidates:
        lines.append(f"### {r.rank}. {r.candidate.label}  ·  overall {r.overall_score:.1f}  ·  conf {r.confidence}")
        lines.append("")
        lines.append(
            f"Corridor `({r.candidate.lat:.4f}, {r.candidate.lon:.4f})` "
            f"radius {r.candidate.radius_km:.1f} km · "
            f"Almanac SII {r.almanac_sii:.0f} ({r.almanac_band}) · "
            f"supporting incidents {r.incidents_supporting} · "
            f"effective samples {r.effective_sample_size:.1f}."
        )
        lines.append("")
        for dim in DEFAULT_WEIGHTS:
            s = r.sub_scores[dim]
            fallback = "  _(fallback)_" if s.fallback else ""
            lines.append(f"- **{_pretty_dim(dim)}** — {s.score:.0f}/100 · {s.detail}{fallback}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ============================================================== demo ==


def _demo_report() -> VantageReport:
    """A small deterministic demo the CLI + tests can share."""
    candidates = [
        Candidate("Baga Corridor",    15.5490, 73.7710, radius_km=3.0),
        Candidate("Aguada Cliff",     15.4920, 73.7822, radius_km=2.5),
        Candidate("Panjim Old Quarter", 15.4989, 73.8278, radius_km=2.0),
    ]
    incidents = [
        {"lat": 15.548, "lon": 73.772, "category": "accident",  "created_at": "2025-11-14T22:10:00", "status": "verified"},
        {"lat": 15.549, "lon": 73.770, "category": "roadblock", "created_at": "2025-11-21T21:40:00", "status": "verified"},
        {"lat": 15.547, "lon": 73.773, "category": "accident",  "created_at": "2025-12-01T22:05:00", "status": "pending"},
        {"lat": 15.492, "lon": 73.783, "category": "landslide", "created_at": "2025-05-11T09:15:00", "status": "verified"},
        {"lat": 15.493, "lon": 73.782, "category": "landslide", "created_at": "2025-05-14T10:00:00", "status": "verified"},
        {"lat": 15.492, "lon": 73.781, "category": "accident",  "created_at": "2025-05-19T18:30:00", "status": "pending"},
        {"lat": 15.499, "lon": 73.828, "category": "roadblock", "created_at": "2025-12-31T23:40:00", "status": "verified"},
        {"lat": 15.500, "lon": 73.827, "category": "roadblock", "created_at": "2026-01-01T00:15:00", "status": "verified"},
        {"lat": 15.499, "lon": 73.829, "category": "flooding",  "created_at": "2025-07-19T14:00:00", "status": "verified"},
    ]
    pois = [
        {"name": "Goa Medical College (GMC) Bambolim", "ptype": "hospital",          "lat": 15.4630, "lon": 73.8525},
        {"name": "Manipal Hospital Goa",               "ptype": "hospital",          "lat": 15.5092, "lon": 73.8296},
        {"name": "Baga Police Outpost",                "ptype": "police",            "lat": 15.5555, "lon": 73.7532},
        {"name": "Baga Tourist Help",                  "ptype": "tourist_help_desk", "lat": 15.5540, "lon": 73.7565},
        {"name": "Candolim Clinic",                    "ptype": "clinic",            "lat": 15.5100, "lon": 73.7650},
        {"name": "Panjim Police Station",              "ptype": "police",            "lat": 15.4985, "lon": 73.8280},
        {"name": "Fire Station Panjim",                "ptype": "fire",              "lat": 15.4970, "lon": 73.8285},
    ]
    return compose_vantage_report(
        candidates,
        planned_start=_date(2026, 5, 24),
        days=4,
        incidents=incidents,
        pois=pois,
        now=datetime(2026, 4, 20, 8, 0, 0),
    )


def _main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Vantage — WaySafe head-to-head demo")
    p.add_argument("--json", action="store_true", help="print JSON envelope instead of markdown")
    p.add_argument("--indent", type=int, default=2, help="indent for --json output")
    args = p.parse_args(argv)
    r = _demo_report()
    if args.json:
        print(to_json(r, indent=args.indent))
    else:
        print(to_markdown(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
