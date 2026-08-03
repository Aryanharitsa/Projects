"""Spec — JD Pre-Flight Auditor.

Mirror of `frontend/src/lib/spec.ts` — every physics constant here is
duplicated in TypeScript so the API and the browser produce byte-identical
audits, health scores, and rewrite proposals.

Given a job-description draft (title, body, must-haves, nice-to-haves,
comp band, location model), the auditor runs eight independent lenses
against it and rolls the per-lens scores into a single 0-100 spec health
score. Each lens returns signals (severity + label + detail + optional
suggestion) and per-lens sub-scores; the composite is a weighted average.

The eight lenses:
  1. inclusion       — biased / gendered / ageist / exclusionary wording
  2. bloat           — must-have overload (>6 = shrinks the pool)
  3. impossibility   — years-of-tech exceeding the tech's own age
  4. comp_reality    — stated comp band vs market P50 for the ask
  5. readability     — Flesch-Kincaid grade level (target: <=14)
  6. completeness    — presence of the eight sections a good JD carries
  7. market_tam      — estimated in-pool candidates given ask + location
  8. fluff           — buzzword density (rockstar, world-class, synergy)

The auditor also produces:
  * `funnel_forecast` — apply-rate, screen-pass, reply-rate → hires ETA
  * `rewrite` — a list of (from → to) diffs that fix critical + warn
                signals in one pass, applied greedily to the body
  * `tier` — "excellent" / "good" / "warning" / "critical"
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Any, Iterable

# ─────────── physics — mirrored with spec.ts ───────────

WEIGHTS: dict[str, float] = {
    "inclusion":     0.16,
    "bloat":         0.14,
    "impossibility": 0.14,
    "comp_reality":  0.12,
    "readability":   0.08,
    "completeness":  0.14,
    "market_tam":    0.12,
    "fluff":         0.10,
}

LENS_LABEL: dict[str, str] = {
    "inclusion":     "Inclusive language",
    "bloat":         "Requirement bloat",
    "impossibility": "Impossible experience",
    "comp_reality":  "Compensation reality",
    "readability":   "Readability",
    "completeness":  "Completeness",
    "market_tam":    "Market TAM",
    "fluff":         "Buzzword / fluff",
}

LENS_HEX: dict[str, str] = {
    "inclusion":     "#f472b6",
    "bloat":         "#f43f5e",
    "impossibility": "#f59e0b",
    "comp_reality":  "#10b981",
    "readability":   "#38bdf8",
    "completeness":  "#a78bfa",
    "market_tam":    "#818cf8",
    "fluff":         "#fbbf24",
}

TIER_ORDER: tuple[str, ...] = ("excellent", "good", "warning", "critical")

TIER_HEX: dict[str, str] = {
    "excellent": "#10b981",
    "good":      "#38bdf8",
    "warning":   "#f59e0b",
    "critical":  "#f43f5e",
}

TIER_LABEL: dict[str, str] = {
    "excellent": "Ship-ready",
    "good":      "Ship with polish",
    "warning":   "Needs rework",
    "critical":  "Do not publish",
}

TIER_BLURB: dict[str, str] = {
    "excellent": "Spec passes every lens above the healthy floor. Publish.",
    "good":      "A few polish signals — accept the rewrite and ship.",
    "warning":   "Multiple lenses failed. Apply the rewrite before matching.",
    "critical":  "Do not publish. The spec will torch your pool.",
}

# Tier thresholds on the composite score
TIER_EXCELLENT = 85
TIER_GOOD = 70
TIER_WARNING = 50


# ─────────── inclusion lens — biased/gendered/ageist terms ───────────

# Curated dictionary; each entry: (regex, severity, why, replacement)
# Sources: Textio public research, Gender Decoder (Kat Matfield), NCWIT
# guidance. Kept small + explainable rather than exhaustive.

INCLUSION_TERMS: list[tuple[str, str, str, str]] = [
    (r"\brockstar\b",         "critical", "Masc-coded; deters women applicants",       "senior engineer"),
    (r"\bninja\b",            "critical", "Masc-coded fluff; carries no signal",       "expert"),
    (r"\bguru\b",             "critical", "Masc-coded fluff; carries no signal",       "specialist"),
    (r"\bwizard\b",           "warn",     "Masc-coded fluff",                          "specialist"),
    (r"\bhacker\b",           "warn",     "Ambiguous, culturally loaded",              "builder"),
    (r"\baggressive\b",       "warn",     "Masc-coded personality signal",             "driven"),
    (r"\bdominant\b",         "warn",     "Masc-coded personality signal",             "leading"),
    (r"\bfearless\b",         "warn",     "Masc-coded personality signal",             "resilient"),
    (r"\bcompetitive\b",      "warn",     "Masc-coded; deters women applicants",       "collaborative"),
    (r"\bmanpower\b",         "warn",     "Gendered; use gender-neutral",              "workforce"),
    (r"\bchairman\b",         "warn",     "Gendered title",                            "chair"),
    (r"\bhe\/she\b",          "warn",     "Binary pronoun list; use they",             "they"),
    (r"\bhis\/her\b",         "warn",     "Binary pronoun list; use their",            "their"),
    (r"\bdigital native\b",   "critical", "Ageist coding; excludes older applicants",  "comfortable online"),
    (r"\byoung team\b",       "critical", "Ageist; explicit age preference",           "team"),
    (r"\byoung and dynamic\b","critical", "Ageist coding",                             "dynamic"),
    (r"\brecent graduate\b",  "warn",     "Age-tied; unless truly entry-level, drop",  "early-career"),
    (r"\bnew grad\b",         "warn",     "Age-tied; unless truly entry-level, drop",  "early-career"),
    (r"\bmillennial\b",       "critical", "Explicit generational filter",              "early-career"),
    (r"\benergetic\b",        "warn",     "Ageist coding when paired with 'young'",    "motivated"),
    (r"\bnative english\b",   "critical", "Nationality/first-language filter; illegal in many jurisdictions", "professional english"),
    (r"\bmother tongue\b",    "warn",     "Language-fluency shortcut; prefer proficiency", "fluent"),
    (r"\brelocate on your dime\b", "critical", "Cost-shift to candidate; drops offers", "relocation supported"),
    (r"\bunpaid\b",           "critical", "Do not describe work as unpaid",            "compensated"),
    (r"\brelentless\b",       "warn",     "Culture signal — burnout tell",             "persistent"),
    (r"\bhustle\b",           "warn",     "Culture signal — burnout tell",             "focus"),
    (r"\bwork hard, play hard\b", "warn", "Burnout tell; drop or replace",             "healthy pace"),
    (r"\bfamily\b",           "info",     "'Family' framing — some read as coercive",  "team"),
    (r"\bwe are looking for a rock ?star\b", "critical", "Combined masc-coded fluff",  "we are hiring a senior engineer"),
]


def _find_all(pattern: str, text: str) -> list[tuple[int, int, str]]:
    """Return [(start, end, match_text)] for every regex hit — case-insensitive."""
    return [(m.start(), m.end(), m.group(0)) for m in re.finditer(pattern, text, re.IGNORECASE)]


def score_inclusion(body: str) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    penalty = 0.0
    seen_spans: set[tuple[int, int]] = set()
    for pat, sev, why, repl in INCLUSION_TERMS:
        for start, end, matched in _find_all(pat, body):
            # Dedup overlapping matches so "young team" doesn't count "young" twice.
            overlap = any(not (end <= s or start >= e) for s, e in seen_spans)
            if overlap:
                continue
            seen_spans.add((start, end))
            hits.append({
                "severity": sev,
                "start": start,
                "end": end,
                "matched": matched,
                "label": f"Biased term: “{matched}”",
                "detail": why,
                "replacement": repl,
                "pattern": pat,
            })
            penalty += {"critical": 22, "warn": 10, "info": 3}[sev]
    # 100 → 0 as penalty accumulates; floor at 0.
    score = max(0.0, 100.0 - penalty)
    return {
        "score": round(score),
        "signals": hits,
        "summary": (
            f"{sum(1 for h in hits if h['severity']=='critical')} critical · "
            f"{sum(1 for h in hits if h['severity']=='warn')} warn · "
            f"{sum(1 for h in hits if h['severity']=='info')} info"
        ),
    }


# ─────────── bloat lens — too many must-haves ───────────

# Every must-have beyond 6 shrinks the pool by ~35% (industry rule of thumb;
# LinkedIn's 2023 Talent Insights).
BLOAT_FLOOR = 6
BLOAT_PENALTY_PER_EXTRA = 12  # points off per must-have over the floor
BLOAT_NICE_TO_HAVE_CAP = 10   # >10 nice-to-haves is spec-leak too


def score_bloat(must_haves: list[str], nice_to_haves: list[str]) -> dict[str, Any]:
    n_must = len(must_haves)
    n_nice = len(nice_to_haves)
    signals: list[dict[str, Any]] = []
    penalty = 0.0

    if n_must > BLOAT_FLOOR:
        extra = n_must - BLOAT_FLOOR
        penalty += extra * BLOAT_PENALTY_PER_EXTRA
        signals.append({
            "severity": "critical" if extra >= 3 else "warn",
            "label": f"{n_must} must-haves — {extra} over the healthy ceiling of {BLOAT_FLOOR}",
            "detail": f"Every must-have past {BLOAT_FLOOR} cuts your pool by ~35%. Move the bottom {extra} to nice-to-have.",
            "suggestion": "demote-must",
            "count": extra,
        })
    elif n_must == 0:
        penalty += 20
        signals.append({
            "severity": "warn",
            "label": "Zero must-haves listed",
            "detail": "Spec has no hard requirements — match will be noisy. Add 3-5 must-haves.",
            "suggestion": "add-must",
            "count": 0,
        })

    if n_nice > BLOAT_NICE_TO_HAVE_CAP:
        penalty += (n_nice - BLOAT_NICE_TO_HAVE_CAP) * 3
        signals.append({
            "severity": "info",
            "label": f"{n_nice} nice-to-haves — over the {BLOAT_NICE_TO_HAVE_CAP} readable cap",
            "detail": "Long nice-to-have lists read as unfocused. Trim to what matters.",
            "suggestion": "trim-nice",
            "count": n_nice - BLOAT_NICE_TO_HAVE_CAP,
        })

    score = max(0.0, 100.0 - penalty)
    healthy_hint = None
    if n_must <= 5 and n_must >= 3:
        healthy_hint = f"{n_must} must-haves — right in the sweet spot (3-5)."

    return {
        "score": round(score),
        "must_count": n_must,
        "nice_count": n_nice,
        "healthy_floor": BLOAT_FLOOR,
        "signals": signals,
        "healthy_hint": healthy_hint,
    }


# ─────────── impossibility lens — years-of-tech exceeding the tech's age ───────────

# Rough "release year" per tech — used to catch "10 years of Kubernetes"
# when Kubernetes shipped in 2014 and today is 2026.

CURRENT_YEAR = 2026

TECH_BIRTH_YEAR: dict[str, int] = {
    "kubernetes":  2014, "k8s":        2014,
    "docker":      2013,
    "react":       2013, "reactjs":    2013,
    "next.js":     2016, "nextjs":     2016,
    "vue":         2014, "vue.js":     2014,
    "svelte":      2016,
    "angular":     2016,  # v2 rewrite
    "typescript":  2012,
    "rust":        2015,  # 1.0
    "go":          2012,  # 1.0
    "swift":       2014,
    "kotlin":      2016,  # v1.0
    "fastapi":     2018,
    "flutter":     2017,
    "graphql":     2015,
    "terraform":   2014,
    "tailwind":    2017, "tailwindcss": 2017,
    "prisma":      2019,  # ORM v2
    "pytorch":     2016,
    "tensorflow":  2015,
    "grpc":        2015,
    "webassembly": 2017, "wasm":       2017,
    "playwright":  2020,
    "cypress":     2017,
    "solidjs":     2021,
    "astro":       2021,
    "rust wasm":   2018,
    "vite":        2020,
    "biome":       2023,
    "bun":         2022,
    "deno":        2018,
    "trpc":        2020,
    "remix":       2021,
    "shadcn":      2023, "shadcn/ui":  2023,
    "gpt-4":       2023, "gpt4":       2023,
    "llm":         2022,
    "langchain":   2022,
    "vercel ai":   2023,
    "supabase":    2020,
    "planetscale": 2021,
    "neon":        2022,
    "duckdb":      2019,
    "polars":      2020,
}

# "8+ years of React" → (8, "react")
YEARS_OF_PAT = re.compile(
    r"(\d{1,2})\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:hands[- ]on\s+)?"
    r"(?:experience\s+with\s+|experience\s+in\s+|with\s+)?"
    r"([A-Za-z0-9\.\+/# ]{2,30}?)"
    r"(?=[.,;\n\r)]|$|\s+(?:and|or|preferred|required|is|are|must|nice))",
    re.IGNORECASE,
)


def score_impossibility(body: str) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    for m in YEARS_OF_PAT.finditer(body):
        years = int(m.group(1))
        tech_raw = m.group(2).strip().lower()
        tech_clean = re.sub(r"[^\w+.\- ]", "", tech_raw).strip()
        # Try the whole phrase first, then the last word.
        keys_to_try = [tech_clean]
        parts = tech_clean.split()
        if parts:
            keys_to_try.append(parts[-1])
            if len(parts) >= 2:
                keys_to_try.append(" ".join(parts[-2:]))
        birth = None
        matched_key = None
        for k in keys_to_try:
            if k in TECH_BIRTH_YEAR:
                birth = TECH_BIRTH_YEAR[k]
                matched_key = k
                break
        if birth is None:
            continue
        max_possible = CURRENT_YEAR - birth
        if years > max_possible:
            gap = years - max_possible
            hits.append({
                "severity": "critical" if gap >= 3 else "warn",
                "start": m.start(),
                "end": m.end(),
                "matched": m.group(0),
                "label": f"{years} years of {matched_key} — impossible; only ~{max_possible} years exist",
                "detail": f"{matched_key} first shipped in {birth}. Anyone claiming {years} years is padding — you're selecting for dishonesty.",
                "years_asked": years,
                "years_possible": max_possible,
                "tech": matched_key,
                "replacement": f"{max(1, max_possible - 2)}+ years of {matched_key}",
            })
    penalty = sum(25 if h["severity"] == "critical" else 12 for h in hits)
    score = max(0.0, 100.0 - penalty)
    return {"score": round(score), "signals": hits}


# ─────────── comp reality lens — comp band vs market ───────────

# Very rough per-seniority INR bands (LPA — lakhs per annum).
# In production you'd swap this for a live market source; here it's a
# defensible baseline that lets the lens flag underprices.
MARKET_BASE_LPA: dict[str, tuple[float, float]] = {
    "intern":    (0.3, 1.2),
    "junior":    (6, 14),
    "mid":       (14, 26),
    "senior":    (26, 45),
    "lead":      (32, 55),
    "staff":     (45, 75),
    "principal": (65, 110),
}

# Skill uplifts (fractions of P50) — hot skills push comp up.
HOT_SKILL_UPLIFT: dict[str, float] = {
    "kubernetes": 0.08, "rust": 0.10, "ml": 0.12, "llm": 0.15,
    "pytorch": 0.10, "tensorflow": 0.08, "go": 0.06, "graphql": 0.04,
    "terraform": 0.05, "typescript": 0.03,
}

LOCATION_MULT: dict[str, float] = {
    "bengaluru": 1.10, "mumbai": 1.05, "delhi": 1.02, "gurgaon": 1.05,
    "hyderabad": 1.00, "pune": 1.00, "chennai": 0.95, "noida": 0.95,
    "kolkata": 0.90, "ahmedabad": 0.90, "kochi": 0.90,
    "remote": 1.00, "hybrid": 1.03, "onsite": 1.00,
}


def market_band(
    seniority: str | None,
    skills: list[str],
    location: str | None,
) -> tuple[float, float, float]:
    """Return (p25, p50, p75) LPA for the given ask. Deterministic."""
    base_lo, base_hi = MARKET_BASE_LPA.get(seniority or "mid", MARKET_BASE_LPA["mid"])
    uplift = 1.0 + sum(HOT_SKILL_UPLIFT.get(s.lower(), 0.0) for s in skills)
    loc_mult = LOCATION_MULT.get((location or "").lower(), 1.0)
    p25 = base_lo * uplift * loc_mult
    p75 = base_hi * uplift * loc_mult
    p50 = (p25 + p75) / 2
    return (round(p25, 1), round(p50, 1), round(p75, 1))


def score_comp_reality(
    comp_min: float | None,
    comp_max: float | None,
    seniority: str | None,
    skills: list[str],
    location: str | None,
) -> dict[str, Any]:
    p25, p50, p75 = market_band(seniority, skills, location)
    signals: list[dict[str, Any]] = []
    score = 100.0
    posture = "aligned"
    if comp_min is None and comp_max is None:
        return {
            "score": 55,
            "market": {"p25": p25, "p50": p50, "p75": p75},
            "posture": "unstated",
            "signals": [{
                "severity": "warn",
                "label": "No compensation range disclosed",
                "detail": (
                    f"Market P50 for this ask is ₹{p50}L. Publishing a range lifts "
                    f"apply-rate ~30% and is legally required in NY/CA/CO."
                ),
                "suggestion": "add-comp",
                "replacement": f"₹{p25}L–₹{p75}L",
            }],
        }
    ask_lo = comp_min if comp_min is not None else comp_max
    ask_hi = comp_max if comp_max is not None else comp_min
    ask_mid = (ask_lo + ask_hi) / 2  # type: ignore[operator]
    # Under-price penalty: mid below P25.
    if ask_mid < p25:
        gap_pct = round((p25 - ask_mid) / p25 * 100)
        score -= min(70, gap_pct * 2)
        posture = "underpriced"
        signals.append({
            "severity": "critical" if gap_pct >= 20 else "warn",
            "label": f"Underpriced by ~{gap_pct}% vs market P25",
            "detail": f"Market P25 is ₹{p25}L; your midpoint is ₹{round(ask_mid,1)}L. Expect low apply-rate and high renege.",
            "suggestion": "lift-comp",
            "replacement": f"₹{p25}L–₹{p75}L",
        })
    elif ask_mid > p75 * 1.15:
        gap_pct = round((ask_mid - p75) / p75 * 100)
        score -= min(30, gap_pct)  # smaller penalty — overpriced hires still land
        posture = "overpriced"
        signals.append({
            "severity": "warn",
            "label": f"~{gap_pct}% above market P75",
            "detail": f"Market P75 is ₹{p75}L; your midpoint is ₹{round(ask_mid,1)}L. Fine if intentional; check peer parity.",
            "suggestion": "review-comp",
        })
    else:
        signals.append({
            "severity": "info",
            "label": "Range aligned with market",
            "detail": f"Market P50 ₹{p50}L falls inside your ₹{round(ask_lo,1)}L–₹{round(ask_hi,1)}L band.",
        })
    if ask_lo is not None and ask_hi is not None and ask_hi - ask_lo < 2:
        score -= 8
        signals.append({
            "severity": "info",
            "label": "Comp band is unusually tight",
            "detail": "A range narrower than ₹2L reads as posted-for-compliance-only; widen for real signal.",
        })
    return {
        "score": max(0, round(score)),
        "market": {"p25": p25, "p50": p50, "p75": p75},
        "ask": {"min": ask_lo, "max": ask_hi, "mid": round(ask_mid, 1)},
        "posture": posture,
        "signals": signals,
    }


# ─────────── readability lens — Flesch-Kincaid grade level ───────────

VOWELS = set("aeiouyAEIOUY")


def _syllable_count(word: str) -> int:
    w = word.lower().strip()
    if not w:
        return 0
    # trim trailing 'e'
    if w.endswith("e") and len(w) > 2:
        w = w[:-1]
    count = 0
    prev_vowel = False
    for ch in w:
        is_vowel = ch in VOWELS
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel
    return max(1, count)


def flesch_kincaid(text: str) -> tuple[float, dict[str, int]]:
    sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
    words = re.findall(r"[A-Za-z']+", text)
    if not sentences or not words:
        return (0.0, {"sentences": 0, "words": 0, "syllables": 0})
    syllables = sum(_syllable_count(w) for w in words)
    grade = 0.39 * (len(words) / len(sentences)) + 11.8 * (syllables / len(words)) - 15.59
    return (round(grade, 1), {
        "sentences": len(sentences),
        "words": len(words),
        "syllables": syllables,
    })


def score_readability(body: str) -> dict[str, Any]:
    grade, stats = flesch_kincaid(body)
    signals: list[dict[str, Any]] = []
    if grade == 0:
        return {"score": 40, "grade": 0, "stats": stats, "signals": [{
            "severity": "warn", "label": "Body is empty or unparseable",
            "detail": "Add prose — a JD with just bullets reads as a checklist.",
        }]}
    # Target grade 10-14. Penalties tighten above 14.
    if grade <= 8:
        score = 85
        signals.append({"severity": "info", "label": f"Grade {grade} — under-detailed",
                        "detail": "Body reads as too simple; add specifics about the work."})
    elif grade <= 14:
        score = 95
    elif grade <= 17:
        score = 70
        signals.append({"severity": "warn", "label": f"Grade {grade} — dense for a JD",
                        "detail": "Target grade 12-14. Shorten sentences; drop nested clauses."})
    else:
        score = 40
        signals.append({"severity": "critical", "label": f"Grade {grade} — very dense",
                        "detail": "This reads like an academic paper. Rewrite as bullets + short sentences."})
    avg_sent_words = stats["words"] / max(1, stats["sentences"])
    if avg_sent_words > 30:
        score = max(0, score - 15)
        signals.append({"severity": "warn", "label": f"Avg sentence length {round(avg_sent_words)} words",
                        "detail": "Sentences over 25 words drop comprehension. Split them."})
    return {"score": score, "grade": grade, "stats": stats, "signals": signals}


# ─────────── completeness lens — sections a good JD carries ───────────

SECTIONS: list[tuple[str, str, list[str], str]] = [
    ("responsibilities", "Responsibilities",
     ["responsibilities", "you will", "you'll", "your role", "what you'll do", "day to day"], "critical"),
    ("requirements", "Requirements",
     ["requirements", "must have", "must-have", "you have", "we expect", "qualifications"], "critical"),
    ("nice_to_have", "Nice-to-haves",
     ["nice to have", "nice-to-have", "bonus", "preferred", "plus"], "info"),
    ("team", "Team / who you'll work with",
     ["team", "team size", "you'll work with", "reports to", "manager"], "warn"),
    ("stack", "Tech stack",
     ["stack", "we use", "we work with", "tools", "our tech"], "warn"),
    ("comp", "Compensation",
     ["salary", "compensation", "comp", "package", "ctc", "₹", "lpa", "lakhs"], "warn"),
    ("location", "Location model",
     ["remote", "hybrid", "onsite", "office", "hq", "location", "work from"], "warn"),
    ("benefits", "Benefits",
     ["benefits", "perks", "insurance", "leave", "wellness", "pto"], "info"),
    ("growth", "Growth path",
     ["growth", "learning", "career", "promotion", "ladder", "level up", "mentor"], "info"),
    ("about", "About the company",
     ["about us", "who we are", "our mission", "what we do"], "info"),
]


def score_completeness(body: str) -> dict[str, Any]:
    text_low = body.lower()
    present: list[str] = []
    missing: list[dict[str, Any]] = []
    max_points = 0
    earned = 0
    weights = {"critical": 20, "warn": 10, "info": 5}
    for key, label, cues, sev in SECTIONS:
        w = weights[sev]
        max_points += w
        if any(cue in text_low for cue in cues):
            present.append(key)
            earned += w
        else:
            missing.append({
                "severity": sev,
                "key": key,
                "label": f"Missing section: {label}",
                "detail": f"Add a section covering {label.lower()}. Cues: {', '.join(cues[:3])}.",
                "suggestion": "add-section",
            })
    score = round(earned / max(1, max_points) * 100)
    return {
        "score": score,
        "present": present,
        "missing": missing,
        "signals": missing,  # missing sections are the signals to fix
    }


# ─────────── market TAM lens — estimated in-pool candidates ───────────

# Given a candidate pool (typically the seeded roster passed in), how many
# match the ask well enough to be plausible? Small pool → low score.

TAM_MIN_HEALTHY = 8    # anything below this is warning
TAM_MIN_CRITICAL = 3   # anything below this is critical


def score_market_tam(
    plan_skills: list[str],
    plan_location: str | None,
    plan_seniority: str | None,
    candidates: list[dict[str, Any]],
) -> dict[str, Any]:
    def _matches(c: dict[str, Any]) -> tuple[bool, int]:
        bag_src = (c.get("tags") or []) + (c.get("keywords") or []) + (c.get("role") or "").split()
        bag = {t.lower().strip() for t in bag_src if t}
        matched = sum(1 for s in plan_skills if s.lower() in bag)
        skill_ratio = matched / len(plan_skills) if plan_skills else 1.0
        loc_ok = True
        if plan_location and plan_location.lower() != "remote":
            cand_loc = (c.get("location") or "").split("(")[0].strip().lower()
            loc_ok = plan_location.lower() in cand_loc or "remote" in cand_loc
        return (skill_ratio >= 0.5 and loc_ok, matched)

    in_pool = [c for c in candidates if _matches(c)[0]]
    n = len(in_pool)
    if n >= 20:
        score = 100
        sev = None
    elif n >= TAM_MIN_HEALTHY:
        score = 85
        sev = None
    elif n >= TAM_MIN_CRITICAL:
        score = 55
        sev = "warn"
    else:
        score = 25
        sev = "critical"
    signals: list[dict[str, Any]] = []
    if sev:
        signals.append({
            "severity": sev,
            "label": f"Only ~{n} plausible candidates in the modeled pool",
            "detail": (
                "Loosen skills (demote must-haves) or open the location model. "
                "Below ~8 in-pool matches you'll struggle to hit a shortlist."
            ),
        })
    return {"score": score, "in_pool": n, "signals": signals}


# ─────────── fluff lens — buzzword density ───────────

FLUFF_TERMS: list[tuple[str, str]] = [
    (r"\bworld[- ]class\b",       "vague marketing"),
    (r"\bbest[- ]in[- ]class\b",  "vague marketing"),
    (r"\bcutting[- ]edge\b",      "vague; say the tech instead"),
    (r"\bbleeding[- ]edge\b",     "vague; say the tech instead"),
    (r"\bnext[- ]gen(?:eration)?\b", "vague marketing"),
    (r"\bstate[- ]of[- ]the[- ]art\b", "vague marketing"),
    (r"\bsynergy\b",              "consultant jargon"),
    (r"\bsynergies\b",            "consultant jargon"),
    (r"\bthought leader(?:ship)?\b", "consultant jargon"),
    (r"\bunicorn\b",              "empty marketing"),
    (r"\bmove(?:s|d)? fast\b",    "burnout tell if unpaired with detail"),
    (r"\bpassionate\b",           "empty adjective"),
    (r"\bgo[- ]getter\b",         "empty adjective"),
    (r"\bself[- ]starter\b",      "empty adjective"),
    (r"\bteam player\b",          "empty adjective"),
    (r"\bmission[- ]driven\b",    "empty adjective unless you name the mission"),
    (r"\bimpact(?:ful)?\b",       "vague — quantify the impact"),
    (r"\bdisrupt(?:ive|ing)?\b",  "vague marketing"),
    (r"\brevolutionize\b",        "vague marketing"),
    (r"\b10x (?:engineer|developer|dev|team)\b", "myth; drop"),
]


def score_fluff(body: str) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    for pat, why in FLUFF_TERMS:
        for m in re.finditer(pat, body, re.IGNORECASE):
            hits.append({
                "severity": "warn" if len(hits) < 3 else "info",
                "start": m.start(),
                "end": m.end(),
                "matched": m.group(0),
                "label": f"Buzzword: “{m.group(0)}”",
                "detail": why,
                "replacement": "",  # deletion suggestion
                "pattern": pat,
            })
    penalty = min(70, len(hits) * 7)
    return {
        "score": max(0, round(100 - penalty)),
        "signals": hits,
        "summary": f"{len(hits)} buzzword hit{'' if len(hits)==1 else 's'}",
    }


# ─────────── funnel forecast — spec → shortlist → hire ───────────

# Rough industry averages for tech hiring in India.
# Apply-rate: fraction of viewers who apply. Screen pass, interview pass,
# offer accept — chained conversions. Tuned so a "clean" JD forecasts
# ~2-3 weeks to first offer with 100 views/day.

BASE_VIEWS_PER_DAY = 60
BASE_APPLY_RATE = 0.028       # 2.8% of viewers apply
BASE_SCREEN_PASS = 0.35       # 35% of applicants pass screen
BASE_INTERVIEW_PASS = 0.40    # 40% pass onsite
BASE_OFFER_ACCEPT = 0.62      # 62% accept
BUSINESS_DAYS_PER_WEEK = 5


def forecast_funnel(
    spec_score: int,
    tam_in_pool: int,
    posture: str,
    completeness_score: int,
) -> dict[str, Any]:
    # Health modifies apply-rate + accept-rate.
    quality_mult = max(0.35, spec_score / 100.0)
    apply_rate = BASE_APPLY_RATE * quality_mult
    accept_rate = BASE_OFFER_ACCEPT * (0.7 if posture == "underpriced" else 1.0)
    # Views also modulated by completeness — thin JDs get scrolled past.
    views_per_day = round(BASE_VIEWS_PER_DAY * (0.5 + completeness_score / 200.0))

    daily_apply = views_per_day * apply_rate
    daily_screen = daily_apply * BASE_SCREEN_PASS
    daily_interview = daily_screen * BASE_INTERVIEW_PASS
    daily_offer = daily_interview
    daily_hire = daily_offer * accept_rate

    # Days to one hire — capped so a broken JD doesn't return "infinity".
    days_to_hire = 0
    if daily_hire > 1e-4:
        days_to_hire = round(1.0 / daily_hire)
    days_to_hire = min(days_to_hire, 180) if days_to_hire else 180

    return {
        "views_per_day": views_per_day,
        "apply_rate": round(apply_rate * 100, 2),        # percent
        "screen_pass_pct": round(BASE_SCREEN_PASS * 100),
        "interview_pass_pct": round(BASE_INTERVIEW_PASS * 100),
        "accept_rate": round(accept_rate * 100),
        "expected_applicants_week": round(daily_apply * BUSINESS_DAYS_PER_WEEK, 1),
        "expected_shortlist_week": round(daily_screen * BUSINESS_DAYS_PER_WEEK, 1),
        "expected_onsites_week": round(daily_interview * BUSINESS_DAYS_PER_WEEK, 1),
        "expected_hires_month": round(daily_hire * 22, 2),
        "days_to_hire": days_to_hire,
        "tam_in_pool": tam_in_pool,
    }


# ─────────── rewrite proposal — greedy diff over the body ───────────

def build_rewrite(
    body: str,
    inclusion_signals: list[dict[str, Any]],
    impossibility_signals: list[dict[str, Any]],
    fluff_signals: list[dict[str, Any]],
    completeness_missing: list[dict[str, Any]],
    comp_signals: list[dict[str, Any]],
) -> dict[str, Any]:
    """Apply severity-ordered fixes greedily, right-to-left so offsets stay valid."""
    edits: list[dict[str, Any]] = []
    for sig in inclusion_signals:
        if sig.get("severity") == "info":
            continue
        edits.append({
            "start": sig["start"], "end": sig["end"],
            "from": sig["matched"],
            "to": sig["replacement"] or "",
            "lens": "inclusion",
            "why": sig["detail"],
            "severity": sig["severity"],
        })
    for sig in impossibility_signals:
        edits.append({
            "start": sig["start"], "end": sig["end"],
            "from": sig["matched"],
            "to": sig["replacement"],
            "lens": "impossibility",
            "why": sig["detail"],
            "severity": sig["severity"],
        })
    for sig in fluff_signals:
        if sig.get("severity") == "info":
            continue
        edits.append({
            "start": sig["start"], "end": sig["end"],
            "from": sig["matched"],
            "to": "",  # delete
            "lens": "fluff",
            "why": sig["detail"],
            "severity": sig["severity"],
        })

    # Sort right-to-left for stable string ops.
    edits_sorted = sorted(edits, key=lambda e: -e["start"])
    new_body = body
    applied: list[dict[str, Any]] = []
    for e in edits_sorted:
        # Sanity check — the slice should still match.
        if new_body[e["start"]:e["end"]].lower() != e["from"].lower():
            # Offsets drifted (overlapping edits) — skip.
            continue
        replacement = e["to"]
        # If we're deleting a word, also chew up surrounding spaces.
        if replacement == "":
            left = e["start"]
            right = e["end"]
            while left > 0 and new_body[left - 1] == " ":
                left -= 1
            while right < len(new_body) and new_body[right] == " ":
                right += 1
            new_body = new_body[:left] + " " + new_body[right:]
        else:
            new_body = new_body[:e["start"]] + replacement + new_body[e["end"]:]
        applied.append({
            "from": e["from"], "to": replacement,
            "lens": e["lens"], "why": e["why"], "severity": e["severity"],
        })

    # Append missing-section stubs at the end.
    added_sections: list[dict[str, str]] = []
    for m in completeness_missing:
        if m.get("severity") not in ("critical", "warn"):
            continue
        key = m["key"]
        stub = _section_stub(key)
        if stub:
            new_body = new_body.rstrip() + "\n\n" + stub
            added_sections.append({"key": key, "stub": stub})

    # Comp-band suggestion — prepend if the current body has no comp signal.
    for sig in comp_signals:
        if sig.get("suggestion") == "add-comp" and sig.get("replacement"):
            new_body = new_body.rstrip() + f"\n\n**Compensation:** {sig['replacement']} (market-aligned)"
            applied.append({
                "from": "(no compensation stated)",
                "to": sig["replacement"],
                "lens": "comp_reality",
                "why": sig["detail"],
                "severity": sig.get("severity", "warn"),
            })
            break

    return {
        "before": body,
        "after": _tidy_whitespace(new_body),
        "edits": applied,
        "added_sections": added_sections,
        "net_char_delta": len(new_body) - len(body),
    }


def _section_stub(key: str) -> str:
    stubs = {
        "responsibilities": (
            "## Responsibilities\n\n"
            "- Ship a first meaningful change in week 2.\n"
            "- Own one area end-to-end after the first quarter.\n"
            "- Partner with product + design on scoping and reviews."
        ),
        "requirements": (
            "## Requirements\n\n"
            "- Strong core stack fluency (see above).\n"
            "- Comfort partnering with product + design.\n"
            "- Track record of shipping in small teams."
        ),
        "team": (
            "## Team\n\n"
            "You'll join a small pod (5-8 engineers) reporting to the "
            "engineering lead. Weekly demos, pair-review culture."
        ),
        "stack": (
            "## Stack\n\n"
            "The core stack is listed in Requirements. We prefer boring, "
            "battle-tested tools and adopt new ones with intent."
        ),
        "comp": "",  # handled by comp signal
        "location": (
            "## Location\n\n"
            "Hybrid — 2 days on-site per week from our office. Full remote "
            "considered for standout candidates."
        ),
        "benefits": (
            "## Benefits\n\n"
            "- Health cover for you + dependents.\n"
            "- Learning budget (₹40k/yr).\n"
            "- Flexible time off."
        ),
        "growth": (
            "## Growth\n\n"
            "Quarterly growth conversations. Clear ladder from Mid → Staff. "
            "One conference per year on us."
        ),
        "about": (
            "## About us\n\n"
            "We're a small, product-led team building for [describe your users]. "
            "One-line mission goes here."
        ),
    }
    return stubs.get(key, "")


def _tidy_whitespace(s: str) -> str:
    # Collapse runs of ≥3 blank lines to 2, ≥2 spaces to 1 (but not in code fences).
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    # Fix common punctuation-with-leading-space artifacts caused by deletions.
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return s.strip() + "\n"


# ─────────── composite ───────────

def _tier_for(score: int) -> str:
    if score >= TIER_EXCELLENT:
        return "excellent"
    if score >= TIER_GOOD:
        return "good"
    if score >= TIER_WARNING:
        return "warning"
    return "critical"


@dataclass
class SpecInput:
    title: str = ""
    body: str = ""
    must_haves: list[str] = field(default_factory=list)
    nice_to_haves: list[str] = field(default_factory=list)
    seniority: str | None = None
    location: str | None = None
    comp_min_lpa: float | None = None
    comp_max_lpa: float | None = None
    candidates: list[dict[str, Any]] = field(default_factory=list)


def audit(spec: SpecInput) -> dict[str, Any]:
    """Run every lens and roll up. Deterministic — same input, same output."""
    lenses: dict[str, dict[str, Any]] = {}

    lenses["inclusion"] = score_inclusion(spec.body)
    lenses["bloat"] = score_bloat(spec.must_haves, spec.nice_to_haves)
    lenses["impossibility"] = score_impossibility(spec.body)
    lenses["comp_reality"] = score_comp_reality(
        spec.comp_min_lpa, spec.comp_max_lpa,
        spec.seniority, spec.must_haves + spec.nice_to_haves, spec.location,
    )
    lenses["readability"] = score_readability(spec.body)
    lenses["completeness"] = score_completeness(spec.body)
    lenses["market_tam"] = score_market_tam(
        spec.must_haves, spec.location, spec.seniority, spec.candidates,
    )
    lenses["fluff"] = score_fluff(spec.body)

    # Weighted composite, rounded.
    composite = 0.0
    for key, w in WEIGHTS.items():
        composite += lenses[key]["score"] * w
    composite = round(composite)
    tier = _tier_for(composite)

    # Aggregate signals across lenses (severity-ordered).
    all_signals: list[dict[str, Any]] = []
    for lens_key, out in lenses.items():
        for sig in out.get("signals", []):
            all_signals.append({**sig, "lens": lens_key})
    sev_order = {"critical": 0, "warn": 1, "info": 2}
    all_signals.sort(key=lambda s: sev_order.get(s.get("severity", "info"), 3))

    rewrite = build_rewrite(
        spec.body,
        lenses["inclusion"]["signals"],
        lenses["impossibility"]["signals"],
        lenses["fluff"]["signals"],
        lenses["completeness"]["missing"],
        lenses["comp_reality"]["signals"],
    )

    funnel = forecast_funnel(
        composite,
        lenses["market_tam"]["in_pool"],
        lenses["comp_reality"].get("posture", "aligned"),
        lenses["completeness"]["score"],
    )

    # Deltas — projected re-audit score if user accepts the rewrite.
    projected = _project_after_rewrite(composite, all_signals)

    return {
        "spec_score": composite,
        "tier": tier,
        "tier_label": TIER_LABEL[tier],
        "tier_blurb": TIER_BLURB[tier],
        "tier_hex": TIER_HEX[tier],
        "lenses": {
            k: {
                **{kk: vv for kk, vv in v.items() if kk != "signals"},
                "weight": WEIGHTS[k],
                "label": LENS_LABEL[k],
                "hex": LENS_HEX[k],
                "signals": v.get("signals", []),
            }
            for k, v in lenses.items()
        },
        "signals": all_signals,
        "counts": {
            "critical": sum(1 for s in all_signals if s.get("severity") == "critical"),
            "warn": sum(1 for s in all_signals if s.get("severity") == "warn"),
            "info": sum(1 for s in all_signals if s.get("severity") == "info"),
        },
        "rewrite": rewrite,
        "funnel": funnel,
        "projected_after_rewrite": projected,
    }


def _project_after_rewrite(current_score: int, signals: list[dict[str, Any]]) -> int:
    """Estimate the score after applying every critical + warn fix.
    Assumes the rewrite fixes ~80% of critical penalty and ~60% of warn."""
    recoverable = 0.0
    for s in signals:
        sev = s.get("severity", "info")
        if sev == "critical":
            recoverable += 8
        elif sev == "warn":
            recoverable += 4
    projected = min(100, round(current_score + recoverable * 0.7))
    return projected


# ─────────── convenience: audit(dict) ───────────

def audit_from_dict(payload: dict[str, Any]) -> dict[str, Any]:
    return audit(SpecInput(
        title=payload.get("title", ""),
        body=payload.get("body", ""),
        must_haves=list(payload.get("must_haves") or []),
        nice_to_haves=list(payload.get("nice_to_haves") or []),
        seniority=payload.get("seniority"),
        location=payload.get("location"),
        comp_min_lpa=payload.get("comp_min_lpa"),
        comp_max_lpa=payload.get("comp_max_lpa"),
        candidates=list(payload.get("candidates") or []),
    ))
