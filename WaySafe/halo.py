"""Halo — Emergency Response Envelope for WaySafe (Day 101).

The question no other WaySafe surface answers
---------------------------------------------
Every prior WaySafe surface asks *"is this place safe?"* or *"when should
I go?"* or *"which route?"*.

  * `safety.compute_safety` scores the corridor as a 0-100 snapshot.
  * `forecast.HazardForecaster` predicts the next 24 hours of risk.
  * `tempo` sweeps a within-day departure grid.
  * `almanac` picks the safer *week* of the year.
  * `refuge` picks the nearest safe *place* to run to if something goes
    wrong.
  * `odyssey / nomad / convoy / ledger` plan and reflow multi-day, multi
    -person trips.

**None** of them answer the question that matters most the moment things
actually go wrong — the *golden-hour* question:

    "If the worst happens right here right now — a fall, a heart attack,
    an accident, a hostile encounter — how quickly can help reach me,
    and can I survive that wait?"

Refuge (Day 78) picks the nearest safe *place*.  That is "where do **I**
run to."  Halo answers the *inverse*: "how fast can **help** reach *me*
where I already am — and, for each kind of help (trauma-ready hospital,
primary care, police, rescue, non-medical refuge), am I inside the
golden hour, the extended window, or the isolated zone?"

That is the question every traveller quietly asks the moment they book
a cliff-side cottage or an interior forest homestay.  Nothing in
WaySafe surfaced it — until Halo.

What Halo does
--------------
For a single target point (or a whole multi-night itinerary) Halo runs
five capability sweeps against the checked-in help-POI roster, models
the *response* reach time (help driving to you) and the *self-recovery*
reach time (you driving to help), layers a synthetic cellular-signal
proxy, composes a 0-100 **Survivability Index**, and emits actionable
recommendations for every isolated envelope it finds.

Physics
-------
1. **Capability tiering** — every POI in `poi.csv` is classified into
   one of five capability tiers:

     * `trauma`       — tertiary trauma-ready hospital (24-h ER, ICU).
       Disambiguated from primary care by name heuristics (`medical
       college`, `manipal`, `trauma`, `tertiary`, `district hospital`).
     * `primary_care` — clinic, sub-district hospital, primary hospital.
     * `law`          — police station / chowki / outpost.
     * `rescue`       — fire service, coast-guard.
     * `refuge`       — tourist help desk, 24-h store, 24-h petrol pump.
       Non-medical safe shelter for people in duress at night.

2. **Reach-time model** — an honest deterministic proxy since no live
   routing engine is bundled.  For each POI-to-target pair we compute:

       haversine_km × detour_factor(corridor_kind) / speed(corridor_kind)

   * `corridor_kind` — a rule-of-thumb classifier for the local
     transport surface: **urban** (short trips inside the Panjim /
     Calangute belt), **coastal** (western coastline sub-arterials),
     **interior** (east of 73.95° — hilly / ghat), **arterial** (main
     highway network).
   * `detour_factor` — arterial 1.20× · coastal 1.35× · interior 1.55×
     · urban 1.20× — the multiplier the road-network adds over
     great-circle distance on this class of road.
   * `speed` — arterial 45 km/h · coastal 32 · interior 28 · urban 22.
   * **Response speed** for POI→target is multiplied by
     `RESPONSE_SPEED_MULT = 1.30` (siren / right-of-way).  Self-recovery
     time uses the base speed.
   * **Corridor penalty** — up to +12 minutes for recent incidents
     within 1.5 km of the great-circle midpoint (severity × recency ×
     verified-bump) plus a flat +5 min if the midpoint sits inside a
     geofenced risk zone.  This folds the *state of the road* into the
     reach time — a nearby landslide really does slow the ambulance.

3. **Envelope banding** — every reach time lands in one of four bands:
   `GOLDEN` <15 min · `EXTENDED` <45 min · `ISOLATED` <90 min ·
   `CRITICAL` ≥90 min.  Bands are the same across every capability so
   the reader can compare tiles at a glance.

4. **Signal proxy** — a synthetic 0-100 cellular coverage estimate.
   Falls off exponentially with distance to the nearest arterial anchor
   POI (police / tourist help desk / all-night store / 24-h petrol
   pump), degraded 25 % if the target sits inside a geofence, dragged
   down by up to 25 pt by recent incidents within 1 km (severity ×
   recency).  Real deployment would swap this for a coverage API — the
   *shape* is what the physics is honest about.  Bands: `STRONG ≥75 ·
   MODERATE ≥55 · WEAK ≥35 · CRITICAL <35`.

5. **Survivability Index** — weighted composite (all weights sum to 1):

       0.35·trauma + 0.18·primary + 0.15·law +
       0.10·rescue + 0.07·refuge + 0.15·signal

   Each capability score is `100 · max(0, 1 − reach_min / MAX_TOLERABLE)`
   with `MAX_TOLERABLE = {trauma:60, primary:45, law:20, rescue:25,
   refuge:30}`.  A trauma reach of 30 min → 50 pt · a 60 min → 0 pt.

6. **Verdict ladder** — `RESILIENT ≥82 · GUARDED ≥65 · EXPOSED ≥45 ·
   CRITICAL <45`.  Reduced to a single tour-lead headline.

7. **Recommendations** — every envelope band worse than `EXTENDED`
   produces an actionable line: "carry a satellite messenger for this
   leg" · "pre-brief nearest trauma centre" · "consider moving stay 4
   km inland — trauma reach would drop from 52 min to 22 min."  Shift
   suggestions do a small nearby-anchor search (± 5 km grid) and keep
   the alternate that lifts survivability by the largest margin — the
   analogue of Almanac's shift search, applied to *place* not *time*.

8. **Itinerary composition** — an optional list of trip stops (label,
   lat, lon).  Halo runs the same physics per stop, ranks by
   survivability, and flags the *weakest night* — the leg the trip
   organiser should worry about first.

9. **Determinism** — `halo_id = "halo-" + sha256(target || itinerary
   || generated_date).hex[:16]`.  Same inputs → byte-identical
   `HaloReport`.  Round-trips through `to_dict / to_json / to_markdown`
   under the `waysafe.halo.v1` envelope.

Pure-stdlib.  Zero new deps.

CLI smoke-check:
    python -m halo             # prints markdown for the checked-in demo
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, List, Mapping, Optional, Sequence, Tuple

from utils import haversine_km, point_in_polygon
from safety import CATEGORY_SEVERITY


# ============================================================ constants ==

SCHEMA = "waysafe.halo.v1"
ENGINE_VERSION = "waysafe-halo/1.0.0"

# Capability tiers.
CAPABILITY_TRAUMA = "trauma"
CAPABILITY_PRIMARY = "primary_care"
CAPABILITY_LAW = "law"
CAPABILITY_RESCUE = "rescue"
CAPABILITY_REFUGE = "refuge"

CAPABILITY_ORDER: Tuple[str, ...] = (
    CAPABILITY_TRAUMA,
    CAPABILITY_PRIMARY,
    CAPABILITY_LAW,
    CAPABILITY_RESCUE,
    CAPABILITY_REFUGE,
)

_CAP_LABELS: Mapping[str, str] = {
    CAPABILITY_TRAUMA: "Trauma-ready hospital",
    CAPABILITY_PRIMARY: "Primary care",
    CAPABILITY_LAW: "Law enforcement",
    CAPABILITY_RESCUE: "Fire / rescue",
    CAPABILITY_REFUGE: "24-h non-medical refuge",
}

# POI ptype → capability. "hospital" defaults to primary and is upgraded to
# trauma by name-marker heuristics below.
PTYPE_TO_CAPABILITY: Mapping[str, str] = {
    "hospital":         CAPABILITY_PRIMARY,
    "clinic":           CAPABILITY_PRIMARY,
    "police":           CAPABILITY_LAW,
    "fire":             CAPABILITY_RESCUE,
    "coast_guard":      CAPABILITY_RESCUE,
    "tourist_help_desk": CAPABILITY_REFUGE,
    "allnight_store":   CAPABILITY_REFUGE,
    "petrol_24h":       CAPABILITY_REFUGE,
}

# Substrings in the POI name that upgrade `hospital` → trauma.  A hospital
# whose name contains any of these markers is treated as trauma-ready.
_TRAUMA_NAME_MARKERS: Tuple[str, ...] = (
    "medical college",
    "gmc ",
    "manipal",
    "trauma",
    "tertiary",
    "district hospital",
)

# Substrings that DEMOTE — a "sub-district hospital" name still contains
# "district hospital" but is primary care, not trauma.  Any marker match
# here short-circuits the trauma upgrade.
_TRAUMA_NAME_DEMOTERS: Tuple[str, ...] = (
    "sub-district",
    "sub district",
)

# Corridor kinds & their physics.
CORRIDOR_URBAN = "urban"
CORRIDOR_COASTAL = "coastal"
CORRIDOR_INTERIOR = "interior"
CORRIDOR_ARTERIAL = "arterial"

DETOUR_FACTOR: Mapping[str, float] = {
    CORRIDOR_URBAN:    1.20,
    CORRIDOR_COASTAL:  1.35,
    CORRIDOR_INTERIOR: 1.55,
    CORRIDOR_ARTERIAL: 1.20,
}

SPEED_KMH: Mapping[str, float] = {
    CORRIDOR_URBAN:    22.0,
    CORRIDOR_COASTAL:  32.0,
    CORRIDOR_INTERIOR: 28.0,
    CORRIDOR_ARTERIAL: 45.0,
}

RESPONSE_SPEED_MULT = 1.30

# Reach-time envelope bands (minutes).
BAND_GOLDEN_MAX = 15.0
BAND_EXTENDED_MAX = 45.0
BAND_ISOLATED_MAX = 90.0

BAND_GOLDEN = "GOLDEN"
BAND_EXTENDED = "EXTENDED"
BAND_ISOLATED = "ISOLATED"
BAND_CRITICAL = "CRITICAL"

BAND_ORDER: Tuple[str, ...] = (BAND_GOLDEN, BAND_EXTENDED, BAND_ISOLATED, BAND_CRITICAL)

# Per-capability tolerable reach time — the point where the score hits zero.
MAX_TOLERABLE_MIN: Mapping[str, float] = {
    CAPABILITY_TRAUMA:  60.0,
    CAPABILITY_PRIMARY: 45.0,
    CAPABILITY_LAW:     20.0,
    CAPABILITY_RESCUE:  25.0,
    CAPABILITY_REFUGE:  30.0,
}

# Survivability composite weights (sum = 1.00).
WEIGHT_TRAUMA = 0.35
WEIGHT_PRIMARY = 0.18
WEIGHT_LAW = 0.15
WEIGHT_RESCUE = 0.10
WEIGHT_REFUGE = 0.07
WEIGHT_SIGNAL = 0.15

VERDICT_RESILIENT = "RESILIENT"
VERDICT_GUARDED = "GUARDED"
VERDICT_EXPOSED = "EXPOSED"
VERDICT_CRITICAL = "CRITICAL"

VERDICT_RESILIENT_MIN = 82.0
VERDICT_GUARDED_MIN = 65.0
VERDICT_EXPOSED_MIN = 45.0

VERDICT_ORDER: Tuple[str, ...] = (
    VERDICT_RESILIENT, VERDICT_GUARDED, VERDICT_EXPOSED, VERDICT_CRITICAL,
)

# Signal proxy tuning.
SIGNAL_URBAN_ANCHOR_KM = 2.5
SIGNAL_FLOOR = 0.20
SIGNAL_CEILING = 0.98
SIGNAL_STRONG_MIN = 75.0
SIGNAL_MODERATE_MIN = 55.0
SIGNAL_WEAK_MIN = 35.0

# Envelope rings the frontend renders (minutes).
RING_MINUTES: Tuple[int, ...] = (15, 30, 45, 60)

# Nearby-anchor search when suggesting a stay-shift.  A 5×5 grid at 1-km
# spacing centred on the target — 25 candidates, deterministic.
STAY_SHIFT_GRID_STEPS = 2   # ± steps from centre in each axis
STAY_SHIFT_STEP_KM = 1.0
STAY_SHIFT_MIN_UPLIFT = 4.0


# ============================================================ dataclasses ==

@dataclass(frozen=True)
class Location:
    """A named point Halo reasons about."""
    label: str
    lat: float
    lon: float


@dataclass(frozen=True)
class PoiReach:
    """One help-POI's reach envelope from the target."""
    name: str
    ptype: str
    capability: str
    distance_km: float
    detour_factor: float
    corridor_kind: str
    base_speed_kmh: float
    reach_min_response: float       # help driving to you (with siren mult)
    reach_min_self: float           # you driving to help (base speed)
    corridor_penalty_min: float
    band: str


