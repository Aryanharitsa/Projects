"""API surface for Spec — the JD Pre-Flight Auditor.

`POST /spec/audit`     — audit one spec draft, return score + lenses + rewrite
`GET  /spec/defaults`  — expose weights / thresholds / dictionaries so the UI
                         renders the exact same numbers the server produces.
"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.spec import (
    INCLUSION_TERMS,
    FLUFF_TERMS,
    LENS_HEX,
    LENS_LABEL,
    MARKET_BASE_LPA,
    LOCATION_MULT,
    HOT_SKILL_UPLIFT,
    SECTIONS,
    TECH_BIRTH_YEAR,
    TIER_EXCELLENT,
    TIER_GOOD,
    TIER_HEX,
    TIER_LABEL,
    TIER_BLURB,
    TIER_ORDER,
    TIER_WARNING,
    WEIGHTS,
    CURRENT_YEAR,
    BLOAT_FLOOR,
    BLOAT_PENALTY_PER_EXTRA,
    BLOAT_NICE_TO_HAVE_CAP,
    TAM_MIN_CRITICAL,
    TAM_MIN_HEALTHY,
    audit_from_dict,
)


router = APIRouter(prefix="/spec", tags=["spec"])


class CandidateIn(BaseModel):
    id: int
    name: str | None = None
    role: str | None = None
    location: str | None = None
    tags: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


class SpecAuditRequest(BaseModel):
    title: str = ""
    body: str = ""
    must_haves: list[str] = Field(default_factory=list)
    nice_to_haves: list[str] = Field(default_factory=list)
    seniority: str | None = None
    location: str | None = None
    comp_min_lpa: float | None = None
    comp_max_lpa: float | None = None
    candidates: list[CandidateIn] = Field(default_factory=list)


@router.post("/audit")
def audit_endpoint(req: SpecAuditRequest) -> dict:
    payload = req.model_dump()
    payload["candidates"] = [c for c in payload.get("candidates") or []]
    return audit_from_dict(payload)


@router.get("/defaults")
def defaults() -> dict:
    return {
        "weights": WEIGHTS,
        "tiers": {
            "order": list(TIER_ORDER),
            "hex": TIER_HEX,
            "label": TIER_LABEL,
            "blurb": TIER_BLURB,
            "thresholds": {
                "excellent": TIER_EXCELLENT,
                "good": TIER_GOOD,
                "warning": TIER_WARNING,
            },
        },
        "lens": {"hex": LENS_HEX, "label": LENS_LABEL},
        "bloat": {
            "floor": BLOAT_FLOOR,
            "per_extra": BLOAT_PENALTY_PER_EXTRA,
            "nice_cap": BLOAT_NICE_TO_HAVE_CAP,
        },
        "tam": {"healthy_floor": TAM_MIN_HEALTHY, "critical_floor": TAM_MIN_CRITICAL},
        "current_year": CURRENT_YEAR,
        "tech_birth_year": TECH_BIRTH_YEAR,
        "market_base_lpa": MARKET_BASE_LPA,
        "location_multiplier": LOCATION_MULT,
        "hot_skill_uplift": HOT_SKILL_UPLIFT,
        "sections": [
            {"key": k, "label": lbl, "cues": cues, "severity": sev}
            for k, lbl, cues, sev in SECTIONS
        ],
        "inclusion_terms": [
            {"pattern": p, "severity": s, "why": w, "replacement": r}
            for p, s, w, r in INCLUSION_TERMS
        ],
        "fluff_terms": [{"pattern": p, "why": w} for p, w in FLUFF_TERMS],
    }
