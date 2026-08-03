# Credicrew

Credicrew is a talent-discovery tool that doesn't stop at "here's a ranked
list." It runs the **whole hiring loop**: parse a JD, get an explainable
shortlist, track candidates through statuses, send a tailored outreach
email, **run the interview** with a JD-tailored prep kit and a weighted
scorecard, **decide** in a calibrated comparison studio that ranks the
entire pool, **close** in an Offer Studio that benchmarks comp against
the market, simulates the candidate's accept-probability live, and ships
a print-ready offer letter, **audits the offer for fairness** against the
team's accepted peer offers so a one-week sprint doesn't quietly torch six
months of pay-band discipline, rolls every role up into a
**Command Center** so a recruiter running ten reqs sees the whole portfolio
on one screen, **calibrates the panel** itself, surfacing which
interviewers are lenient or severe, how reliably the panel agrees, and
whether removing that bias changes who you'd hire, closes the loop *back
to the top of the funnel* with **Channel Studio**, the sourcing-intelligence
layer that scores every channel on quality, conversion, cost, and speed
— **forecasts the funnel itself** with **Forecast Studio**, a Monte-Carlo
simulator that answers the one question every hiring manager opens with:
*will I have a hire by the start date?*, **runs cadence on the
per-candidate layer** with **Cadence Studio** — every candidate&apos;s stage
age vs the stage SLA, who&apos;s about to fall off this week, and the
exponential-hazard exit forecast over the next 7 days, and now
**reactivates the silver-medalist pool** with **Revive** — the candidates
you already paid to source but passed on, re-scored against every other
open role with a 90-day recency-decay so the queue stays fresh and
sunk-cost talent never falls out of the funnel quietly, and now
**closes the entire loop with hindsight** through **Hindsight** — every
accepted offer becomes a tracked hire, the engine pairs each one with
its post-hire performance + tenure, and a Pearson-driven rubric tuner
tells you exactly which interview dims actually predicted who succeeded
— flags false positives the panel over-scored, false negatives it
under-scored, and writes a 50/50 evidence-and-intent reweighting of the
rubric so next quarter you're hiring on what worked, not what felt
right, and now **opens the graveyard with Verdict** — every candidate
sitting in a role's shortlist with status `passed` is re-scored,
categorised into a seven-cell rejection ontology in strict priority
order, rolled up into a `signalHealth` verdict on your JD spec (healthy
/ spec_leak / overfished / mixed), and the Refinement Advisor turns the
mix into deterministic JD tweaks — *"open the role to remote,"* *"move
Docker to nice-to-have,"* *"split into Senior + Staff variants"* —
each with a quantified `+N recoverable` impact chip and a confidence bar
so you know whether the reject pile is your JD or your pool, and now
**hands the interviewer their prep sheet** through **Brief** — the
60-second packet the calibrated rubric, the JD plan, and the
candidate's own profile fold into automatically: which dims THIS stage
should probe, how many minutes to spend on each, which candidate-specific
angles to test (missing skills, matched deep-dives, seniority stretch,
location fit, motivation, ownership), the 5 top-ranked questions from
the interview kit, the dims *already saturated* so the panel doesn't
double-probe, and the red flags to watch for — same input bytes → same
brief bytes, deterministic, printable, and Markdown-exportable, and now
**closes the last 25 minutes of the loop with Reference** — the
structured reference-check composer that turns every candidate claim
worth corroborating and every rubric flag worth probing into a
deterministic per-referee question sheet (manager · peer · report ·
skip-level, tier-aware mix), folds the referees' verdicts
(*corroborated / concerned / contradicted / no_signal*) back into a
score-shifted composite (–25..+15 pts, weighted by question priority),
and issues one of five terminal calls — *proceed / proceed with caveat /
reopen the loop / block offer / awaiting refs* — before the offer letter
ever goes out, and now **puts the whole hiring machine on one dial** with
**Compass** — a Loop Health Radar that scores the six upstream engines
(funnel, calibration, predictiveness, pay parity, rejection signal,
channel ROI) on a 0–100 axis each, composites them into a single number
your Head of Talent can glance at on a Monday morning, calls out the
weakest axis with a specific move to make, and links every tile back to
the surface that produced it — so the boss dashboard and the drill-down
share the same math, and now **puts a radar on the ghost problem itself**
with **Anchor** — every active candidate in the pipeline is scored on
six momentum axes (recency, reply cadence, reliability, stage pace,
sentiment, competing offers), inverted into a 0..100 risk score, mapped
through a stage-conditioned Bayesian ghost probability onto a five-rung
recovery ladder (hold · soft ping · warm re-engage · executive touch ·
concede & release), with a copy-paste nudge script pre-written for the
top driver, a half-life-in-days estimate for how long the momentum
lasts if left untouched, and a portfolio-wide ₹ exposure roll-up so the
Tuesday-morning question — *which candidates am I about to lose, and
what do I say now?* — has an answer before the second coffee, and now
**closes the loop back at the top** with **Spec** — the JD Pre-Flight
Auditor that runs eight independent lenses (inclusion, requirement
bloat, impossible-experience asks, comp reality, readability,
completeness, market TAM, buzzword fluff) against your draft, rolls
them into a single 0-100 spec-health score, highlights every biased
term / impossible ask / buzzword inline in the body, applies a
one-click rewrite that swaps `rockstar → senior engineer`, deletes
`world-class` and `synergy`, walks `12 years of Kubernetes` down to
`~10+ years of Kubernetes` with the birth-year math shown, stubs the
missing sections your JD forgot (Responsibilities · Team · Growth ·
Benefits · Comp), auto-appends a market-aligned comp band when yours
is missing, and forecasts the funnel that JD would produce (days to
hire · applicants per week · onsites per week · projected hires per
month · post-rewrite score delta) — so a JD never leaves for Discover
carrying signals that torch the pool downstream. All from a dark, fast,
single-page workspace.

The same scoring + email + interview + decision + offer logic runs in
the browser (for instant UI feedback) and on the FastAPI backend (for
programmatic / agentic use), so plans, drafts, composite scores, ranked
verdicts, and comp benchmarks are byte-for-byte identical wherever
they're generated.

---

## What's new — Spec (Day 102)

Every prior Credicrew surface starts from a JD and works forward: Discover
matches, Verdict explains the passes, Brief preps the panelist, Ramp
onboards the hire. Nothing looked at the JD itself *before* it hit the
funnel — and a broken JD torches the funnel silently. **Spec** (`/spec`)
is the pre-flight lens.

Paste a draft. Eight independent lenses run against it — inclusion,
requirement bloat, impossible-experience asks, comp reality, readability,
completeness, market TAM, buzzword fluff — and roll their per-lens
scores into a single 0-100 **spec-health score** (weighted average,
byte-identical between the browser and the FastAPI `POST /spec/audit`
endpoint). Alongside every hit sits a **rewrite proposal** the studio can
apply in one click: biased terms (`rockstar`, `young team`,
`digital native`, `native english`) auto-swap to inclusive replacements
with the reason inline; buzzwords (`world-class`, `synergy`,
`10x engineer`, `cutting-edge`) get deleted; **impossible asks** get
walked down (a call for `12 years of Kubernetes` when Kubernetes shipped
in 2014 rewrites to `~10+ years of Kubernetes` with the birth year
explained); **missing sections** (Responsibilities, Requirements, Team,
Stack, Comp, Location, Benefits, Growth, About) get stubbed with
market-ready boilerplate; a **missing comp band** appends the market
P25–P75 automatically. The audit also predicts the funnel that JD will
produce: views/day, apply-rate, expected onsites/week, days-to-hire,
projected hires/month, and — crucially — the **projected spec score if
you accept the rewrite** so you can see the delta before you commit.

Under the hood: `backend/app/services/spec.py` (~700 LOC pure-stdlib,
regex-driven) ships an `INCLUSION_TERMS` dictionary of 29 curated bias
patterns (each with severity, why, and replacement), a `FLUFF_TERMS`
list of 20 buzzword patterns, a `TECH_BIRTH_YEAR` map for 40+
technologies (React=2013, Kubernetes=2014, Rust=2015, Next.js=2016,
Bun=2022, Shadcn=2023…), a Flesch-Kincaid grade-level implementation
from scratch, a **10-section completeness rubric** (weighted
`critical/warn/info`), an INR-based comp market model (`MARKET_BASE_LPA`
per seniority × `HOT_SKILL_UPLIFT` per hot skill × `LOCATION_MULT`),
and a greedy rewrite compiler that applies fixes right-to-left so
offsets stay valid. `frontend/src/lib/spec.ts` (~700 LOC) mirrors every
constant and function so an offline audit in the studio matches the API
byte-for-byte. `POST /spec/audit` accepts `{title, body, must_haves,
nice_to_haves, seniority, location, comp_min_lpa, comp_max_lpa,
candidates}` and returns the same `{spec_score, tier, tier_label, lenses,
signals, counts, rewrite, funnel, projected_after_rewrite}` the studio
renders. `GET /spec/defaults` exposes every physics constant so an
external client can render the same score.

The `/spec` studio itself is a dark, dense workspace: a **spec-health
score ring** (color-graded by tier — Ship-ready · Ship with polish ·
Needs rework · Do not publish) sits next to a tier-blurb and the
post-rewrite projection; four **seed JDs** load from a dropdown (the
Rockstar JD, the Clean JD, the Underpriced JD, the Impossible-Years JD)
so you can watch every lens fire on the way to a score; the JD editor
carries title, seniority, location, comp band, and chip editors for
must-haves and nice-to-haves; a **live highlighted body** underlines
every biased term, impossible ask, and buzzword inline with tooltips;
an **8-lens grid** shows per-lens score, weight, and contribution with a
sparkline bar and top signals; a **signals stream** aggregates every
warning severity-first with the lens color as a left-border; a
**rewrite panel** carries a before/after diff with `-<from>` /
`+<to>` chips, the lens tag, and the reason for every applied edit; a
**funnel-forecast strip** shows the six KPIs the JD would produce in
production; the whole draft persists to `localStorage` and exports to
Markdown.

Every other Credicrew surface starts from a JD. Now Credicrew fixes the
JD too.

---

## Previous move — Ramp (Day 97)

Every prior Credicrew surface answers a *hiring* question. Match ranks
fit, Roles moves people through pipeline, Interview Kit runs the loop,
Decision Studio aggregates, Verdict explains why, Brief preps the
panelist, Offer benchmarks comp, Reference closes the last mile, Anchor
watches drop-off risk. Nothing answered the question the manager types
into a blank doc the morning the offer is signed:

> "OK — they said yes. What are they doing on day 1, week 2, month 3?"

**Ramp** (`/ramp`) is that blank doc, filled. Given the role's
`QueryPlan` + the candidate's profile + (optionally) their filled-in
`InterviewRecord`, it composes a deterministic **30 / 60 / 90-day
onboarding plan**:

- **Readiness score** — `0.35 · match + 0.30 · loop + 0.15 · seniority + 0.20 · gap-coverage`, tiered `Guarded` · `Watch` · `Nominal` · `Strong` with a tier-specific manager blurb.
- **Skill-gap ladders** — every missing plan-skill becomes a hand-authored 2–4-item curriculum (read → pair → build) anchored on the right window; the first two gaps land in M30, next two in M60, rest in M90. Fallback rungs by category (`frontend` · `backend` · `data` · `infra` · `ml` · `language` · `cross`) so any skill in the vocabulary gets a rung, not `[]`.
- **Milestones** — 3–4 measurable outcomes per window with focus keys picked from role skills + gap keys + strongest interview-dim signal, plus meetings-per-week budget.
- **Week-by-week timeline** — 13 rows across `Land / Trace / Ship / Read / Own / Extend / Review / Design / Deliver / Handoff / Lead / Compress / Steady-state`, each with 2–3 objectives, 3 activities, 1–2 deliverables, a meetings count that tapers within the window (M30 8 → M90 3), and a study/shipping hour split scaled by seniority (junior ×1.35, senior ×0.75) and +4h/wk on stretch roles.
- **Support graph** — buddy · mentor · skip-level · on-call pair, each with hours/week and active-window chips.
- **Meeting cadence** — 7 rituals (1:1, buddy sync, mentor pair, skip-level, standup, design/RFC review, on-call), frequency tuned by seniority.
- **Watchpoints** — one-line signals + next-move on named weeks (1, 2, 3, 4, 5, 6, 8, 9, 11, 12), only firing when the state that would trigger the signal is possible (e.g. senior+ RFC watchpoint only for senior/staff/lead/principal).
- **Cost roll-up** — total onboarding hours split candidate study / candidate shipping / mentor / buddy, plus a study:ship ratio.

Mirrored byte-for-byte in `backend/app/services/ramp.py` (`POST /ramp/compose`, `POST /ramp/markdown`, `GET /ramp/defaults`), so an agentic caller gets the same milestones, the same weeks, the same watchpoints, the same numbers.

## What's new — Anchor (Day 92)

Every other Credicrew surface answers *who should I hire?* — Match ranks
fit, Decision aggregates the loop, Offer benchmarks comp, Peer Parity
audits fairness, Compass rolls the whole shop up. **Anchor** answers the
question every recruiter opens their inbox with on a Tuesday morning:
*which of the people already in my pipeline are about to ghost me, and
what should I do about it in the next hour?*