@dataclass(frozen=True)
class CapabilityEnvelope:
    """Best reach + score for one capability tier."""
    capability: str
    label: str
    best_poi_name: Optional[str]
    best_poi_km: Optional[float]
    nearest_min: float              # reach minutes; 999.0 if no POI of tier
    band: str
    score: float                    # 0..100 per-capability score


@dataclass(frozen=True)
class SignalEstimate:
    """Synthetic cellular-signal coverage proxy."""
    coverage_pct: float
    band: str
    nearest_arterial_km: float
    geofence_hit: bool
    incident_drag_pct: float


@dataclass(frozen=True)
class Recommendation:
    """A single actionable line."""
    kind: str
    text: str
    priority: str                   # critical · high · medium · low


@dataclass(frozen=True)
class ShiftCandidate:
    """A nearby anchor that would materially lift survivability."""
    lat: float
    lon: float
    offset_km: float
    survivability: float
    uplift: float
    trauma_reach_min: float


@dataclass(frozen=True)
class ItineraryNight:
    """One trip stop, scored on the same physics as the primary target."""
    day_index: int
    label: str
    lat: float
    lon: float
    survivability: float
    verdict: str
    weakest_capability: str
    weakest_min: float
    is_weakest: bool


@dataclass
class HaloReport:
    halo_id: str
    schema: str
    engine_version: str
    generated_at: str

    target: Location
    survivability: float
    verdict: str
    headline: str

    envelopes: Tuple[CapabilityEnvelope, ...]
    signal: SignalEstimate

    poi_reach_table: Tuple[PoiReach, ...]
    recommendations: Tuple[Recommendation, ...]
    shift_candidates: Tuple[ShiftCandidate, ...]

    itinerary_nights: Tuple[ItineraryNight, ...]

    ring_minutes: Tuple[int, ...]
    ring_radius_km: Tuple[float, ...]

    summary_lines: Tuple[str, ...]


