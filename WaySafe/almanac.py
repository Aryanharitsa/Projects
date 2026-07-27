"""Almanac — Seasonal Departure Advisor for WaySafe (Day 96).

The question no other WaySafe surface answers
---------------------------------------------
Every prior WaySafe surface prices *now* or *soon*:

  * `safety.compute_safety` scores the corridor at this instant.
  * `forecast.HazardForecaster` predicts the next 24 hours at 1-hour
    resolution.
  * `tempo` sweeps a *within-day* departure grid.
  * `odyssey` / `nomad` / `convoy` / `ledger` operate on trip windows
    the traveller has *already committed to*.

None of them answer the actual first question a trip-planner asks weeks
before departure:

    "I'm booking Goa for 4 nights around **May 24**. Is this a quiet
    week for this corridor, or am I walking into a seasonal peak? If
    it's a peak, would shifting by ±14 days materially help — and how
    much would I actually gain?"

That is a *seasonal* question, not a nowcast — the leverage is enormous
because a two-week shift can dodge the pre-monsoon landslide window on
the cliff roads, or land you the week *after* the tourist surge instead
of during it.  Almanac closes that gap.

What Almanac does
-----------------
Almanac consumes the same `incidents.csv` the rest of the app uses, plus
a small hand-curated `SEASONAL_CALENDAR` for the region (monsoon window,
tourist high season, festival dates), and emits an `AlmanacReport` with:

  1. **Seasonal Intensity Index (SII)** — 0..100 for the planned window,
     calibrated so 50 = annual average, 80+ = seasonal peak, ≤20 =
     seasonal trough for this corridor.  The heavy lifting is a
     *day-of-year density function*: every historical incident at DOY
     `d_i` contributes a Gaussian bump of width σ ≈ 4 days around `d_i`,
     turning a sparse single-year sample into a smooth annual density
     curve.  This is honest single-year smoothing (no invented data)
     that lets us integrate SII over any [start, start+days] window and
     compare it against the annual mean.

  2. **Band** — quiet · typical · elevated · peak — a four-way ladder
     with explicit thresholds so the verdict is auditable.

  3. **Category shift** — for each incident category present in the
     dataset (accident, landslide, flooding, roadblock, …), the % lift
     of *this week's* density over the annual mean for that category.
     A traveller looking at "+180% landslide" in mid-May knows exactly
     what to worry about even before the events overlay fires.

  4. **Event overlay** — active seasonal events in the planned window:
     monsoon-onset, peak monsoon, tourist high season, off-season lull,
     festival dates.  Each event carries category amplifiers (monsoon
     boosts landslide + flooding, festival boosts roadblock, etc.) that
     compose multiplicatively into the SII.

  5. **Shift recommendations** — the top-3 alternative windows within
     ±30 days (1-day steps, same duration) ranked by SII improvement
     with a weekend-preservation nudge (a shift that keeps the weekend
     structure intact is preferred over one that fragments it).  Each
     shift carries a "cost" — one line explaining what you lose (later
     into monsoon, misses the festival, etc.).

  6. **Best-shift verdict** — a single sentence: KEEP · SLIGHT_SHIFT ·
     STRONG_SHIFT — the tour lead's headline.

  7. **Confidence** — LOW / MEDIUM / HIGH — based on the *effective*
     number of incident samples that fall within the window's kernel
     (a window with 0 supporting incidents ships as LOW even if the
     event overlay flags it).

Everything round-trips through `to_dict / to_json / to_markdown` under
the `waysafe.almanac.v1` envelope so it can be diffed, versioned, and
consumed by downstream tools without re-running the physics.

Pure-stdlib.  Zero new deps.  Deterministic.

CLI smoke-check:
    python -m almanac              # prints the markdown for a demo run
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from datetime import date as _date, datetime, timedelta
from typing import Any, Iterable, List, Mapping, Optional, Sequence, Tuple

from utils import haversine_km
from safety import CATEGORY_SEVERITY


# ============================================================ constants ==

# Gaussian half-width (days) for smoothing a single day-of-year sample
# into a smooth annual density.  σ=4 gives a full-width-half-max of ~9.4
# days — wide enough that a 39-row demo dataset produces a continuous
# curve, narrow enough that a spike a week away doesn't smear into the
# planned window.
DOY_SIGMA_DAYS = 4.0

# Distance kernel — incidents further from the destination contribute
# less. Half-power at HALF_KM, hard cutoff at CUTOFF_KM.
DEFAULT_RADIUS_KM = 3.0
DIST_HALF_KM = 1.5
DIST_CUTOFF_KM = 6.0

# Verified incidents count for more than pending ones (the pending bar
# on this dataset is low; still, we down-weight them so a batch of
# unverified reports can't drag the whole week into the "peak" band).
VERIFIED_BUMP = 1.0
PENDING_BUMP  = 0.6

# SII band ladder — the same 4-way ladder Odyssey uses so downstream
# surfaces can share hue mappings.
BAND_QUIET    = "quiet"
BAND_TYPICAL  = "typical"
BAND_ELEVATED = "elevated"
BAND_PEAK     = "peak"
BAND_THRESHOLDS: Tuple[Tuple[str, float], ...] = (
    (BAND_PEAK, 78.0),      # ≥78  → peak
    (BAND_ELEVATED, 60.0),  # 60..78 → elevated
    (BAND_TYPICAL, 35.0),   # 35..60 → typical
    (BAND_QUIET, 0.0),      # <35   → quiet
)

# Shift recommendation search window.
SHIFT_LOOKBACK_D  = 30
SHIFT_LOOKAHEAD_D = 30
# Minimum SII drop required to trigger a shift verdict from KEEP.
SLIGHT_SHIFT_MIN = 8.0     # 8 SII points is roughly one band step
STRONG_SHIFT_MIN = 18.0    # 18+ crosses two bands

# Confidence — effective sample count needed inside the kernel.
CONF_HIGH_ESS   = 6.0
CONF_MEDIUM_ESS = 2.5

# Weekend-preservation nudge: how many SII points we credit a shift
# whose start-day-of-week matches the planned window's start.  Small so
# it only breaks ties.
WEEKEND_PRESERVE_BONUS = 1.5


# =============================================== seasonal event overlay ==

@dataclass(frozen=True)
class SeasonalEvent:
    """A hand-curated seasonal event window with category amplifiers.

    Windows are defined by day-of-year (`start_doy`, `end_doy`) to keep
    the calendar year-agnostic; a window that straddles year-end
    (start > end) wraps naturally through Jan 1.
    """
    key: str
    label: str
    start_doy: int
    end_doy: int
    # Per-category multipliers applied to incident weights when the
    # window is active.  Missing categories default to 1.0.
    category_amp: Mapping[str, float] = field(default_factory=dict)
    # A single-line traveller-facing note.
    note: str = ""
    # Kind — "risk" (widens the danger window) or "load" (widens the
    # crowd-load window without amplifying physical danger).
    kind: str = "risk"


# The default calendar is tuned to Goa's geography and matches what the
# rest of WaySafe already knows (landslide-heavy pre-monsoon; flooding-
# heavy peak monsoon; roadblock-heavy tourist high season around New
# Year and around March–April school holidays).  Consumers may pass a
# custom overlay to `compose_almanac_report(seasonal_calendar=...)` to
# use a different region.
SEASONAL_CALENDAR: Tuple[SeasonalEvent, ...] = (
    SeasonalEvent(
        key="pre_monsoon_landslide",
        label="Pre-monsoon landslide window",
        start_doy=125,   # ~ May 5
        end_doy=160,     # ~ Jun 9
        category_amp={"landslide": 1.9, "flooding": 1.2, "accident": 1.15},
        note="Cliff-road boulders loosen ahead of the first heavy rains.",
        kind="risk",
    ),
    SeasonalEvent(
        key="monsoon_peak",
        label="Peak monsoon (flooding)",
        start_doy=161,   # ~ Jun 10
        end_doy=258,     # ~ Sep 15
        category_amp={"flooding": 2.1, "landslide": 1.5, "roadblock": 1.3, "accident": 1.2},
        note="Knee-deep water at junctions; low-lying corridors close intermittently.",
        kind="risk",
    ),
    SeasonalEvent(
        key="monsoon_tail",
        label="Monsoon tail",
        start_doy=259,   # ~ Sep 16
        end_doy=288,     # ~ Oct 15
        category_amp={"flooding": 1.4, "landslide": 1.15},
        note="Rain volume drops but debris clean-up lags — expect residual roadblocks.",
        kind="risk",
    ),
    SeasonalEvent(
        key="high_season_load",
        label="Tourist high season (crowd load)",
        start_doy=335,   # ~ Dec 1
        end_doy=15,      # ~ Jan 15 (wraps year-end)
        category_amp={"roadblock": 1.6, "accident": 1.35},
        note="Tito's Lane and Baga corridor gridlock 21:00→02:00 nightly.",
        kind="load",
    ),
    SeasonalEvent(
        key="shoulder_holidays",
        label="Spring school-holiday surge",
        start_doy=90,    # ~ Mar 31
        end_doy=120,     # ~ Apr 30
        category_amp={"roadblock": 1.3, "accident": 1.2},
        note="Family-travel spike — parking overflow around beach corridors.",
        kind="load",
    ),
    SeasonalEvent(
        key="post_monsoon_quiet",
        label="Post-monsoon quiet window",
        start_doy=289,   # ~ Oct 16
        end_doy=320,     # ~ Nov 16
        category_amp={"roadblock": 0.85, "accident": 0.9},
        note="Cleanup done, tourist load hasn't arrived — the traveller's sweet spot.",
        kind="load",
    ),
)


# ======================================================= data structures ==

@dataclass(frozen=True)
class Location:
    """A named point on the ground.

    `label` is the traveller-facing name ("Baga Corridor"); `radius_km`
    is the search radius used when filtering incidents to this point.
    """
    label: str
    lat: float
    lon: float
    radius_km: float = DEFAULT_RADIUS_KM


@dataclass(frozen=True)
class CategoryShift:
    """Per-category deviation of the planned window vs annual baseline.

    `lift_pct` is the multiplicative deviation: +100 means 2× baseline,
    -50 means half baseline.  `share_pct` is the category's share of
    total weighted incidents inside the window (so the reader knows a
    +500% lift on a category with 0.5% share isn't the headline).
    """
    category: str
    baseline_density: float
    window_density: float
    lift_pct: float
    share_pct: float
    severity: int
    verdict: str  # "surge" | "elevated" | "flat" | "muted"


@dataclass(frozen=True)
class EventFlag:
    """One seasonal event fully or partially overlapping the window."""
    key: str
    label: str
    kind: str
    coverage_pct: float
    note: str
    top_amplified: Tuple[Tuple[str, float], ...]


@dataclass(frozen=True)
class ShiftOption:
    """One alternative departure window and how it compares."""
    start_date: str          # ISO YYYY-MM-DD
    days: int
    sii: float
    delta_sii: float         # planned_sii − sii  (positive = better)
    band: str
    preserves_weekend: bool
    top_reason: str
    trade_off: str


@dataclass
class AlmanacReport:
    almanac_id: str
    schema: str
    generated_at: str

    destination: Location
    planned_start: str        # ISO YYYY-MM-DD
    planned_end: str          # ISO YYYY-MM-DD (exclusive)
    days: int

    planned_sii: float
    planned_band: str
    annual_mean_density: float
    planned_window_density: float
    incidents_supporting: int
    effective_sample_size: float
    confidence: str            # "LOW" | "MEDIUM" | "HIGH"

    category_shifts: Tuple[CategoryShift, ...]
    active_events: Tuple[EventFlag, ...]
    shift_options: Tuple[ShiftOption, ...]

    # 366 daily SII samples (one per day-of-year) for the mini calendar.
    doy_curve: Tuple[float, ...]

    verdict: str               # "KEEP" | "SLIGHT_SHIFT" | "STRONG_SHIFT"
    headline: str
    summary_lines: Tuple[str, ...]


# =========================================================== primitives ==

def _clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def _parse_ts(s) -> Optional[datetime]:
    if s is None:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "")).replace(tzinfo=None)
    except Exception:
        return None


def _to_doy(d: _date) -> int:
    """Day-of-year in 1..366."""
    return int(d.timetuple().tm_yday)


def _dist_weight(km: float, *, half: float = DIST_HALF_KM, cutoff: float = DIST_CUTOFF_KM) -> float:
    """Distance weight in [0, 1]. Half-power at `half`, zero past `cutoff`."""
    if km >= cutoff:
        return 0.0
    if km <= 0:
        return 1.0
    return 1.0 / (1.0 + (km / half) ** 2)


def _wraparound_delta(doy_a: int, doy_b: int) -> int:
    """Shortest wrap-around distance in days between two day-of-year values.

    Returned as an unsigned int in 0..183; direction is discarded because
    the Gaussian kernel is symmetric.
    """
    raw = abs(int(doy_a) - int(doy_b))
    return min(raw, 366 - raw)


def _in_event_window(doy: int, ev: SeasonalEvent) -> bool:
    """True if `doy` (1..366) falls inside an event's DOY window.

    Handles wrap-around (start > end) — the high-season window that
    starts in December and ends mid-January is one window, not two.
    """
    if ev.start_doy <= ev.end_doy:
        return ev.start_doy <= doy <= ev.end_doy
    # Wrap-around: [start_doy .. 366] ∪ [1 .. end_doy].
    return doy >= ev.start_doy or doy <= ev.end_doy


def _event_days_in_window(start_doy: int, days: int, ev: SeasonalEvent) -> int:
    """How many of the `days` starting at `start_doy` fall inside the event."""
    hits = 0
    for i in range(days):
        d = ((start_doy - 1 + i) % 366) + 1
        if _in_event_window(d, ev):
            hits += 1
    return hits


# ================================================= density from incidents ==

def _filter_and_weight(
    incidents: Sequence[Mapping],
    dest: Location,
    *,
    include_pending: bool = True,
) -> List[Tuple[int, str, float]]:
    """Return (doy, category, weight) for every incident inside the radius.

    Weight combines distance kernel, category severity, and verified /
    pending status.  Rows that fail parsing are silently dropped.
    """
    out: List[Tuple[int, str, float]] = []
    for r in incidents:
        try:
            lat = float(r.get("lat"))
            lon = float(r.get("lon"))
        except (TypeError, ValueError):
            continue
        km = haversine_km(dest.lat, dest.lon, lat, lon)
        if km > max(dest.radius_km, DIST_CUTOFF_KM):
            continue
        dw = _dist_weight(km, cutoff=max(dest.radius_km + 1.0, DIST_CUTOFF_KM))
        if dw <= 0:
            continue
        ts = _parse_ts(r.get("created_at"))
        if ts is None:
            continue
        cat = str(r.get("category", "other")).lower().strip() or "other"
        sev = CATEGORY_SEVERITY.get(cat, 2)
        status = str(r.get("status", "verified")).lower()
        if status == "pending":
            if not include_pending:
                continue
            sbump = PENDING_BUMP
        else:
            sbump = VERIFIED_BUMP
        weight = dw * (0.5 + 0.5 * (sev / 5.0)) * sbump
        out.append((_to_doy(ts.date()), cat, weight))
    return out


def _doy_curve_for_category(
    weighted: Sequence[Tuple[int, str, float]],
    *,
    category: Optional[str] = None,
    sigma: float = DOY_SIGMA_DAYS,
) -> List[float]:
    """Smooth a set of (doy, cat, weight) samples into a 366-day density.

    If `category` is None, all samples are used.  Otherwise only samples
    matching that category contribute.  Each sample contributes a
    Gaussian bump of width `sigma` centred on its DOY, with wrap-around
    distance so the curve is periodic.
    """
    if not weighted:
        return [0.0] * 366
    kernel_radius = int(math.ceil(3.0 * sigma))  # 3σ tail
    twosig2 = 2.0 * sigma * sigma
    curve = [0.0] * 366
    for doy, cat, w in weighted:
        if category is not None and cat != category:
            continue
        if w <= 0:
            continue
        for offset in range(-kernel_radius, kernel_radius + 1):
            target = ((doy - 1 + offset) % 366) + 1
            g = math.exp(-(offset * offset) / twosig2)
            curve[target - 1] += w * g
    return curve


def _integrate_window(curve: Sequence[float], start_doy: int, days: int) -> float:
    """Sum of `curve` across the `days` starting at `start_doy` (1-indexed)."""
    if not curve or days <= 0:
        return 0.0
    total = 0.0
    for i in range(days):
        idx = (start_doy - 1 + i) % 366
        total += curve[idx]
    return total


def _apply_event_amplifiers(
    per_cat_curves: Mapping[str, Sequence[float]],
    events: Sequence[SeasonalEvent],
) -> List[float]:
    """Combine per-category DOY curves into a single amplified curve.

    For each DOY, sum the category curves after multiplying by any
    active event's category amplifier.  Missing category amplifiers
    default to 1.0.  The result is the *effective* seasonal density
    that downstream SII / band / shift math consumes.
    """
    if not per_cat_curves:
        return [0.0] * 366
    combined = [0.0] * 366
    for doy in range(1, 367):
        # Which events are active at this DOY?
        active_amps: List[Mapping[str, float]] = []
        for ev in events:
            if _in_event_window(doy, ev):
                active_amps.append(ev.category_amp)
        total_amp_by_cat: dict[str, float] = {}
        if active_amps:
            for amps in active_amps:
                for cat, m in amps.items():
                    total_amp_by_cat[cat] = total_amp_by_cat.get(cat, 1.0) * float(m)
        s = 0.0
        for cat, curve in per_cat_curves.items():
            base = curve[doy - 1]
            if base <= 0:
                continue
            amp = total_amp_by_cat.get(cat, 1.0)
            s += base * amp
        combined[doy - 1] = s
    return combined


def _sii_from_density(window_density: float, annual_mean_density: float) -> float:
    """Map (window_density, annual_mean_density) → SII in 0..100.

    The mapping is:
      * ratio = window_density / annual_mean_density
      * SII = 50 + 22 · ln(ratio)     (natural log)
      * clamp to [0, 100]

    ln(2) ≈ 0.693 → +15 pts (a doubled week lands around 65 = elevated).
    ln(4) ≈ 1.386 → +30 pts (4× lands around 80 = peak).
    ln(0.5) → −15 pts (halved week lands around 35 = quiet edge).
    """
    if annual_mean_density <= 1e-9:
        # Nothing in the year — surface neutral 50 rather than divide-by-zero.
        return 50.0
    if window_density <= 1e-12:
        return 5.0
    ratio = window_density / annual_mean_density
    sii = 50.0 + 22.0 * math.log(ratio)
    return _clamp(sii, 0.0, 100.0)


def _band_for_sii(sii: float) -> str:
    for name, threshold in BAND_THRESHOLDS:
        if sii >= threshold:
            return name
    return BAND_QUIET


def _confidence_for_ess(ess: float) -> str:
    if ess >= CONF_HIGH_ESS:
        return "HIGH"
    if ess >= CONF_MEDIUM_ESS:
        return "MEDIUM"
    return "LOW"


def _effective_sample_size(
    weighted: Sequence[Tuple[int, str, float]],
    start_doy: int,
    days: int,
    *,
    sigma: float = DOY_SIGMA_DAYS,
) -> float:
    """How many incidents effectively support this window?

    Sums per-incident Gaussian mass falling *inside* the window (rather
    than counting raw hits, which would double-count edge cases and
    ignore the σ kernel).  Verified/pending weight cancels out because
    the caller already applied it — this returns the raw contribution
    without the severity/distance multipliers so LOW confidence really
    means "we're extrapolating from thin data" not "we down-weighted".
    """
    if not weighted:
        return 0.0
    twosig2 = 2.0 * sigma * sigma
    total = 0.0
    for doy, _cat, _w in weighted:
        # Wrap-around distance from this incident's DOY to each window day.
        best_mass = 0.0
        for i in range(days):
            wd = ((start_doy - 1 + i) % 366) + 1
            delta = _wraparound_delta(doy, wd)
            best_mass += math.exp(-(delta * delta) / twosig2)
        total += best_mass
    return total


# ================================================== category shift table ==

def _build_category_shifts(
    per_cat_curves: Mapping[str, Sequence[float]],
    start_doy: int,
    days: int,
) -> List[CategoryShift]:
    """Per-category deviation of the planned window vs annual baseline."""
    shifts: List[CategoryShift] = []
    total_window_density = 0.0
    windows_by_cat: dict[str, float] = {}
    for cat, curve in per_cat_curves.items():
        w = _integrate_window(curve, start_doy, days)
        windows_by_cat[cat] = w
        total_window_density += w
    for cat, curve in per_cat_curves.items():
        annual_total = sum(curve)
        if annual_total <= 0:
            continue
        annual_mean = annual_total / 366.0
        window_mean = windows_by_cat[cat] / max(1, days)
        if annual_mean <= 1e-12:
            lift = 0.0
        else:
            lift = (window_mean - annual_mean) / annual_mean * 100.0
        share = 0.0
        if total_window_density > 0:
            share = windows_by_cat[cat] / total_window_density * 100.0
        if lift >= 100.0:
            verdict = "surge"
        elif lift >= 25.0:
            verdict = "elevated"
        elif lift <= -25.0:
            verdict = "muted"
        else:
            verdict = "flat"
        shifts.append(
            CategoryShift(
                category=cat,
                baseline_density=round(annual_mean, 5),
                window_density=round(window_mean, 5),
                lift_pct=round(lift, 1),
                share_pct=round(share, 1),
                severity=CATEGORY_SEVERITY.get(cat, 2),
                verdict=verdict,
            )
        )
    # Sort: surges first, then by share desc.
    verdict_order = {"surge": 0, "elevated": 1, "flat": 2, "muted": 3}
    shifts.sort(key=lambda s: (verdict_order.get(s.verdict, 9), -s.share_pct))
    return shifts


# =========================================================== event flags ==

def _build_event_flags(
    start_doy: int,
    days: int,
    calendar: Sequence[SeasonalEvent],
) -> List[EventFlag]:
    """Which seasonal events touch the planned window, and how much."""
    flags: List[EventFlag] = []
    for ev in calendar:
        hits = _event_days_in_window(start_doy, days, ev)
        if hits <= 0:
            continue
        cov = 100.0 * hits / max(1, days)
        # Top-3 amplified categories for the flag chip.
        amps_sorted = sorted(
            ev.category_amp.items(), key=lambda kv: kv[1], reverse=True
        )[:3]
        flags.append(
            EventFlag(
                key=ev.key,
                label=ev.label,
                kind=ev.kind,
                coverage_pct=round(cov, 1),
                note=ev.note,
                top_amplified=tuple((k, round(v, 2)) for k, v in amps_sorted),
            )
        )
    flags.sort(key=lambda f: (-f.coverage_pct, f.label))
    return flags


# ================================================== shift recommendations ==

def _search_shift_options(
    combined_curve: Sequence[float],
    planned_start: _date,
    days: int,
    calendar: Sequence[SeasonalEvent],
    *,
    lookback: int = SHIFT_LOOKBACK_D,
    lookahead: int = SHIFT_LOOKAHEAD_D,
    top_k: int = 3,
) -> List[ShiftOption]:
    """Sweep the ±lookback/lookahead window and rank by SII improvement.

    A shift that KEEPS the planned weekday of the trip's *start* gets a
    small `WEEKEND_PRESERVE_BONUS` credit — this only breaks ties
    between shifts that are otherwise similar; a shift that materially
    lowers SII wins even if it fragments the weekend.
    """
    annual_mean = sum(combined_curve) / 366.0 if combined_curve else 0.0
    planned_sii = _sii_from_density(
        _integrate_window(combined_curve, _to_doy(planned_start), days) / max(1, days),
        annual_mean,
    )
    planned_weekday = planned_start.weekday()

    candidates: List[Tuple[float, ShiftOption]] = []
    for offset in range(-lookback, lookahead + 1):
        if offset == 0:
            continue
        try:
            alt_start = planned_start + timedelta(days=offset)
        except OverflowError:
            continue
        alt_doy = _to_doy(alt_start)
        window_density = _integrate_window(combined_curve, alt_doy, days) / max(1, days)
        sii = _sii_from_density(window_density, annual_mean)
        delta = planned_sii - sii
        preserves = alt_start.weekday() == planned_weekday
        # Adjusted-for-ranking score: SII drop + a tiny weekend nudge.
        rank_score = delta + (WEEKEND_PRESERVE_BONUS if preserves else 0.0)
        top_reason = _shift_top_reason(alt_doy, days, calendar)
        trade_off = _shift_trade_off(alt_doy, days, calendar, offset=offset)
        candidates.append((
            rank_score,
            ShiftOption(
                start_date=alt_start.isoformat(),
                days=days,
                sii=round(sii, 1),
                delta_sii=round(delta, 1),
                band=_band_for_sii(sii),
                preserves_weekend=preserves,
                top_reason=top_reason,
                trade_off=trade_off,
            ),
        ))
    # Keep only shifts that materially improve on planned.
    candidates = [c for c in candidates if c[1].delta_sii > 0.5]
    candidates.sort(key=lambda c: c[0], reverse=True)
    return [c[1] for c in candidates[:top_k]]


def _shift_top_reason(start_doy: int, days: int, calendar: Sequence[SeasonalEvent]) -> str:
    """Best one-line reason a shift lands where it does."""
    quiet_events = [e for e in calendar if e.kind == "load" and any(v < 1.0 for v in e.category_amp.values())]
    for ev in quiet_events:
        if _event_days_in_window(start_doy, days, ev) >= max(1, days // 2):
            return f"Lands inside the {ev.label.lower()} — {ev.note.lower().rstrip('.')}"
    risky = [e for e in calendar if e.kind == "risk"]
    for ev in risky:
        if _event_days_in_window(start_doy, days, ev) == 0:
            return f"Skips the {ev.label.lower()} entirely."
    return "Lower-density week for this corridor."


def _shift_trade_off(
    start_doy: int, days: int,
    calendar: Sequence[SeasonalEvent],
    *, offset: int,
) -> str:
    """What you give up by taking this shift — surfaced in the recommendation."""
    if offset > 0:
        direction = f"pushes departure +{offset} days"
    else:
        direction = f"pulls departure {offset} days"
    active_here = [e for e in calendar if _event_days_in_window(start_doy, days, e) > 0]
    load_names = [e.label.lower() for e in active_here if e.kind == "load"]
    if load_names:
        return f"{direction}; lands in {load_names[0]}"
    return f"{direction}; keeps otherwise-similar travel conditions."


# =========================================================== composition ==

def _stable_almanac_id(dest: Location, planned_start: _date, days: int, now: datetime) -> str:
    payload = f"{dest.label}|{dest.lat:.4f}|{dest.lon:.4f}|{planned_start.isoformat()}|{days}|{now.date().isoformat()}"
    return "alm-" + hex(abs(hash(payload)))[2:14]


def _summary_lines(
    planned_sii: float,
    planned_band: str,
    confidence: str,
    shift_options: Sequence[ShiftOption],
    active_events: Sequence[EventFlag],
    category_shifts: Sequence[CategoryShift],
) -> List[str]:
    """Human-readable one-liners for the top of the report."""
    lines: List[str] = []
    lines.append(
        f"Planned window SII = **{planned_sii:.1f}** → band **{planned_band}** "
        f"(confidence: **{confidence}**)."
    )
    if shift_options:
        best = shift_options[0]
        lines.append(
            f"Best alternative: shift to **{best.start_date}** — SII drops "
            f"{best.delta_sii:+.1f} → **{best.band}**. {best.top_reason}"
        )
    else:
        lines.append("No ±30-day shift materially improves the planned window — the calendar is against you here.")
    hot_cats = [c for c in category_shifts if c.verdict in ("surge", "elevated") and c.share_pct >= 8.0]
    if hot_cats:
        c0 = hot_cats[0]
        lines.append(
            f"Category in play: **{c0.category}** — {c0.lift_pct:+.0f}% vs annual baseline "
            f"({c0.share_pct:.0f}% of window activity)."
        )
    active_risk = [e for e in active_events if e.kind == "risk"]
    if active_risk:
        e0 = active_risk[0]
        lines.append(
            f"Active seasonal event: **{e0.label}** covering {e0.coverage_pct:.0f}% of the window — {e0.note}"
        )
    return lines


def _verdict_from_shifts(planned_sii: float, shift_options: Sequence[ShiftOption]) -> Tuple[str, str]:
    """Reduce the shift table to a single tour-lead verdict + headline."""
    if not shift_options:
        return (
            "KEEP",
            f"Keep planned window — no alternate in ±30 days improves on SII {planned_sii:.1f} by ≥{SLIGHT_SHIFT_MIN:.0f}.",
        )
    best = shift_options[0]
    if best.delta_sii >= STRONG_SHIFT_MIN:
        return (
            "STRONG_SHIFT",
            f"Shift to **{best.start_date}** ({best.delta_sii:+.1f} SII, "
            f"crosses band → {best.band}) — {best.top_reason}",
        )
    if best.delta_sii >= SLIGHT_SHIFT_MIN:
        return (
            "SLIGHT_SHIFT",
            f"Consider {best.start_date} ({best.delta_sii:+.1f} SII → {best.band}). "
            f"{best.top_reason}",
        )
    return (
        "KEEP",
        f"Keep planned window — best shift only saves {best.delta_sii:.1f} SII.",
    )


def compose_almanac_report(
    destination: Location,
    planned_start: _date,
    days: int,
    incidents: Sequence[Mapping],
    *,
    seasonal_calendar: Sequence[SeasonalEvent] = SEASONAL_CALENDAR,
    include_pending: bool = True,
    now: Optional[datetime] = None,
) -> AlmanacReport:
    """Compose the seasonal advisory for a destination + window.

    Order of operations:

      1. Filter incidents by distance and weight them (severity ×
         distance kernel × verified/pending bump).
      2. Build per-category DOY density curves (Gaussian-smoothed).
      3. Apply seasonal event amplifiers → the combined effective curve.
      4. Compute the SII for the planned window vs annual mean.
      5. Compute confidence from the effective sample size inside the
         window kernel.
      6. Build the category-shift table, event flag list, and the
         ±30-day shift-option ranking.
      7. Reduce to a single verdict + headline and stamp everything
         into an AlmanacReport.
    """
    if days <= 0:
        raise ValueError("days must be positive")
    now = now or datetime.utcnow()

    weighted = _filter_and_weight(incidents, destination, include_pending=include_pending)

    # Discover categories present in the data (so a dataset with only
    # accidents doesn't show a phantom "flooding" row).
    categories = sorted({c for _, c, _ in weighted})
    if not categories:
        # Degrade gracefully: no incidents in radius → neutral 50 SII,
        # confidence LOW, no shifts.
        planned_start_doy = _to_doy(planned_start)
        planned_end = planned_start + timedelta(days=days)
        return AlmanacReport(
            almanac_id=_stable_almanac_id(destination, planned_start, days, now),
            schema="waysafe.almanac.v1",
            generated_at=now.isoformat(),
            destination=destination,
            planned_start=planned_start.isoformat(),
            planned_end=planned_end.isoformat(),
            days=days,
            planned_sii=50.0,
            planned_band=BAND_TYPICAL,
            annual_mean_density=0.0,
            planned_window_density=0.0,
            incidents_supporting=0,
            effective_sample_size=0.0,
            confidence="LOW",
            category_shifts=tuple(),
            active_events=tuple(_build_event_flags(planned_start_doy, days, seasonal_calendar)),
            shift_options=tuple(),
            doy_curve=tuple([0.0] * 366),
            verdict="KEEP",
            headline="No incidents in the search radius — Almanac cannot recommend a seasonal shift.",
            summary_lines=(
                "No historical incidents found within the destination radius.",
                "Consider widening the radius or checking a different corridor.",
            ),
        )

    per_cat_curves = {
        cat: _doy_curve_for_category(weighted, category=cat)
        for cat in categories
    }
    combined = _apply_event_amplifiers(per_cat_curves, seasonal_calendar)
    annual_total = sum(combined)
    annual_mean = annual_total / 366.0

    start_doy = _to_doy(planned_start)
    window_density_total = _integrate_window(combined, start_doy, days)
    window_density_mean = window_density_total / max(1, days)
    planned_sii = _sii_from_density(window_density_mean, annual_mean)
    planned_band = _band_for_sii(planned_sii)

    ess = _effective_sample_size(weighted, start_doy, days)
    confidence = _confidence_for_ess(ess)

    category_shifts = _build_category_shifts(per_cat_curves, start_doy, days)
    event_flags = _build_event_flags(start_doy, days, seasonal_calendar)
    shift_options = _search_shift_options(combined, planned_start, days, seasonal_calendar)

    verdict, headline = _verdict_from_shifts(planned_sii, shift_options)
    summary = _summary_lines(
        planned_sii, planned_band, confidence,
        shift_options, event_flags, category_shifts,
    )

    incidents_supporting = sum(
        1 for doy, _cat, _w in weighted
        if _wraparound_delta(doy, start_doy) <= days + int(round(2 * DOY_SIGMA_DAYS))
    )

    planned_end = planned_start + timedelta(days=days)
    return AlmanacReport(
        almanac_id=_stable_almanac_id(destination, planned_start, days, now),
        schema="waysafe.almanac.v1",
        generated_at=now.isoformat(),
        destination=destination,
        planned_start=planned_start.isoformat(),
        planned_end=planned_end.isoformat(),
        days=days,
        planned_sii=round(planned_sii, 1),
        planned_band=planned_band,
        annual_mean_density=round(annual_mean, 5),
        planned_window_density=round(window_density_mean, 5),
        incidents_supporting=incidents_supporting,
        effective_sample_size=round(ess, 2),
        confidence=confidence,
        category_shifts=tuple(category_shifts),
        active_events=tuple(event_flags),
        shift_options=tuple(shift_options),
        doy_curve=tuple(round(v, 5) for v in combined),
        verdict=verdict,
        headline=headline,
        summary_lines=tuple(summary),
    )


# ============================================================ serializers ==

def _location_to_dict(l: Location) -> dict:
    return {
        "label": l.label,
        "lat": round(l.lat, 6),
        "lon": round(l.lon, 6),
        "radius_km": round(l.radius_km, 3),
    }


def _cs_to_dict(c: CategoryShift) -> dict:
    return {
        "category": c.category,
        "baseline_density": c.baseline_density,
        "window_density": c.window_density,
        "lift_pct": c.lift_pct,
        "share_pct": c.share_pct,
        "severity": c.severity,
        "verdict": c.verdict,
    }


def _ef_to_dict(e: EventFlag) -> dict:
    return {
        "key": e.key,
        "label": e.label,
        "kind": e.kind,
        "coverage_pct": e.coverage_pct,
        "note": e.note,
        "top_amplified": [list(t) for t in e.top_amplified],
    }


def _so_to_dict(o: ShiftOption) -> dict:
    return {
        "start_date": o.start_date,
        "days": o.days,
        "sii": o.sii,
        "delta_sii": o.delta_sii,
        "band": o.band,
        "preserves_weekend": o.preserves_weekend,
        "top_reason": o.top_reason,
        "trade_off": o.trade_off,
    }


def to_dict(report: AlmanacReport) -> dict:
    return {
        "schema": report.schema,
        "almanac_id": report.almanac_id,
        "generated_at": report.generated_at,
        "destination": _location_to_dict(report.destination),
        "planned_start": report.planned_start,
        "planned_end": report.planned_end,
        "days": report.days,
        "planned_sii": report.planned_sii,
        "planned_band": report.planned_band,
        "annual_mean_density": report.annual_mean_density,
        "planned_window_density": report.planned_window_density,
        "incidents_supporting": report.incidents_supporting,
        "effective_sample_size": report.effective_sample_size,
        "confidence": report.confidence,
        "verdict": report.verdict,
        "headline": report.headline,
        "summary_lines": list(report.summary_lines),
        "category_shifts": [_cs_to_dict(c) for c in report.category_shifts],
        "active_events": [_ef_to_dict(e) for e in report.active_events],
        "shift_options": [_so_to_dict(o) for o in report.shift_options],
        "doy_curve": list(report.doy_curve),
    }


def to_json(report: AlmanacReport, *, indent: int = 2) -> str:
    return json.dumps(to_dict(report), indent=indent, sort_keys=False)


def to_markdown(report: AlmanacReport) -> str:
    lines: List[str] = []
    lines.append(f"# Almanac · {report.destination.label}")
    lines.append("")
    lines.append(
        f"Window: **{report.planned_start} → {report.planned_end}** "
        f"({report.days} day{'s' if report.days != 1 else ''}) · "
        f"SII **{report.planned_sii}** · band **{report.planned_band}** · "
        f"confidence **{report.confidence}**"
    )
    lines.append("")
    lines.append(f"> {report.headline}")
    lines.append("")
    for s in report.summary_lines:
        lines.append(f"- {s}")
    lines.append("")

    if report.active_events:
        lines.append("## Seasonal events touching this window")
        lines.append("")
        lines.append("| Event | Kind | Coverage | Amplifies | Note |")
        lines.append("|---|---|---:|---|---|")
        for e in report.active_events:
            amp = ", ".join(f"{k} ×{v}" for k, v in e.top_amplified) or "—"
            lines.append(
                f"| {e.label} | {e.kind} | {e.coverage_pct:.0f}% | {amp} | {e.note} |"
            )
        lines.append("")

    if report.category_shifts:
        lines.append("## Category shift vs annual baseline")
        lines.append("")
        lines.append("| Category | Verdict | Lift | Share | Severity |")
        lines.append("|---|---|---:|---:|---:|")
        for c in report.category_shifts:
            lines.append(
                f"| {c.category} | {c.verdict} | {c.lift_pct:+.0f}% | "
                f"{c.share_pct:.0f}% | {c.severity} |"
            )
        lines.append("")

    if report.shift_options:
        lines.append("## Alternative windows (±30 days)")
        lines.append("")
        lines.append("| Start | Days | SII | ΔSII | Band | Weekend | Reason |")
        lines.append("|---|---:|---:|---:|---|---|---|")
        for o in report.shift_options:
            wknd = "yes" if o.preserves_weekend else "no"
            lines.append(
                f"| {o.start_date} | {o.days} | {o.sii} | {o.delta_sii:+.1f} | "
                f"{o.band} | {wknd} | {o.top_reason} |"
            )
        lines.append("")
        lines.append(f"_Verdict: **{report.verdict}**_")
        lines.append("")

    lines.append(
        f"_Effective sample size in window kernel: **{report.effective_sample_size}** "
        f"(supporting incidents: {report.incidents_supporting})_"
    )
    return "\n".join(lines)


# ================================================================= CLI ==

def _demo() -> str:
    """Standalone smoke check. Prints the markdown for a synthetic run."""
    dest = Location(label="Baga Corridor", lat=15.5490, lon=73.7710, radius_km=3.0)
    # Read the checked-in demo incidents.
    import csv
    from pathlib import Path
    rows: List[Mapping] = []
    p = Path(__file__).resolve().parent / "data" / "incidents.csv"
    if p.exists():
        with p.open() as f:
            for r in csv.DictReader(f):
                rows.append(r)
    report = compose_almanac_report(
        destination=dest,
        planned_start=_date(2026, 4, 25),
        days=4,
        incidents=rows,
        now=datetime(2026, 4, 15, 12, 0, 0),
    )
    return to_markdown(report)


if __name__ == "__main__":  # pragma: no cover
    print(_demo())