That question is not paranoia — it is the single biggest waste in modern
hiring. A candidate you sourced, screened, and loved on the phone
disappears between the second and third interview because a competing
offer landed on Friday, calendar-tag slipped twice, and by the time
*"just circling back!"* hits their inbox they've already accepted. The
signals were there for a week. Nobody was looking at them together.

Anchor (`/anchor`) puts a radar on it. Given each active candidate + their
pipeline state + a signal packet (recency, cadence, reschedules,
sentiment, competing pipelines, external offer, note keyphrase), it
computes:

| # | Axis | Weight | What it measures |
|---|---|---|---|
| 1 | Recency | 0.25 | Days since last touch, +8 pts if the candidate replied last. Dies at 12 days of silence. |
| 2 | Reply cadence | 0.20 | Median hours to reply. Dies at 50h latency. |
| 3 | Reliability | 0.15 | Per-reschedule −15 pts, no-show −30. Floored at 20 so a messy calendar can't null-out reliable email. |
| 4 | Stage pace | 0.20 | Days in current stage vs the stage budget (`new` 4d · `outreach` 6d · `screening` 8d · `interview` 10d · `offer` 7d). Decays −6 pts per over-budget day. |
| 5 | Sentiment | 0.10 | Warm 90 · neutral 60 · cool 30, harvested from last-note keyphrase. |
| 6 | Competing offers | 0.10 | −25 pts per concurrent process (cap 3). |

**Momentum** = weighted mean, **risk** = `100 − momentum` (+15 if an
external offer is confirmed, ceiling 98). **Ghost probability** =
`σ(logit(prior_stage) + (risk − 50)/20)`, with stage priors
`{new:0.35 · outreach:0.30 · screening:0.22 · interview:0.15 · offer:0.10}`
— an offer-stage ghost is much rarer than a screening-stage drop, and
the risk score has to bend the prior, not replace it. **Half-life days**
= how long until momentum decays past the recover-floor (30) if untouched
— low-care candidates decay 2× faster (we watch them less).

Every candidate gets a **recovery tier** from the ladder — `hold` (< 25
risk) · `ping` (25) · `reengage` (45) · `exec` (65) · `release` (82) —
and a **copy-paste nudge script** tailored to `(tier × top driver)`. The
scripts are opinionated on tone: no *"I hope this email finds you well,"*
a specific ask, a concrete next-step commitment, and — for `release` — a
graceful close that hands the candidate off to Revive for future roles.

Rolled up: **at-risk queue** (risk ≥ 45), **critical queue** (`exec` +
`release`), a **salvage queue** ranked by
`care × (1 − ghost_probability) × 100` so the recruiter's next hour of
attention lands on the highest-recovery-value candidates first, a
**stage risk heatmap** showing which stages leak most, a **driver
histogram** showing which signal dominates the leak, and a portfolio
**₹ exposure at risk** — drafted-offer year-1 total cash × ghost
probability across the drift pool, split from a "pre-offer sunk cost"
line for candidates you've already spent time on but haven't drafted yet.

Signals are deterministic per `(candidateId, roleId, status)` for demo
state, so the same pipeline always produces the same board — swap in a
real message-log later and the engine won't move. Every physics constant
is inline in `frontend/src/lib/anchor.ts`; a byte-for-byte Python mirror
lives at `backend/app/services/anchor.py` served over `POST
/anchor/summary` / `POST /anchor/markdown` / `GET /anchor/defaults`.

---

## What's new — Compass (Day 87)

Every prior Credicrew surface answers a *local* question. Portfolio tells
you how one role is doing. Calibration tells you whether one panel is
noisy. Hindsight tells you whether the rubric predicted one quarter's
hires. Peer Parity tells you if one offer is drifting. Verdict tells you
whether one JD's rejection pile reads as JD tuning or as pool quality.
Sources tells you which channel is producing hires per rupee.

None of them answers the one question a Head of Talent opens their week
with: **is the whole hiring loop healthy — or is it quietly leaking
somewhere?**

**Compass** is that answer. Six axes, each already earned by an upstream
engine, each scored 0..100 by the same math the source surface already
publishes:

| # | Axis | Source engine | What it measures |
|---|---|---|---|
| 1 | Funnel | Portfolio | portfolioHealth, minus a stale-share penalty so ten dormant reqs don't hide behind one hot one |
| 2 | Calibration | Calibration Studio | ICC (de-biased) blended with cross-cell consensus, penalised per flagged rater |
| 3 | Predictiveness | Hindsight | Pearson(composite × performance) blended with hit-rate and (1−Brier), small-sample-penalised until n≥8 |
| 4 | Pay parity | Peer Parity | Inverted drift z-score (`100 − (drift / 3) · 100`), plus penalties for inversions and out-of-band dims |
| 5 | Signal | Verdict | signalHealth bucket, penalised outside the [35–65]% pass-share window and for funnel-waste over 60/100 |
| 6 | Channel | Sources | Volume-weighted ROI, blended with Shannon-entropy diversification, less a cost-per-offer penalty above ₹500k |

The **composite** is a weighted mean over axes with data — a fresh
workspace with no hires won't crash to 20/100 just because Hindsight is
empty. **Weights:** funnel 20 · calibration 15 · predictiveness 15 ·
parity 10 · signal 15 · channel 10. **Band cut-offs:** 75+ strong ·
55+ stable · 35+ warning · else critical.