# ============================================================ primitives ==

def _clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def _parse_ts(s) -> datetime:
    try:
        return datetime.fromisoformat(str(s).replace("Z", "")).replace(tzinfo=None)
    except Exception:
        return datetime.utcnow()


def _classify_corridor(
    lat_a: float, lon_a: float, lat_b: float, lon_b: float,
) -> str:
    """Rule-of-thumb corridor classifier.

    We do not carry a road-network graph.  This is an honest proxy tied
    to the region we ship data for — the Goa coastline (~15.2°–15.65° N,
    73.70°–74.10° E).  Interior side (lon ≥ 73.95°) reaches the Western
    Ghats; the western strip below 73.80° is the coastal beach belt; the
    urban core sits at 15.42°–15.60° / 73.80°–73.85°.
    """
    lon_mean = (lon_a + lon_b) / 2.0
    lat_mean = (lat_a + lat_b) / 2.0
    if lon_mean >= 73.95:
        return CORRIDOR_INTERIOR
    d_km = haversine_km(lat_a, lon_a, lat_b, lon_b)
    if d_km <= 3.0 and 15.42 <= lat_mean <= 15.60 and 73.79 <= lon_mean <= 73.85:
        return CORRIDOR_URBAN
    if lon_mean <= 73.80:
        return CORRIDOR_COASTAL
    return CORRIDOR_ARTERIAL


def _capability_of(name: str, ptype: str) -> Optional[str]:
    """Classify a POI into a capability tier, or None if not help-relevant."""
    pt = (ptype or "").lower()
    cap = PTYPE_TO_CAPABILITY.get(pt)
    if cap is None:
        return None
    if cap == CAPABILITY_PRIMARY and pt == "hospital":
        low = (name or "").lower()
        if any(d in low for d in _TRAUMA_NAME_DEMOTERS):
            return CAPABILITY_PRIMARY
        if any(m in low for m in _TRAUMA_NAME_MARKERS):
            return CAPABILITY_TRAUMA
    return cap


def _reach_band(minutes: float) -> str:
    if not math.isfinite(minutes):
        return BAND_CRITICAL
    if minutes < BAND_GOLDEN_MAX:
        return BAND_GOLDEN
    if minutes < BAND_EXTENDED_MAX:
        return BAND_EXTENDED
    if minutes < BAND_ISOLATED_MAX:
        return BAND_ISOLATED
    return BAND_CRITICAL


def _verdict_from(score: float) -> str:
    if score >= VERDICT_RESILIENT_MIN:
        return VERDICT_RESILIENT
    if score >= VERDICT_GUARDED_MIN:
        return VERDICT_GUARDED
    if score >= VERDICT_EXPOSED_MIN:
        return VERDICT_EXPOSED
    return VERDICT_CRITICAL


def _cap_label(cap: str) -> str:
    return _CAP_LABELS.get(cap, cap)


def _capability_score(reach_min: float, capability: str) -> float:
    if not math.isfinite(reach_min):
        return 0.0
    max_ok = MAX_TOLERABLE_MIN.get(capability, 60.0)
    if reach_min >= max_ok:
        return 0.0
    return round(100.0 * (1.0 - reach_min / max_ok), 1)


# ============================================================ physics ==

