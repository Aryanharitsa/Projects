"""API surface for Ramp — the Post-Offer Onboarding Ramp Plan Composer.

`POST /ramp/compose`   — {plan, candidate, [interview | loop], stretchUp?} → RampSummary
`POST /ramp/markdown`  — same input → {markdown: "..."}
`GET  /ramp/defaults`  — physics constants + palettes for the UI

Byte-for-byte parity with `frontend/src/lib/ramp.ts`.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.match import QueryPlan
from app.services.ramp import (
    InterviewRecordIn,
    InterviewRubricDim,
    InterviewStageIn,
    LoopSignalIn,
    RampInput,
    compose,
    defaults as ramp_defaults,
    summary_as_dict,
    to_markdown,
)


router = APIRouter(prefix="/ramp", tags=["ramp"])


class QueryPlanIn(BaseModel):
    text: str = ""
    skills: list[str] = Field(default_factory=list)
    location: Optional[str] = None
    seniority: Optional[str] = None


class RubricDimIn(BaseModel):
    key: str
    label: str
    description: str = ""
    weight: float = 0.0
    source: str = "skill"


class StageIn(BaseModel):
    stage: str
    status: str = "planned"
    scores: list[dict[str, Any]] = Field(default_factory=list)
    signals: list[dict[str, Any]] = Field(default_factory=list)
    notes: Optional[str] = None


class InterviewIn(BaseModel):
    rubric: list[RubricDimIn] = Field(default_factory=list)
    stages: list[StageIn] = Field(default_factory=list)


class LoopIn(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    loop_composite: Optional[int] = None


class ComposeRequest(BaseModel):
    roleId: str = "role_1"
    candidateId: int = 0
    plan: QueryPlanIn
    candidate: dict[str, Any] = Field(default_factory=dict)
    interview: Optional[InterviewIn] = None
    loop: Optional[LoopIn] = None
    startAt: int = 0
    stretchUp: bool = False


def _to_input(req: ComposeRequest) -> RampInput:
    plan = QueryPlan(
        text=req.plan.text,
        skills=req.plan.skills,
        location=req.plan.location,
        seniority=req.plan.seniority,
    )
    interview = None
    if req.interview is not None:
        interview = InterviewRecordIn(
            rubric=[
                InterviewRubricDim(
                    key=d.key, label=d.label, description=d.description,
                    weight=d.weight, source=d.source,
                )
                for d in req.interview.rubric
            ],
            stages=[
                InterviewStageIn(
                    stage=s.stage, status=s.status,
                    scores=s.scores, signals=s.signals, notes=s.notes,
                )
                for s in req.interview.stages
            ],
        )
    loop_signal = None
    if req.loop is not None:
        loop_signal = LoopSignalIn(
            strengths=req.loop.strengths,
            weaknesses=req.loop.weaknesses,
            loop_composite=req.loop.loop_composite,
        )
    return RampInput(
        role_id=req.roleId,
        candidate_id=req.candidateId,
        plan=plan,
        candidate=req.candidate,
        interview=interview,
        loop_signal=loop_signal,
        start_at=req.startAt,
        stretch_up=req.stretchUp,
    )


@router.post("/compose")
def compose_endpoint(req: ComposeRequest) -> dict[str, Any]:
    result = compose(_to_input(req))
    return summary_as_dict(result)


@router.post("/markdown")
def markdown_endpoint(req: ComposeRequest) -> dict[str, Any]:
    result = compose(_to_input(req))
    return {"markdown": to_markdown(result)}


@router.get("/defaults")
def get_defaults() -> dict[str, Any]:
    return ramp_defaults()