Every axis tile carries a one-sentence headline (*"panels are unreliable —
one rater is deciding it"* / *"pool is fished out — open new channels"*),
2-4 evidence bullets pulled straight from the source engine, and a deep
link back to the surface that produced the score. The **weakest** axis
gets called out with a specific recommended move; the **strongest** gets
a bragging-rights chip. A Markdown brief is one click away, so the whole
loop rolls up into a paste-able weekly update.

The engine lives in `frontend/src/lib/compass.ts` (~14 kB, pure functions
only). The page lives in `frontend/src/app/compass/page.tsx`. Both are
byte-for-byte mirrorable in `backend/app/services/compass.py` on the day
we need it.

---

## What's new — Reference (Day 82)

Every prior Credicrew surface answers a hiring question. Discover ranks
who to talk to. Roles moves them through pipeline. Interview Kit runs
the loop. Decision Studio aggregates the panel. Offer Studio benchmarks
comp. Peer Parity audits fairness. Brief hands the interviewer their
60-second prep sheet. What nothing has ever built is the *reference
call* — the last 25-minute conversation between "we like this candidate"
and "we send the offer letter." It is almost universally improvised:
whoever draws the short straw phones two names on Monday, freestyles
fifteen questions, and writes back a two-line note. Meanwhile the panel
already ranked ownership at 2/5 and nobody probes it on the ref call,
the candidate's headline claims *"Led team of 6 · Migrated production
Postgres to shard-per-tenant"* and no reference is ever asked to speak
to that specific claim, and the offer letter goes out anyway.

**Reference** (`/reference`) closes that gap. Given a role's
`QueryPlan`, a candidate, and (optionally) an `InterviewRecord`, it
produces a deterministic `ReferenceBundle`:

- **Claim harvest** — every corroboration-worthy assertion in the
  candidate profile, weighted by kind (`impact` and `leadership` at
  0.85, `seniority` at 0.80, `skill` and metric-numbers at 0.70,
  `panel_strength_note` at 0.60). Impact verbs (`led`, `migrated`,
  `shipped`, `architected`, `owned`, `drove`, ...) get snippet-extracted
  from headline / role, seniority tier is detected by keyword, numerical
  claims (`40%`, `3x`, `10M/s`) fire their own probe, and panel strength
  signals from the interview record become claim-checks the referee can
  either confirm or deflate.
- **Red-flag harvest** — every rubric dim the panel scored ≤ 2
  (severity `block`), ≤ 3 on a ≥ 10% weight dim (`concern`), ≤ 3 on a
  light-weight dim (`watch`), or never rated at all on a ≥ 10% weight
  dim (`gap`). Each flag carries the dim label, the panel's latest
  rating, and the stage it came from.
- **Reference slots** — tier-aware mix: `junior` → manager + peer,
  `mid` → manager + peer + peer, `senior` → manager + peer + report,
  `staff` → manager + peer + report + skip-level.
- **Per-slot question sheet** — 4–7 questions per referee, mixed
  deterministically: `delivery` anchor (always first, "describe one
  shipped project they clearly owned end-to-end"), `flag` probes
  prioritised by kind-affinity (manager gets ownership / delivery /
  scope; peer gets collaboration / communication / depth; report gets
  collaboration / ownership / feedback; skip-level gets scope /
  delivery / trajectory), `claim` probes tuned per (claim-kind, ref-kind)
  pair from a 24-cell text bank, then `growth` and `open` closers. Each
  question carries a priority score, minute allocation, and links back
  to the claim / flag it probes.
- **Minutes budget** — 3.5 min × question count, capped at 30 min per
  slot. Panels get ~24 minutes on 7-question sheets — realistic for a
  real reference call.
- **Markdown export** — paste-into-doc reference sheet with the full
  headline, corpus hash, per-slot question stack, and claim / flag
  ledgers.

Once the calls happen and the responses come back, `POST
/reference/score` folds each verdict into a **score-shift** in
`(–25, +15)` weighted by question priority: `corroborated` adds
+1.0×priority, `no_signal` is a 0, `concerned` is −1.5×priority,
`contradicted` is −3.0×priority. Score-shift is clamped at both ends
so five bad refs don't tank a hire that interviewed 80/100, and five
great refs don't compensate for a *contradicted* leadership claim.

That folds into a **terminal verdict ladder** with five explicit rungs:

- **`proceed`** — shift ≥ +3 pts and nothing contradicted.
- **`proceed_with_caveat`** — shift in `[–3, +3)`, no confirmed hard
  flags. The offer goes out, but with the noted watch-item recorded
  in the offer memo.
- **`reopen`** — exactly one contradicted claim OR one confirmed
  hard flag OR shift in `[–12, –3)`. A single confirmed hard flag or
  contradicted claim *always* reopens the loop regardless of the shift
  arithmetic — the panel needs to re-check that specific angle before
  we send an offer.
- **`block`** — two or more contradicted claims / confirmed hard
  flags, or shift ≤ –12. Do not send the letter.
- **`pending`** — coverage < 15%. Not enough answers to decide yet.

Every verdict ships with a **headline sentence** ordered by
information density — shift first, claim outcomes second, flag
outcomes third, coverage last — and a **projected composite** =
`interview_composite + score_shift` clamped to `[0, 100]` so a hiring
manager sees exactly how much the ref calls moved the number.

The surface (`/reference`) opens on a verdict-tinted hero with a
projected-composite conic ring, tinted by verdict (`emerald` proceed,
`sky` caveat, `amber` reopen, `rose` block, `slate` pending) and a
5-tile metric strip (interview composite · score shift · projected
composite · slot count · time budget). Below that, one card per
reference slot — kind icon in a tinted ring (★ manager, ● peer, ↳
report, ↑ skip-level), intro one-liner, focus-dim chips, coverage
bar, then the question stack. Each question is a card carrying the
kind pill (`Delivery` / `Flag probe` / `Claim check` / `Growth` /
`Open`), a claim / flag chip if it links back to one, the priority
score, and a 5-button verdict picker that lights up in the picked
verdict's tone; picking anything but `pending` reveals a note textarea
that persists to `localStorage` per `roleId::candidateId` and flows
into the JSON export. A right-side rail carries a live **claim
status** panel (each claim tinted by `confirmed / contradicted /
concern / unknown` with per-verdict tick / warn / cross tallies), a
live **flag status** panel (same shape, plus severity ribbon), and an
**actions** panel (copy Markdown · copy JSON envelope · reset
responses).

Same input bytes → same bundle bytes. Corpus hash `sha256[:16]` over
`(role_id, candidate_id, tier, slot kinds, claim ids, flag dims)` so
two runs on the same data produce byte-identical output — verifiable
end-to-end. Mirrored 1:1 in `backend/app/services/reference.py` so
programmatic / agentic clients get identical bundles.

Four endpoints — `POST /reference/compose`, `POST /reference/score`,
`POST /reference/markdown`, `GET /reference/defaults` — mirrored
through the API. Engine: `credicrew-reference/1.0.0`. Envelope:
`credicrew.reference.v1`. Verification: FastAPI TestClient smoke
validates all four endpoints (200s + 422 on missing candidate +
`pending` verdict when coverage < 15%); a 12-question × 3-slot mixed
response set on the seed data lands `verdict=reopen, shift=+5.96,
projected_composite=66, coverage=100%, corpus_hash=aeb0445aae65d59c`,
byte-identical across runs. Frontend `tsc --noEmit` clean, `next
build` clean (`/reference` at 13.4 kB / 121 kB First Load).

---

## What's new — Brief (Day 77)

Every prior surface answers *who to interview.* Discover ranks the pool.
Roles moves them through the pipeline. Interview Kit builds a
JD-tailored rubric with a stage-aware question bank. Decision Studio
aggregates what came out. What nobody has ever built is the
60-second brief the interviewer actually opens the moment before the
call: what to probe, what to skip, which of THIS candidate's angles
pays into THIS stage's rubric gaps, and what red flags to watch for.

Prep is where interviews quietly die — most panelists open the calendar
invite five minutes before the call, skim the resume, and improvise.
The output is a call that re-tests dims another stage already saturated
and never probes the ones that matter. That's not an interviewer
problem; it's an artefact problem.

**Brief** (`/brief`) composes that artefact deterministically. It
takes the role's `plan`, the candidate profile, the target
`InterviewStage`, and any existing `InterviewRecord` and turns them
into a `credicrew.brief.v1` bundle with:

- **Focus this stage** — 4 rubric dims ranked by
  `weight × gap × (0.5 + stage-affinity)`, where `gap = 0` if the dim
  is already saturated, `0.4` if partial, `1.0` if open. Each focus
  dim carries a suggested minute allocation proportional to its
  priority against the stage's time budget (30m phone screen, 60m
  technical + system design, 45m behavioral).
- **Signals to probe** — up to six candidate-specific angles. Missing
  required skills fire `missing_skill` probes ("probe Redis
  familiarity — closest thing they've shipped"). Matched skills fire
  `matched_deepen` probes ("test depth vs. name-drop — hardest bug
  in Postgres"). Seniority-tier drift fires `seniority_scope`
  probes ("stretch check — Mid presenting for Senior"). Hybrid
  locations fire `location_fit`. Phone screens fall back to
  `motivation`; behaviorals always add an `ownership_probe` with a
  specific ask for a first-person shipped failure.
- **Questions to ask** — up to five items from the JD-tailored
  question bank, filtered to this stage, ranked
  `0.55 · focus-weight + 0.25 · stage-affinity + 0.20 · difficulty-fit`.
  Difficulty-fit sweet-spots at 1 for phone screens, 2 for
  behaviorals, 3 for technicals and system-design.
- **Skip — already covered** — dims saturated (rated ≥ 4) in prior
  stages. The panel doesn't burn budget re-probing them.
- **Warm-up hooks** — 2–3 personalisation lines drawn from the
  candidate's current title, tag focus, direct-stack-overlap, and
  city. Signal to the candidate you actually read their profile
  before dialling in.
- **Red flags** — enumerated: `low_match_score`,
  `missing_required_skill`, `seniority_mismatch`, `location_partial`,
  `key_dim_open` (high-weight dim still open), `thin_signal`,
  `no_prior_stages`. Each flag names the specific fact behind it
  ("Missing fastapi, postgres, redis — probe adjacency, not just
  presence").
- **Coverage strip** — every rubric dim rendered as a segment on a
  weight-proportional bar, coloured green / amber / rose for
  `covered / partial / open` — one glance tells the panelist how much
  signal the rubric already has.
- **Match breakdown** — the composite score with per-factor impact
  (baseline, skills, location, seniority) plus matched-skill and
  missing-skill chips so the interviewer walks in knowing exactly
  where the candidate looks strong vs. thin.
- **Two headline numbers**: **decision confidence** —
  `(covered-weight + 0.5 · partial-weight) / total-weight` — how close
  to a decidable rubric we already are; and **criticality** —
  `focus-weight × 0.7 + score-lever + (100 − decision) / 400`, where
  `score-lever` steps 0.35 → 0.20 → 0.10 as the composite crosses
  60 / 75. Criticality tells the panelist how much *this* stage
  matters for the ultimate call.

Composition is deterministic — same input bytes produce the same
brief bytes — with no LLM anywhere in the loop. The whole engine ships
in the browser (`frontend/src/lib/brief.ts`) and is mirrored
byte-for-byte on the backend (`backend/app/services/brief.py`), with
three new endpoints under `/brief`:

- `POST /brief/compose` — `{role, candidate, stage, interview?}` →
  `BriefBundle`
- `POST /brief/markdown` — same input → a printable Markdown packet
- `GET /brief/defaults` — physics constants + palettes + stage
  affinities so the UI stays calibrated without hard-coding numbers

Sample:

```bash
curl -s -X POST http://localhost:8000/brief/compose \
  -H 'Content-Type: application/json' \
  -d '{
    "role": {"id": "r_demo", "name": "Senior Backend",
             "plan": {"text": "Senior FastAPI + Postgres in Bengaluru",
                      "skills": ["fastapi","postgres","redis","python","docker"],
                      "location": "bengaluru", "seniority": "senior"}},
    "candidate": {"id": 4, "name": "Vikram Iyer",
                  "role": "Senior Backend Engineer", "location": "Bengaluru",
                  "tags": ["fastapi","postgres","docker"],
                  "headline": "3M-user fintech ETL"},
    "stage": "technical"
  }' | jq '{match: .match.score, decision: .decisionConfidence, focus: [.focus[].label], questions: [.questions[].id]}'
```

lands `match=89`, `decision=0`, `focus=["Backend depth","Data
systems","Language craft","System design"]`, `questions=["py.001",
"py.002","pg.001","pg.002","fastapi.001"]` — deterministic to the id.

The UI at `/brief` renders the packet inside a stage-tinted hero (sky
= phone screen, indigo = technical, violet = system design, emerald =
behavioral) with a conic score-ring for the match composite, a
4-tile stat strip (composite match · dims with signal · focus
minutes · criticality), the weighted coverage strip, an ordered
Focus card with per-dim priority bars and minute allocations, an
angle-listed Probes card, a numbered Questions card with signal + diff
+ source metadata, a strikethrough Skip chip row, a candidate
mini-profile with headline + tag chips, the Match breakdown, the
Warm-up hooks card, and the Red-flags card. Every brief gets three
one-click exports — Copy Markdown, Copy JSON, Download `.md` — so it
travels to Slack, Notion, or the calendar-invite description without
a rewrite. Every prior surface answered *who to interview*; Brief
finally answers *what to actually say when you get on the call*.

---

## What's new — Verdict (Day 72)

Every prior surface answers *who to pick.* Discover ranks the pool.
Decision Studio ranks who interviewed best. Forecast Studio predicts
whether a hire will close. Crosswind reroutes whom you have. Revive
reactivates whom you passed on. Hindsight looks at hires 90 days on.
Nobody, until now, opens the graveyard and asks the two questions every
quarter-two recruiter opens with:

> Why am I passing everyone?
> Is my JD the reason, or is my pool the reason?

**Verdict** (`/verdict`) is the diagnostic. For every candidate sitting
in a role's shortlist with status `passed`, it re-computes
`matchCandidate(plan, candidate)` and drops the pass into one of a
seven-cell ontology in **strict priority order** — the first bucket a
candidate qualifies for wins, so the mix never double-counts:

1. **culture_signal** — score ≥ 65, skills ≥ 60%, seniority match,
   location full/partial. Panel said no despite a spec fit. This is the
   *healthy* category — it means the human signal is filtering what the
   spec cannot.
2. **location_gap** — spec has a location constraint (non-remote) that
   failed hard.
3. **seniority_over** — candidate tier > wanted tier + 1 (a Principal
   passed on a Senior role).
4. **seniority_under** — candidate tier < wanted tier.
5. **skills_short** — matched < 40% of a spec that asks for at least 3
   skills.
6. **mixed_signal** — moderate score 40–64 with no dominant miss.
7. **other** — default fallback.

The mix rolls up into a **signalHealth** verdict on the whole spec:

- **healthy** — culture_signal ≥ 40% (panel is doing the signal work,
  spec is well-tuned).
- **spec_leak** — location_gap + seniority_* ≥ 50% (the JD spec is
  filtering people the sourcer should have; your recruiter is doing the
  spec's job).
- **overfished** — skills_short ≥ 50% (the source pool is off-spec).
- **mixed** — no dominant pattern.

The **Refinement Advisor** then turns the mix into deterministic,
impact-quantified JD tweaks — every suggestion carries a `+N recoverable`
chip, a confidence bar, and a one-click **Apply to JD plan** button that
mutates the role's plan directly (without touching the JD text, so your
copy stays yours):

- `seniority_over` ≥ 3 candidates & ≥ 20% share → *split into Senior + Staff variants* (widens plan seniority).
- `seniority_under` ≥ 3 & ≥ 30% → *tighten the minimum-seniority bar*.
- `location_gap` ≥ 25% → *open the role to remote or hybrid*.
- `skills_short` ≥ 40% with a common missing skill ≥ 3 rejects → *move "X" from must-have to nice-to-have*.
- `culture_signal` ≥ 40% → *advisory only: spec is well-tuned; focus tuning on the interview loop*.

The page renders a **portfolio strip** across the top (Whole portfolio +
one card per active role, each with its own mixHealth pill and a mini
stacked bar), a **health ring** that reads "Spec leak / Healthy /
Overfished / Mixed" before you read the text, a horizontal **rejection
mix bar** with a chip legend, **reason cards** per non-zero category
listing the top-5 rejects and the driver behind each drop, a **score-band
strip** of the reject pile (strong / solid / weak), a **skills
most-often-missing** leaderboard sorted by count, and a **Current plan**
sidebar so you know exactly what you're mutating before you click Apply.

Verdict is deterministic — the browser and the FastAPI endpoint (`POST
/verdict/summary` / `POST /verdict/portfolio`, physics at
`app/services/verdict.py`) produce byte-identical mixes, health verdicts,
and refinement suggestions from the same inputs.

---

## What's new — Hindsight (Day 67)

Every other Credicrew surface is forward-looking. Discover ranks who to
talk to. Decision Studio ranks who interviewed best. Forecast Studio
predicts whether a hire will close. None of them answer the question
that the next quarter's hiring loop hinges on:

> Now that this person has been on the team for 90 days — did our rubric
> actually predict who would succeed?

**Hindsight** (`/hindsight`) is the missing retrospective. It treats every
offer-status shortlist entry as a tracked hire, pairs each one with its
post-hire performance + tenure outcome (logged by the recruiter, or
synthesised deterministically from the FNV-1a hash of
`candidateId::roleId` until the recruiter starts logging), and writes the
calibration math every rubric assumes is already done.

- **Pool-level calibration** — Pearson(composite, performance),
  Spearman, and a Brier score (`mean((composite/100 − goodHire)²)`)
  hero-stamp the whole pool. The band reads off the Pearson — excellent
  ≥ 0.55 · good ≥ 0.35 · mixed ≥ 0.15 · concerning otherwise — and tints
  the conic ring + every accent so the verdict reads before the text.
- **Per-dim predictive power** — for every rubric dim that's been rated
  on at least four hires, the engine computes Pearson(rating,
  performance) and Pearson(rating, tenureDays) and bucket the dim
  `strong (≥ 0.55) · moderate (≥ 0.35) · weak (≥ 0.10) · unknown`.
  Every dim's row shows a 0–100 power bar, the raw r values, and a
  rendered weight bar with both the current weight and the suggested
  weight as a coloured tick — promote/reduce direction is read by colour
  before number.
- **Suggested rubric weights** — `0.5 · (|r| / Σ|r|) + 0.5 · current`,
  renormalised across all dims to sum to 1. Half evidence, half intent:
  a single quarter's calibration never tears down the whole rubric, but
  the dims doing the predictive work *do* shift up and the silent ones
  shift down. Promote / Keep / Reduce / Drop cards split the
  recommendation into a four-quadrant grid, with the actual delta on
  every line.
- **Surprise hires** — composite ≥ 80 + perf ≤ 2 (the panel over-scored:
  false positive) and composite ≤ 55 + perf ≥ 4 (the panel under-scored:
  false negative) get their own card grid. Each card names the driver
  dim — the highest-rated dim on an FP, the lowest-rated dim on an FN —
  and prints the why: *Rated 5/5 on System design at interview · landed
  at perf 2/5 — left after 187d*. These are the calibration teachers.
- **Calibration curve** — bucket every hire by composite (10-pt bins)
  and plot mean performance per bucket as a fat dot, with dot radius
  scaling to bin size. A dashed reference line draws the *ideal*
  monotone (perf 1 at composite 0, perf 5 at composite 100); the
  observed line lights up the actual mapping. Hover a dot for the bin's
  exact n, mean perf, good-rate %, mean tenure.
- **Tenure × recommendation band** — does the team's "strong hire"
  bucket actually stick longer than the "mixed" bucket? Five tiles, one
  per recommendation band, render mean tenure and mean performance per
  band so the answer is a glance, not a query.
- **Hire roster + outcome editor** — every hire renders as a row with
  composite chip, performance dot, tenure pill, attrition state, and an
  *Edit outcome / Log real outcome* button that pops a 1–5 performance
  picker + active/attrited toggle + manager note. Logged outcomes are
  persisted to `localStorage:credicrew:hires:v1` and override the
  synthetic seed on every render. Filter by *all / real / synthetic* to
  audit how much of the calibration is still seeded.
- **Empty-state seed** — if you have no offer-status entries yet, a
  one-click *Seed demo hires* button drops 6 unused candidates into the
  first three roles as accepted hires, ensures interview records exist
  for them, and lets the engine show its math on a real fixture.
- **Markdown brief** — Copy or download a calibration brief
  (headline, actions, per-dim table with r/power/Δ, promote/reduce/drop
  lists, surprise hires, calibration curve table) for a quarterly
  hiring review or a post-mortem.

**Backend mirror** — `backend/app/services/hindsight.py` is the
byte-for-byte Python port: same thresholds (`PP_STRONG=0.55`,
`PP_MODERATE=0.35`, `PP_WEAK=0.10`, `RETUNE_BLEND=0.5`,
`GOOD_HIRE_FLOOR=4`, `FP_COMPOSITE_FLOOR=80`, `FP_PERF_FLOOR=2`,
`FN_COMPOSITE_CEIL=55`, `FN_PERF_FLOOR=4`, `MIN_SAMPLES=4`), same
FNV-1a 32-bit seed (`fnv1a("hello") = 0x4f9f2cab`), same Pearson +
Spearman + Brier formulas, same predictive-power bucketing, same blended
reweight, same surprise + tenure-by-band rules. Verified end-to-end via
`/hindsight/summary` on a 6-hire fixture: same Pearson 0.94 and same
per-dim suggested-weight deltas in TS and Python.

```bash
curl -s -X POST http://127.0.0.1:8000/hindsight/summary \
  -H 'content-type: application/json' \
  -d '{ "roles": [...], "candidates": [...], "interviews": [...],
        "outcomes": [...], "includeBrief": true }' \
  | jq '.calibration_band, .pearson, .per_dimension[0].label, .actions[0]'
```

API version bumped `0.14.0 → 0.15.0`.

---

## What's new — Revive (Day 62)

Crosswind (Day 57) routes the candidates sitting in your pipelines
*right now*. It explicitly skips `passed` and `offer` statuses, because
re-routing rejected candidates is a different problem from re-routing
active ones. The side effect: every **already-sourced** candidate you
ever marked Passed becomes invisible to every cross-role surface in
Credicrew. That dormant pool — your silver medalists — is the highest-ROI
sourcing channel a recruiter has, and Credicrew had no surface for it.

**Revive** (`/revive`) is the Silver Medalist Reactivation Engine. It
walks every role's shortlist, lifts out the `passed` entries, and
re-scores each one against every *other currently open role's* plan with
the same `matchCandidate` engine that powers Discover and Crosswind.
From the resulting candidate × role grid it computes a single
**reactivation score** per opportunity:

```
reactivation = matchScore × (0.5 + 0.5 × recency)
recency      = 2 ^ (−daysDormant / 90)
```

A 90-day half-life with a 0.5 recency floor: match quality dominates,
recency tilts the queue, and a year-old silver medalist never falls
below half their fit weight. Opportunities below the **match floor**
(65) and below the **composite floor** (55) are pruned so the queue
stays honest.

- **Hero strip** — pool size, revivable count, estimated sourcing-cost
  saved (`|distinct_revivable_candidates| × $1500`), top-pick
  reactivation score. A band line (high-yield / healthy / niche /
  low-yield) reads off the revivable/silver ratio so you know whether
  the queue is worth working today.
- **Opportunity cards** — for every silver medalist with a passing fit,
  a card shows their from-role → to-role with both scores and a Δ pill,
  a 108-px conic reactivation ring tinted by tier (hot / warm / tepid),
  a matched-skills vs missing-skills diff for the new role, a recency
  bar (tabular days-dormant + recency %), and a list of "why now"
  reasons. One emerald button reactivates them.
- **Reactivate** is a one-click move: it adds the candidate to the new
  role's shortlist as `new` with a provenance note ("Reactivated from
  *original role*"), then removes them from the original role's passed
  bucket so the queue doesn't re-surface the same person.
- **By candidate / by open role** toggle — same grid, two reads. The
  candidate view collapses each silver to a single best fit and tucks
  the alternative roles into a "show N other fits" expander. The role
  view sorts roles by best available reactivation and lists the top
  picks for each.
- **Filters** — min reactivation score slider, hide-stale (>180 days)
  toggle. Both run against the same in-memory opportunity list so the
  hero counts and the queue stay consistent.
- **Empty state with seed** — if your roles have no `passed` entries
  yet, Revive offers a one-click "seed demo pool" that drops 8 unused
  candidates across your roles as silver medalists with a synthetic
  dormancy spread (5d, 27d, 49d, 71d, …) so you can see the engine work
  on a real fixture without manually clicking Pass 8 times.
- **Copy briefing** — pours the engine summary into a markdown brief
  (pool size, revivable count, cost saved, top pick + why, top
  per-role picks) for paste into the morning recruiter standup.

**Backend mirror** — `backend/app/services/revive.py` is the
byte-for-byte Python port: same thresholds
(`RECENCY_HALF_LIFE_DAYS=90`, `RECENCY_FLOOR=0.5`,
`REVIVE_MATCH_FLOOR=65`, `REVIVE_COMPOSITE_FLOOR=55`,
`STALE_DAYS=180`, `SOURCING_COST_PER_HIRE_USD=1500`), same per-candidate
de-dupe by most recent pass, same recency math, same "why" line
generator. Verified on a 3-role × 3-candidate fixture: same
`revivable_count=2`, `cost_saved=3000`, identical top-pick (Asha P,
Senior Backend → Mid Python Remote, reactivation 80 at 20 days).

```bash
curl -s -X POST http://127.0.0.1:8000/revive/summary \
  -H 'content-type: application/json' \
  -d '{ "roles": [...], "candidates": [...], "includeBrief": true }' \
  | jq '.revivable_count, .top_pick.candidate_name, .band.label'
```

API version bumped `0.13.0 → 0.14.0`.

---

## What's new — Crosswind (Day 57)

Every other Credicrew surface is **role-scoped**: Discover ranks the
global pool against *one* role, Forecast and Cadence are per-role,
Decision and Offer are per-candidate-within-role. A recruiter running ten
reqs has a portfolio-level question none of them answer:

> Of all the candidates I've already paid sourcing cost on, are they each
> in the role that actually fits them best?

**Crosswind** (`/crosswind`) is the cross-role routing layer. It re-uses
the same explainable match engine that drives Discover (`matchCandidate`)
to score every active candidate × every open role, then derives four
portfolio-level signals from the resulting grid.

- **Match matrix (centerpiece)** — rows are every active candidate
  currently sitting in some shortlist (statuses ≠ `passed`/`offer`),
  columns are every open role. Cells are coloured by score tier
  (emerald ≥ 80 · sky 70 · amber 55 · rose 35 · slate &lt; 35). A
  candidate's *home* role (where they currently sit) gets a white ring;
  off-home cells scoring ≥ +10 over home get an emerald `↑` chip.
  Clicking any non-home cell adds the candidate to that role's shortlist
  as `new` — one click, one routing move.
- **Routing moves** — sorted by score delta. Each move shows
  from-role(score) → to-role(score), the delta as a pill, and a
  **why** diff: matched skills gained/lost (named), location-state
  transition (`partial → full`), seniority match flip. Apply button
  writes the new shortlist entry directly.
- **Talent magnets** — candidates with a `strong` match (≥ 80) in ≥ 3
  distinct roles. These are scarce portfolio-level assets: losing them
  costs you N reqs, not 1, so the panel surfaces them before they stall.
- **Lonely roles** — roles whose own shortlist has *no* match ≥ 80, but
  at least one candidate from another role's pool would score ≥ 70 here
  *and* the move doesn't hurt their own home fit by more than 5 pts.
  These are the "transplant" opportunities sitting in plain sight.
- **Portfolio lift hero** — Σ(best_alt_score − current_score) over every
  active candidate, normalised to a conic ring and band-tinted
  (idle · modest · meaningful · urgent based on lift + move count).
  Plus tiles: active candidates · open roles · routing moves · avg lift
  per move · talent magnets · lonely roles.
- **Routing flow** — a Sankey-style SVG with source roles on the left
  (rose, count of candidates lost) and target roles on the right
  (emerald, count gained), with edge thickness ∝ score gain. One glance
  shows whether your portfolio is converging or diverging.
- **Score histogram** — every (candidate × role) cell, bucketed into
  10-pt bins so you can see at a glance whether your pool is broadly
  strong across roles or whether 80% of cells live below 55.

**Backend mirror** — `backend/app/services/crosswind.py` is the
byte-for-byte Python port: same thresholds (`STRONG_FLOOR=80`,
`MISPLACE_THRESHOLD=10`, `MAGNET_ROLES=3`, `TRANSPLANT_FLOOR=70`), same
frozen statuses (`passed`, `offer`), same diff-why builder, same
`(skill 0.55 · loc 0.15 · sen 0.20 · base 0.10)` weights. Verified on a
5-candidate × 3-role fixture: same `current_total=390`,
`optimal_total=500`, `lift=110`, two routing moves at +55 each,
identical "why" lines.

```bash
curl -s -X POST http://127.0.0.1:8000/crosswind/summary \
  -H 'content-type: application/json' \
  -d '{ "roles": [...], "candidates": [...], "includeBrief": true }' \
  | jq '.lift_total, .moves[0].why, .magnets[0].candidate_name'
```

API version bumped `0.12.0 → 0.13.0`.

---

## What's new — Cadence Studio (Day 52)

Forecast Studio (Day 47) is the **aggregate** answer: *will I hire by
start_date?* — a Monte-Carlo over the funnel shape. It treats the pipeline
as a population. What it *can&apos;t* answer is the question every recruiter
opens Monday with:

> Which candidates in my pipeline are about to fall off this week,
> and what should I do about each one — today?

**Cadence Studio** (`/cadence`) is the per-candidate companion. For every
shortlist entry it computes:

- **stage age** — days since the candidate entered their current stage
  (read from a real `stageChangedAt` timestamp when present; otherwise
  deterministically synthesised from the role+candidate+stage hash so the
  surface lights up immediately with a realistic spread on first open).
- **band** — `on_track ≤ 0.7×SLA`, `slowing ≤ SLA`, `at_risk ≤ 1.6×SLA`,
  `stalled > 1.6×SLA`. SLAs are mirrored from the Forecast Studio velocity
  priors (new 1d · outreach 3d · screening 5d · interview 7d · offer 5d),
  so the two surfaces stay calibrated on the same physics.
- **survive_7d** = `exp(-7 · ln 2 / median)` — a memoryless exponential
  hazard giving the probability the candidate is still sitting in this
  stage in a week. Summed across a stage that&apos;s the projected weekly
  exit count.
- **risk score** ∈ 0..100 = `0.6 · clip((age − sla)/median, 0, 1)
  + 0.4 · clip(age/(4·median), 0, 1)` — the hot list&apos;s sort key.
- a band-keyed plain-English **recommendation** string — what to do
  today, written from the actual numbers.

**Surface** — dark glass page at `/cadence`, sitting between Channels and
Pipeline in the nav.

- **Hero** — a conic-gradient health ring (0..100, re-tinted by band:
  emerald ≥ 80, amber ≥ 60, orange ≥ 40, rose otherwise) flanked by four
  metric tiles (Active · On track · At risk · Stalled), plus a right-rail
  card showing projected exits over the next 7 days.
- **Recommendations strip** — violet-tinted callout with band-keyed
  bullet list ("**Bottleneck: Outreach** — 5 of 12 candidates past SLA
  (median age 6d vs SLA 3d)" etc.).
- **Stage swim lanes** — 5 cards (new · outreach · screening · interview
  · offer), each showing count, median + p75 age, expected exits/7d,
  stacked band bar with legend, and a *pulsing* rose ring on whichever
  stage is the bottleneck (defined as stage with the largest
  `at_risk + stalled` count where ≥ 25% of the stage is stuck).
- **7-day exit forecast** — per-stage projection cards with the stage hue
  and the implied attrition % for the week.
- **Today&apos;s hot list** — top 8 candidates by risk score, ordered with
  match-score ties, each rendered as a row with avatar, role link, stage
  pill, age bar with SLA marker, risk chip, recommendation tagline, and a
  ✓ Nudged button that resets the stage timer to *now* (persisted as a
  `stageChangedAt` override in `localStorage`).
- **By role grid** — health cards sorted ascending (worst first), each
  with band breakdown, 4-tile band counts and a top-stalled list.
- **Stage × age heatmap** — rows = stage, cols = age vs SLA buckets,
  cells coloured by band hue at intensity-proportional alpha.
- **All active candidates** — collapsible filtered list with
  stage/band dropdowns.
- **How cadence is computed** — collapsible explainer with the band rule,
  survival formula, risk formula, and an SLA + median table.

**Backend mirror** — `backend/app/services/cadence.py` is a byte-for-byte
mirror of the TS engine (verified on a fixed 6-candidate fixture: same
stage ages, same band distribution {0/3/2/1}, same health 75, same
worstStage `offer`, same bottleneck on `outreach`, identical hot-list
ordering [5, 3, 1]). `backend/app/routers/cadence.py` exposes:

- `POST /cadence/summary` — full per-stage + per-role + hot-list +
  recommendations payload (both `camelCase` and `snake_case` accepted via
  Pydantic aliases). Pass `includeBrief: true` to get the markdown brief
  inline.
- `POST /cadence/brief` — re-render a markdown brief from a cached summary.
- `GET /cadence/defaults` — SLA + median priors + band/survival/risk
  formulas, so callers stay in sync without hard-coding numbers.

Persistence touch: `ShortlistEntry.stageChangedAt?` was added to the
local-storage role model, and `setStatus(...)` now stamps it on every
transition so the engine reads real ages once the user starts moving
candidates.

API version bumped `0.11.0 → 0.12.0`.

```bash
curl -s -X POST http://127.0.0.1:8000/cadence/summary \
  -H 'content-type: application/json' \
  -d '{
    "candidates": [
      {"candidateId": 1, "candidateName": "Ananya", "roleId": "r1",
       "roleName": "FE", "stage": "outreach", "stageAgeDays": 4.4},
      {"candidateId": 2, "candidateName": "Aarav",  "roleId": "r1",
       "roleName": "FE", "stage": "offer",     "stageAgeDays": 9.0}
    ],
    "includeBrief": true
  }' | jq '.healthScore, .worstStage, .hotList[0].recommendation'
```

---

## What's new — Forecast Studio (Day 47)

Every other Credicrew surface is descriptive: who's in the funnel, who
scored what, who's offering what comp, which channel is paying off. None
of them answer the question that every hiring manager opens a 1-on-1
with — *"will I have a hire by start_date?"* **Forecast Studio**
(`/roles/:id/forecast`) is the missing predictive layer.

- **Monte-Carlo pipeline simulator** — every candidate currently in the
  funnel is walked forward, trial by trial, through Outreach → Screening
  → Interview → Offer → Accept. Each transition has a Bernoulli outcome
  (the conversion slider) and a LogNormal-distributed duration (the days
  slider, σ = 0.45 — moderate variance, calibrated so a 5-day median puts
  ~10% of trials past 9 days). A trial that produces at least one
  accepted offer records an earliest-hire date = `accept_ts + notice_period`.
  3,000 trials run on every render; numbers are stable because the RNG is
  seeded by an FNV-1a hash of the funnel shape.
- **P(hire-by-target) hero** — a conic-gradient ring stamps the headline
  number; the band hue retints (emerald ≥ 75%, amber ≥ 40%, orange ≥ 15%,
  rose otherwise) so the recruiter sees the verdict before reading any
  text. A right-side strip carries any-hire probability, median hire date,
  and expected hires per trial.
- **P10 / P50 / P90 fan chart** — earliest-hire-date distribution
  rendered as a gradient bar spanning P10 → P90 with a white P50 dot, a
  vertical emerald **target** marker, and a vertical white **today**
  marker so the user can eyeball whether the median lands before or after
  the start date. Three percentile cards below render the actual dates in
  human format.
- **Funnel with expected advancers + dropout cliff** — each stage card
  shows `here` (current count), `expected` (mean reach across trials),
  and `→ hires` (mean # who reach hire from this stage). The
  **bottleneck** — the stage whose `expected reach × (1 − conversion)`
  is highest, i.e. where the most absolute candidates die — gets a rose
  ring and a "cliff" badge so the recruiter knows which stage to fix.
- **What-if levers** — each stage has a conversion slider (0 → 1) and a
  velocity slider (1 → 30 days), plus a global notice-period slider, plus
  an "inject candidates" stepper on the upstream stages (`new`,
  `outreach`). The Monte-Carlo re-runs on every change; a closed-form
  quick estimate is shown alongside as a sanity check.
- **Sensitivity tornado** — for every stage, the engine reruns the MC at
  conversion ± 15pp and velocity ± 30%, plus an "add 5 candidates" lever
  on the upstream stages. Levers are ranked by total swing in
  P(hire-by-target) and drawn as a centred tornado (rose left, emerald
  right) so the biggest lever lives at the top. This is the
  question-behind-the-question — "if I had one hour, where would I spend
  it?" — answered numerically.
- **Action recommendations** — the engine writes a 4-bullet action list
  from the actual numbers: a band-keyed headline ("Strong shape — 78% to
  close by Aug 15. Focus on keeping the top of the funnel warm." / "At
  risk — only 22%, push the target out or escalate sourcing."), a
  bottleneck callout ("The Interview stage is your dropout cliff —
  tighten the bar earlier or coach the panel to convert more of them."),
  the biggest-lever swing ("Biggest lever: Outreach conversion — pushing
  it favourably moves P(hire-by-target) by +18 points."), and the P10 /
  P50 / P90 dates.
- **Backend mirror** — `POST /forecast/run` takes `{ funnel, targetDate,
  now?, trials?, seed?, assumptions? }` and returns the same payload the
  TS engine produces — same RNG (mulberry32), same LogNormal sampler,
  same MC walk, **byte-identical probabilityByTarget and percentile dates
  for the same seed** so an agentic client and the on-screen recruiter
  never disagree about the verdict. `GET /forecast/defaults` returns the
  baseline conversion + velocity table so a CLI client can render a
  what-if sandbox without hard-coding industry priors.
- **Theme** — per-stage hue tokens (`sky / indigo / violet / amber /
  emerald` for `new / outreach / screening / interview / offer`) reused
  across the funnel cards, the lever sliders, and the sensitivity rows so
  the eye tracks one stage end-to-end at a glance.

---

## What's new — Channel Studio (Day 42)

Every other Credicrew surface analyses what happens *after* a candidate
is already in the pipeline: match scoring, interview rubric, calibration,
decision verdict, offer benchmark, peer parity, portfolio health. None
of them answer the question that sits at the top of the funnel — *where
should I spend my next hour of outreach?* **Channel Studio** (`/sources`)
is the missing sourcing-intelligence layer.

- **Per-candidate attribution** — every shortlisted candidate is bucketed
  into one of eight channels: `linkedin_outreach`, `referral`, `job_post`,
  `agency`, `community`, `university`, `ai_sourcing`, `silver_medal`.
  The seed assigns a channel deterministically from the candidate id
  (FNV-1a hash → weighted choice) so the surface lights up immediately;
  recruiters can re-tag any candidate from the per-channel drawer and
  the override persists to localStorage.
- **Four-dial ROI** — every channel gets a 0–100 ROI ring computed as
  `0.4·quality + 0.3·conversion + 0.2·cost-efficiency + 0.1·speed`:
  - **Quality** blends mean match score, mean interview composite (when
    available), and mean accept-probability. Missing components are
    re-normalised out so a channel without offers yet isn't unfairly
    punished — the same philosophy used by the interview rubric.
  - **Conversion** is `100 · (1 − e^(−12 · reached-offer / count))` —
    a sigmoid step where 25% to-offer = ~90, 10% = ~60, 5% = ~35.
  - **Cost efficiency** comes from cost-per-offer (₹k) on a `100 −
    0.085·cpo` slope; ₹50k/offer ≈ 95, ₹500k ≈ 40, ₹1M ≈ 15. Per-channel
    default costs ship in the engine (`agency` 60k, `linkedin_outreach`
    4k, `job_post` 1k, …) and a sidebar editor lets the recruiter tune
    them globally — the ROI recomputes live.
  - **Speed** is `clip(120 − 2.5·mean-days-to-offer, 0, 100)`; 14 d ≈ 95,
    30 d ≈ 60, 45 d ≈ 35.
  - Each dial rendered as its own progress bar inside the channel card.
- **Verdict bands** — `scale ≥ 70 · steady ≥ 50 · experiment ≥ 35 · cut
  < 35`, with a `count < 4` short-circuit to `experiment` so the engine
  never recommends "scale" from a single data point. Best / worst
  callouts ignore the `experiment` band.
- **Funnel per channel** — five-cell strip (`new · outreach · screening
  · interview · offer`) with reached counts + adjacent-stage conversion
  rates. The page also draws a **channel × stage heatmap** where every
  cell is hue-coded by stage-tone × intensity, with a ROI column on the
  right colour-tinted by the channel's verdict band.
- **One-liner recommendations** — the engine writes a per-channel
  recommendation string from the actual numbers ("Cost-per-offer
  ₹230k is too high — pause Recruiter agency unless quality lifts.";
  "Highest-quality + highest-converting channel — double InMail seats /
  referral bonuses here this quarter."), plus a top-of-page
  **"this week's moves"** list that surfaces the strongest *scale*
  candidate, the worst *cut* candidate, a **concentration-risk** flag
  when a single channel owns > 55% of the active pipeline, and a
  **promote-to-experiment** flag for thin-but-high-quality channels.
- **Spend rollup** — total ₹k spent across the book, ₹k/interview,
  ₹k/offer, **diversification score** (normalised Shannon entropy across
  channel counts — `< 0.5` flags concentration risk).
- **One-click brief** — Copy or download a Markdown sourcing brief
  (pipeline · spend · best/worst channel · recommendations · per-channel
  breakdown table) for a recruiting standup or a budget review.
- **Backend mirror** — `POST /sources/summary` takes the flat candidate
  list (each with its match score, interview composite, accept-prob,
  and source attribution) and returns the identical per-channel rollup
  the TS engine produces. `POST /sources/brief` re-renders the Markdown
  from a cached summary. Both accept `camelCase` and `snake_case`
  payloads via Pydantic aliases.
- **Theme** — `.cc-src-*` family in `globals.css`: per-card accent CSS
  custom property (`--src-accent`) driven by the verdict band so the
  card glow, ROI ring, and top hairline all retheme by swapping one
  className; hero radial gradient; heatmap hover lift; drawer slide-in
  via `cc-src-slide`.

---

## What's new — Calibration Studio (Day 37)

Every interview surface so far assumed a **single rater**: one scorecard,
one composite. Real hiring runs panels — and the loudest hidden source of
unfair decisions is that interviewers aren't calibrated. Some rate everyone
high (leniency), some low (severity), some give everyone a 3 (central
tendency), and some just disagree with the room. A candidate's fate then
turns on *who happened to interview them*. **Calibration Studio**
(`/roles/[id]/calibration`) models the whole panel and answers the three
questions no single scorecard can.

- **Interviewer bias** — for each panelist, *leniency* (mean deviation from
  the per-cell panel consensus, signed: + lenient / − severe), *spread*
  (rating stdev — a near-zero spread is central-tendency "flat" scoring),
  and *consensus correlation* (Pearson r against the panel mean — low =
  off-consensus). Rendered as a diverging severe ←→ lenient bar chart with
  auto-flags: `lenient` · `severe` · `flat` · `off-consensus`.
- **Panel reliability** — two complementary numbers. A **consensus index**
  (`1 − cellVar/4`, averaged over multi-rated cells) for cell-level
  agreement, and **ICC(1)** — an unbalanced one-way intraclass correlation
  over the candidate×dimension cells that measures how much of the rating
  variance is *real candidate signal* vs. rater noise. Both handle
  unbalanced panels (different candidates seen by different interviewers).
- **De-biasing recovers signal** — the same ICC is recomputed after
  subtracting each rater's leniency. On a biased panel the lift is dramatic
  (the seed lands ICC **0.00 → 0.34**): proof that calibration isn't
  cosmetic — it restores the panel's power to tell candidates apart.
- **Raw vs. de-biased ranking** — every candidate gets a raw consensus
  composite and a *calibrated* composite (each rater's systematic offset
  removed before averaging), then a bump chart draws the rank shifts. When
  the lenient EM only saw the juniors and the severe staffer only saw the
  seniors, the raw ranking compresses the real gap — and calibration pulls
  it back apart, reordering the boundary candidates.
- **Agreement heatmap** — a candidate × rubric-dimension grid heat-mapped
  by panel agreement (rose = split, emerald = consensus); disagreement
  hot-cells are ringed. Click any cell to inspect each interviewer's rating
  and **edit it inline (1–5)** — bias, ranking and reliability all recompute
  live.
- **Manage the panel** — a drawer to add/remove interviewers; new
  interviewers are auto-scored on every shortlisted candidate (pick a
  *calibrated / lenient / severe / flat* archetype) so the audit stays
  populated, or reset to the seed. Persisted per role in localStorage.
- **One-click report** — Copy or download a Markdown calibration report
  (verdict, reliability, per-interviewer calibration, raw-vs-de-biased
  ranking, hot-cells, actions) for a calibration meeting.
- **Backend mirror** — `POST /calibration/summary` takes the panel
  (interviewers + ratings), the candidates, and the rubric and returns the
  identical audit. The engine is **byte-for-byte parity** with the browser
  engine — confirmed by transpiling `calibration.ts` standalone and running
  the same fixture through both (every rater stat, cell, composite, rank,
  consensus index, ICC and verdict matched exactly). Accepts `camelCase`
  and `snake_case` payloads.

---

## What's new — Command Center (Day 32)

Every other surface in Credicrew is single-role / single-candidate: open a
role, work one shortlist, score one interview, draft one offer. A recruiter
running ten reqs at once had no bird's-eye view. **Command Center** (`/hq`)
is the missing portfolio layer — every role, one screen.

- **Portfolio health score** — a single 0–100 number per role and across
  the book. It's a renormalised weighted blend of *momentum* (fresh vs
  stale candidates, 0.30), *interview coverage* (interviewed / reached
  interview, 0.25), *decision quality* (mean hire-signal, 0.25), and
  *offer confidence* (mean accept-probability, 0.20). Absent signals drop
  out and the remaining weights renormalise — same philosophy as the
  interview rubric — so a role with no offers yet isn't unfairly punished.
  The portfolio number weights each role by its active-candidate count.
- **Aggregate funnel** — `new → outreach → screening → interview → offer`
  rolled across all roles, with reached-at-least bars and adjacent-stage
  conversion rates colour-graded ≥50% emerald / 25–50% amber / <25% rose.
- **Comp-spend forecast** — sums year-1 total cash (`base + sign-on +
  base·bonus%`, mirroring the peer-parity definition) across every drafted
  offer. Shows **committed** (if every offer signs) vs **expected**
  (risk-weighted by each offer's live accept-probability from the Offer
  Studio logistic), plus average base and average accept odds.
- **Role leaderboard** — every role as a row with its health ring, a
  proportional stage bar, top candidate by hire signal, days open, a
  *stale* badge, and a *stuck · <stage>* bottleneck chip. Sort by health,
  in-flight count, or days open. Each row deep-links to the role.
- **Cross-role talent leaderboard** — your eight strongest people across
  *all* roles, ranked by hire signal, each deep-linking straight to their
  scorecard. The "who should I be fighting hardest to close" view.
- **Attention feed** — a prioritised, deep-linked action list: stale
  candidates (≥14 days, high at ≥21), offers tracking <45% to accept,
  signal-≥75 candidates still parked in *new/outreach* (fast-track), roles
  with a shortlist but no interviews, and empty roles. Sorted high → low.
- **One-click brief** — Copy or download a Markdown portfolio brief
  (health, comp forecast, funnel, top talent, attention) for a standup or
  a weekly hiring review.
- **Backend mirror** — `POST /portfolio/summary` takes a flattened
  snapshot of every role + shortlist (each candidate carrying match score,
  interview composite, offer draft, accept-probability) and returns the
  identical rollup. Math is byte-for-byte parity with the TS engine —
  confirmed by running the same fixed input through both. Accepts
  `camelCase` and `snake_case` payloads.

---

## What's new — Peer Parity (Day 27)

Decision Studio computes a calibrated interview composite. Offer Studio
turns that composite into a comp package. Until Day 27 the gap between
them was a blind spot: nothing checked whether the proposed offer was
*consistent* with how the team had paid past hires at a similar bar.
Day 27 closes that gap with **Peer Parity** — a fairness audit that sits
under the Offer Studio dial and flags every dimension that drifts off
the team's own band.

- **Per-dimension regression** — fits `dim = a·composite + b` across the
  team's peer offers for five dimensions (base · equity · sign-on ·
  target-bonus · year-1 total cash), z-scores the proposed offer against
  the residual stddev (with a `5%·mean` floor so a homogeneous team
  isn't infinitely strict), and bands each dim `in_band` (|z|<1.5),
  `stretch` (1.5–3.0), or `severe` (≥3.0).
- **Rank-inversion check** — for any peer who scored higher on interview
  composite yet is paid less than the proposal, the engine flags an
  **inversion** with the composite gap and the total-cash gap %. Even
  with all dims in-band, a single inversion bumps the verdict to
  `inversion` — the worst classification — because that's the one that
  blows up six months later when comp data leaks across the team.
- **Verdict ladder** — `fair · within team band` → `stretch · drifts on
  one dim` → `drift · multiple dims out-of-band or one severe` →
  `inversion · leapfrogs higher-composite peer`. Hero pill is
  band-coloured; drift score = max(|z|) is reported alongside.
- **Composite vs base scatter** — SVG chart of every peer with the
  dashed regression line, a translucent ±1σ band, and the proposed
  offer as a glowing star at the proposed composite. Hover any dot for
  the peer's composite + base + total. Pure inline SVG; zero new
  chart deps.
- **Per-dim parity bars** — 5 horizontal bars (one per dim) showing the
  expected band `[expected−σ, expected+σ]` as a violet→sky gradient,
  the expected center as a tick, and the proposed value as a pulsing
  status-tinted dot. Reads "where am I relative to where I should
  be" at a glance.
- **One-click fix suggestions** — for the worst-drifting dim, the
  engine computes the smallest single-axis move that brings |z| back
  inside 1.5 and prints it ("Bring base salary down to ₹68 LPA
  (Δ −₹12 LPA) to land inside the ±1.5σ band."). For each inversion,
  it prints the total-cash cut needed to clear it. A **"Snap to peer
  band"** button on the inversion alert applies the largest cut
  directly to the base slider — the rest of the Offer Studio
  (dial, factor bars, band ladder, letter) re-renders live off the
  parity move.
- **Per-role peer pool** — peers are scoped to the role's `id` in
  localStorage (`credicrew:peers:v1`) so deletions in one role don't
  leak across. First open auto-seeds the pool with 8 realistic
  India-engineering offers (Bengaluru/Mumbai/Pune, junior → principal,
  composite 65–89, base ₹28–₹138 LPA, R² ≈ 0.87) so the audit lights
  up immediately on a fresh install. A **Publish to peer pool** button
  snapshots the current proposal into the pool as a future peer.
  A right-side **Manage peers** drawer lists / adds / removes peers
  with a 10-field form (name · role · seniority · location ·
  composite · base · equity · sign-on · bonus · accepted-on).
- **Backend mirror** — `POST /peer-parity/check` (audit a proposal
  with caller-supplied peers — both `camelCase` and `snake_case`
  payloads accepted), `GET/POST/DELETE /peer-parity/peers?team=ID`
  (in-memory team pool CRUD, thread-safe via `RLock`), and
  `POST /peer-parity/check_team?team=ID` (audit using the pooled
  peers). Math is byte-identical to the TS engine — same regression
  closed form, same z thresholds, same suggestion strings.
- **Theme polish** — `.cc-parity-*` family in `globals.css`: hue-driven
  CSS custom property `--parity-hue` per verdict, a top accent rail
  drawn via `linear-gradient` + `color-mix(in srgb, …)`, a pulsing
  ring on the inversion-alert card, a drift-marker `cc-parity-pulse`
  animation that breathes the proposed dot inside each dim bar, and a
  drawer slide-in via `cc-parity-slide`.

---

## What's new — Offer Studio (Day 22)

Decision Studio picked the candidate. Offer Studio gets them to sign.
Day 22 closes the JD → match → outreach → interview → decision → **offer**
loop with the missing money + math layer.

- **Deterministic compensation benchmark** — P25 / P50 / P75 / P90 base
  bands derived from a Bengaluru-normalised seniority anchor, a city
  multiplier (Mumbai 1.05× · Bengaluru 1.00× · Pune 0.92× · Kochi
  0.78× …), and a skill-rarity premium (Kubernetes / Rust / PyTorch /
  Kafka / LLM bump +4% each; modern-stack signals — TS / FastAPI /
  Next.js / Postgres … — bump +1.5% each, capped at +20%). Equity
  bands by seniority (intern 0% · senior 0.10–0.30% · staff 0.25–0.65%
  · principal 0.50–1.40% …), target bonus %, and a suggested sign-on
  that auto-fills 50% of the P50→P75 gap.
- **Win-probability simulator** — explainable logistic model. Logit is
  a sum of weighted terms — `+3.5·(base/P50 − 1) + 0.8·(equity/P50 − 1)
  + 1.8·(signOn/base) − 0.18·rareSkills − 0.45·topTier − 0.2·decay
  − 0.5·thinData …` — and the UI renders every contribution as a
  signed bar so you can see *why* the number moves when you drag a
  slider. σ(logit) → probability, banded `long_shot / uphill /
  coin_flip / likely / lock`.
- **Live counterfactual sliders** — drag base, equity %, sign-on, target
  bonus %, vesting years, cliff. Comp ladder marker snaps to its band
  position; dial recomputes; factor stack re-orders by magnitude.
- **Print-ready offer letter** — Markdown composer renders a clean
  letter (company, role, location, table of comp items, vesting, band
  position commentary, notes, sign-off) into an in-app preview;
  `Print / PDF` button uses a dedicated `@media print` stylesheet to
  swap to light-on-white. `Download .md` ships the Markdown.
- **iCal offer-expiry event** — generates an RFC-5545 `.ics` for the
  offer-expiry date with all the comp lines folded into the
  DESCRIPTION, so your calendar reminds you (and your candidate) before
  it lapses.
- **Auto-save drafts** — every slider tweak persists to localStorage
  under `credicrew:offers:v1`, keyed `${roleId}:${candidateId}`, so you
  can flip between candidates without losing state.
- **Backend mirror** — 4 new endpoints on the FastAPI app, all
  parity-tested against the TS engine. `POST /offer/benchmark` (band +
  equity + sign-on + bonus from JD/plan + matched skills),
  `POST /offer/simulate` (win-prob + per-factor logit contributions for
  a draft), `POST /offer/compose` (Markdown letter), and
  `POST /offer/full` (one-shot bundle for agentic clients). Pydantic
  accepts both snake_case and camelCase so curl-driven and TS clients
  hit the same endpoints.
- **Deep links** — Decision Studio focus pane gained `Offer Studio →`
  (gradient emerald→violet). Role-detail shortlist rows gained a
  per-row `Offer →` button next to *Start interview*.

---

## What's new — Decision Studio (Day 17)

The interview kit produced a per-candidate scorecard but stopped there.
Day 17 adds the missing **decision layer**: side-by-side calibration,
ranked verdicts, and one-click iCal scheduling.

- **Calibrated comparison matrix** — All shortlisted candidates as
  columns × rubric dimensions as rows. Cells are heat-mapped 1–5 (rose →
  amber → indigo → emerald), with a ★ marker on the top scorer per dim.
  Click a dim label to sort the matrix by it; click a column header to
  inspect that candidate; click ☆ to pin candidates and toggle a
  pinned-only view for head-to-head comparison.
- **Hire signal** — Composite × √(confidence). A 100-composite candidate
  with only 40% of dims rated lands at signal ≈ 63 — *still ranked*, but
  visibly behind a fully-rated 80-composite peer at signal 80. Sqrt
  blunts the penalty so partial coverage doesn't completely tank a strong
  candidate. Tier histogram across the pool sits above the matrix.
- **Risk flags per candidate** — `thin_data`, `low_confidence`,
  `missing_key_dim` (top-3 weighted dim has no rating), `high_variance`
  (stdev across rated dims ≥ 1.5), `rubric_drift` (a dim was rated in one
  done stage but not in another), `no_interview`, `unrated`.
- **Hiring committee debrief** — One-click Markdown export with the
  ranked verdict list, per-candidate strengths/concerns/flags, recommended
  hire callout, recommendation tally, next-round candidates, and
  per-rubric mean/spread/coverage.
- **iCal slot proposer** — RFC-5545-compliant `.ics` generator. Auto-fills
  the next 5 weekday business slots (10:00 / 14:00 / 16:00 local), pick
  any subset, fills `SUMMARY` / `DESCRIPTION` / `LOCATION` / organiser /
  attendee, then downloads a single `VCALENDAR` with N `VEVENT`s.
  CRLF-terminated, UTC `Z`-suffixed, `,;\n\\` escaped, line-folded at 75
  octets. Drops cleanly into Gmail, Outlook, Apple Calendar.
- **Pipeline analytics** — Reached-at-least funnel + adjacent-stage
  conversion rates (≥50% emerald, 25-50% amber, <25% rose), status mix
  bar, stale-candidate watchlist (≥14 days in non-terminal status).
- **Backend mirror** — `POST /decision/summary` (calibrated ranking
  + verdicts + per-dim stats + counts + optional debrief),
  `POST /decision/debrief` (Markdown only), `POST /interview/ics`
  (returns `text/calendar` with a `Content-Disposition: attachment`
  filename header). Same engine, same numbers — agentic clients get
  byte-identical verdicts.

---

## What's new — Interview Kit (Day 12)

The hiring loop ended at *outreach* — when a candidate flipped to
`interview` status, the app went silent. Day 12 fills that gap with a
deterministic, JD-tailored Interview Kit.

- **Tailored question bank** — From the parsed JD plan, the engine picks
  prompts out of a 13-skill bank (React, Next.js, TypeScript, FastAPI,
  Python, Postgres, MongoDB, Redis, AWS, Docker, Kubernetes, PyTorch, LLM)
  and slots each into the natural stage (technical / system design),
  alongside a universal phone-screen / behavioral set. A typical
  back-end JD produces ~18 prompts across 4 stages.
- **Weighted rubric** — 4–7 dimensions: skill-driven dims (Frontend depth,
  Backend depth, Data systems, Cloud / infra, ML systems, Language craft)
  collapse duplicate skills (`react` + `next.js` both feed *Frontend
  depth*), with Σ-weight bumped per duplicate skill. Universal dims —
  *Communication · Ownership · Collaboration · System design* — round it
  out, plus a *Scope & influence* bonus dim for senior+ roles. Weights
  renormalise so they always sum to 1.
- **Composite + recommendation** — `Σ ((rating−1)/4) · weight · 100` over
  rated dims (weights renormalise across rated dims so a half-finished
  scorecard still produces a meaningful number). Bands: ≥80 strong-hire ·
  ≥65 lean-yes · ≥50 mixed · ≥35 lean-no · else no-hire.
- **Workspace UI** — `/roles/[id]/interview/[candidateId]`. Stage stepper
  with per-stage rated/total counts; expandable question cards with
  difficulty + signal pills + collapsible follow-ups; per-stage rubric
  sliders coloured by rating; per-stage signal log (strengths / concerns)
  with quick-add; live recommendation ring + composite breakdown bar
  chart; Markdown report export.
- **Role-detail integration** — every shortlist row now shows an
  `iv · <composite>` chip in the candidate's recommendation tone the
  moment any rating is filled in, plus an *Open / Start interview* button
  that drops into the workspace. A new **Export CSV** action ships the
  whole shortlist (incl. interview composite + recommendation) for ATS
  handoff — closing another roadmap item.

---

## What's new — Recruiter Workspace

Day 7 of the rotation moved Credicrew from "ranking page" to "hiring loop."

- **Roles** — Save a JD as a Role with its own parsed plan and shortlist.
  Edit the JD, rename the role, browse fresh matches, and add candidates
  with one click. Each role lives in your browser via localStorage.
- **Pipeline statuses** — Every shortlisted candidate moves through
  `New → Outreach → Screening → Interview → Offer / Passed` via a per-row
  status select. Per-status counts and a coloured pipeline strip show
  the funnel at a glance.
- **Outreach composer** — A deterministic email generator (no LLM call)
  that pulls in the candidate's first name, the matched skills, the JD's
  pitch line, the score, and the location stance. Edit, copy subject /
  body / both, or hand off to your mail client via `mailto:`.
- **Diversity widget** — Live composition view of the current pool:
  city donut (top 5 + "Other"), seniority bars, top skill frequencies.
  Renders both on Discover and inside each Role.
- **Shareable role links** — `Share link` on a role copies a URL that
  encodes the role name, JD, and shortlist into the URL hash. Recipients
  can preview before saving to their own workspace.

---

## Features

### Explainable matching
- Free-text query parsing: extracts **skills**, **location**, and **seniority**
  from natural prose (`"Senior backend (FastAPI + Postgres) in Bengaluru"` →
  skills `fastapi, postgres`, location `bengaluru`, seniority `senior`).
- Alias normalization: `reactjs → react`, `nodejs → node.js`,
  `bangalore → bengaluru`, `k8s → kubernetes`, etc.
- Per-candidate breakdown: matched skills, missing skills, location state
  (`full` / `partial` / `none`), seniority match.
- Score bands: **strong** (≥80), **solid** (≥60), **weak** otherwise — shown
  as coloured dot counts in the results header and as a conic-gradient ring
  on each card.

### Scoring formula
Composite score in `[0, 1]`, scaled to 0–100:

| Factor      | Weight | What it measures                                  |
|-------------|-------:|---------------------------------------------------|
| Skills      | 0.55   | Fraction of requested skills the candidate has    |
| Seniority   | 0.20   | Exact match (1.0), known-but-different (0.3), unknown (0.6) |
| Location    | 0.15   | Exact / remote (1.0), hybrid (0.5), mismatch (0.0)|
| Baseline    | 0.10   | Flat floor so a blank query still ranks sensibly  |

### Roles & pipeline
- `/roles` — list of saved roles with a per-role pipeline strip and chips
  for the parsed plan.
- `/roles/new` — paste a JD, sample loader for a quick demo, live plan
  detection.
- `/roles/[id]` — JD editor, plan chips, **Matches** tab with the
  Diversity widget, **Shortlist** tab with status select + private notes,
  delete, share.
- `/roles/share` — preview and import a role from a `data=…` hash token.

### Outreach
- `composeEmail({ role, candidate, match })` produces `{ subject, body }`.
- Subject highlights the top matched skill when available.
- Body addresses the candidate by first name, names the matched skills,
  threads in the JD pitch line, addresses the location stance, and
  optionally cites the explainable score.
- Modal is editable and offers copy-to-clipboard for subject / body / both
  plus an `Open in mail app` mailto link.

### Discover (existing)
- Detected-plan chips show exactly which tokens the parser picked up.
- Min-score slider filters the deck live.
- "Save as role" button captures the current query as a Role.
- Each `CandidateCard` ring's colour matches the score band; matched
  skills are emerald chips, missing skills are rose strike-throughs.
- `MatchExplain` popover lists every factor's contribution in points.
- Per-card **Shortlist** picker drops a candidate into any saved role.

---

## Tech stack
- **Frontend:** Next.js 14 (App Router) · TypeScript · TailwindCSS
- **Backend:** FastAPI · Pydantic v2 · SQLAlchemy 2.0
- **Match + outreach engines:** pure functions, no external NLP / LLM deps —
  kept in lockstep between
  `frontend/src/lib/{match,outreach}.ts` and
  `backend/app/services/{match,outreach}.py`.

---

## Getting started

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload   # http://127.0.0.1:8000

# Frontend (new shell)
cd frontend
npm install
npm run dev                     # http://localhost:3000
```

---

## API

### `POST /match`
Rank an arbitrary list of candidates against a natural-language query.

```bash
curl -X POST http://127.0.0.1:8000/match \
  -H 'content-type: application/json' \
  -d '{
    "query": "Senior backend (FastAPI + Postgres) in Bengaluru",
    "candidates": [
      {"id": 1, "name": "A Patel", "role": "Senior Backend Engineer",
       "location": "Bengaluru", "tags": ["fastapi","postgres"], "keywords": []},
      {"id": 2, "name": "B Kumar", "role": "Frontend Engineer",
       "location": "Remote (India)", "tags": ["react","typescript"], "keywords": []}
    ]
  }'
```

### `POST /outreach`
Compose a personalized outreach email. Either pass a `jd` (parsed
server-side) or pre-parsed `plan_*` fields.

```bash
curl -X POST http://127.0.0.1:8000/outreach \
  -H 'content-type: application/json' \
  -d '{
    "role_name": "Senior Backend Engineer",
    "jd": "Senior Backend Engineer (FastAPI + Postgres) in Bengaluru. Real-time risk engine.",
    "candidate": {
      "id": 1, "name": "A Patel", "role": "Senior Backend Engineer",
      "location": "Bengaluru", "tags": ["fastapi","postgres"]
    },
    "sender": "— Aryan, Founding Recruiter"
  }'
```

Response:
```json
{
  "subject": "Quick chat about a Senior Backend Engineer role — your fastapi work caught my eye",
  "body": "Hi A,\n\nI'm reaching out about a Senior Backend Engineer opportunity — …",
  "context": {
    "role_name": "Senior Backend Engineer",
    "matched_skills": ["fastapi", "postgres"],
    "score": 100,
    "plan": {"skills": ["fastapi","postgres"], "location": "bengaluru", "seniority": "senior"}
  }
}
```

### `POST /interview/plan`
Generate a tailored interview plan (rubric + question bank + empty stage
records) from a JD or pre-parsed plan.

```bash
curl -X POST http://127.0.0.1:8000/interview/plan \
  -H 'content-type: application/json' \
  -d '{"jd": "Senior backend engineer (FastAPI + Postgres) in Bengaluru"}'
```

Returns `{ rubric: [...], questions: [...], stages: [...] }`. Rubric
weights always sum to 1.

### `POST /interview/score`
Aggregate a filled-in scorecard to a composite + recommendation.

```bash
curl -X POST http://127.0.0.1:8000/interview/score \
  -H 'content-type: application/json' \
  -d '{
    "rubric": [{"key":"backend_depth","label":"Backend depth","description":"","weight":0.25,"source":"skill"},
               {"key":"data_systems","label":"Data systems","description":"","weight":0.25,"source":"skill"},
               {"key":"system_design_skill","label":"System design","description":"","weight":0.25,"source":"skill"},
               {"key":"communication","label":"Communication","description":"","weight":0.25,"source":"communication"}],
    "stages": [{"stage":"technical","status":"done","scores":[{"key":"backend_depth","rating":4},{"key":"data_systems","rating":4}]},
               {"stage":"behavioral","status":"done","scores":[{"key":"communication","rating":5}]}]
  }'
```

Returns `{ composite, recommendation, rated_count, total_count, per_dimension }`.

### `POST /decision/summary`
Calibrated ranking across a role's interviewed pool. Pass each candidate's
parsed plan or JD plus their interview record (rubric + filled stages).
Returns ranked `verdicts[]` with `hire_signal = round(composite ·
√confidence)`, per-candidate flags, per-dim stats (mean / coverage /
spread / best scorer), recommendation counts, and the top-hire id. Set
`include_debrief: true` to bundle the committee Markdown.

### `POST /decision/debrief`
Same input shape as `/decision/summary`, returns `{ markdown }` only —
useful when the client already has the summary cached.

### `POST /interview/ics`
Build an iCalendar `VCALENDAR` with N `VEVENT`s and stream it as
`text/calendar; charset=utf-8` with a `Content-Disposition: attachment`
header. CRLF-terminated, UTC `Z`-suffixed `DTSTART`/`DTEND`, line-folded
at 75 octets, `\,;\n\\` escaped per RFC 5545 §3.3.11.

### `POST /offer/benchmark`
Compensation benchmark from a JD (or pre-parsed plan) + the candidate's
matched skill list. Returns `{ benchmark: { base: {p25,p50,p75,p90}, equity:
{pct_p25,pct_p50,pct_p75}, targetBonusPct, signOnSuggested, citymult,
skillPremium, rationale }, suggested?: OfferDraft }`.

```bash
curl -X POST http://127.0.0.1:8000/offer/benchmark \
  -H 'content-type: application/json' \
  -d '{
    "jd": "Senior backend engineer (FastAPI + Postgres + Kubernetes) in Bengaluru",
    "matched_skills": ["fastapi","postgres","kubernetes"]
  }'
```

### `POST /offer/simulate`
Runs the win-probability logistic for a given draft + benchmark.
Returns `{ benchmark, win: { probability, logit, band, factors[] }, bandPosition }`
where each `factor` carries a `delta` (its contribution to the logit) so the
caller can render the explanation. Accepts both snake_case and camelCase
draft fields (`equity_pct` ≡ `equityPct`, `sign_on` ≡ `signOn`, …).

### `POST /offer/compose`
Renders the Markdown offer letter. Returns `{ markdown, benchmark }`.

### `POST /offer/full`
Convenience bundle — runs `benchmark + simulate + compose` in one
round-trip. Used by agentic clients that don't want three sequential calls.

### `POST /peer-parity/check`
Fairness audit. Accepts a proposed offer (composite + base + equity %
+ sign-on + target-bonus %) and a list of peer offers, returns the
parity verdict, per-dim z-scores, the regression coefficients
(`a · b · r² · σ · n`), the ranked inversion list, the 5 nearest peers
by composite, the SVG-ready scatter array, and one-line suggestions.
Both `camelCase` and `snake_case` payloads accepted via Pydantic
aliases.

### `POST /portfolio/summary`
Portfolio rollup across every role. Accepts `{ roles: [...], now? }` where
each role carries its shortlist and each candidate carries `matchScore`,
`composite`, `confidence`, `recommendation`, an optional `offer` draft, and
an optional `winProbability`. Returns `{ totals, funnel, compForecast,
roleHealth, talent, attention, recommendationMix, portfolioHealth,
bottleneck }`. Both `camelCase` and `snake_case` payloads accepted.

```bash
curl -X POST http://127.0.0.1:8000/portfolio/summary \
  -H 'content-type: application/json' \
  -d '{
    "roles": [{
      "id": "r1", "name": "Senior Backend", "seniority": "senior",
      "candidates": [
        {"candidateId": 1, "name": "Asha", "status": "offer",
         "matchScore": 88, "composite": 82, "confidence": 1.0,
         "recommendation": "strong_hire",
         "offer": {"base": 52, "equityPct": 0.18, "targetBonusPct": 12, "signOn": 6},
         "winProbability": 0.7}
      ]
    }]
  }'
```

### `POST /calibration/summary`
Audit an interview panel. Accepts `{ roleId, interviewers, ratings,
candidates, rubric }` where `ratings` is a flat list of
`{ interviewerId, candidateId, dimKey, rating }`. Returns per-interviewer
bias (`leniency · spread · consensusCorr · flags`), per-cell agreement +
disagreement hot-cells, each candidate's `rawComposite` /
`calibratedComposite` / `rankShift`, the panel `consensusIndex`, raw and
de-biased `icc`, the overall `verdict`, suggestions and notes. Both
`camelCase` and `snake_case` payloads accepted.

```bash
curl -X POST http://127.0.0.1:8000/calibration/summary \
  -H 'content-type: application/json' \
  -d '{
    "roleId": "r1",
    "interviewers": [{"id":"a","name":"Meera","title":"EM"},
                     {"id":"b","name":"Arjun","title":"Staff"}],
    "candidates": [{"id":1,"name":"Asha"},{"id":2,"name":"Dev"}],
    "rubric": [{"key":"backend_depth","label":"Backend depth","weight":0.6},
               {"key":"communication","label":"Communication","weight":0.4}],
    "ratings": [
      {"interviewerId":"a","candidateId":1,"dimKey":"backend_depth","rating":5},
      {"interviewerId":"b","candidateId":1,"dimKey":"backend_depth","rating":3},
      {"interviewerId":"a","candidateId":2,"dimKey":"communication","rating":4},
      {"interviewerId":"b","candidateId":2,"dimKey":"communication","rating":4}
    ]
  }'
```

### `POST /peer-parity/check_team?team=ID`
Same response shape but pulls peers from the in-memory team pool
keyed by `team` (defaults to `"default"`). Useful when an agentic
client has already curated a team pool and just wants the audit.

### `GET/POST/DELETE /peer-parity/peers?team=ID`
Team pool CRUD. `GET` returns `{ team, peers, count }`. `POST` accepts
a `PeerIn` body and upserts by `id`. `DELETE /peer-parity/peers/{id}`
returns 404 if the id wasn't in the pool. Thread-safe via `RLock`.

### `POST /sources/summary`
Per-channel ROI rollup across every role's shortlist. Accepts
`{ candidates, costOverrides?, now?, includeBrief? }` where each
candidate carries its `roleId`, `roleName`, `status`, `addedAt`,
`matchScore`, optional `composite` / `confidence` / `winProbability` /
`hasOffer`, and `source: { channel, detail?, costOverride? }`. Returns
`{ byChannel: [{ channel, roi, band, qualityScore, conversionScore,
costScore, speedScore, reached, conversion, costPerOffer,
costPerInterview, meanComposite, meanWinProb, meanDaysToOffer,
topLocations, recommendation, … }], totalCandidates, totalActive,
totalSpend, totalOffers, totalInterviewed, costPerInterview,
costPerOffer, bestChannel, worstChannel, diversification, recommendations }`.
Set `includeBrief: true` to bundle the Markdown brief. Both `camelCase`
and `snake_case` payloads accepted.

```bash
curl -X POST http://127.0.0.1:8000/sources/summary \
  -H 'content-type: application/json' \
  -d '{
    "candidates": [
      {"candidateId": 1, "name": "Asha", "roleId": "r1", "roleName": "Senior BE",
       "status": "offer", "addedAt": 1717000000000, "matchScore": 88,
       "composite": 82, "confidence": 1.0, "hasOffer": true,
       "winProbability": 0.7, "location": "Bengaluru",
       "source": {"channel": "referral", "detail": "Aman P"}},
      {"candidateId": 2, "name": "Dev", "roleId": "r1", "roleName": "Senior BE",
       "status": "interview", "addedAt": 1717800000000, "matchScore": 80,
       "composite": 70, "confidence": 0.8, "location": "Pune",
       "source": {"channel": "referral"}}
    ],
    "includeBrief": true
  }'
```

### `POST /sources/brief`
Re-render the Markdown sourcing brief from a cached summary. Takes
`{ summary, title? }`, returns `{ markdown }`. Useful when an agentic
client already has the analysis cached and just wants the prose.

### `POST /forecast/run`
Monte-Carlo pipeline forecast. Accepts
`{ funnel: { new, outreach, screening, interview, offer }, targetDate,
now?, trials?, seed?, assumptions?: { conversion?, velocity?,
noticePeriodDays?, durationSigma? } }`. Returns
`{ probabilityByTarget, hireDate: { p10, p50, p90, anyHireProbability },
expectedHires, funnel: [{ key, here, expectedAdvancers, expectedHires }],
bottleneck, sensitivity: [{ lever, label, baseline, upliftPlus,
upliftMinus, delta }], recommendations, assumptions, trials, targetDate,
now }`. Same RNG + sampler as the in-browser engine, so the same `seed`
+ `funnel` + `targetDate` produces byte-identical numbers wherever it
runs.

```bash
curl -X POST http://127.0.0.1:8000/forecast/run \
  -H 'content-type: application/json' \
  -d '{
    "funnel": {"new": 5, "outreach": 3, "screening": 2, "interview": 1, "offer": 1},
    "targetDate": "2026-08-15",
    "trials": 3000
  }'
```

### `GET /forecast/defaults`
Returns the baseline assumption table — `conversion`, `velocity`,
`noticePeriodDays`, `durationSigma`, and the canonical `progression`
order — so a CLI / agentic client can render a what-if sandbox without
hard-coding industry priors.

### `POST /cadence/summary`
Per-candidate stage-aging + SLA engine (Cadence Studio). Accepts
`{ candidates: [{ candidateId, candidateName, roleId, roleName, stage,
stageAgeDays?, pipelineAgeDays?, matchScore?, location? }], horizonDays?,
now?, includeBrief? }`. When `stageAgeDays` is omitted the engine
synthesises a deterministic age from the `(roleId, candidateId, stage)`
hash, matching the in-browser engine. Returns `{ totalActive,
onTrackCount, atRiskCount, stalledCount, healthScore, expectedExits7d,
worstStage, worstRoleId, byStage: [{ stage, count, ageMedian, ageP75,
bands, expectedExits7d, bottleneck, health, slaDays, medianDays }],
byRole: [...], hotList: [...], items: [...], recommendations,
generatedAt }`. Both `camelCase` (TS-engine style) and `snake_case`
(curl-style) payloads accepted.

```bash
curl -X POST http://127.0.0.1:8000/cadence/summary \
  -H 'content-type: application/json' \
  -d '{
    "candidates": [
      {"candidateId": 1, "candidateName": "Ananya", "roleId": "r1",
       "roleName": "FE", "stage": "outreach", "stageAgeDays": 4.4},
      {"candidateId": 2, "candidateName": "Aarav",  "roleId": "r1",
       "roleName": "FE", "stage": "offer",     "stageAgeDays": 9.0}
    ],
    "includeBrief": true
  }'
```

### `POST /cadence/brief`
Re-render the Markdown brief from a cached summary payload. Body:
`{ summary, isoDate? }`. Returns `{ markdown }`.

### `GET /cadence/defaults`
Returns the per-stage SLA + median priors, band labels, horizon (default
7 days), and the formulas (`bandRule`, `survival7d`, `risk`) so callers
keep the calibration in sync without hard-coding numbers.

### Endpoint map

| Method | Path                          | Purpose                                                 |
|-------:|-------------------------------|---------------------------------------------------------|
| GET    | `/health`                     | liveness                                                |
| GET    | `/candidates`                 | demo candidate listing                                  |
| GET    | `/roles`                      | demo role listing                                       |
| POST   | `/match`                      | rank candidates against a query (explainable)           |
| POST   | `/outreach`                   | compose deterministic outreach email                    |
| POST   | `/interview/plan`             | tailored rubric + question bank from JD / plan          |
| POST   | `/interview/score`            | aggregate scorecard → composite + recommendation        |
| POST   | `/interview/ics`              | RFC-5545 `.ics` for proposed interview slots            |
| POST   | `/decision/summary`           | calibrated ranking + verdicts + per-dim stats           |
| POST   | `/decision/debrief`           | Markdown committee debrief                              |
| POST   | `/offer/benchmark`            | comp + equity + sign-on benchmark (P25/P50/P75/P90)     |
| POST   | `/offer/simulate`             | win-probability + per-factor logit contributions        |
| POST   | `/offer/compose`              | Markdown offer letter                                   |
| POST   | `/offer/full`                 | benchmark + simulate + compose bundle                   |
| POST   | `/peer-parity/check`          | audit a proposal against caller-supplied peers          |
| POST   | `/peer-parity/check_team`     | audit a proposal against the in-memory team pool        |
| GET    | `/peer-parity/peers`          | list peers in the team pool                             |
| POST   | `/peer-parity/peers`          | add / upsert a peer in the team pool                    |
| DELETE | `/peer-parity/peers/{id}`     | remove a peer from the team pool                        |
| POST   | `/portfolio/summary`          | portfolio rollup across every role (Command Center)     |
| POST   | `/calibration/summary`        | panel bias + reliability + de-biased ranking            |
| POST   | `/sources/summary`            | per-channel ROI rollup (Channel Studio)                 |
| POST   | `/sources/brief`              | Markdown sourcing brief from a cached summary           |
| POST   | `/forecast/run`               | Monte-Carlo pipeline forecast (Forecast Studio)         |
| GET    | `/forecast/defaults`          | baseline conversion + velocity priors                   |
| POST   | `/cadence/summary`            | per-candidate stage aging + SLA + hot list (Cadence)    |
| POST   | `/cadence/brief`              | Markdown brief from a cached cadence summary            |
| GET    | `/cadence/defaults`           | per-stage SLAs + medians + formulas                     |

---

## Project structure

```
Credicrew/
├── backend/
│   └── app/
│       ├── main.py                 # FastAPI + CORS + routers
│       ├── routers/
│       │   ├── match.py            # POST /match
│       │   ├── outreach.py         # POST /outreach
│       │   ├── interview.py        # POST /interview/{plan,score}
│       │   ├── decision.py         # POST /decision/{summary,debrief}
│       │   ├── offer.py            # POST /offer/{benchmark,simulate,compose,full}
│       │   ├── peer_parity.py      # POST /peer-parity/{check,check_team} + peers CRUD
│       │   ├── portfolio.py        # POST /portfolio/summary
│       │   ├── calibration.py      # POST /calibration/summary
│       │   ├── sources.py          # POST /sources/{summary,brief}
│       │   ├── forecast.py         # POST /forecast/run · GET /forecast/defaults
│       │   └── cadence.py          # POST /cadence/{summary,brief} · GET /cadence/defaults
│       └── services/
│           ├── match.py            # explainable engine
│           ├── outreach.py         # email composer
│           ├── interview.py        # rubric · question bank · scorecard
│           ├── decision.py         # calibrated ranking + verdicts
│           ├── offer.py            # comp band · win-prob · letter
│           ├── peer_parity.py      # regression · z-scores · inversions · suggestions
│           ├── portfolio.py        # portfolio rollup · funnel · comp forecast · health
│           ├── calibration.py      # rater bias · consensus · ICC · de-biased ranking
│           ├── sources.py          # channel attribution · ROI rollup · recommendations
│           ├── forecast.py         # mulberry32 RNG · MC pipeline simulator · sensitivity
│           └── cadence.py          # stage-age engine · band rule · survival · risk score
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── page.tsx            # Discover (search + composition + roles)
│       │   ├── hq/page.tsx         # Command Center (portfolio rollup)
│       │   ├── compass/page.tsx    # Compass — Loop Health Radar (NEW)
│       │   ├── sources/page.tsx    # Channel Studio (sourcing intelligence)
│       │   ├── cadence/page.tsx    # Cadence Studio (stage aging + SLA — NEW)
│       │   ├── pipeline/page.tsx   # Quick-saves
│       │   └── roles/
│       │       ├── page.tsx        # Roles list
│       │       ├── new/page.tsx    # New role from JD
│       │       ├── share/page.tsx  # Import a shared role
│       │       └── [id]/
│       │           ├── page.tsx    # Role detail (JD, matches, shortlist, CSV)
│       │           ├── decision/page.tsx                 # Decision Studio
│       │           ├── interview/[candidateId]/page.tsx  # Interview workspace
│       │           ├── offer/[candidateId]/page.tsx      # Offer Studio
│       │           └── calibration/page.tsx              # Calibration Studio (NEW)
│       ├── components/
│       │   ├── AgreementGrid.tsx        # candidate × dim heatmap + cell editor (NEW)
│       │   ├── CalibrationBias.tsx      # diverging interviewer-bias bars (NEW)
│       │   ├── CandidateCard.tsx
│       │   ├── CompLadder.tsx           # P25→P90 comp band with offer marker
│       │   ├── DecisionMatrix.tsx       # rubric × candidate heatmap
│       │   ├── DiversityCard.tsx
│       │   ├── InterviewStepper.tsx
│       │   ├── MatchExplain.tsx
│       │   ├── OfferLetterPreview.tsx   # print-ready offer letter renderer
│       │   ├── OutreachModal.tsx
│       │   ├── PanelDrawer.tsx          # add/remove interviewers (NEW)
│       │   ├── PeerParityPanel.tsx      # SVG scatter + per-dim bars + suggestions
│       │   ├── PeerPoolDrawer.tsx       # right-side drawer for peer CRUD
│       │   ├── PipelineAnalytics.tsx    # funnel + conversion rates
│       │   ├── QuestionCard.tsx
│       │   ├── RankShiftChart.tsx       # raw→de-biased bump chart (NEW)
│       │   ├── RecommendationRing.tsx
│       │   ├── RoleCard.tsx
│       │   ├── RubricSlider.tsx
│       │   ├── SlotProposer.tsx         # iCal slot picker
│       │   ├── StatusPill.tsx
│       │   └── WinProbabilityDial.tsx   # SVG dial + signed factor bars
│       └── lib/
│           ├── csv.ts              # tiny RFC-4180 writer + downloader
│           ├── decision.ts         # calibrated ranking · flags · debrief
│           ├── ics.ts              # RFC-5545 minimal generator
│           ├── interview.ts        # rubric · question bank · scorecard
│           ├── match.ts            # TS match engine (parity w/ backend)
│           ├── offer.ts            # comp band · win-prob · letter (parity w/ backend)
│           ├── outreach.ts         # TS email composer (parity w/ backend)
│           ├── peer_parity.ts      # regression · z-scores · inversions (parity w/ backend)
│           ├── peer_seed.ts        # 8-peer realistic seed for fresh roles
│           ├── portfolio.ts        # portfolio rollup · funnel · comp forecast · health
│           ├── compass.ts          # loop-health radar · six axes · composite (NEW)
│           ├── calibration.ts      # rater bias · consensus · ICC · de-biased ranking (parity w/ backend)
│           ├── panel_seed.ts       # deterministic biased-panel seed for a role
│           ├── sources.ts          # channel ROI · funnel · brief (parity w/ backend)
│           ├── forecast.ts         # mulberry32 RNG · MC pipeline simulator (parity w/ backend)
│           ├── cadence.ts          # stage-age engine · band rule · survival (parity w/ backend)
│           ├── pipeline.ts         # quick-save ids
│           └── roles.ts            # roles + shortlist + share-link state
└── docs/
```

---

## Roadmap
- Server-persisted roles (Postgres) so they survive across browsers.
- LLM-assisted JD parsing for messy real-world specs (still fall back to
  the deterministic path).
- Pull real per-interviewer ratings from the Interview workspace into the
  panel (today the studio seeds a panel; next, wire live scorecards in).
- ~~Per-role "team peer parity" check — flag offers that drift too far
  from the team's existing accepted offers at similar interview composite.~~ ✅ Day 27.
- ~~iCal export for an "Interview" status with proposed slots.~~ ✅ Day 17.
- ~~CSV export of a shortlist for ATS handoff.~~ ✅ Day 12.
- ~~Interview kit: tailored prompts, weighted rubric, scorecard, hire/no-hire signal.~~ ✅ Day 12.
- ~~Decision Studio: calibrated comparison, hire signal, committee debrief.~~ ✅ Day 17.
- ~~Offer Studio: comp benchmarking, accept-probability simulator, print-ready letter.~~ ✅ Day 22.
- ~~Command Center: portfolio rollup, funnel, comp forecast, health, attention feed.~~ ✅ Day 32.
- ~~Calibration Studio: rater bias, inter-rater reliability, de-biased ranking.~~ ✅ Day 37.

---

## License
MIT © 2025 Credicrew