def _corridor_penalty_min(
    lat_a: float, lon_a: float, lat_b: float, lon_b: float,
    incidents: Sequence[Mapping], geofences: Mapping, now: datetime,
) -> float:
    """Additional minutes added to reach time for corridor risk.

    Uses the great-circle midpoint as a proxy for the corridor centre —
    incidents within 1.5 km contribute (severity × recency × verified),
    capped at 3 min each and 12 min total.  A midpoint that sits inside a
    geofenced risk zone adds a flat 5 min.
    """
    penalty = 0.0
    mid_lat = (lat_a + lat_b) / 2.0
    mid_lon = (lon_a + lon_b) / 2.0
    for feat in (geofences or {}).get("features", []) or []:
        try:
            coords = feat["geometry"]["coordinates"][0]
        except (KeyError, IndexError, TypeError):
            continue
        if point_in_polygon(mid_lat, mid_lon, coords):
            penalty += 5.0
            break
    for r in incidents or []:
        try:
            ilat = float(r.get("lat")); ilon = float(r.get("lon"))
        except (TypeError, ValueError):
            continue
        d = haversine_km(mid_lat, mid_lon, ilat, ilon)
        if d > 1.5:
            continue
        sev = CATEGORY_SEVERITY.get(str(r.get("category", "other")).lower(), 2)
        ts = _parse_ts(str(r.get("created_at", "")))
        hours = max(0.0, (now - ts).total_seconds() / 3600.0)
        rec = 0.5 ** (hours / 72.0)
        verified = 1.5 if str(r.get("status")) == "verified" else 1.0
        penalty += min(3.0, sev * rec * verified * 0.6)
    return round(min(penalty, 12.0), 2)


def _compute_signal(
    target: Location,
    pois: Sequence[Mapping],
    incidents: Sequence[Mapping],
    geofences: Mapping,
    now: datetime,
) -> SignalEstimate:
    """Synthetic cellular-coverage estimate for the target."""
    arterial_tags = {"police", "tourist_help_desk", "allnight_store", "petrol_24h"}
    nearest = math.inf
    for p in pois or []:
        try:
            plat = float(p.get("lat")); plon = float(p.get("lon"))
        except (TypeError, ValueError):
            continue
        if (p.get("ptype") or "").lower() not in arterial_tags:
            continue
        d = haversine_km(target.lat, target.lon, plat, plon)
        if d < nearest:
            nearest = d
    if not math.isfinite(nearest):
        nearest = 25.0
    base = math.exp(-nearest / SIGNAL_URBAN_ANCHOR_KM)

    hit = False
    for feat in (geofences or {}).get("features", []) or []:
        try:
            coords = feat["geometry"]["coordinates"][0]
        except (KeyError, IndexError, TypeError):
            continue
        if point_in_polygon(target.lat, target.lon, coords):
            hit = True
            break
    if hit:
        base *= 0.75

    drag = 0.0
    for r in incidents or []:
        try:
            ilat = float(r.get("lat")); ilon = float(r.get("lon"))
        except (TypeError, ValueError):
            continue
        d = haversine_km(target.lat, target.lon, ilat, ilon)
        if d > 1.0:
            continue
        sev = CATEGORY_SEVERITY.get(str(r.get("category", "other")).lower(), 2)
        ts = _parse_ts(str(r.get("created_at", "")))
        hours = max(0.0, (now - ts).total_seconds() / 3600.0)
        rec = 0.5 ** (hours / 72.0)
        drag += sev * rec * 2.5
    drag = min(drag, 25.0)
    base *= (1.0 - drag / 100.0)

    coverage = _clamp(base, SIGNAL_FLOOR, SIGNAL_CEILING) * 100.0
    if coverage >= SIGNAL_STRONG_MIN:
        band = "STRONG"
    elif coverage >= SIGNAL_MODERATE_MIN:
        band = "MODERATE"
    elif coverage >= SIGNAL_WEAK_MIN:
        band = "WEAK"
    else:
        band = "CRITICAL"
    return SignalEstimate(
        coverage_pct=round(coverage, 1),
        band=band,
        nearest_arterial_km=round(nearest, 2),
        geofence_hit=hit,
        incident_drag_pct=round(drag, 1),
    )


def _build_reach_table(
    target: Location,
    pois: Sequence[Mapping],
    incidents: Sequence[Mapping],
    geofences: Mapping,
    now: datetime,
) -> List[PoiReach]:
    """Per-POI reach envelope, sorted by response time asc."""
    reaches: List[PoiReach] = []
    for p in pois or []:
        try:
            plat = float(p.get("lat")); plon = float(p.get("lon"))
        except (TypeError, ValueError):
            continue
        name = str(p.get("name", "POI"))
        ptype = str(p.get("ptype", "")).lower()
        cap = _capability_of(name, ptype)
        if cap is None:
            continue
        d_km = haversine_km(target.lat, target.lon, plat, plon)
        kind = _classify_corridor(target.lat, target.lon, plat, plon)
        detour = DETOUR_FACTOR[kind]
        speed = SPEED_KMH[kind]
        road_km = d_km * detour
        penalty = _corridor_penalty_min(
            target.lat, target.lon, plat, plon, incidents, geofences, now,
        )
        base_min = (road_km / max(speed, 1.0)) * 60.0
        response_min = (road_km / max(speed * RESPONSE_SPEED_MULT, 1.0)) * 60.0 + penalty
        self_min = base_min + penalty
        reaches.append(PoiReach(
            name=name,
            ptype=ptype,
            capability=cap,
            distance_km=round(d_km, 3),
            detour_factor=detour,
            corridor_kind=kind,
            base_speed_kmh=speed,
            reach_min_response=round(response_min, 2),
            reach_min_self=round(self_min, 2),
            corridor_penalty_min=penalty,
            band=_reach_band(response_min),
        ))
    reaches.sort(key=lambda r: r.reach_min_response)
    return reaches


def _build_envelopes(reaches: Sequence[PoiReach]) -> List[CapabilityEnvelope]:
    caps: List[CapabilityEnvelope] = []
    for cap in CAPABILITY_ORDER:
        of_cap = [r for r in reaches if r.capability == cap]
        if of_cap:
            best = of_cap[0]
            nearest_min = best.reach_min_response
            best_name: Optional[str] = best.name
            best_km: Optional[float] = best.distance_km
        else:
            best = None
            nearest_min = math.inf
            best_name = None
            best_km = None
        score = _capability_score(nearest_min, cap)
        band = _reach_band(nearest_min)
        caps.append(CapabilityEnvelope(
            capability=cap,
            label=_cap_label(cap),
            best_poi_name=best_name,
            best_poi_km=round(best_km, 3) if best_km is not None else None,
            nearest_min=round(nearest_min, 2) if math.isfinite(nearest_min) else 999.0,
            band=band,
            score=score,
        ))
    return caps


