"""Ramp — Post-Offer Onboarding Ramp Plan Composer (Day 97 · Round-20).

Python mirror of `frontend/src/lib/ramp.ts`. Every physics constant and
template line here is duplicated in the TS module so the API and the
browser produce byte-identical ramp bundles.

Every prior Credicrew surface answers a *hiring* question. Match ranks
fit, Roles moves people through pipeline, Interview Kit runs the loop,
Decision Studio aggregates, Verdict explains why, Brief preps the
panelist, Offer benchmarks comp, Reference closes the last mile, Anchor
watches drop-off, Compass rolls it up. Nothing answers the question the
manager types into a blank doc the morning the offer is signed:

    "OK — they said yes. What are they doing on day 1, week 2, month 3?"

Ramp is that blank doc, filled. Given the role's QueryPlan + candidate
profile + (optionally) their InterviewRecord, it composes a
deterministic 30/60/90 onboarding plan: skill-gap-driven learning paths,
week-by-week objectives + deliverables, milestone commitments per
window, meeting cadence, buddy/mentor slots, a watchpoints list a
manager can glance at once a week to catch drift early, and an
onboarding-cost roll-up.

No LLM, no I/O. All pure functions. Same input bytes → same output bytes.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Literal, Optional

from app.services.match import QueryPlan, match_candidate
from app.services.interview import RubricDim, StageRecord, summarise

# ─────────────────── physics constants ───────────────────

RAMP_WEEKS = 13
WINDOW_DAYS: tuple[int, ...] = (30, 60, 90)
WORK_DAYS_PER_WEEK = 5
HOURS_PER_DAY = 8

READINESS_WEIGHTS: dict[str, float] = {
    "match": 0.35,
    "loop": 0.30,
    "senior": 0.15,
    "gaps": 0.20,
}

SKILL_STUDY_HOURS: dict[str, int] = {
    "language": 12,
    "frontend": 14,
    "backend": 16,
    "data": 18,
    "infra": 20,
    "ml": 22,
    "cross": 10,
}

WindowLabel = Literal["m30", "m60", "m90"]
WINDOW_ORDER: tuple[WindowLabel, ...] = ("m30", "m60", "m90")

MEETING_BUDGET_PER_WINDOW: dict[WindowLabel, int] = {
    "m30": 8,
    "m60": 5,
    "m90": 3,
}

SENIORITY_RANK: dict[str, int] = {
    "intern": 0,
    "junior": 1,
    "mid": 2,
    "senior": 3,
    "lead": 4,
    "staff": 4,
    "principal": 5,
}

SENIORITY_STUDY_MULT: dict[str, float] = {
    "intern": 1.60,
    "junior": 1.35,
    "mid": 1.00,
    "senior": 0.75,
    "lead": 0.65,
    "staff": 0.60,
    "principal": 0.50,
}

WINDOW_TITLE: dict[WindowLabel, str] = {
    "m30": "First 30 days · Foundation",
    "m60": "Days 31–60 · Ownership",
    "m90": "Days 61–90 · Delivery",
}

WINDOW_SHORT: dict[WindowLabel, str] = {
    "m30": "30d",
    "m60": "60d",
    "m90": "90d",
}

WINDOW_HEX: dict[WindowLabel, str] = {
    "m30": "#38bdf8",
    "m60": "#818cf8",
    "m90": "#10b981",
}

ReadinessTier = Literal["guarded", "watch", "nominal", "strong"]

READINESS_TIER_HEX: dict[ReadinessTier, str] = {
    "guarded": "#f43f5e",
    "watch": "#f59e0b",
    "nominal": "#38bdf8",
    "strong": "#10b981",
}

READINESS_TIER_LABEL: dict[ReadinessTier, str] = {
    "guarded": "Guarded",
    "watch": "Watch",
    "nominal": "Nominal",
    "strong": "Strong",
}

READINESS_TIER_BLURB: dict[ReadinessTier, str] = {
    "guarded": "Deep skill gaps + weak loop signal — plan pair-programming, block calendar for study, split M30 into two.",
    "watch": "Fit is real but with load — hold the M30 outcomes tight, defer stretch scope to M60.",
    "nominal": "Standard ramp cadence — manager can trust the plan, watch weekly.",
    "strong": "High-fit hire — accelerate scope handoff, put them on an owner track by M60.",
}

# ─────────────────── skill category map ───────────────────

SkillCategory = Literal["language", "frontend", "backend", "data", "infra", "ml", "cross"]

SKILL_CATEGORY: dict[str, SkillCategory] = {
    "react": "frontend", "next.js": "frontend", "vue": "frontend",
    "svelte": "frontend", "angular": "frontend", "tailwind": "frontend",
    "css": "frontend", "html": "frontend", "sass": "frontend",
    "fastapi": "backend", "flask": "backend", "django": "backend",
    "express": "backend", "nest.js": "backend", "spring": "backend",
    "node.js": "backend",
    "typescript": "language", "javascript": "language", "python": "language",
    "go": "language", "rust": "language", "java": "language",
    "kotlin": "language", "swift": "language",
    "postgres": "data", "mysql": "data", "mongodb": "data",
    "redis": "data", "kafka": "data", "rabbitmq": "data",
    "prisma": "data", "sqlalchemy": "data", "pandas": "data", "numpy": "data",
    "aws": "infra", "gcp": "infra", "azure": "infra",
    "docker": "infra", "kubernetes": "infra", "terraform": "infra",
    "pytorch": "ml", "tensorflow": "ml", "scikit-learn": "ml",
    "ml": "ml", "nlp": "ml", "llm": "ml",
    "graphql": "cross", "rest": "cross", "grpc": "cross",
    "cypress": "cross", "jest": "cross", "playwright": "cross", "pytest": "cross",
}


def skill_category(skill: str) -> SkillCategory:
    return SKILL_CATEGORY.get(skill, "cross")


CATEGORY_LABEL: dict[SkillCategory, str] = {
    "language": "Language",
    "frontend": "Frontend",
    "backend": "Backend",
    "data": "Data systems",
    "infra": "Cloud & infra",
    "ml": "ML / AI",
    "cross": "Cross-cutting",
}

CATEGORY_HEX: dict[SkillCategory, str] = {
    "language": "#a78bfa",
    "frontend": "#f472b6",
    "backend": "#38bdf8",
    "data": "#fbbf24",
    "infra": "#818cf8",
    "ml": "#22d3ee",
    "cross": "#94a3b8",
}

# ─────────────────── learning resource templates ───────────────────

_LearningResource = dict[str, Any]  # {title, kind, budgetHours, why}


def _r(title: str, kind: str, budget: int, why: str) -> _LearningResource:
    return {"title": title, "kind": kind, "budgetHours": budget, "why": why}


LEARNING: dict[str, list[_LearningResource]] = {
    "react": [
        _r("Read: reactive rendering model in the React docs (Rendering + Effects)", "read", 2,
           "ground truth for why `useEffect` fires when it fires"),
        _r("Pair: rebuild the team's two most-touched components with a mentor", "pair", 4,
           "catch our house patterns (data fetching, error boundaries)"),
        _r("Build: profile & fix a slow list in our app with React Profiler", "build", 3,
           "own perf on day 1, not day 30"),
    ],
    "next.js": [
        _r("Read: App Router routing + caching + server components", "read", 3,
           "server/client split is our single biggest source of bugs"),
        _r("Read_repo: `app/` directory — trace one request end to end", "read_repo", 2,
           "RSC boundaries live where the seams live"),
        _r("Build: add a new page + server action + revalidateTag flow", "build", 4,
           "prove the pattern lands"),
    ],
    "typescript": [
        _r("Read: TS handbook — narrowing, generics, mapped types", "read", 3,
           "we lean on discriminated unions everywhere"),
        _r("Build: convert one loose module to strict-mode + no `any`", "build", 3,
           "muscle memory for the type gymnastics we do"),
    ],
    "python": [
        _r("Read: `asyncio` docs (event loop, tasks, cancellation)", "read", 3,
           "our backend is async-first, cancel semantics matter"),
        _r("Build: write a tracing decorator that covers async + sync", "build", 3,
           "grounds you in what actually runs where"),
    ],
    "fastapi": [
        _r("Read: FastAPI dependencies + background tasks + lifespan", "read", 2,
           "our request-scoped session pattern lives here"),
        _r("Pair: walk a full request path — router → service → repo → DB", "pair", 3,
           "so you find *our* layering, not the docs' example"),
        _r("Build: add a new endpoint with validation, tests, and error shape", "build", 4,
           "first patch, small, shippable"),
    ],
    "postgres": [
        _r("Read: EXPLAIN ANALYZE — reading the plan", "read", 2,
           "query review is a house sport here"),
        _r("Read_repo: the migration folder — patterns for zero-downtime", "read_repo", 2,
           "we do these weekly, hard to unlearn wrong habits"),
        _r("Build: write a slow query, then fix it with an index", "build", 3,
           "closing the loop on the \"why\" of the plan"),
    ],
    "mysql": [
        _r("Read: InnoDB isolation levels + gap locks", "read", 2,
           "phantom-read bugs cost us a weekend last quarter"),
        _r("Build: reproduce a deadlock, then fix it", "build", 3,
           "the fix teaches the causal model"),
    ],
    "mongodb": [
        _r("Read: schema design patterns (embed vs reference)", "read", 2,
           "we mix both — knowing when matters"),
        _r("Build: model a nested doc + write an aggregation pipeline", "build", 3,
           "gets aggregation reflexes on day 1"),
    ],
    "redis": [
        _r("Read: expiration + pub/sub + streams overview", "read", 2,
           "we lean on all three, one team member per surface"),
        _r("Build: implement a small rate limiter with token bucket", "build", 2,
           "grounds you in atomic ops"),
    ],
    "kafka": [
        _r("Read: consumer groups + rebalance + at-least-once semantics", "read", 3,
           "idempotence is our contract with downstream"),
        _r("Build: write a consumer with manual commit + retry", "build", 4,
           "the mental model only sticks when you fail once"),
    ],
    "aws": [
        _r("Read: IAM policy structure + resource-based vs identity-based", "read", 2,
           "least-privilege is the most-broken instinct"),
        _r("Build: stand up a small VPC + Lambda + S3 with Terraform", "build", 4,
           "you inherit our patterns by running them"),
    ],
    "gcp": [
        _r("Read: IAM + service accounts + workload identity", "read", 2,
           "workload identity is the pattern in our house"),
        _r("Build: deploy a small Cloud Run + Pub/Sub pipeline", "build", 4,
           "the shape of our data plane"),
    ],
    "azure": [
        _r("Read: RBAC + managed identities", "read", 2,
           "managed identity is our default"),
        _r("Build: deploy an app service + storage acct + KV via Bicep", "build", 4,
           "the shape of our control plane"),
    ],
    "docker": [
        _r("Read: layer caching + multi-stage builds", "read", 2,
           "our CI budget lives in the Dockerfile"),
        _r("Build: shrink an image by half without breaking startup", "build", 2,
           "proves you can read a Dockerfile"),
    ],
    "kubernetes": [
        _r("Read: workloads (Deploy/StatefulSet/Job) + probes", "read", 3,
           "readiness/liveness contracts trip everyone once"),
        _r("Build: deploy a stateful app, then break a probe & fix it", "build", 4,
           "the pain memory is worth 100 pages of docs"),
    ],
    "terraform": [
        _r("Read: state file, backends, modules", "read", 2,
           "state is where operators fight each other"),
        _r("Build: import an existing resource into a module", "build", 3,
           "proves you can talk to the state file"),
    ],
    "graphql": [
        _r("Read: N+1 patterns + dataloader", "read", 2,
           "we ship with dataloaders on every resolver"),
        _r("Build: add a field + resolver + tests to our schema", "build", 3,
           "closes the loop on schema-first workflow"),
    ],
    "rest": [
        _r("Read: HTTP semantics + idempotency keys", "read", 2,
           "our retry contract lives on those keys"),
        _r("Build: add a versioned endpoint + contract tests", "build", 3,
           "contract tests are how we prevent regressions"),
    ],
    "ml": [
        _r("Read: our model card + eval harness", "read_repo", 2,
           "you inherit the metric before the model"),
        _r("Build: run the eval harness end-to-end and swap one baseline", "build", 4,
           "muscle memory for what \"improved\" means"),
    ],
    "llm": [
        _r("Read: our prompt registry + eval JSONL", "read_repo", 2,
           "prompts live in git; edits go through PR"),
        _r("Build: add a new prompt + eval case + regression check", "build", 3,
           "first patch, safe, shippable"),
    ],
}

CATEGORY_RUNG: dict[SkillCategory, list[_LearningResource]] = {
    "language": [
        _r("Read: language spec section that covers the ownership / typing model", "read", 3,
           "shortest path to writing idiomatic code"),
        _r("Build: port a small utility from your prior stack to ours", "build", 3,
           "transferring instincts is the whole task"),
    ],
    "frontend": [
        _r("Read: our design-system README + storybook", "read_repo", 2,
           "we compose, not restyle"),
        _r("Build: ship one componentised card in a real page", "build", 4,
           "proves you can read our styling contract"),
    ],
    "backend": [
        _r("Read: our service layout doc + boundary conventions", "read_repo", 2,
           "service seams are the hardest thing to unlearn"),
        _r("Build: add a new endpoint with validation, tests, and error shape", "build", 4,
           "small, safe, teaches the shape"),
    ],
    "data": [
        _r("Read: our schema + migration patterns", "read_repo", 2,
           "we do zero-downtime migrations weekly"),
        _r("Build: write a slow query, fix with an index, benchmark", "build", 3,
           "closes the loop on the \"why\""),
    ],
    "infra": [
        _r("Read: our infra README + on-call runbook", "read_repo", 3,
           "you inherit our patterns by seeing them"),
        _r("Build: shadow one deploy and one rollback in staging", "pair", 4,
           "the muscle memory for the button"),
    ],
    "ml": [
        _r("Read: our model card + eval harness", "read_repo", 2,
           "you inherit the metric before the model"),
        _r("Build: swap one baseline and re-run eval", "build", 4,
           "grounds you in what \"improved\" means"),
    ],
    "cross": [
        _r("Read: our engineering handbook + code-review guide", "read_repo", 2,
           "our review ritual is where mid-level engineers get made"),
        _r("Build: land one docs PR fixing something you tripped on", "build", 2,
           "first PR = smallest, highest-signal patch"),
    ],
}


def learning_rung(skill: str) -> list[_LearningResource]:
    rung = LEARNING.get(skill)
    if rung:
        return rung
    cat = skill_category(skill)
    return CATEGORY_RUNG[cat]


# ─────────────────── week theme sequence ───────────────────

WEEK_THEME_BY_WEEK: tuple[str, ...] = (
    "Land: environment, buddies, calendar",
    "Trace: read one request end to end",
    "Ship: first small PR under supervision",
    "Read: onboarding docs + on-call ramp",
    "Own: pick up first small ticket",
    "Extend: touch a new service",
    "Review: give first code-review",
    "Design: sketch a feature, walk the RFC",
    "Deliver: land a mid-sized feature",
    "Handoff: rotate on-call under mentorship",
    "Lead: run one design review",
    "Compress: retro + own one KPI dial",
    "Steady state: 90-day self-review",
)


def week_window(week: int) -> WindowLabel:
    if week <= 4:
        return "m30"
    if week <= 8:
        return "m60"
    return "m90"


# ─────────────────── helpers ───────────────────

def _clamp(x: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, x))


def _round1(x: float) -> float:
    return round(x * 10) / 10


def coerce_seniority(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    k = s.lower()
    if k in SENIORITY_RANK:
        return k
    return None


def seniority_factor(wanted: Optional[str], candidate: Optional[str]) -> float:
    if not wanted or not candidate:
        return 0.85
    w = SENIORITY_RANK[wanted]
    c = SENIORITY_RANK[candidate]
    diff = c - w
    if diff == 0:
        return 1.00
    if diff == 1:
        return 0.85
    if diff == -1:
        return 0.75
    return 0.55


# ─────────────────── input dataclasses ───────────────────

@dataclass
class LoopSignalIn:
    """Optional distilled interview signal supplied by the client.

    If the client can pass a full InterviewRecord (rubric + stages) we
    prefer that so we can recompute the composite ourselves. Otherwise
    they can hand us `strengths` and `weaknesses` directly.
    """
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    loop_composite: Optional[int] = None


@dataclass
class InterviewRubricDim:
    key: str
    label: str
    description: str = ""
    weight: float = 0.0
    source: str = "skill"


@dataclass
class InterviewStageIn:
    stage: str
    status: str = "planned"
    scores: list[dict[str, Any]] = field(default_factory=list)
    signals: list[dict[str, Any]] = field(default_factory=list)
    notes: Optional[str] = None


@dataclass
class InterviewRecordIn:
    rubric: list[InterviewRubricDim]
    stages: list[InterviewStageIn]


@dataclass
class RampInput:
    role_id: str
    candidate_id: int
    plan: QueryPlan
    candidate: dict[str, Any]
    interview: Optional[InterviewRecordIn] = None
    loop_signal: Optional[LoopSignalIn] = None
    start_at: int = 0
    stretch_up: bool = False


# ─────────────────── loop signal harvest ───────────────────

def harvest_loop_signal(
    record: Optional[InterviewRecordIn],
    fallback: Optional[LoopSignalIn],
) -> LoopSignalIn:
    if record is None:
        return fallback or LoopSignalIn()
    latest: dict[str, Optional[int]] = {d.key: None for d in record.rubric}
    for stage in record.stages:
        for score in stage.scores:
            r = score.get("rating")
            if r is not None:
                latest[score["key"]] = int(r)
    strengths: list[str] = []
    weaknesses: list[str] = []
    for k, v in latest.items():
        if v is None:
            continue
        if v >= 4:
            strengths.append(k)
        elif v <= 2:
            weaknesses.append(k)
    strengths.sort()
    weaknesses.sort()

    rubric_dims = [
        RubricDim(
            key=d.key, label=d.label, description=d.description,
            weight=d.weight, source=d.source,
        )
        for d in record.rubric
    ]
    stages_records = [
        StageRecord(
            stage=st.stage, status=st.status,
            scores=list(st.scores), signals=list(st.signals),
            notes=st.notes,
        )
        for st in record.stages
    ]
    summary = summarise(rubric_dims, stages_records)
    loop_composite = summary.composite if summary.rated_count > 0 else None
    return LoopSignalIn(strengths=strengths, weaknesses=weaknesses, loop_composite=loop_composite)


# ─────────────────── skill gaps ───────────────────

@dataclass
class SkillGap:
    skill: str
    category: SkillCategory
    target_hours: int
    rung: list[_LearningResource]
    window: WindowLabel


def synthesise_gaps(missing: list[str]) -> list[SkillGap]:
    out: list[SkillGap] = []
    seen: set[str] = set()
    ordered_uniq = [s for s in missing if not (s in seen or seen.add(s))]
    for i, skill in enumerate(ordered_uniq):
        cat = skill_category(skill)
        base_hours = SKILL_STUDY_HOURS[cat]
        rung = learning_rung(skill)
        window: WindowLabel = "m30" if i < 2 else "m60" if i < 4 else "m90"
        out.append(SkillGap(skill=skill, category=cat, target_hours=base_hours, rung=rung, window=window))
    return out


# ─────────────────── milestones ───────────────────

@dataclass
class Milestone:
    window: WindowLabel
    title: str
    outcomes: list[str]
    focus: list[str]
    meetings: int
    week_range: tuple[int, int]


def milestones_for(
    plan: QueryPlan,
    candidate: dict[str, Any],
    gaps: list[SkillGap],
    loop: LoopSignalIn,
    seniority: Optional[str],
) -> list[Milestone]:
    skills_head = plan.skills[:3]
    primary = skills_head[0] if skills_head else "the stack"
    secondary = skills_head[1] if len(skills_head) > 1 else "the codebase"
    tertiary = skills_head[2] if len(skills_head) > 2 else "the team"
    strongest_loop = loop.strengths[0] if loop.strengths else None
    gap_count = len(gaps)

    m30_gaps = [g.skill for g in gaps if g.window == "m30"]
    m60_gaps = [g.skill for g in gaps if g.window == "m60"]
    m90_gaps = [g.skill for g in gaps if g.window == "m90"]

    m30 = Milestone(
        window="m30",
        title=WINDOW_TITLE["m30"],
        week_range=(1, 4),
        meetings=MEETING_BUDGET_PER_WINDOW["m30"],
        focus=(skills_head + m30_gaps)[:4],
        outcomes=[
            "Land: dev env + docs + calendar + buddies signed off by end of week 1",
            f"Trace one request end-to-end through {primary} → {secondary} and write a public note",
            "Ship first PR (docs fix or small refactor) with two reviewers signing off",
            (
                f"Complete study ladder for {' + '.join(m30_gaps[:2])}"
                if m30_gaps
                else "Present the on-call runbook back to the mentor in own words"
            ),
        ],
    )

    m60_focus = (skills_head + m60_gaps + ([strongest_loop] if strongest_loop else []))
    m60 = Milestone(
        window="m60",
        title=WINDOW_TITLE["m60"],
        week_range=(5, 8),
        meetings=MEETING_BUDGET_PER_WINDOW["m60"],
        focus=[x for x in m60_focus if x][:4],
        outcomes=[
            f"Own and land a first mid-sized ticket in {secondary} with a mentor doing code-review",
            "Give first code-review on someone else's PR (comment on design, not style)",
            (
                f"Draft a small RFC for a scoped change to {tertiary} and get one round of feedback"
                if seniority and SENIORITY_RANK[seniority] >= 3
                else "Pair with mentor on one on-call rotation (secondary responder)"
            ),
            (
                f"Close remaining {gap_count - 2} skill gap(s) with hands-on build tasks"
                if gap_count > 2
                else "Take secondary ownership of one existing feature dial (metric or SLA)"
            ),
        ],
    )

    m90 = Milestone(
        window="m90",
        title=WINDOW_TITLE["m90"],
        week_range=(9, 13),
        meetings=MEETING_BUDGET_PER_WINDOW["m90"],
        focus=(skills_head + m90_gaps)[:4],
        outcomes=[
            "Lead one design review or RFC for a feature landing in the next quarter",
            "Land a mid- to large-sized feature end-to-end (design → ship → measure)",
            (
                "Take primary ownership of a metric dial and drive one measurable move"
                if seniority and SENIORITY_RANK[seniority] >= 3
                else "Rotate to primary on-call responder for a week with mentor shadow"
            ),
            "Write a 90-day self-review + retro; identify 2 things to do differently next quarter",
        ],
    )
    return [m30, m60, m90]


# ─────────────────── weekly plan ───────────────────

@dataclass
class WeekPlan:
    week: int
    window: WindowLabel
    theme: str
    objectives: list[str]
    activities: list[str]
    deliverables: list[str]
    meetings: int
    hours_study: float
    hours_shipping: float
    spotlight_skill: Optional[str] = None


def _objectives_for_week(
    week: int,
    skills_head: list[str],
    gap_pool: list[SkillGap],
    loop: LoopSignalIn,
) -> list[str]:
    first = skills_head[0] if skills_head else "the stack"
    gap = gap_pool[week % max(len(gap_pool), 1)].skill if gap_pool else None
    if week == 1:
        return [
            "Complete dev-env setup, access, and calendar",
            "Meet buddy + mentor + manager 1:1 by EOW",
            "Ship a \"hello world\" PR (docs typo counts)",
        ]
    if week == 2:
        return [
            f"Trace one full user request through {first}",
            (f"Start ladder for {gap} (read section)" if gap else "Read on-call runbook end to end"),
            "Attend all team rituals as observer",
        ]
    if week == 3:
        return [
            "Pick up a first small ticket (< 1 day of shipping work)",
            (f"Ladder for {gap} — pair with mentor" if gap else "Shadow one on-call primary"),
            "Give first thumbs-up on a peer's PR",
        ]
    if week == 4:
        return [
            "Land the small ticket, close 30-day check-in",
            (f"Deliberate practice on: {loop.weaknesses[0]}" if loop.weaknesses else "Recap 30d learnings in a public note"),
            "Confirm 60-day scope with manager",
        ]
    if week == 5:
        return [
            "Take first mid-sized ticket (2–3 days)",
            (f"Build task for {gap}" if gap else "Design-review a peer's RFC"),
            "Attend design review, ask one question",
        ]
    if week == 6:
        return [
            "Ship the mid-sized ticket",
            (f"Close ladder for {gap}" if gap else "Pick one metric dial to shadow"),
            "Give a real code-review (not just approve)",
        ]
    if week == 7:
        return [
            "Take secondary on-call rotation",
            "Draft an RFC or design sketch",
            "Present one lesson to the team (15 minutes)",
        ]
    if week == 8:
        return [
            "Close 60-day check-in",
            "Own one small feature dial (metric or SLA)",
            "Retro: what to change for M90",
        ]
    if week == 9:
        return [
            "Start the M90 anchor feature (design phase)",
            "Rotate on-call primary with shadow",
            "First 1:1 skip-level",
        ]
    if week == 10:
        return [
            "Continue anchor feature (build phase)",
            "Lead one design review",
            "Handoff one earlier surface to next-onboarder",
        ]
    if week == 11:
        return [
            "Ship anchor feature to staging",
            "Own the roll-out plan for the feature",
            "Retro on one thing that broke early ramp",
        ]
    if week == 12:
        return [
            "Ship anchor feature to production",
            "Take primary ownership of the metric dial",
            "Write 90-day self-review",
        ]
    if week == 13:
        return [
            "Close 90-day check-in with manager",
            "Present retro to team + manager",
            "Set Q+1 goals with manager",
        ]
    return ["Sync with mentor", "Land pending work"]


def _activities_for_week(week: int, spotlight: Optional[str], loop: LoopSignalIn) -> list[str]:
    s = spotlight or "the primary stack"
    out: list[str] = []
    if week <= 2:
        out.append("Read: architecture doc + folder tour with buddy")
        out.append(f"Pair: one 2-hour session on {s} with mentor")
        out.append("Build: fork the repo, run tests locally, break one on purpose")
    elif week <= 4:
        out.append("Read: on-call runbook + last 4 incident postmortems")
        out.append("Ship: land the \"first PR\" and the \"first small ticket\"")
        out.append("Shadow: attend the on-call rotation as observer")
    elif week <= 6:
        out.append(f"Build: complete build-task from {s} ladder")
        out.append("Review: post one substantive design comment on a peer PR")
        out.append("Write: 60d note — what surprised you, what you'd change")
    elif week <= 8:
        out.append("Own: draft an RFC on a scoped change")
        out.append("Rotate: secondary on-call for one week")
        if loop.weaknesses:
            out.append(f"Practice: deliberate work on {loop.weaknesses[0]}")
        else:
            out.append("Teach: 15-min lesson on something you now know")
    elif week <= 10:
        out.append("Design: RFC review for anchor feature")
        out.append("Build: implement the anchor feature")
        out.append("Handoff: pair with next new-hire on their week-1")
    elif week <= 12:
        out.append("Ship: stage → prod rollout with feature flag")
        out.append("Measure: watch the metric dial for 48h post-launch")
        out.append("Retro: write and share the retro doc")
    else:
        out.append("Present: 90-day retro + Q+1 plan")
        out.append("Ceremony: skip-level 1:1 to close ramp")
        out.append("Reset: switch to team-standard cadence")
    return out


def _deliverables_for_week(week: int) -> list[str]:
    table = {
        1: ["Signed-off dev env + first PR merged"],
        2: ["Public trace note for one request path"],
        3: ["First small ticket landed"],
        4: ["30d check-in signed by manager"],
        5: ["First code review with substantive feedback"],
        6: ["Mid-sized ticket landed", "Ladder close-out note"],
        7: ["RFC draft in the repo", "On-call shadow signed off"],
        8: ["60d check-in signed by manager"],
        9: ["RFC review meeting on calendar"],
        10: ["Anchor feature in review"],
        11: ["Anchor feature in staging"],
        12: ["Anchor feature in production"],
        13: ["90d self-review + retro doc"],
    }
    return table.get(week, ["—"])


def build_weeks(
    plan: QueryPlan,
    gaps: list[SkillGap],
    loop: LoopSignalIn,
    seniority: Optional[str],
    stretch: bool,
) -> list[WeekPlan]:
    study_mult = SENIORITY_STUDY_MULT.get(seniority or "mid", 1.0)
    stretch_add = 4 if stretch else 0
    skills_head = plan.skills[:3]
    gap_by_window = {
        "m30": [g for g in gaps if g.window == "m30"],
        "m60": [g for g in gaps if g.window == "m60"],
        "m90": [g for g in gaps if g.window == "m90"],
    }
    weeks: list[WeekPlan] = []
    for w in range(1, RAMP_WEEKS + 1):
        window = week_window(w)
        budget = MEETING_BUDGET_PER_WINDOW[window]
        if window == "m30":
            pos = (w - 1) / 3
        elif window == "m60":
            pos = (w - 5) / 3
        else:
            pos = (w - 9) / 4
        meetings = round(budget - pos * (budget * 0.35))
        gap_pool = gap_by_window[window]
        spotlight = None
        if gap_pool:
            spotlight = gap_pool[w % len(gap_pool)].skill
        theme = WEEK_THEME_BY_WEEK[w - 1]
        base_study = 16 if window == "m30" else 10 if window == "m60" else 6
        hours_study = _round1(_clamp((base_study + stretch_add) * study_mult, 3, 28))
        hours_shipping = _round1(_clamp(WORK_DAYS_PER_WEEK * HOURS_PER_DAY - hours_study - meetings, 6, 40))

        objectives = _objectives_for_week(w, skills_head, gap_pool, loop)
        activities = _activities_for_week(w, spotlight, loop)
        deliverables = _deliverables_for_week(w)

        weeks.append(WeekPlan(
            week=w, window=window, theme=theme,
            objectives=objectives, activities=activities, deliverables=deliverables,
            meetings=meetings, hours_study=hours_study, hours_shipping=hours_shipping,
            spotlight_skill=spotlight,
        ))
    return weeks


# ─────────────────── buddies ───────────────────

@dataclass
class BuddySlot:
    role: str
    focus: str
    hours_per_week: float
    windows: list[WindowLabel]
    why: str


def build_buddies(plan: QueryPlan, seniority: Optional[str], stretch: bool) -> list[BuddySlot]:
    primary = plan.skills[0] if plan.skills else "the stack"
    secondary = plan.skills[1] if len(plan.skills) > 1 else "the codebase"
    buddy_hours = 4 if (seniority and SENIORITY_RANK[seniority] <= 1) else 2
    mentor_hours = 4 if stretch else 3
    return [
        BuddySlot(
            role="buddy",
            focus="Day-to-day questions, environment, team norms",
            hours_per_week=buddy_hours,
            windows=["m30"],
            why="Cuts the \"is it dumb to ask?\" hesitation in the first two weeks",
        ),
        BuddySlot(
            role="mentor",
            focus=f"Technical depth in {primary}; pairs on hard PRs",
            hours_per_week=mentor_hours,
            windows=["m30", "m60", "m90"],
            why="Owns the technical calibration and code-review pattern",
        ),
        BuddySlot(
            role="skip_level",
            focus="Career direction, blockers not visible to the manager",
            hours_per_week=1,
            windows=["m60", "m90"],
            why="The one relationship a new hire can't self-schedule but always needs",
        ),
        BuddySlot(
            role="on_call_pair",
            focus=f"Shadow primary responder, then pair as secondary on {secondary}",
            hours_per_week=2,
            windows=["m60", "m90"],
            why="On-call is the fastest reality-check on the mental model",
        ),
    ]


# ─────────────────── cadence ───────────────────

@dataclass
class CadenceItem:
    ritual: str
    frequency: str
    window: list[WindowLabel]
    minutes: int
    purpose: str


def build_cadence(seniority: Optional[str]) -> list[CadenceItem]:
    is_senior = bool(seniority and SENIORITY_RANK[seniority] >= 3)
    return [
        CadenceItem(
            ritual="1:1 with manager",
            frequency="Daily in week 1 → 3×/wk in M30 → weekly through M90",
            window=["m30", "m60", "m90"],
            minutes=30,
            purpose="Front-loads blockers, protects manager time later",
        ),
        CadenceItem(
            ritual="Buddy sync",
            frequency="3×/wk in M30, then optional",
            window=["m30"],
            minutes=20,
            purpose="Cuts small-friction cost in the first month",
        ),
        CadenceItem(
            ritual="Mentor pair session",
            frequency="1× 2h/wk in M30 · 1× 1h/wk in M60+M90",
            window=["m30", "m60", "m90"],
            minutes=60,
            purpose="Technical calibration + code-review pattern",
        ),
        CadenceItem(
            ritual="Skip-level",
            frequency="Bi-weekly in M60, monthly in M90",
            window=["m60", "m90"],
            minutes=30,
            purpose="Catches things a manager 1:1 won't surface",
        ),
        CadenceItem(
            ritual="Team standup",
            frequency="Team default cadence",
            window=["m30", "m60", "m90"],
            minutes=15,
            purpose="Baseline visibility on team work",
        ),
        CadenceItem(
            ritual="RFC review" if is_senior else "Design review",
            frequency=("Owned in M60" if is_senior else "Attended in M30, co-drives in M90"),
            window=(["m60", "m90"] if is_senior else ["m30", "m60", "m90"]),
            minutes=60,
            purpose=("Anchor for early scope handoff" if is_senior else "Learn our design bar by proximity"),
        ),
        CadenceItem(
            ritual="On-call rotation",
            frequency="Shadow in M30, secondary in M60, primary in M90",
            window=["m30", "m60", "m90"],
            minutes=0,
            purpose="Fastest reality-check on the operational model",
        ),
    ]


# ─────────────────── watchpoints ───────────────────

@dataclass
class Watchpoint:
    week: int
    category: str
    signal: str
    action: str


def build_watchpoints(
    gaps: list[SkillGap],
    loop: LoopSignalIn,
    seniority: Optional[str],
    match_score: int,
) -> list[Watchpoint]:
    out: list[Watchpoint] = []
    out.append(Watchpoint(1, "engagement",
                          "Buddy has not been engaged (no message in Slack)",
                          "Ping the buddy directly, hold a 15-min intro yourself"))
    out.append(Watchpoint(2, "progress",
                          "No PR opened by EOW-2 (not even docs)",
                          "Sit with them to unblock the environment or scope"))
    if len(gaps) >= 2:
        out.append(Watchpoint(
            3, "load",
            f"Study progress on {gaps[0].skill} + {gaps[1].skill} is < 50% of ladder",
            "Cut a ticket, protect study time on the calendar",
        ))
    if loop.weaknesses:
        out.append(Watchpoint(
            4, "progress",
            f"Weak loop dim ({loop.weaknesses[0]}) has not shown up in code-review notes",
            "Deliberately assign a task that surfaces that dim; observe",
        ))
    if match_score < 60:
        out.append(Watchpoint(
            5, "ownership",
            f"Composite match was {match_score} — thin fit; watch for hesitation on first ticket",
            "Rebalance the mid-sized ticket into two smaller ones",
        ))
    out.append(Watchpoint(6, "engagement",
                          "No code-review comments given on peer PRs",
                          "Pair with mentor on one review, then have them do the next solo"))
    out.append(Watchpoint(8, "progress",
                          "60d check-in slips more than 3 days",
                          "Absolute reset — cut everything else, run the check-in this week"))
    if seniority and SENIORITY_RANK[seniority] >= 3:
        out.append(Watchpoint(9, "ownership",
                              "No draft RFC by W9 for a senior+ hire",
                              "Nominate a scoped project, block a 4h RFC session"))
    out.append(Watchpoint(11, "load",
                          "Study/shipping ratio is still > 40% at W11",
                          "Move gap-closing to background; foreground shipping"))
    out.append(Watchpoint(12, "ownership",
                          "No metric dial owned; anchor feature not landed",
                          "Hold; extend M90 by 2 weeks; re-plan"))
    return out


# ─────────────────── readiness ───────────────────

@dataclass
class ReadinessComponents:
    match: int
    loop: int
    senior: int
    gaps: int


def readiness_score(
    match_score: int,
    loop_composite: Optional[int],
    sen_factor: float,
    matched_count: int,
    missing_count: int,
) -> tuple[int, ReadinessComponents]:
    match_n = _clamp(match_score / 100, 0, 1)
    loop_n = 0.5 if loop_composite is None else _clamp(loop_composite / 100, 0, 1)
    senior_n = _clamp(sen_factor, 0, 1)
    total = matched_count + missing_count
    gaps_n = matched_count / total if total > 0 else 0.7

    r = (
        match_n * READINESS_WEIGHTS["match"]
        + loop_n * READINESS_WEIGHTS["loop"]
        + senior_n * READINESS_WEIGHTS["senior"]
        + gaps_n * READINESS_WEIGHTS["gaps"]
    )
    scaled = round(_clamp(r, 0, 1) * 100)
    return scaled, ReadinessComponents(
        match=round(match_n * 100),
        loop=round(loop_n * 100),
        senior=round(senior_n * 100),
        gaps=round(gaps_n * 100),
    )


def readiness_tier(readiness: int) -> ReadinessTier:
    if readiness >= 82:
        return "strong"
    if readiness >= 65:
        return "nominal"
    if readiness >= 48:
        return "watch"
    return "guarded"


# ─────────────────── cost roll-up ───────────────────

@dataclass
class RampCost:
    candidate_study_hours: float
    candidate_shipping_hours: float
    mentor_hours: float
    buddy_hours: float
    total_onboarding_hours: float


def cost_rollup(weeks: list[WeekPlan], buddies: list[BuddySlot]) -> RampCost:
    candidate_study = sum(w.hours_study for w in weeks)
    candidate_ship = sum(w.hours_shipping for w in weeks)
    windows_weeks: dict[WindowLabel, int] = {"m30": 4, "m60": 4, "m90": 5}
    mentor_h = 0.0
    buddy_h = 0.0
    for b in buddies:
        active_weeks = sum(windows_weeks[w] for w in b.windows)
        h = active_weeks * b.hours_per_week
        if b.role == "mentor":
            mentor_h += h
        else:
            buddy_h += h
    total = candidate_study + candidate_ship + mentor_h + buddy_h
    return RampCost(
        candidate_study_hours=_round1(candidate_study),
        candidate_shipping_hours=_round1(candidate_ship),
        mentor_hours=_round1(mentor_h),
        buddy_hours=_round1(buddy_h),
        total_onboarding_hours=_round1(total),
    )


# ─────────────────── narrative ───────────────────

def make_narrative(
    inp: RampInput,
    readiness: int,
    tier: ReadinessTier,
    loop: LoopSignalIn,
    gaps: list[SkillGap],
    match_score: int,
    seniority: Optional[str],
) -> str:
    name = (inp.candidate.get("name") or "the hire").split()[0]
    primary = inp.plan.skills[0] if inp.plan.skills else "the stack"
    tier_blurb = READINESS_TIER_BLURB[tier]
    if not gaps:
        gap_phrase = "No named skill gap on paper"
    else:
        head = ", ".join(g.skill for g in gaps[:3])
        extra = f", +{len(gaps) - 3}" if len(gaps) > 3 else ""
        gap_phrase = f"Named gaps: {head}{extra}"
    if loop.loop_composite is None:
        loop_phrase = "no loop signal yet"
    else:
        strong = f", strongest dim: {loop.strengths[0]}" if loop.strengths else ""
        loop_phrase = f"loop composite {loop.loop_composite}/100{strong}"
    sen_phrase = f"{seniority} tier" if seniority else "tier unset"
    stretch_note = " (stretch role — level bump)" if inp.stretch_up else ""
    return (
        f"{name} · match {match_score}/100 on {primary} · {loop_phrase} · {sen_phrase}{stretch_note}. "
        f"{gap_phrase}. Readiness {readiness}/100 · {READINESS_TIER_LABEL[tier]} — {tier_blurb}"
    )


# ─────────────────── main entry ───────────────────

@dataclass
class RampSummary:
    input: dict[str, Any]
    health: dict[str, Any]
    loop: dict[str, Any]
    gaps: list[dict[str, Any]]
    milestones: list[dict[str, Any]]
    weeks: list[dict[str, Any]]
    buddies: list[dict[str, Any]]
    cadence: list[dict[str, Any]]
    watchpoints: list[dict[str, Any]]
    cost: dict[str, Any]
    cost_ratio: float
    narrative: str


def compose(inp: RampInput) -> RampSummary:
    plan_seniority = coerce_seniority(inp.plan.seniority)
    cand_role = inp.candidate.get("role", "")
    # Prefer plan seniority for the "wanted tier"; use candidate role text for
    # what the candidate is coming in as.
    cand_seniority_raw = coerce_seniority(
        _extract_seniority_from_text(cand_role) or _extract_seniority_from_text(inp.candidate.get("headline") or "")
    )
    effective_seniority = plan_seniority or cand_seniority_raw

    # Match — mirror of the frontend engine.
    match = match_candidate(inp.plan, inp.candidate)
    loop = harvest_loop_signal(inp.interview, inp.loop_signal)
    sen_factor = seniority_factor(plan_seniority, cand_seniority_raw or effective_seniority)

    gaps = synthesise_gaps(match.missing_skills)
    readiness, components = readiness_score(
        match.score,
        loop.loop_composite,
        sen_factor,
        len(match.matched_skills),
        len(match.missing_skills),
    )
    tier = readiness_tier(readiness)

    total_skills = len(match.matched_skills) + len(match.missing_skills)
    coverage_pct = round((len(match.matched_skills) / total_skills) * 100) if total_skills > 0 else 100

    stretch_score = round(_clamp(
        (1 - sen_factor) * 60 + (len(match.missing_skills) * 8) + (25 if inp.stretch_up else 0),
        0, 100,
    ))

    milestones = milestones_for(inp.plan, inp.candidate, gaps, loop, effective_seniority)
    weeks = build_weeks(inp.plan, gaps, loop, effective_seniority, inp.stretch_up)
    buddies = build_buddies(inp.plan, effective_seniority, inp.stretch_up)
    cadence = build_cadence(effective_seniority)
    watchpoints = build_watchpoints(gaps, loop, effective_seniority, match.score)
    cost = cost_rollup(weeks, buddies)

    total_cand = cost.candidate_study_hours + cost.candidate_shipping_hours
    cost_ratio = round((cost.candidate_study_hours / total_cand) * 1000) / 1000 if total_cand > 0 else 0.0

    meeting_load = round(_clamp(
        sum(w.meetings for w in weeks) / (RAMP_WEEKS * 8) * 100,
        0, 100,
    ))

    narrative = make_narrative(
        inp, readiness, tier, loop, gaps, match.score, effective_seniority,
    )

    return RampSummary(
        input={
            "roleId": inp.role_id,
            "candidateId": inp.candidate_id,
            "candidateName": inp.candidate.get("name"),
            "seniority": effective_seniority,
            "location": inp.candidate.get("location"),
            "stretchUp": inp.stretch_up,
            "startAt": inp.start_at,
        },
        health={
            "readiness": readiness,
            "tier": tier,
            "stretchScore": stretch_score,
            "coveragePct": coverage_pct,
            "loopComposite": loop.loop_composite,
            "meetingLoadIndex": meeting_load,
            "components": asdict(components),
        },
        loop={
            "strengths": loop.strengths,
            "weaknesses": loop.weaknesses,
            "loopComposite": loop.loop_composite,
        },
        gaps=[
            {
                "skill": g.skill,
                "category": g.category,
                "targetHours": g.target_hours,
                "rung": g.rung,
                "window": g.window,
            }
            for g in gaps
        ],
        milestones=[
            {
                "window": m.window,
                "title": m.title,
                "outcomes": m.outcomes,
                "focus": m.focus,
                "meetings": m.meetings,
                "weekRange": list(m.week_range),
            }
            for m in milestones
        ],
        weeks=[
            {
                "week": w.week,
                "window": w.window,
                "theme": w.theme,
                "objectives": w.objectives,
                "activities": w.activities,
                "deliverables": w.deliverables,
                "meetings": w.meetings,
                "hoursStudy": w.hours_study,
                "hoursShipping": w.hours_shipping,
                "spotlightSkill": w.spotlight_skill,
            }
            for w in weeks
        ],
        buddies=[
            {
                "role": b.role,
                "focus": b.focus,
                "hoursPerWeek": b.hours_per_week,
                "windows": b.windows,
                "why": b.why,
            }
            for b in buddies
        ],
        cadence=[
            {
                "ritual": c.ritual,
                "frequency": c.frequency,
                "window": c.window,
                "minutes": c.minutes,
                "purpose": c.purpose,
            }
            for c in cadence
        ],
        watchpoints=[asdict(w) for w in watchpoints],
        cost={
            "candidateStudyHours": cost.candidate_study_hours,
            "candidateShippingHours": cost.candidate_shipping_hours,
            "mentorHours": cost.mentor_hours,
            "buddyHours": cost.buddy_hours,
            "totalOnboardingHours": cost.total_onboarding_hours,
        },
        cost_ratio=cost_ratio,
        narrative=narrative,
    )


def _extract_seniority_from_text(text: str) -> Optional[str]:
    if not text:
        return None
    t = text.lower()
    for s in ("intern", "junior", "mid", "senior", "staff", "principal", "lead"):
        if s in t:
            return s
    return None


# ─────────────────── markdown export ───────────────────

def to_markdown(summary: RampSummary) -> str:
    lines: list[str] = []
    inp = summary.input
    h = summary.health

    name = inp.get("candidateName") or f"Candidate #{inp['candidateId']}"
    lines.append(f"# Ramp plan · {name}")
    lines.append("")
    lines.append(f"> {summary.narrative}")
    lines.append("")
    lines.append(
        f"**Readiness** {h['readiness']}/100 · **Tier** {READINESS_TIER_LABEL[h['tier']]} · "
        f"**Stretch** {h['stretchScore']}/100 · **Coverage** {h['coveragePct']}% · "
        f"**Meeting load** {h['meetingLoadIndex']}/100"
    )
    lines.append("")

    for m in summary.milestones:
        lines.append(f"## {m['title']}")
        lines.append(f"_Weeks {m['weekRange'][0]}–{m['weekRange'][1]} · {m['meetings']} meetings/wk_")
        lines.append("")
        lines.append("**Outcomes**")
        for o in m["outcomes"]:
            lines.append(f"- {o}")
        lines.append("")
        if m["focus"]:
            lines.append(f"**Focus**: {', '.join(m['focus'])}")
            lines.append("")

    lines.append("## Week-by-week")
    lines.append("")
    lines.append("| Week | Window | Theme | Objectives | Deliverable | Meetings | Study h | Ship h |")
    lines.append("|---:|---|---|---|---|---:|---:|---:|")
    for w in summary.weeks:
        objs = "<br>".join(f"• {o}" for o in w["objectives"][:2])
        deliv = w["deliverables"][0] if w["deliverables"] else "—"
        lines.append(
            f"| {w['week']} | {WINDOW_SHORT[w['window']]} | {w['theme']} | {objs} | {deliv} | "
            f"{w['meetings']} | {w['hoursStudy']} | {w['hoursShipping']} |"
        )
    lines.append("")

    if summary.gaps:
        lines.append("## Skill-gap ladders")
        lines.append("")
        for g in summary.gaps:
            lines.append(
                f"### {g['skill']} · {CATEGORY_LABEL[g['category']]} · "
                f"~{g['targetHours']}h · anchored in {WINDOW_SHORT[g['window']]}"
            )
            for r in g["rung"]:
                lines.append(
                    f"- **{r['kind']}** ({r['budgetHours']}h) — {r['title']}. *{r['why']}*"
                )
            lines.append("")

    lines.append("## Support graph")
    lines.append("")
    for b in summary.buddies:
        wins = " · ".join(WINDOW_SHORT[w] for w in b["windows"])
        lines.append(
            f"- **{b['role']}** — {b['focus']} _({b['hoursPerWeek']}h/wk in {wins})_. {b['why']}"
        )
    lines.append("")

    lines.append("## Meeting cadence")
    lines.append("")
    for c in summary.cadence:
        wins = " · ".join(WINDOW_SHORT[w] for w in c["window"])
        lines.append(
            f"- **{c['ritual']}** — {c['frequency']} _({c['minutes']} min, {wins})_. {c['purpose']}"
        )
    lines.append("")

    lines.append("## Watchpoints for the manager")
    lines.append("")
    lines.append("| W | Category | Signal | Action |")
    lines.append("|---:|---|---|---|")
    for w in summary.watchpoints:
        lines.append(f"| {w['week']} | {w['category']} | {w['signal']} | {w['action']} |")
    lines.append("")

    lines.append("## Onboarding cost")
    lines.append("")
    lines.append(f"- Candidate study: **{summary.cost['candidateStudyHours']}h**")
    lines.append(f"- Candidate shipping: **{summary.cost['candidateShippingHours']}h**")
    lines.append(f"- Mentor time: **{summary.cost['mentorHours']}h**")
    lines.append(f"- Buddy time: **{summary.cost['buddyHours']}h**")
    lines.append(
        f"- **Total: {summary.cost['totalOnboardingHours']}h** across 13 weeks · "
        f"study:ship {round(summary.cost_ratio * 100)}%"
    )
    lines.append("")
    return "\n".join(lines)


# ─────────────────── defaults surface ───────────────────

def defaults() -> dict[str, Any]:
    return {
        "RAMP_WEEKS": RAMP_WEEKS,
        "WINDOW_DAYS": list(WINDOW_DAYS),
        "WORK_DAYS_PER_WEEK": WORK_DAYS_PER_WEEK,
        "HOURS_PER_DAY": HOURS_PER_DAY,
        "READINESS_WEIGHTS": READINESS_WEIGHTS,
        "SKILL_STUDY_HOURS": SKILL_STUDY_HOURS,
        "MEETING_BUDGET_PER_WINDOW": MEETING_BUDGET_PER_WINDOW,
        "SENIORITY_STUDY_MULT": SENIORITY_STUDY_MULT,
        "WINDOW_TITLE": WINDOW_TITLE,
        "WINDOW_SHORT": WINDOW_SHORT,
        "WINDOW_HEX": WINDOW_HEX,
        "READINESS_TIER_LABEL": READINESS_TIER_LABEL,
        "READINESS_TIER_HEX": READINESS_TIER_HEX,
        "READINESS_TIER_BLURB": READINESS_TIER_BLURB,
        "CATEGORY_LABEL": CATEGORY_LABEL,
        "CATEGORY_HEX": CATEGORY_HEX,
        "WEEK_THEME_BY_WEEK": list(WEEK_THEME_BY_WEEK),
    }


def summary_as_dict(s: RampSummary) -> dict[str, Any]:
    return {
        "input": s.input,
        "health": s.health,
        "loop": s.loop,
        "gaps": s.gaps,
        "milestones": s.milestones,
        "weeks": s.weeks,
        "buddies": s.buddies,
        "cadence": s.cadence,
        "watchpoints": s.watchpoints,
        "cost": s.cost,
        "cost_ratio": s.cost_ratio,
        "narrative": s.narrative,
    }
