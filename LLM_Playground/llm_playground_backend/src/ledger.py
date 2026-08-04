"""Ledger — Multi-Workload Cost Forecast & Budget Guard (Day 103).

Round-22 for LLM_Playground. Every prior surface answered one production
question:

* quality (Arena, Rubrics, Judge, Suites)
* robustness (Adversary, Drift, Surgeon)
* single-call cost / model pick (Frontier)
* cascade routing (Relay)
* input-side safety (Sentinel)
* semantic response caching (Cache)
* two-sided data-egress (Curtain)
* claim grounding (Attest)

None of them answer the *ops question* every LLM deployment hits by the end
of month one, when finance asks the CTO for a number: **at the traffic mix
we're actually running, what are we on track to spend this month, next
quarter, next year — and where do the guard rails sit before the bill
becomes the news?**

Ledger is that surface, end to end. Deterministic, offline, zero third-party
deps, zero persistence, zero LLM calls — same
``(workload, routing, growth_rate, horizon)`` tuple yields the same forecast
byte-for-byte, which is why the studio lights up on first page load without
any provider credentials and stays byte-identical across refreshes.

The physics
-----------

Given

* a **workload** (five seeds ship: support_chat, dev_copilot, content_ops,
  data_extraction, voice_agent) — each carries a daily request base,
  input/output token distributions, a diurnal + weekly arrival curve,
  and a retry rate,
* a **model** picked from a 14-entry catalog spanning
  cheap-tier / mid-tier / flagship across three providers, each with
  input $/1M, output $/1M, latency, RPM / TPM caps, and a 0-100
  quality score,
* an optional **growth rate** (percent per month, compounded weekly),
* an optional **forecast horizon** (default 30 days for the chart, 365
  days for the annual roll-up),

Ledger:

1. Simulates a **daily traffic curve** — Poisson-ish request count per day
   with weekday cycle (Mon-Tue peak, weekend dip) and week-over-week
   growth applied at 7-day boundaries. Fully deterministic (LCG seeded
   off ``sha256(workload_id · model_id · growth · horizon)``).
2. Draws **token distributions** — per-request input & output tokens as
   log-normal-ish samples anchored on the workload's median with the
   catalog's per-workload variance profile.
3. Accounts for **retries** — TPM/RPM-cap-driven 429 backoff cost is
   modelled as a fixed retry multiplier per workload, priced at the
   full request cost of each retry (worst-case: retries always succeed
   on second try).
4. Computes the **breakdown** — input token cost, output token cost,
   retry surcharge, failed-request write-off (0 today; hook for
   fail-and-drop policies).
5. Rolls to a **per-day series** and a **per-week roll-up**, then out to
   monthly + annual projections including confidence bands
   (p50, p90, p99).
6. **Budget planner** — given a monthly cap, compute
   ``headroom_pct``, ``days_to_exhaust`` at current burn, and a
   band chip (``green`` / ``amber`` / ``red``). Suggest downgrade
   paths: pick the top-2 next-cheaper models in the catalog and
   compute the ``if_shift_pct → new_spend`` counter-factual, so
   the frontend can render "shift 30% off flagship → save $Nk"
   chips.
7. **Route optimizer** — given a monthly budget cap AND a quality
   floor, iterate every ``(workload → model)`` assignment in the
   catalog, score each on
   ``cost / quality × penalty_if_over_cap``, and return three
   shippable picks: **conservative** (cheapest under cap that still
   clears the quality floor), **balanced** (best cost / quality
   ratio under cap), **aggressive** (max quality under cap).
   Each pick carries a stable 12-char ``recipe_id`` (SHA-256 over
   ``(workload_id, model_id)``).
8. **Tenant guard** — a Zipf-ish per-tenant split of the workload
   into synthetic tenants (deterministic count per workload, first
   14 shown). Detect noisy neighbors (any tenant whose share
   > ``noisy_neighbor_threshold * median_share``) and propose a
   fair-share reallocation: cap each noisy tenant at ``k × median``
   and redistribute the excess evenly.
9. **Comparison matrix** — the full ``workloads × models`` cost grid
   in one call (5 workloads × 14 models = 70 cells), so the
   frontend can render a decision heatmap the CFO can point at.
10. **Compiler** — emits a byte-stable JSON config with
    ``pipeline[]`` (forecast → cap → downgrade_if → alert → export)
    plus an ``expected{}`` block (monthly cost, headroom, burn,
    peak concurrency) and a stable
    ``ledger_id = sha256(workload · model · monthly_cap ·
    growth_pct · horizon)[:16]`` a middleware can pin to.

Public surface: ``defaults``, ``list_catalog``, ``list_workloads``,
``load_workload``, ``forecast``, ``budget_plan``, ``optimize_routing``,
``tenant_split``, ``comparison_matrix``, ``compile_ledger``,
``ledger_markdown``, ``seed_demo``.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple


ENGINE_VERSION = "ledger/1.0.0"
DEFAULT_SALT = "ledger-2026"


# ═══════════════════════════════════════════════════════════════════════════
# Model catalog — 14 canonical models across three providers and three tiers.
# Prices are 2026 list prices for the underlying model families, held here as
# a static reference. RPM / TPM are conservative published defaults for a
# Tier-1 org. Quality is a 0-100 relative score anchored to independent
# eval boards (higher = stronger reasoning + instruction following).
# ═══════════════════════════════════════════════════════════════════════════
_MODEL_CATALOG: List[Dict[str, Any]] = [
    # Flagships
    {"id": "opus-5",     "name": "Claude Opus 5",       "provider": "Anthropic",
     "tier": "flagship", "input_usd_per_m": 15.00, "output_usd_per_m": 75.00,
     "median_latency_ms": 4200, "rpm": 200,  "tpm": 400_000, "quality": 96},
    {"id": "gpt-5",      "name": "GPT-5",               "provider": "OpenAI",
     "tier": "flagship", "input_usd_per_m": 12.00, "output_usd_per_m": 48.00,
     "median_latency_ms": 3600, "rpm": 300,  "tpm": 500_000, "quality": 95},
    {"id": "gemini-2u",  "name": "Gemini 2.0 Ultra",    "provider": "Google",
     "tier": "flagship", "input_usd_per_m":  9.00, "output_usd_per_m": 36.00,
     "median_latency_ms": 3400, "rpm": 350,  "tpm": 500_000, "quality": 92},
    # Mid-tier
    {"id": "sonnet-5",   "name": "Claude Sonnet 5",     "provider": "Anthropic",
     "tier": "mid",      "input_usd_per_m":  3.00, "output_usd_per_m": 15.00,
     "median_latency_ms": 1800, "rpm": 500,  "tpm": 800_000, "quality": 88},
    {"id": "gpt-5-mini", "name": "GPT-5 Mini",          "provider": "OpenAI",
     "tier": "mid",      "input_usd_per_m":  2.40, "output_usd_per_m":  9.60,
     "median_latency_ms": 1400, "rpm": 800,  "tpm": 1_200_000, "quality": 84},
    {"id": "gemini-2p",  "name": "Gemini 2.0 Pro",      "provider": "Google",
     "tier": "mid",      "input_usd_per_m":  1.80, "output_usd_per_m":  7.20,
     "median_latency_ms": 1500, "rpm": 750,  "tpm": 1_000_000, "quality": 83},
    {"id": "opus-4-8",   "name": "Claude Opus 4.8",     "provider": "Anthropic",
     "tier": "mid",      "input_usd_per_m":  4.50, "output_usd_per_m": 22.50,
     "median_latency_ms": 2100, "rpm": 400,  "tpm": 700_000, "quality": 89},
    # Cheap tier — inline / short-form / batch
    {"id": "haiku-4-5",  "name": "Claude Haiku 4.5",    "provider": "Anthropic",
     "tier": "cheap",    "input_usd_per_m":  0.80, "output_usd_per_m":  4.00,
     "median_latency_ms":  620, "rpm": 1200, "tpm": 2_000_000, "quality": 75},
    {"id": "gpt-5-nano", "name": "GPT-5 Nano",          "provider": "OpenAI",
     "tier": "cheap",    "input_usd_per_m":  0.30, "output_usd_per_m":  1.20,
     "median_latency_ms":  480, "rpm": 2000, "tpm": 3_000_000, "quality": 71},
    {"id": "gemini-2f",  "name": "Gemini 2.0 Flash",    "provider": "Google",
     "tier": "cheap",    "input_usd_per_m":  0.35, "output_usd_per_m":  1.40,
     "median_latency_ms":  560, "rpm": 1800, "tpm": 2_500_000, "quality": 72},
    # Batch / spec — good on scale, weak on nuance
    {"id": "haiku-4",    "name": "Claude Haiku 4",      "provider": "Anthropic",
     "tier": "cheap",    "input_usd_per_m":  0.25, "output_usd_per_m":  1.25,
     "median_latency_ms":  520, "rpm": 1500, "tpm": 2_400_000, "quality": 68},
    {"id": "llama-3-1-70b", "name": "Llama 3.1 70B",    "provider": "OpenAI",
     "tier": "cheap",    "input_usd_per_m":  0.60, "output_usd_per_m":  0.80,
     "median_latency_ms":  680, "rpm": 1500, "tpm": 2_000_000, "quality": 74},
    {"id": "gemini-1p",  "name": "Gemini 1.5 Pro",      "provider": "Google",
     "tier": "mid",      "input_usd_per_m":  1.25, "output_usd_per_m":  5.00,
     "median_latency_ms": 1600, "rpm": 700,  "tpm": 900_000, "quality": 78},
    {"id": "gpt-4-1",    "name": "GPT-4.1",             "provider": "OpenAI",
     "tier": "mid",      "input_usd_per_m":  2.00, "output_usd_per_m":  8.00,
     "median_latency_ms": 1700, "rpm": 600,  "tpm": 800_000, "quality": 82},
]

_MODEL_INDEX: Dict[str, Dict[str, Any]] = {m["id"]: m for m in _MODEL_CATALOG}


# ═══════════════════════════════════════════════════════════════════════════
# Workload seeds — five canonical shapes. Each is a *distribution*, not a
# transcript. Deterministic samplers hydrate them.
# ═══════════════════════════════════════════════════════════════════════════
_WORKLOADS: List[Dict[str, Any]] = [
    {
        "id": "support_chat",
        "name": "Customer Support Chat",
        "blurb": "High-volume conversational support: FAQ, refunds, order lookup.",
        "hue": "sky",
        "requests_per_day_base": 42_000,
        "median_input_tokens": 180,
        "median_output_tokens": 240,
        "token_variance": 0.45,
        "retry_rate_pct": 3.5,
        "peak_hour_multiplier": 2.6,
        "weekend_dip_pct": 32.0,
        "concurrency_p95": 42,
        "tenant_count": 68,
        "tenant_alpha": 1.15,   # Zipf-ish shape parameter — higher = more skewed
        "default_model": "haiku-4-5",
        "quality_floor": 72,    # workload's own minimum acceptable quality
    },
    {
        "id": "dev_copilot",
        "name": "Dev Copilot",
        "blurb": "IDE autocomplete + code chat: long context, premium reasoning.",
        "hue": "violet",
        "requests_per_day_base": 8_500,
        "median_input_tokens": 3_400,
        "median_output_tokens": 780,
        "token_variance": 0.55,
        "retry_rate_pct": 1.8,
        "peak_hour_multiplier": 3.2,
        "weekend_dip_pct": 55.0,
        "concurrency_p95": 18,
        "tenant_count": 22,
        "tenant_alpha": 0.95,
        "default_model": "sonnet-5",
        "quality_floor": 84,
    },
    {
        "id": "content_ops",
        "name": "Content Ops",
        "blurb": "Bulk generation: SEO briefs, product descriptions, alt text.",
        "hue": "amber",
        "requests_per_day_base": 3_200,
        "median_input_tokens": 620,
        "median_output_tokens": 1_450,
        "token_variance": 0.6,
        "retry_rate_pct": 2.4,
        "peak_hour_multiplier": 4.5,   # editorial batch runs
        "weekend_dip_pct": 78.0,
        "concurrency_p95": 6,
        "tenant_count": 14,
        "tenant_alpha": 1.35,
        "default_model": "gpt-5-mini",
        "quality_floor": 80,
    },
    {
        "id": "data_extraction",
        "name": "Data Extraction",
        "blurb": "Structured extraction from PDFs / emails: schemas + JSON mode.",
        "hue": "emerald",
        "requests_per_day_base": 14_800,
        "median_input_tokens": 2_800,
        "median_output_tokens": 320,
        "token_variance": 0.35,
        "retry_rate_pct": 5.5,   # JSON validators fail loud
        "peak_hour_multiplier": 2.1,
        "weekend_dip_pct": 45.0,
        "concurrency_p95": 24,
        "tenant_count": 32,
        "tenant_alpha": 1.05,
        "default_model": "gpt-5-mini",
        "quality_floor": 82,
    },
    {
        "id": "voice_agent",
        "name": "Voice Agent",
        "blurb": "Realtime voice: sub-second latency, short tokens, high volume.",
        "hue": "rose",
        "requests_per_day_base": 62_500,
        "median_input_tokens": 90,
        "median_output_tokens": 65,
        "token_variance": 0.25,
        "retry_rate_pct": 1.2,
        "peak_hour_multiplier": 2.8,
        "weekend_dip_pct": 22.0,
        "concurrency_p95": 96,
        "tenant_count": 46,
        "tenant_alpha": 1.25,
        "default_model": "gpt-5-nano",
        "quality_floor": 70,
    },
]
_WORKLOAD_INDEX: Dict[str, Dict[str, Any]] = {w["id"]: w for w in _WORKLOADS}


# ═══════════════════════════════════════════════════════════════════════════
# Defaults
# ═══════════════════════════════════════════════════════════════════════════
DEFAULT_HORIZON_DAYS = 30
DEFAULT_ANNUAL_HORIZON = 365
DEFAULT_GROWTH_PCT_PER_MONTH = 8.0
DEFAULT_MONTHLY_BUDGET_USD = 25_000.0
DEFAULT_QUALITY_FLOOR = 78
DEFAULT_NOISY_THRESHOLD = 3.5  # tenant share > this * median-share flags them


# ═══════════════════════════════════════════════════════════════════════════
# PRNG — small LCG so the demo is byte-stable across CPython versions
# ═══════════════════════════════════════════════════════════════════════════
class _LCG:
    """Numerical Recipes 32-bit LCG. Byte-deterministic."""

    __slots__ = ("_s",)

    def __init__(self, seed: int) -> None:
        self._s = (seed & 0xFFFFFFFF) or 1

    def next_u32(self) -> int:
        self._s = (self._s * 1664525 + 1013904223) & 0xFFFFFFFF
        return self._s

    def uniform(self) -> float:
        return self.next_u32() / 0x1_0000_0000

    def normal(self) -> float:
        # Box-Muller — one draw returned, one discarded. Fine at our volumes.
        u1 = max(self.uniform(), 1e-9)
        u2 = self.uniform()
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

    def lognormal(self, median: float, variance: float) -> float:
        # variance in log-space; median is exp(mu). Returns clipped ≥ 1.
        val = median * math.exp(self.normal() * variance)
        return max(1.0, val)

    def poisson(self, lam: float) -> int:
        # Knuth's method — cheap enough for our lam range (a few hundred).
        if lam < 30:
            L = math.exp(-lam)
            k, p = 0, 1.0
            while p > L:
                k += 1
                p *= self.uniform()
            return k - 1
        # Normal approximation for larger lambdas — massively faster.
        return max(0, int(round(lam + math.sqrt(lam) * self.normal())))


def _seed_int(*parts: Any) -> int:
    h = hashlib.sha256(DEFAULT_SALT.encode())
    for p in parts:
        h.update(b"\x00")
        h.update(str(p).encode())
    return int.from_bytes(h.digest()[:4], "big")


# ═══════════════════════════════════════════════════════════════════════════
# Catalog & workload helpers
# ═══════════════════════════════════════════════════════════════════════════
def list_catalog() -> List[Dict[str, Any]]:
    return [dict(m) for m in _MODEL_CATALOG]


def list_workloads() -> List[Dict[str, Any]]:
    return [dict(w) for w in _WORKLOADS]


def load_workload(wid: str) -> Dict[str, Any]:
    w = _WORKLOAD_INDEX.get(wid)
    if not w:
        raise ValueError(f"unknown workload_id: {wid}")
    return dict(w)


def _resolve_model(model_id: str) -> Dict[str, Any]:
    m = _MODEL_INDEX.get(model_id)
    if not m:
        raise ValueError(f"unknown model_id: {model_id}")
    return m


def _resolve_workload(workload_id: str) -> Dict[str, Any]:
    w = _WORKLOAD_INDEX.get(workload_id)
    if not w:
        raise ValueError(f"unknown workload_id: {workload_id}")
    return w


def defaults() -> Dict[str, Any]:
    return {
        "engine": ENGINE_VERSION,
        "horizon_days": DEFAULT_HORIZON_DAYS,
        "annual_horizon_days": DEFAULT_ANNUAL_HORIZON,
        "growth_pct_per_month": DEFAULT_GROWTH_PCT_PER_MONTH,
        "monthly_budget_usd": DEFAULT_MONTHLY_BUDGET_USD,
        "quality_floor": DEFAULT_QUALITY_FLOOR,
        "noisy_neighbor_threshold": DEFAULT_NOISY_THRESHOLD,
        "workload_count": len(_WORKLOADS),
        "model_count": len(_MODEL_CATALOG),
        "workload_ids": [w["id"] for w in _WORKLOADS],
        "model_ids": [m["id"] for m in _MODEL_CATALOG],
    }


# ═══════════════════════════════════════════════════════════════════════════
# Arrival curve — diurnal (24 buckets) × weekly (7 buckets) × growth
# ═══════════════════════════════════════════════════════════════════════════
# Diurnal multiplier per hour — normalised so sum = 24 (i.e., mean = 1.0).
# Trough at 03:00 local, peak at 14:00-15:00 local. Same shape used across
# workloads; per-workload ``peak_hour_multiplier`` scales the sharpness.
_HOURLY_BASE = (
    0.35, 0.28, 0.22, 0.20, 0.24, 0.34, 0.55, 0.85, 1.15, 1.40,
    1.55, 1.62, 1.60, 1.58, 1.65, 1.52, 1.40, 1.30, 1.20, 1.05,
    0.92, 0.80, 0.62, 0.48,
)
# Weekly multiplier — Mon=1, ..., Sun=0. Anchored so mean = 1.0. Support
# workloads shift the weekend dip by their own ``weekend_dip_pct``.
_WEEKLY_BASE = (1.12, 1.15, 1.08, 1.05, 0.98, 0.83, 0.79)


def _daily_multiplier(day_idx: int, weekend_dip_pct: float) -> float:
    dow = day_idx % 7
    base = _WEEKLY_BASE[dow]
    if dow in (5, 6):
        # Interpolate against custom dip
        target = 1.0 - (weekend_dip_pct / 100.0)
        base = 0.5 * base + 0.5 * target
    return base


def _growth_multiplier(day_idx: int, growth_pct_per_month: float) -> float:
    # Compound weekly: 1 month ~ 30 days → 4.33 weeks
    weeks = day_idx / 7.0
    weekly = math.pow(1.0 + growth_pct_per_month / 100.0, 1.0 / 4.33)
    return math.pow(weekly, weeks)


# ═══════════════════════════════════════════════════════════════════════════
# Forecast — the workhorse
# ═══════════════════════════════════════════════════════════════════════════
def forecast(
    workload_id: str,
    model_id: str,
    monthly_budget_usd: Optional[float] = None,
    growth_pct_per_month: float = DEFAULT_GROWTH_PCT_PER_MONTH,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    volume_multiplier: float = 1.0,
) -> Dict[str, Any]:
    """Simulate ``horizon_days`` of traffic against the model, return a
    day-by-day series plus monthly / annual roll-ups and confidence bands.
    """
    w = _resolve_workload(workload_id)
    m = _resolve_model(model_id)

    horizon = max(1, min(365, int(horizon_days)))
    seed = _seed_int(workload_id, model_id, growth_pct_per_month, horizon,
                     volume_multiplier)
    rng = _LCG(seed)

    days: List[Dict[str, Any]] = []
    cum_cost = 0.0
    cum_requests = 0
    cum_in_tokens = 0
    cum_out_tokens = 0
    cum_retry_cost = 0.0
    peak_concurrency = 0

    daily_base = w["requests_per_day_base"] * volume_multiplier
    in_price = m["input_usd_per_m"] / 1_000_000.0
    out_price = m["output_usd_per_m"] / 1_000_000.0
    retry_mult = w["retry_rate_pct"] / 100.0

    for d in range(horizon):
        daily_mult = _daily_multiplier(d, w["weekend_dip_pct"])
        growth = _growth_multiplier(d, growth_pct_per_month)
        # Small day-of-day jitter (±6%) via LCG normal, clipped
        jitter = 1.0 + max(-0.12, min(0.12, rng.normal() * 0.06))
        # Poisson-ish sample around the expected daily count
        expected_daily = daily_base * daily_mult * growth * jitter
        # Aggregate via normal approx to stay stable at huge volumes
        stddev = math.sqrt(max(1.0, expected_daily))
        requests = max(0, int(round(expected_daily + stddev * rng.normal() * 0.5)))

        # Token draws — one aggregate lognormal on the mean, not per-request
        in_median = w["median_input_tokens"]
        out_median = w["median_output_tokens"]
        var = w["token_variance"] * 0.4  # tempered for the aggregate mean
        mean_in = rng.lognormal(in_median, var)
        mean_out = rng.lognormal(out_median, var)
        in_tokens = int(requests * mean_in)
        out_tokens = int(requests * mean_out)

        in_cost = in_tokens * in_price
        out_cost = out_tokens * out_price
        gross = in_cost + out_cost
        retry_cost = gross * retry_mult
        total = gross + retry_cost

        # Peak concurrency (simple: peak-hour requests × latency-seconds / 3600)
        hour_peak = requests * (max(_HOURLY_BASE) / sum(_HOURLY_BASE) * 24)
        concurrency = int(round(hour_peak * (m["median_latency_ms"] / 1000.0)
                                / 3600.0))
        if concurrency > peak_concurrency:
            peak_concurrency = concurrency

        days.append({
            "day": d,
            "requests": requests,
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
            "input_cost_usd": round(in_cost, 4),
            "output_cost_usd": round(out_cost, 4),
            "retry_cost_usd": round(retry_cost, 4),
            "total_cost_usd": round(total, 4),
            "concurrency_p95": concurrency,
        })
        cum_cost += total
        cum_requests += requests
        cum_in_tokens += in_tokens
        cum_out_tokens += out_tokens
        cum_retry_cost += retry_cost

    # Roll to weekly buckets
    weekly = []
    for w_start in range(0, horizon, 7):
        chunk = days[w_start:w_start + 7]
        if not chunk:
            break
        weekly.append({
            "week": w_start // 7,
            "requests": sum(d["requests"] for d in chunk),
            "input_cost_usd": round(sum(d["input_cost_usd"] for d in chunk), 4),
            "output_cost_usd": round(sum(d["output_cost_usd"] for d in chunk), 4),
            "retry_cost_usd": round(sum(d["retry_cost_usd"] for d in chunk), 4),
            "total_cost_usd": round(sum(d["total_cost_usd"] for d in chunk), 4),
        })

    # Extrapolate to a monthly + annual projection using observed run-rate
    # Compensate for the fact that the horizon may not equal a month.
    days_used = max(1, horizon)
    daily_run = cum_cost / days_used
    monthly = daily_run * 30
    quarterly = daily_run * 90
    annual = daily_run * 365

    # Growth-adjusted 3-month / 12-month projections
    def _projected(m_months: int) -> float:
        # Compound daily growth over the projection window
        total = 0.0
        base = daily_run / _growth_multiplier(days_used - 1, growth_pct_per_month)
        for d in range(m_months * 30):
            total += base * _growth_multiplier(d, growth_pct_per_month)
        return total

    projected_3mo = _projected(3)
    projected_12mo = _projected(12)

    # Confidence bands — the more days we observed, the tighter
    sample = [d["total_cost_usd"] for d in days] or [0.0]
    sample_sorted = sorted(sample)
    p50 = sample_sorted[len(sample_sorted) // 2]
    p90 = sample_sorted[int(len(sample_sorted) * 0.9)] if sample_sorted else 0.0
    p99 = sample_sorted[min(len(sample_sorted) - 1,
                             int(len(sample_sorted) * 0.99))] if sample_sorted else 0.0

    # Optional budget
    headroom = None
    days_to_exhaust = None
    band = "green"
    if monthly_budget_usd is not None and monthly_budget_usd > 0:
        # Headroom relative to *projected* month
        headroom = 1.0 - (monthly / monthly_budget_usd)
        if headroom < 0:
            headroom = max(-0.99, headroom)  # cap negative for display
        if daily_run > 0:
            days_to_exhaust = round(monthly_budget_usd / daily_run, 1)
        if monthly / monthly_budget_usd >= 1.0:
            band = "red"
        elif monthly / monthly_budget_usd >= 0.9:
            band = "red"
        elif monthly / monthly_budget_usd >= 0.7:
            band = "amber"
        else:
            band = "green"

    return {
        "engine": ENGINE_VERSION,
        "workload_id": workload_id,
        "workload_name": w["name"],
        "workload_hue": w["hue"],
        "model_id": model_id,
        "model_name": m["name"],
        "model_provider": m["provider"],
        "model_tier": m["tier"],
        "horizon_days": horizon,
        "growth_pct_per_month": growth_pct_per_month,
        "volume_multiplier": volume_multiplier,
        "days": days,
        "weekly": weekly,
        "totals": {
            "requests": cum_requests,
            "input_tokens": cum_in_tokens,
            "output_tokens": cum_out_tokens,
            "cost_usd": round(cum_cost, 2),
            "retry_cost_usd": round(cum_retry_cost, 2),
            "peak_concurrency": peak_concurrency,
        },
        "runrate": {
            "daily_usd": round(daily_run, 2),
            "monthly_usd": round(monthly, 2),
            "quarterly_usd": round(quarterly, 2),
            "annual_usd": round(annual, 2),
        },
        "projected": {
            "3mo_usd": round(projected_3mo, 2),
            "12mo_usd": round(projected_12mo, 2),
        },
        "confidence": {
            "p50_daily_usd": round(p50, 4),
            "p90_daily_usd": round(p90, 4),
            "p99_daily_usd": round(p99, 4),
        },
        "budget": {
            "monthly_cap_usd": monthly_budget_usd,
            "headroom_pct": (None if headroom is None
                              else round(headroom * 100.0, 1)),
            "days_to_exhaust": days_to_exhaust,
            "band": band,
        },
    }


# ═══════════════════════════════════════════════════════════════════════════
# Budget planner — headroom + downgrade paths
# ═══════════════════════════════════════════════════════════════════════════
def budget_plan(
    workload_id: str,
    model_id: str,
    monthly_budget_usd: float,
    growth_pct_per_month: float = DEFAULT_GROWTH_PCT_PER_MONTH,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    volume_multiplier: float = 1.0,
) -> Dict[str, Any]:
    if monthly_budget_usd <= 0:
        raise ValueError("monthly_budget_usd must be > 0")

    base = forecast(workload_id, model_id, monthly_budget_usd,
                    growth_pct_per_month, horizon_days, volume_multiplier)
    baseline_monthly = base["runrate"]["monthly_usd"]

    # Two downgrade paths: next-cheaper in provider, next-cheaper overall
    workload = _resolve_workload(workload_id)
    quality_floor = workload["quality_floor"]

    current = _resolve_model(model_id)
    cheaper = sorted(
        (m for m in _MODEL_CATALOG
         if m["id"] != model_id
         and m["quality"] >= quality_floor
         and (m["input_usd_per_m"] + m["output_usd_per_m"]) <
             (current["input_usd_per_m"] + current["output_usd_per_m"])),
        key=lambda m: (m["input_usd_per_m"] + m["output_usd_per_m"] * 3),
    )[:3]

    downgrade_paths: List[Dict[str, Any]] = []
    for alt in cheaper:
        alt_forecast = forecast(workload_id, alt["id"],
                                 monthly_budget_usd, growth_pct_per_month,
                                 horizon_days, volume_multiplier)
        alt_monthly = alt_forecast["runrate"]["monthly_usd"]
        # If shift X% of traffic to alt, blended monthly:
        # blended(x) = (1-x) * baseline + x * alt_monthly
        # Solve for x such that blended = budget_cap (or floor 0)
        shift_to_cap = None
        if alt_monthly < baseline_monthly and baseline_monthly > monthly_budget_usd:
            # x = (baseline - budget) / (baseline - alt)
            shift = (baseline_monthly - monthly_budget_usd) / max(
                1e-6, baseline_monthly - alt_monthly)
            shift_to_cap = round(min(1.0, max(0.0, shift)) * 100.0, 1)
        # Also compute headroom savings at fixed 25/50/75% shifts
        blends = []
        for pct in (0.25, 0.50, 0.75, 1.00):
            blended_monthly = (1 - pct) * baseline_monthly + pct * alt_monthly
            blends.append({
                "shift_pct": round(pct * 100.0, 0),
                "blended_monthly_usd": round(blended_monthly, 2),
                "savings_usd": round(baseline_monthly - blended_monthly, 2),
                "headroom_pct": round(
                    (1.0 - blended_monthly / monthly_budget_usd) * 100.0, 1),
            })
        downgrade_paths.append({
            "model_id": alt["id"],
            "model_name": alt["name"],
            "quality": alt["quality"],
            "alt_monthly_usd": round(alt_monthly, 2),
            "shift_to_cap_pct": shift_to_cap,
            "blends": blends,
        })

    return {
        "engine": ENGINE_VERSION,
        "workload_id": workload_id,
        "current_model_id": model_id,
        "monthly_budget_usd": round(monthly_budget_usd, 2),
        "baseline_monthly_usd": round(baseline_monthly, 2),
        "over_budget_by_usd": round(
            max(0.0, baseline_monthly - monthly_budget_usd), 2),
        "headroom_pct": base["budget"]["headroom_pct"],
        "days_to_exhaust": base["budget"]["days_to_exhaust"],
        "band": base["budget"]["band"],
        "downgrade_paths": downgrade_paths,
    }


# ═══════════════════════════════════════════════════════════════════════════
# Route optimizer — three shippable picks per workload
# ═══════════════════════════════════════════════════════════════════════════
def optimize_routing(
    workload_id: str,
    monthly_budget_usd: float,
    quality_floor: Optional[int] = None,
    growth_pct_per_month: float = DEFAULT_GROWTH_PCT_PER_MONTH,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    volume_multiplier: float = 1.0,
) -> Dict[str, Any]:
    w = _resolve_workload(workload_id)
    if quality_floor is None:
        quality_floor = w["quality_floor"]

    candidates: List[Dict[str, Any]] = []
    for m in _MODEL_CATALOG:
        f = forecast(workload_id, m["id"], monthly_budget_usd,
                      growth_pct_per_month, horizon_days, volume_multiplier)
        monthly = f["runrate"]["monthly_usd"]
        under_cap = monthly <= monthly_budget_usd
        meets_quality = m["quality"] >= quality_floor
        # Combined score: cost efficiency × quality (ratio-style)
        # Higher = better; penalise over-cap heavily
        cost_penalty = 1.0 if under_cap else monthly_budget_usd / max(1.0, monthly)
        cost_score = min(1.0, monthly_budget_usd / max(1.0, monthly))
        combined = cost_score * (m["quality"] / 100.0) * cost_penalty
        recipe_id = hashlib.sha256(
            f"{workload_id}::{m['id']}::{monthly_budget_usd}".encode()
        ).hexdigest()[:12]
        candidates.append({
            "recipe_id": recipe_id,
            "model_id": m["id"],
            "model_name": m["name"],
            "model_provider": m["provider"],
            "model_tier": m["tier"],
            "quality": m["quality"],
            "monthly_usd": round(monthly, 2),
            "annual_usd": f["runrate"]["annual_usd"],
            "headroom_pct": (
                None if not monthly_budget_usd else
                round((1.0 - monthly / monthly_budget_usd) * 100.0, 1)),
            "under_cap": under_cap,
            "meets_quality": meets_quality,
            "combined_score": round(combined, 4),
            "cost_per_1k_requests_usd": round(
                monthly / max(1, f["totals"]["requests"] / horizon_days * 30) * 1000,
                4),
        })

    eligible = [c for c in candidates if c["meets_quality"]]

    def _pick(policy: str) -> Optional[Dict[str, Any]]:
        if policy == "conservative":
            # Cheapest that meets quality floor, prefer under-cap
            pool = [c for c in eligible if c["under_cap"]] or eligible
            pool = sorted(pool, key=lambda c: (c["monthly_usd"], -c["quality"]))
            return pool[0] if pool else None
        if policy == "balanced":
            # Best combined score, must be under cap
            pool = [c for c in eligible if c["under_cap"]] or eligible
            pool = sorted(pool, key=lambda c: -c["combined_score"])
            return pool[0] if pool else None
        if policy == "aggressive":
            # Highest quality, must be under cap (else falls back to highest quality)
            pool = [c for c in eligible if c["under_cap"]] or eligible
            pool = sorted(pool, key=lambda c: (-c["quality"], c["monthly_usd"]))
            return pool[0] if pool else None
        return None

    picks = {
        "conservative": _pick("conservative"),
        "balanced": _pick("balanced"),
        "aggressive": _pick("aggressive"),
    }

    return {
        "engine": ENGINE_VERSION,
        "workload_id": workload_id,
        "monthly_budget_usd": round(monthly_budget_usd, 2),
        "quality_floor": quality_floor,
        "candidates": sorted(candidates, key=lambda c: c["monthly_usd"]),
        "picks": picks,
        "eligible_count": len(eligible),
        "total_count": len(candidates),
    }


# ═══════════════════════════════════════════════════════════════════════════
# Tenant guard — Zipf-ish per-tenant split + noisy-neighbor detection
# ═══════════════════════════════════════════════════════════════════════════
_TENANT_NAMES = (
    "Northwind Inc", "Contoso Ltd", "Fabrikam", "Acme Corp", "Globex",
    "Initech", "Umbrella Co", "Wayne Enterprises", "Stark Industries",
    "Wonka Sweets", "Massive Dynamic", "Cyberdyne", "Weyland-Yutani",
    "Tyrell Corp", "Nakatomi", "Vandelay Ind", "Sirius Cybernetics",
    "Duff Beer", "Krusty Krab", "Vault-Tec", "Aperture Sci",
    "Rekall Ltd", "Oscorp", "Cerberus", "Bluebook", "Nakatomi Plaza",
    "Panopticon", "Sirius Prod", "Vector Solutions", "Beacon Labs",
    "Halcyon Systems", "Chronos Ltd", "Argus Corp", "Meridian",
    "Ellipse Group", "Radiant Health", "Prism Analytics", "Solstice",
    "Terracotta LLC", "Kestrel Digital", "Zenith AI", "Praxis",
    "Vellum Group", "Fulcrum Labs", "Quorum Capital", "Sable Media",
    "Bluemarble Data", "Onyx Retail", "Vireo Health", "Halcyon Bank",
    "Foundry Games", "Ridgeline Corp", "Wildcard Studios", "Blackwood",
    "Ivory Networks", "Copper Loop", "Quill Publishing", "Ember Robotics",
    "Silverline", "Kestrel Air", "Wavefront", "Talon Cybersec",
    "Rockridge Ltd", "Anchor Foods", "Meridian Motors", "Verdant Ag",
    "Cascade Farms", "Bluecrest Bio",
)


def tenant_split(
    workload_id: str,
    model_id: str,
    monthly_budget_usd: Optional[float] = None,
    noisy_threshold: float = DEFAULT_NOISY_THRESHOLD,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    growth_pct_per_month: float = DEFAULT_GROWTH_PCT_PER_MONTH,
) -> Dict[str, Any]:
    w = _resolve_workload(workload_id)
    m = _resolve_model(model_id)

    f = forecast(workload_id, model_id, monthly_budget_usd,
                  growth_pct_per_month, horizon_days)
    total_monthly = f["runrate"]["monthly_usd"]
    total_requests_month = f["totals"]["requests"] / max(1, horizon_days) * 30

    n = int(w["tenant_count"])
    alpha = float(w["tenant_alpha"])
    # Deterministic tenant name pool
    seed = _seed_int("tenants", workload_id, model_id)
    rng = _LCG(seed)
    # Shuffle a copy of the tenant pool deterministically
    pool = list(_TENANT_NAMES)
    for i in range(len(pool) - 1, 0, -1):
        j = rng.next_u32() % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    names = pool[:n]

    # Zipf-ish weights: w_k = 1 / (k + 1)^alpha, k = 0..n-1
    raw = [1.0 / math.pow(k + 1, alpha) for k in range(n)]
    total = sum(raw)
    shares = [r / total for r in raw]  # normalised

    # Inject a small deterministic wobble (±8%) so shares don't look canned
    jitter = []
    for k in range(n):
        j = 1.0 + max(-0.08, min(0.08, rng.normal() * 0.045))
        jitter.append(j)
    jittered = [shares[k] * jitter[k] for k in range(n)]
    jt = sum(jittered) or 1.0
    shares = [j / jt for j in jittered]

    median_share = sorted(shares)[n // 2] if n else 0.0
    threshold_share = median_share * noisy_threshold if median_share else 0.0

    tenants = []
    for k in range(n):
        monthly = round(shares[k] * total_monthly, 2)
        req_month = int(shares[k] * total_requests_month)
        is_noisy = shares[k] > threshold_share and n > 4
        tenants.append({
            "tenant_id": f"t_{k + 1:03d}",
            "name": names[k] if k < len(names) else f"Tenant {k + 1}",
            "share_pct": round(shares[k] * 100.0, 3),
            "monthly_usd": monthly,
            "monthly_requests": req_month,
            "noisy": is_noisy,
        })

    noisy = [t for t in tenants if t["noisy"]]

    # Fair-share proposal: cap noisy at 3× median, redistribute
    cap_share = median_share * 3.0
    if cap_share <= 0:
        cap_share = 1.0 / max(1, n)
    reallocated = []
    excess_pool = 0.0
    for t in tenants:
        if t["share_pct"] / 100.0 > cap_share:
            excess_pool += (t["share_pct"] / 100.0) - cap_share
            reallocated.append({**t, "new_share_pct": round(cap_share * 100.0, 3)})
        else:
            reallocated.append({**t, "new_share_pct": t["share_pct"]})
    # Redistribute excess evenly to non-noisy tenants
    non_noisy = [t for t in reallocated if not t["noisy"]]
    if non_noisy and excess_pool > 0:
        bump = excess_pool / len(non_noisy)
        for t in reallocated:
            if not t["noisy"]:
                t["new_share_pct"] = round(t["new_share_pct"] + bump * 100.0, 3)
                t["new_monthly_usd"] = round(t["new_share_pct"] / 100.0 * total_monthly, 2)
            else:
                t["new_monthly_usd"] = round(t["new_share_pct"] / 100.0 * total_monthly, 2)
    else:
        for t in reallocated:
            t["new_monthly_usd"] = t["monthly_usd"]

    return {
        "engine": ENGINE_VERSION,
        "workload_id": workload_id,
        "model_id": model_id,
        "tenant_count": n,
        "monthly_total_usd": round(total_monthly, 2),
        "noisy_threshold_x_median": noisy_threshold,
        "median_share_pct": round(median_share * 100.0, 3),
        "noisy_share_pct": round(sum(t["share_pct"] for t in noisy), 2),
        "tenants": tenants,
        "noisy_tenants": noisy,
        "reallocated": reallocated,
        "reallocation_moves_usd": round(excess_pool * total_monthly, 2),
    }


# ═══════════════════════════════════════════════════════════════════════════
# Comparison matrix — 5 × 14 cost heatmap
# ═══════════════════════════════════════════════════════════════════════════
def comparison_matrix(
    growth_pct_per_month: float = DEFAULT_GROWTH_PCT_PER_MONTH,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    volume_multiplier: float = 1.0,
) -> Dict[str, Any]:
    cells: List[Dict[str, Any]] = []
    workloads = list_workloads()
    models = list_catalog()
    for w in workloads:
        for m in models:
            f = forecast(w["id"], m["id"],
                          None, growth_pct_per_month,
                          horizon_days, volume_multiplier)
            cells.append({
                "workload_id": w["id"],
                "model_id": m["id"],
                "monthly_usd": f["runrate"]["monthly_usd"],
                "annual_usd": f["runrate"]["annual_usd"],
                "quality": m["quality"],
                "meets_quality": m["quality"] >= w["quality_floor"],
                "tier": m["tier"],
                "provider": m["provider"],
            })
    # Column-wise min/max for shading
    monthly_vals = [c["monthly_usd"] for c in cells if c["monthly_usd"] > 0]
    return {
        "engine": ENGINE_VERSION,
        "workloads": workloads,
        "models": models,
        "cells": cells,
        "monthly_min_usd": min(monthly_vals) if monthly_vals else 0.0,
        "monthly_max_usd": max(monthly_vals) if monthly_vals else 0.0,
    }


# ═══════════════════════════════════════════════════════════════════════════
# Compiler — final config a middleware can pin to
# ═══════════════════════════════════════════════════════════════════════════
def compile_ledger(
    workload_id: str,
    model_id: str,
    monthly_budget_usd: float,
    quality_floor: Optional[int] = None,
    growth_pct_per_month: float = DEFAULT_GROWTH_PCT_PER_MONTH,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    downgrade_model_id: Optional[str] = None,
    downgrade_shift_pct: float = 0.0,
    salt: str = DEFAULT_SALT,
) -> Dict[str, Any]:
    w = _resolve_workload(workload_id)
    m = _resolve_model(model_id)
    if quality_floor is None:
        quality_floor = w["quality_floor"]

    # Base + optional downgrade blend
    base = forecast(workload_id, model_id, monthly_budget_usd,
                     growth_pct_per_month, horizon_days)
    baseline_monthly = base["runrate"]["monthly_usd"]

    blended_monthly = baseline_monthly
    downgrade = None
    if downgrade_model_id and downgrade_shift_pct > 0:
        alt = _resolve_model(downgrade_model_id)
        alt_f = forecast(workload_id, downgrade_model_id, monthly_budget_usd,
                          growth_pct_per_month, horizon_days)
        alt_monthly = alt_f["runrate"]["monthly_usd"]
        pct = max(0.0, min(1.0, downgrade_shift_pct / 100.0))
        blended_monthly = (1 - pct) * baseline_monthly + pct * alt_monthly
        downgrade = {
            "model_id": downgrade_model_id,
            "model_name": alt["name"],
            "shift_pct": round(pct * 100.0, 1),
            "alt_monthly_usd": round(alt_monthly, 2),
            "blended_monthly_usd": round(blended_monthly, 2),
            "savings_usd": round(baseline_monthly - blended_monthly, 2),
        }

    over = blended_monthly > monthly_budget_usd
    headroom_pct = round((1.0 - blended_monthly / monthly_budget_usd) * 100.0, 1)

    pipeline = [
        {"step": "forecast",
         "detail": f"simulate {horizon_days}d of {w['name']} on {m['name']}, "
                   f"growth {growth_pct_per_month}%/mo"},
        {"step": "cap",
         "detail": f"monthly budget cap ${monthly_budget_usd:,.2f}"},
    ]
    if downgrade:
        pipeline.append({
            "step": "downgrade_if",
            "detail": f"shift {downgrade['shift_pct']}% of traffic to "
                      f"{downgrade['model_name']}",
        })
    pipeline.append({
        "step": "alert",
        "detail": "band=amber at 70% of cap, band=red at 90% of cap",
    })
    pipeline.append({
        "step": "export",
        "detail": "publish daily runrate to metrics; page on-call at red band",
    })

    key = (f"{workload_id}::{model_id}::{monthly_budget_usd:.2f}::"
           f"{quality_floor}::{growth_pct_per_month:.2f}::{horizon_days}::"
           f"{downgrade_model_id or 'none'}::{downgrade_shift_pct:.2f}::{salt}")
    ledger_id = hashlib.sha256(key.encode()).hexdigest()[:16]

    return {
        "engine": ENGINE_VERSION,
        "ledger_id": ledger_id,
        "workload_id": workload_id,
        "workload_name": w["name"],
        "model_id": model_id,
        "model_name": m["name"],
        "provider": m["provider"],
        "tier": m["tier"],
        "monthly_budget_usd": round(monthly_budget_usd, 2),
        "quality_floor": quality_floor,
        "growth_pct_per_month": growth_pct_per_month,
        "horizon_days": horizon_days,
        "pipeline": pipeline,
        "downgrade": downgrade,
        "expected": {
            "monthly_usd": round(blended_monthly, 2),
            "annual_usd": round(blended_monthly * 12, 2),
            "headroom_pct": headroom_pct,
            "over_budget": over,
            "peak_concurrency": base["totals"]["peak_concurrency"],
            "daily_usd_p90": base["confidence"]["p90_daily_usd"],
        },
        "salt": salt,
    }


def ledger_markdown(compiled: Dict[str, Any]) -> str:
    """Render a paste-into-runbook Markdown for the compiled ledger."""
    lines = [
        f"# Ledger — {compiled['workload_name']} on {compiled['model_name']}",
        "",
        f"`ledger_id: {compiled['ledger_id']}` · "
        f"provider: **{compiled['provider']}** · tier: **{compiled['tier']}**",
        "",
        f"**Monthly budget:** ${compiled['monthly_budget_usd']:,.2f}",
        f"**Quality floor:** {compiled['quality_floor']}/100  ·  "
        f"**Growth:** {compiled['growth_pct_per_month']}%/month  ·  "
        f"**Horizon:** {compiled['horizon_days']} days",
        "",
        "## Pipeline",
        "",
    ]
    for i, step in enumerate(compiled["pipeline"], 1):
        lines.append(f"{i}. **{step['step']}** — {step['detail']}")
    lines.extend([
        "",
        "## Expected",
        "",
        f"- Monthly cost: **${compiled['expected']['monthly_usd']:,.2f}**",
        f"- Annual projection: **${compiled['expected']['annual_usd']:,.2f}**",
        f"- Headroom vs cap: **{compiled['expected']['headroom_pct']}%**",
        f"- Peak concurrency: **{compiled['expected']['peak_concurrency']} rps**",
        f"- Daily p90: **${compiled['expected']['daily_usd_p90']:,.2f}**",
    ])
    if compiled.get("downgrade"):
        d = compiled["downgrade"]
        lines.extend([
            "",
            "## Downgrade path",
            "",
            f"- Shift **{d['shift_pct']}%** of traffic to **{d['model_name']}**",
            f"- Alt monthly on that split: **${d['alt_monthly_usd']:,.2f}**",
            f"- Blended monthly: **${d['blended_monthly_usd']:,.2f}** "
            f"(save **${d['savings_usd']:,.2f}**)",
        ])
    if compiled["expected"]["over_budget"]:
        lines.extend(["", "> ⚠️ Blended projection is **over** monthly cap."])
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════
# Seed — deterministic demo that lights up first render
# ═══════════════════════════════════════════════════════════════════════════
def seed_demo() -> Dict[str, Any]:
    """Deterministic first-load bundle. Same inputs every call — the entire
    frontend hydrates from this without any user action.

    Anchored on **dev_copilot × Opus 5** because that's the scenario where
    every UI panel earns its place: the workload is expensive enough to
    saturate the default $25k monthly cap, the budget guard flips to
    ``red``, downgrade paths carry real savings, the route optimizer's
    three picks land on distinct models, and the tenant-guard fair-share
    proposal is non-trivial.
    """
    workload_id = "dev_copilot"
    model_id = "opus-5"

    fc = forecast(workload_id, model_id,
                   DEFAULT_MONTHLY_BUDGET_USD,
                   DEFAULT_GROWTH_PCT_PER_MONTH,
                   DEFAULT_HORIZON_DAYS)
    plan = budget_plan(workload_id, model_id, DEFAULT_MONTHLY_BUDGET_USD)
    opt = optimize_routing(workload_id, DEFAULT_MONTHLY_BUDGET_USD)
    tenants = tenant_split(workload_id, model_id,
                            DEFAULT_MONTHLY_BUDGET_USD)
    matrix = comparison_matrix()

    balanced = opt["picks"].get("balanced") or {}
    downgrade_model = balanced.get("model_id") if balanced else None

    compiled = compile_ledger(
        workload_id=workload_id,
        model_id=model_id,
        monthly_budget_usd=DEFAULT_MONTHLY_BUDGET_USD,
        downgrade_model_id=downgrade_model if downgrade_model != model_id else None,
        downgrade_shift_pct=40.0 if downgrade_model and downgrade_model != model_id else 0.0,
    )

    return {
        "engine": ENGINE_VERSION,
        "defaults": defaults(),
        "workloads": list_workloads(),
        "catalog": list_catalog(),
        "workload_id": workload_id,
        "model_id": model_id,
        "monthly_budget_usd": DEFAULT_MONTHLY_BUDGET_USD,
        "forecast": fc,
        "plan": plan,
        "optimize": opt,
        "tenants": tenants,
        "matrix": matrix,
        "compiled": compiled,
        "markdown": ledger_markdown(compiled),
    }