def _survivability(caps: Sequence[CapabilityEnvelope], signal: SignalEstimate) -> float:
    def s(cap: str) -> float:
        for c in caps:
            if c.capability == cap:
                return c.score
        return 0.0
    total = (
        WEIGHT_TRAUMA  * s(CAPABILITY_TRAUMA)
        + WEIGHT_PRIMARY * s(CAPABILITY_PRIMARY)
        + WEIGHT_LAW     * s(CAPABILITY_LAW)
        + WEIGHT_RESCUE  * s(CAPABILITY_RESCUE)
        + WEIGHT_REFUGE  * s(CAPABILITY_REFUGE)
        + WEIGHT_SIGNAL  * signal.coverage_pct
    )
    return round(_clamp(total, 0.0, 100.0), 1)


# ============================================================ shifts ==

def _search_stay_shifts(
    target: Location,
    baseline_score: float,
    pois: Sequence[Mapping],
    incidents: Sequence[Mapping],
    geofences: Mapping,
    now: datetime,
) -> List[ShiftCandidate]:
    """Sweep a small nearby-anchor grid; keep candidates that lift survivability.

    A 5x5 grid at ± STAY_SHIFT_GRID_STEPS × STAY_SHIFT_STEP_KM around the
    target, converting km offsets to lat/lon using the standard 111.32
    km/deg lat factor and cos-latitude for lon.  Cheap: 25 candidates
    max, and the physics call for each is the same lightweight code path
    as the primary run.
    """
    out: List[ShiftCandidate] = []
    km_per_deg_lat = 111.32
    km_per_deg_lon = max(30.0, math.cos(math.radians(target.lat)) * 111.32)
    for i in range(-STAY_SHIFT_GRID_STEPS, STAY_SHIFT_GRID_STEPS + 1):
        for j in range(-STAY_SHIFT_GRID_STEPS, STAY_SHIFT_GRID_STEPS + 1):
            if i == 0 and j == 0:
                continue
            d_km_axis = math.sqrt(i * i + j * j) * STAY_SHIFT_STEP_KM
            lat = target.lat + (i * STAY_SHIFT_STEP_KM) / km_per_deg_lat
            lon = target.lon + (j * STAY_SHIFT_STEP_KM) / km_per_deg_lon
            cand_loc = Location(label="shift-candidate", lat=lat, lon=lon)
            reaches = _build_reach_table(cand_loc, pois, incidents, geofences, now)
            caps = _build_envelopes(reaches)
            signal = _compute_signal(cand_loc, pois, incidents, geofences, now)
            surv = _survivability(caps, signal)
            uplift = surv - baseline_score
            trauma_min = 999.0
            for c in caps:
                if c.capability == CAPABILITY_TRAUMA:
                    trauma_min = c.nearest_min
                    break
            if uplift >= STAY_SHIFT_MIN_UPLIFT:
                out.append(ShiftCandidate(
                    lat=round(lat, 5),
                    lon=round(lon, 5),
                    offset_km=round(d_km_axis, 2),
                    survivability=surv,
                    uplift=round(uplift, 1),
                    trauma_reach_min=round(trauma_min, 1),
                ))
    out.sort(key=lambda c: -c.uplift)
    return out[:3]


# ============================================================ headline ==

def _dominant_weakness(
    caps: Sequence[CapabilityEnvelope], signal: SignalEstimate,
) -> str:
    """Human-readable dominant drag — the axis pulling survivability down.

    Compares the *weighted* drag (weight × missing pts) across the five
    capabilities and the signal proxy — whichever is largest is named.
    """
    def _drag(score: float, weight: float) -> float:
        return round(weight * (100.0 - score), 2)
    candidates: List[Tuple[float, str]] = []
    for c in caps:
        w = {
            CAPABILITY_TRAUMA:  WEIGHT_TRAUMA,
            CAPABILITY_PRIMARY: WEIGHT_PRIMARY,
            CAPABILITY_LAW:     WEIGHT_LAW,
            CAPABILITY_RESCUE:  WEIGHT_RESCUE,
            CAPABILITY_REFUGE:  WEIGHT_REFUGE,
        }.get(c.capability, 0.0)
        if c.nearest_min < 500:
            reach_txt = f"{c.nearest_min:.0f} min ({c.band.lower()})"
        else:
            reach_txt = "out of range"
        candidates.append((_drag(c.score, w), f"{c.label.lower()} at {reach_txt}"))
    candidates.append((
        _drag(signal.coverage_pct, WEIGHT_SIGNAL),
        f"signal proxy {signal.coverage_pct:.0f}% ({signal.band.lower()})",
    ))
    candidates.sort(key=lambda t: -t[0])
    return candidates[0][1]


def _headline_from(
    target: Location,
    survivability: float,
    verdict: str,
    caps: Sequence[CapabilityEnvelope],
    signal: SignalEstimate,
) -> str:
    trauma = next((c for c in caps if c.capability == CAPABILITY_TRAUMA), None)
    trauma_txt = (
        f"trauma reach {trauma.nearest_min:.0f} min ({trauma.band.lower()})"
        if trauma and trauma.nearest_min < 500
        else "no trauma-ready hospital in range"
    )
    dom = _dominant_weakness(caps, signal)
    if verdict == VERDICT_RESILIENT:
        return (
            f"{target.label}: survivability {survivability:.0f}/100 · resilient — "
            f"{trauma_txt}, signal {signal.band.lower()} at {signal.coverage_pct:.0f}%."
        )
    if verdict == VERDICT_GUARDED:
        return (
            f"{target.label}: survivability {survivability:.0f}/100 · guarded — "
            f"{trauma_txt}. Weakest axis is {dom} — one weak envelope is "
            "carrying the whole surface."
        )
    if verdict == VERDICT_EXPOSED:
        return (
            f"{target.label}: survivability {survivability:.0f}/100 · exposed — "
            f"dominant drag is {dom}. Do not stay here overnight without a "
            "satcom fallback and a hard-timed check-in cadence."
        )
    return (
        f"{target.label}: survivability {survivability:.0f}/100 · CRITICAL — "
        f"the dominant drag is {dom}. This is not a survivable envelope for a "
        "medical emergency; reconsider the location or move to one of the "
        "nearby shift candidates listed below."
    )


def _recommendations_from(
    target: Location,
    caps: Sequence[CapabilityEnvelope],
    signal: SignalEstimate,
    shifts: Sequence[ShiftCandidate],
) -> List[Recommendation]:
    """Actionable recs — one per weak envelope + one per macro signal."""
    recs: List[Recommendation] = []
    for c in caps:
        if c.band in (BAND_ISOLATED, BAND_CRITICAL):
            pri = "critical" if c.band == BAND_CRITICAL else "high"
            if c.capability == CAPABILITY_TRAUMA:
                recs.append(Recommendation(
                    kind="prebrief_hospital",
                    text=(
                        f"Trauma reach is {c.nearest_min:.0f} min "
                        f"({c.band.lower()}). Pre-brief the nearest trauma centre "
                        "(name, phone, GPS pin) and carry a compact trauma kit for "
                        "the golden hour before help arrives."
                    ),
                    priority=pri,
                ))
            elif c.capability == CAPABILITY_LAW:
                recs.append(Recommendation(
                    kind="law_beacon",
                    text=(
                        f"Nearest police contact is {c.nearest_min:.0f} min "
                        f"({c.band.lower()}). Configure Beacon check-in on the "
                        "stay's arrival/departure so a duty officer knows to look "
                        "if a check-in is missed."
                    ),
                    priority=pri,
                ))
            elif c.capability == CAPABILITY_RESCUE:
                recs.append(Recommendation(
                    kind="fire_prevent",
                    text=(
                        f"Fire/rescue reach is {c.nearest_min:.0f} min "
                        f"({c.band.lower()}). Verify smoke/CO detectors on site "
                        "and a defensible-space clearing around the stay before "
                        "checking in."
                    ),
                    priority="medium" if pri == "high" else pri,
                ))
            elif c.capability == CAPABILITY_REFUGE:
                recs.append(Recommendation(
                    kind="refuge_carry",
                    text=(
                        f"Nearest 24-h refuge is {c.nearest_min:.0f} min away. "
                        "Carry water, torch, and offline map — a night breakdown "
                        "in this envelope is a self-recovery scenario."
                    ),
                    priority="medium",
                ))
            elif c.capability == CAPABILITY_PRIMARY:
                recs.append(Recommendation(
                    kind="meds_carry",
                    text=(
                        f"Primary care is {c.nearest_min:.0f} min away. "
                        "Carry any regular medication + a compact first-aid kit "
                        "for the whole stay — pharmacy runs are non-trivial."
                    ),
                    priority="medium",
                ))
    if signal.band in ("WEAK", "CRITICAL"):
        recs.append(Recommendation(
            kind="carry_satcom",
            text=(
                f"Cellular coverage proxy is {signal.coverage_pct:.0f}% "
                f"({signal.band.lower()}). Carry a satellite messenger "
                "(Garmin inReach / Zoleo) or agree a hard-timed check-in "
                "cadence with a contact off-network."
            ),
            priority="high" if signal.band == "CRITICAL" else "medium",
        ))
    if shifts:
        top = shifts[0]
        recs.append(Recommendation(
            kind="shift_stay",
            text=(
                f"A stay {top.offset_km:.1f} km at "
                f"({top.lat:.4f}, {top.lon:.4f}) would lift survivability by "
                f"+{top.uplift:.1f} pt (trauma reach drops to "
                f"{top.trauma_reach_min:.0f} min). Consider a nearby alternate."
            ),
            priority="high",
        ))
    if not recs:
        recs.append(Recommendation(
            kind="ok",
            text=(
                "All five capability envelopes and the signal proxy pass — "
                "no operational mitigations required for this location."
            ),
            priority="low",
        ))
    return recs


def _summary_lines(
    target: Location,
    survivability: float,
    verdict: str,
    caps: Sequence[CapabilityEnvelope],
    signal: SignalEstimate,
    nights: Sequence[ItineraryNight],
) -> List[str]:
    lines: List[str] = []
    lines.append(
        f"Survivability **{survivability:.0f}** / 100 → verdict **{verdict}** "
        f"at {target.label}."
    )
    worst = min(
        [c for c in caps if c.capability in
         (CAPABILITY_TRAUMA, CAPABILITY_PRIMARY, CAPABILITY_LAW)],
        key=lambda c: c.score,
        default=None,
    )
    if worst is not None:
        lines.append(
            f"Weakest medical/safety envelope: **{worst.label}** at "
            f"**{worst.nearest_min:.0f} min** ({worst.band.lower()})."
        )
    lines.append(
        f"Signal proxy: **{signal.coverage_pct:.0f}%** ({signal.band.lower()}) — "
        f"nearest arterial anchor {signal.nearest_arterial_km:.1f} km away."
    )
    if nights:
        weakest = next((n for n in nights if n.is_weakest), None)
        if weakest:
            lines.append(
                f"Weakest itinerary night: **Day {weakest.day_index} · "
                f"{weakest.label}** — survivability {weakest.survivability:.0f} "
                f"({_cap_label(weakest.weakest_capability)} "
                f"{weakest.weakest_min:.0f} min)."
            )
    return lines


# ============================================================ id ==

def _stable_halo_id(
    target: Location, itinerary: Sequence[Mapping], now: datetime,
) -> str:
    parts = [
        target.label,
        f"{target.lat:.5f}", f"{target.lon:.5f}",
        f"n{len(itinerary)}",
    ]
    for stop in itinerary:
        try:
            parts.append(f"{float(stop['lat']):.5f}|{float(stop['lon']):.5f}")
        except Exception:
            continue
    parts.append(now.date().isoformat())
    payload = "|".join(parts).encode("utf-8")
    return "halo-" + hashlib.sha256(payload).hexdigest()[:16]


# ============================================================ compose ==

def compose_halo_report(
    target: Location,
    pois: Sequence[Mapping],
    incidents: Sequence[Mapping],
    geofences: Mapping,
    *,
    itinerary: Optional[Sequence[Mapping]] = None,
    now: Optional[datetime] = None,
    top_poi_n: int = 20,
    search_shifts: bool = True,
) -> HaloReport:
    """Compose an emergency-response envelope report for a target point.

    Args:
        target: named point Halo is scoring.
        pois: iterable of `{name, ptype, lat, lon}` rows (WaySafe POI CSV
            shape).
        incidents: iterable of `{lat, lon, category, status, created_at}`
            rows — used for the corridor penalty and the signal drag.
        geofences: GeoJSON FeatureCollection with polygon features.
        itinerary: optional list of `{label, lat, lon}` stops to score
            in the same run.  The primary `target` is scored on top and
            each stop is scored on its own; the *weakest night* is flagged.
        now: reference time (defaults to `datetime.utcnow()`).
        top_poi_n: how many POI rows to keep in `poi_reach_table` (sorted
            by response time asc).
        search_shifts: if True, run the nearby-anchor shift search.  The
            recursive itinerary calls turn this off to keep the runtime
            bounded.
    """
    now = now or datetime.utcnow()
    itinerary = list(itinerary or [])

    reaches = _build_reach_table(target, pois, incidents, geofences, now)
    caps = _build_envelopes(reaches)
    signal = _compute_signal(target, pois, incidents, geofences, now)
    survivability = _survivability(caps, signal)
    verdict = _verdict_from(survivability)
    headline = _headline_from(target, survivability, verdict, caps, signal)

    shifts: List[ShiftCandidate] = []
    if search_shifts and verdict in (VERDICT_EXPOSED, VERDICT_CRITICAL, VERDICT_GUARDED):
        shifts = _search_stay_shifts(
            target, survivability, pois, incidents, geofences, now,
        )

    recs = _recommendations_from(target, caps, signal, shifts)

    # Itinerary composition — one sub-run per stop.
    nights: List[ItineraryNight] = []
    if itinerary:
        scored = []
        for i, stop in enumerate(itinerary):
            try:
                slat = float(stop.get("lat")); slon = float(stop.get("lon"))
            except (TypeError, ValueError):
                continue
            slabel = str(stop.get("label", f"Night {i + 1}"))
            sub_loc = Location(label=slabel, lat=slat, lon=slon)
            sub_reaches = _build_reach_table(sub_loc, pois, incidents, geofences, now)
            sub_caps = _build_envelopes(sub_reaches)
            sub_signal = _compute_signal(sub_loc, pois, incidents, geofences, now)
            sub_score = _survivability(sub_caps, sub_signal)
            weakest = min(sub_caps, key=lambda c: c.score) if sub_caps else None
            scored.append({
                "day_index": i + 1,
                "label": slabel,
                "lat": slat,
                "lon": slon,
                "survivability": sub_score,
                "verdict": _verdict_from(sub_score),
                "weakest_cap": weakest.capability if weakest else "n/a",
                "weakest_min": weakest.nearest_min if weakest else 999.0,
            })
        if scored:
            worst_idx = min(range(len(scored)), key=lambda i: scored[i]["survivability"])
            for i, n in enumerate(scored):
                nights.append(ItineraryNight(
                    day_index=n["day_index"],
                    label=n["label"],
                    lat=n["lat"],
                    lon=n["lon"],
                    survivability=n["survivability"],
                    verdict=n["verdict"],
                    weakest_capability=n["weakest_cap"],
                    weakest_min=round(n["weakest_min"], 1),
                    is_weakest=(i == worst_idx),
                ))

    kind_local = _classify_corridor(target.lat, target.lon, target.lat, target.lon)
    resp_kmh = SPEED_KMH[kind_local] * RESPONSE_SPEED_MULT
    ring_km = tuple(round((m / 60.0) * resp_kmh, 2) for m in RING_MINUTES)

    summary_lines = _summary_lines(target, survivability, verdict, caps, signal, nights)

    halo_id = _stable_halo_id(target, itinerary, now)

    return HaloReport(
        halo_id=halo_id,
        schema=SCHEMA,
        engine_version=ENGINE_VERSION,
        generated_at=now.isoformat(),
        target=target,
        survivability=survivability,
        verdict=verdict,
        headline=headline,
        envelopes=tuple(caps),
        signal=signal,
        poi_reach_table=tuple(reaches[:top_poi_n]),
        recommendations=tuple(recs),
        shift_candidates=tuple(shifts),
        itinerary_nights=tuple(nights),
        ring_minutes=RING_MINUTES,
        ring_radius_km=ring_km,
        summary_lines=tuple(summary_lines),
    )


# ============================================================ envelope ==

def _location_to_dict(loc: Location) -> dict:
    return {"label": loc.label, "lat": loc.lat, "lon": loc.lon}


def _pr_to_dict(p: PoiReach) -> dict:
    return {
        "name": p.name,
        "ptype": p.ptype,
        "capability": p.capability,
        "distance_km": p.distance_km,
        "detour_factor": p.detour_factor,
        "corridor_kind": p.corridor_kind,
        "base_speed_kmh": p.base_speed_kmh,
        "reach_min_response": p.reach_min_response,
        "reach_min_self": p.reach_min_self,
        "corridor_penalty_min": p.corridor_penalty_min,
        "band": p.band,
    }


def _ce_to_dict(c: CapabilityEnvelope) -> dict:
    return {
        "capability": c.capability,
        "label": c.label,
        "best_poi_name": c.best_poi_name,
        "best_poi_km": c.best_poi_km,
        "nearest_min": c.nearest_min,
        "band": c.band,
        "score": c.score,
    }


def _sig_to_dict(s: SignalEstimate) -> dict:
    return {
        "coverage_pct": s.coverage_pct,
        "band": s.band,
        "nearest_arterial_km": s.nearest_arterial_km,
        "geofence_hit": s.geofence_hit,
        "incident_drag_pct": s.incident_drag_pct,
    }


def _rec_to_dict(r: Recommendation) -> dict:
    return {"kind": r.kind, "text": r.text, "priority": r.priority}


def _shift_to_dict(s: ShiftCandidate) -> dict:
    return {
        "lat": s.lat, "lon": s.lon, "offset_km": s.offset_km,
        "survivability": s.survivability, "uplift": s.uplift,
        "trauma_reach_min": s.trauma_reach_min,
    }


def _night_to_dict(n: ItineraryNight) -> dict:
    return {
        "day_index": n.day_index,
        "label": n.label,
        "lat": n.lat, "lon": n.lon,
        "survivability": n.survivability,
        "verdict": n.verdict,
        "weakest_capability": n.weakest_capability,
        "weakest_min": n.weakest_min,
        "is_weakest": n.is_weakest,
    }


def to_dict(report: HaloReport) -> dict:
    return {
        "schema": report.schema,
        "engine_version": report.engine_version,
        "halo_id": report.halo_id,
        "generated_at": report.generated_at,
        "target": _location_to_dict(report.target),
        "survivability": report.survivability,
        "verdict": report.verdict,
        "headline": report.headline,
        "envelopes": [_ce_to_dict(c) for c in report.envelopes],
        "signal": _sig_to_dict(report.signal),
        "poi_reach_table": [_pr_to_dict(p) for p in report.poi_reach_table],
        "recommendations": [_rec_to_dict(r) for r in report.recommendations],
        "shift_candidates": [_shift_to_dict(s) for s in report.shift_candidates],
        "itinerary_nights": [_night_to_dict(n) for n in report.itinerary_nights],
        "ring_minutes": list(report.ring_minutes),
        "ring_radius_km": list(report.ring_radius_km),
        "summary_lines": list(report.summary_lines),
    }


def to_json(report: HaloReport, *, indent: int = 2) -> str:
    return json.dumps(to_dict(report), indent=indent, sort_keys=False)


def to_markdown(report: HaloReport) -> str:
    lines: List[str] = []
    lines.append(f"# Halo · {report.target.label}")
    lines.append("")
    lines.append(
        f"Survivability **{report.survivability}** / 100 · verdict "
        f"**{report.verdict}**"
    )
    lines.append("")
    lines.append(f"> {report.headline}")
    lines.append("")
    for s in report.summary_lines:
        lines.append(f"- {s}")
    lines.append("")

    lines.append("## Capability envelopes")
    lines.append("")
    lines.append("| Capability | Best POI | Reach | Band | Score |")
    lines.append("|---|---|---:|---|---:|")
    for c in report.envelopes:
        name = c.best_poi_name or "—"
        reach = f"{c.nearest_min:.0f} min" if c.nearest_min < 500 else "n/a"
        lines.append(
            f"| {c.label} | {name} | {reach} | {c.band} | {c.score:.0f} |"
        )
    lines.append("")

    s = report.signal
    lines.append("## Signal coverage")
    lines.append("")
    lines.append(
        f"- Coverage proxy: **{s.coverage_pct:.0f}%** ({s.band.lower()})"
    )
    lines.append(
        f"- Nearest arterial anchor: **{s.nearest_arterial_km:.1f} km** away"
    )
    if s.geofence_hit:
        lines.append("- Target sits inside a geofenced risk zone (coverage penalty applied)")
    if s.incident_drag_pct > 0:
        lines.append(
            f"- Recent-incident drag: **−{s.incident_drag_pct:.0f} pt** on the coverage proxy"
        )
    lines.append("")

    if report.itinerary_nights:
        lines.append("## Itinerary — per-night envelope")
        lines.append("")
        lines.append("| # | Stop | Survivability | Verdict | Weakest | Weakest min |")
        lines.append("|---:|---|---:|---|---|---:|")
        for n in report.itinerary_nights:
            marker = " ⚑" if n.is_weakest else ""
            lines.append(
                f"| {n.day_index} | {n.label}{marker} | "
                f"{n.survivability:.0f} | {n.verdict} | "
                f"{_cap_label(n.weakest_capability)} | {n.weakest_min:.0f} |"
            )
        lines.append("")

    if report.shift_candidates:
        lines.append("## Nearby stay-shift candidates")
        lines.append("")
        lines.append("| Lat | Lon | Offset (km) | Survivability | Uplift | Trauma reach |")
        lines.append("|---:|---:|---:|---:|---:|---:|")
        for c in report.shift_candidates:
            lines.append(
                f"| {c.lat:.4f} | {c.lon:.4f} | {c.offset_km:.1f} | "
                f"{c.survivability:.0f} | +{c.uplift:.1f} | "
                f"{c.trauma_reach_min:.0f} min |"
            )
        lines.append("")

    if report.recommendations:
        lines.append("## Recommendations")
        lines.append("")
        for r in report.recommendations:
            tag = r.priority.upper()
            lines.append(f"- **[{tag}]** {r.text}")
        lines.append("")

    lines.append(
        f"_halo_id: `{report.halo_id}` · engine: {report.engine_version}_"
    )
    return "\n".join(lines)


# ============================================================ CLI ==

def _demo() -> str:
    """Standalone smoke check — prints the markdown for a demo run."""
    import csv
    import json as _json
    from pathlib import Path

    root = Path(__file__).resolve().parent / "data"

    pois: List[Mapping] = []
    p = root / "poi.csv"
    if p.exists():
        with p.open() as f:
            for r in csv.DictReader(f):
                pois.append(r)

    incidents: List[Mapping] = []
    p = root / "incidents.csv"
    if p.exists():
        with p.open() as f:
            for r in csv.DictReader(f):
                incidents.append(r)

    geofences: Mapping = {"features": []}
    p = root / "goa_geofences.geojson"
    if p.exists():
        try:
            with p.open() as f:
                geofences = _json.load(f)
        except Exception:
            geofences = {"features": []}

    # A cliff-side interior anchor — exactly the "you're beautiful but you're
    # far from anything" scenario Halo was built for.
    target = Location(label="Interior forest homestay", lat=15.4200, lon=74.0400)
    itinerary = [
        {"label": "Night 1 · Interior homestay", "lat": 15.4200, "lon": 74.0400},
        {"label": "Night 2 · Baga beach hotel", "lat": 15.5540, "lon": 73.7550},
        {"label": "Night 3 · Panjim heritage stay", "lat": 15.4970, "lon": 73.8280},
    ]
    report = compose_halo_report(
        target=target,
        pois=pois,
        incidents=incidents,
        geofences=geofences,
        itinerary=itinerary,
        now=datetime(2026, 8, 1, 10, 30, 0),
    )
    return to_markdown(report)


if __name__ == "__main__":  # pragma: no cover
    print(_demo())
