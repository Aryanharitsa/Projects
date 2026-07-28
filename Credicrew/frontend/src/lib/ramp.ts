// Ramp — Post-Offer Onboarding Ramp Plan Composer (Day 97 · Round-20).
//
// Every Credicrew surface up to Anchor answers a *hiring* question. Match
// ranks fit. Roles moves candidates through pipeline. Interview Kit runs
// the loop. Decision Studio aggregates the panel. Verdict tells the story
// of why you passed. Brief hands the interviewer their prep. Offer
// benchmarks comp. Reference closes the last mile before the letter goes
// out. Anchor watches drop-off risk. Compass rolls it all up. Not a
// single surface answers the question the manager types into a blank doc
// the morning the offer is signed:
//
//   "OK — they said yes. What are they doing on day 1, week 2, month 3?"
//
// Ramp is that blank doc, filled. Given a role's QueryPlan + the
// candidate's profile + (optionally) their InterviewRecord, it composes
// a deterministic 30/60/90 onboarding plan: skill-gap-driven learning
// paths, week-by-week objectives and deliverables, milestone commitments
// per window, a meeting cadence, buddy/mentor slots, and a watchpoints
// list a manager can glance at once a week to catch drift early.
//
// Same input bytes → same output bytes. Mirrored byte-for-byte in
// `backend/app/services/ramp.py`.
//
// No LLM. No network. All pure functions.
// ─────────────────────────────────────────────────────────────────────

import type { CandidateLike, QueryPlan } from '@/lib/match';
import { matchCandidate } from '@/lib/match';
import type { InterviewRecord } from '@/lib/interview';
import { summarise as summariseInterview } from '@/lib/interview';

// ─────────────────── physics constants ───────────────────

/** Weekly grain — 13 weeks ≈ 90 days. Each week is uniquely themed. */
export const RAMP_WEEKS = 13;

/** Milestone windows in days from start. */
export const WINDOW_DAYS: readonly number[] = [30, 60, 90];

/** Days per week used for hour budgeting. */
export const WORK_DAYS_PER_WEEK = 5;

/** Standard workday hours (used for time-budget splits). */
export const HOURS_PER_DAY = 8;

/** Weight vector for the readiness score.
 *  match  = base fit signal (0..1 from Match composite)
 *  loop   = interview signal density (0..1 from InterviewRecord ratings)
 *  senior = seniority-fit factor (1.0 = matched, 0.7 = stretch up,
 *           0.85 = stretch down)
 *  gaps   = 1 - (missing_skill_count / (missing + matched)); the fewer
 *           blank cells, the higher the readiness.
 *  Weights sum to 1.
 */
export const READINESS_WEIGHTS = {
  match: 0.35,
  loop: 0.30,
  senior: 0.15,
  gaps: 0.20,
} as const;

/** Skill-difficulty base hours per skill category. Used to compute the
 *  hours-of-focused-study each missing skill demands during ramp. */
export const SKILL_STUDY_HOURS: Record<SkillCategory, number> = {
  language: 12,
  frontend: 14,
  backend: 16,
  data: 18,
  infra: 20,
  ml: 22,
  cross: 10,
};

/** Weekly meeting cadence anchor per phase (used before per-role
 *  adjustment). Foundation is heavy 1:1 & shadowing; delivery loosens. */
export const MEETING_BUDGET_PER_WINDOW: Record<WindowLabel, number> = {
  m30: 8,   // 1:1 daily + 2 team stand-ups per week + 1 skip-level
  m60: 5,   // 1:1 3×/wk + weekly team retro + skip-level bi-weekly
  m90: 3,   // 1:1 2×/wk + team ritual + skip-level monthly
};

/** Seniority tier used across ramp physics. */
export type SeniorityTier = 'intern' | 'junior' | 'mid' | 'senior' | 'staff' | 'principal' | 'lead';

export const SENIORITY_RANK: Record<SeniorityTier, number> = {
  intern: 0,
  junior: 1,
  mid: 2,
  senior: 3,
  lead: 4,
  staff: 4,
  principal: 5,
};

/** Per-seniority ramp intensity multiplier — juniors demand more study
 *  time, seniors more shipping time. Applied to weekly study hours. */
export const SENIORITY_STUDY_MULT: Record<SeniorityTier, number> = {
  intern:    1.60,
  junior:    1.35,
  mid:       1.00,
  senior:    0.75,
  lead:      0.65,
  staff:     0.60,
  principal: 0.50,
};

// ─────────────────── palettes ───────────────────

/** Window label used everywhere. */
export type WindowLabel = 'm30' | 'm60' | 'm90';

export const WINDOW_ORDER: readonly WindowLabel[] = ['m30', 'm60', 'm90'];

export const WINDOW_TITLE: Record<WindowLabel, string> = {
  m30: 'First 30 days · Foundation',
  m60: 'Days 31–60 · Ownership',
  m90: 'Days 61–90 · Delivery',
};

export const WINDOW_SHORT: Record<WindowLabel, string> = {
  m30: '30d',
  m60: '60d',
  m90: '90d',
};

export const WINDOW_HEX: Record<WindowLabel, string> = {
  m30: '#38bdf8',
  m60: '#818cf8',
  m90: '#10b981',
};

/** Readiness tier for the composite score. */
export type ReadinessTier = 'guarded' | 'watch' | 'nominal' | 'strong';

export const READINESS_TIER_HEX: Record<ReadinessTier, string> = {
  guarded: '#f43f5e',
  watch:   '#f59e0b',
  nominal: '#38bdf8',
  strong:  '#10b981',
};

export const READINESS_TIER_LABEL: Record<ReadinessTier, string> = {
  guarded: 'Guarded',
  watch:   'Watch',
  nominal: 'Nominal',
  strong:  'Strong',
};

export const READINESS_TIER_BLURB: Record<ReadinessTier, string> = {
  guarded: 'Deep skill gaps + weak loop signal — plan pair-programming, block calendar for study, split M30 into two.',
  watch:   'Fit is real but with load — hold the M30 outcomes tight, defer stretch scope to M60.',
  nominal: 'Standard ramp cadence — manager can trust the plan, watch weekly.',
  strong:  'High-fit hire — accelerate scope handoff, put them on an owner track by M60.',
};

// ─────────────────── skill category map ───────────────────
//
// Mirrors the categories in `interview.ts`'s SKILL_BANK so we get one
// vocabulary across the product. Anything not listed defaults to 'cross'.

export type SkillCategory = 'language' | 'frontend' | 'backend' | 'data' | 'infra' | 'ml' | 'cross';

export const SKILL_CATEGORY: Record<string, SkillCategory> = {
  // frontend
  react:     'frontend',
  'next.js': 'frontend',
  vue:       'frontend',
  svelte:    'frontend',
  angular:   'frontend',
  tailwind:  'frontend',
  css:       'frontend',
  html:      'frontend',
  sass:      'frontend',
  // backend
  fastapi:   'backend',
  flask:     'backend',
  django:    'backend',
  express:   'backend',
  'nest.js': 'backend',
  spring:    'backend',
  'node.js': 'backend',
  // languages
  typescript: 'language',
  javascript: 'language',
  python:     'language',
  go:         'language',
  rust:       'language',
  java:       'language',
  kotlin:     'language',
  swift:      'language',
  // data
  postgres: 'data',
  mysql:    'data',
  mongodb:  'data',
  redis:    'data',
  kafka:    'data',
  rabbitmq: 'data',
  prisma:   'data',
  sqlalchemy: 'data',
  pandas:   'data',
  numpy:    'data',
  // infra
  aws:        'infra',
  gcp:        'infra',
  azure:      'infra',
  docker:     'infra',
  kubernetes: 'infra',
  terraform:  'infra',
  // ml
  pytorch:      'ml',
  tensorflow:   'ml',
  'scikit-learn': 'ml',
  ml:           'ml',
  nlp:          'ml',
  llm:          'ml',
  // cross
  graphql: 'cross',
  rest:    'cross',
  grpc:    'cross',
  cypress: 'cross',
  jest:    'cross',
  playwright: 'cross',
  pytest:  'cross',
};

export function skillCategory(skill: string): SkillCategory {
  return SKILL_CATEGORY[skill] ?? 'cross';
}

export const CATEGORY_LABEL: Record<SkillCategory, string> = {
  language: 'Language',
  frontend: 'Frontend',
  backend:  'Backend',
  data:     'Data systems',
  infra:    'Cloud & infra',
  ml:       'ML / AI',
  cross:    'Cross-cutting',
};

export const CATEGORY_HEX: Record<SkillCategory, string> = {
  language: '#a78bfa',
  frontend: '#f472b6',
  backend:  '#38bdf8',
  data:     '#fbbf24',
  infra:    '#818cf8',
  ml:       '#22d3ee',
  cross:    '#94a3b8',
};

// ─────────────────── learning resource templates ───────────────────
//
// Deterministic mini-curriculum per skill. Each entry is a small,
// hand-authored 3–4 item ladder that walks foundation → depth →
// applied practice. We prefer authoritative canonical resources over
// clickbait tutorials, and we always pair *reading* with *doing*.

export type LearningResource = {
  title: string;
  kind: 'read' | 'watch' | 'build' | 'pair' | 'read_repo';
  budgetHours: number;
  why: string;
};

type LearningRung = LearningResource[];

const LEARNING: Record<string, LearningRung> = {
  react: [
    { title: 'Read: reactive rendering model in the React docs (Rendering + Effects)', kind: 'read', budgetHours: 2, why: 'ground truth for why `useEffect` fires when it fires' },
    { title: 'Pair: rebuild the team\'s two most-touched components with a mentor', kind: 'pair', budgetHours: 4, why: 'catch our house patterns (data fetching, error boundaries)' },
    { title: 'Build: profile & fix a slow list in our app with React Profiler', kind: 'build', budgetHours: 3, why: 'own perf on day 1, not day 30' },
  ],
  'next.js': [
    { title: 'Read: App Router routing + caching + server components', kind: 'read', budgetHours: 3, why: 'server/client split is our single biggest source of bugs' },
    { title: 'Read_repo: `app/` directory — trace one request end to end', kind: 'read_repo', budgetHours: 2, why: 'RSC boundaries live where the seams live' },
    { title: 'Build: add a new page + server action + revalidateTag flow', kind: 'build', budgetHours: 4, why: 'prove the pattern lands' },
  ],
  typescript: [
    { title: 'Read: TS handbook — narrowing, generics, mapped types', kind: 'read', budgetHours: 3, why: 'we lean on discriminated unions everywhere' },
    { title: 'Build: convert one loose module to strict-mode + no `any`', kind: 'build', budgetHours: 3, why: 'muscle memory for the type gymnastics we do' },
  ],
  python: [
    { title: 'Read: `asyncio` docs (event loop, tasks, cancellation)', kind: 'read', budgetHours: 3, why: 'our backend is async-first, cancel semantics matter' },
    { title: 'Build: write a tracing decorator that covers async + sync', kind: 'build', budgetHours: 3, why: 'grounds you in what actually runs where' },
  ],
  fastapi: [
    { title: 'Read: FastAPI dependencies + background tasks + lifespan', kind: 'read', budgetHours: 2, why: 'our request-scoped session pattern lives here' },
    { title: 'Pair: walk a full request path — router → service → repo → DB', kind: 'pair', budgetHours: 3, why: 'so you find *our* layering, not the docs\' example' },
    { title: 'Build: add a new endpoint with validation, tests, and error shape', kind: 'build', budgetHours: 4, why: 'first patch, small, shippable' },
  ],
  postgres: [
    { title: 'Read: EXPLAIN ANALYZE — reading the plan', kind: 'read', budgetHours: 2, why: 'query review is a house sport here' },
    { title: 'Read_repo: the migration folder — patterns for zero-downtime', kind: 'read_repo', budgetHours: 2, why: 'we do these weekly, hard to unlearn wrong habits' },
    { title: 'Build: write a slow query, then fix it with an index', kind: 'build', budgetHours: 3, why: 'closing the loop on the "why" of the plan' },
  ],
  mysql: [
    { title: 'Read: InnoDB isolation levels + gap locks', kind: 'read', budgetHours: 2, why: 'phantom-read bugs cost us a weekend last quarter' },
    { title: 'Build: reproduce a deadlock, then fix it', kind: 'build', budgetHours: 3, why: 'the fix teaches the causal model' },
  ],
  mongodb: [
    { title: 'Read: schema design patterns (embed vs reference)', kind: 'read', budgetHours: 2, why: 'we mix both — knowing when matters' },
    { title: 'Build: model a nested doc + write an aggregation pipeline', kind: 'build', budgetHours: 3, why: 'gets aggregation reflexes on day 1' },
  ],
  redis: [
    { title: 'Read: expiration + pub/sub + streams overview', kind: 'read', budgetHours: 2, why: 'we lean on all three, one team member per surface' },
    { title: 'Build: implement a small rate limiter with token bucket', kind: 'build', budgetHours: 2, why: 'grounds you in atomic ops' },
  ],
  kafka: [
    { title: 'Read: consumer groups + rebalance + at-least-once semantics', kind: 'read', budgetHours: 3, why: 'idempotence is our contract with downstream' },
    { title: 'Build: write a consumer with manual commit + retry', kind: 'build', budgetHours: 4, why: 'the mental model only sticks when you fail once' },
  ],
  aws: [
    { title: 'Read: IAM policy structure + resource-based vs identity-based', kind: 'read', budgetHours: 2, why: 'least-privilege is the most-broken instinct' },
    { title: 'Build: stand up a small VPC + Lambda + S3 with Terraform', kind: 'build', budgetHours: 4, why: 'you inherit our patterns by running them' },
  ],
  gcp: [
    { title: 'Read: IAM + service accounts + workload identity', kind: 'read', budgetHours: 2, why: 'workload identity is the pattern in our house' },
    { title: 'Build: deploy a small Cloud Run + Pub/Sub pipeline', kind: 'build', budgetHours: 4, why: 'the shape of our data plane' },
  ],
  azure: [
    { title: 'Read: RBAC + managed identities', kind: 'read', budgetHours: 2, why: 'managed identity is our default' },
    { title: 'Build: deploy an app service + storage acct + KV via Bicep', kind: 'build', budgetHours: 4, why: 'the shape of our control plane' },
  ],
  docker: [
    { title: 'Read: layer caching + multi-stage builds', kind: 'read', budgetHours: 2, why: 'our CI budget lives in the Dockerfile' },
    { title: 'Build: shrink an image by half without breaking startup', kind: 'build', budgetHours: 2, why: 'proves you can read a Dockerfile' },
  ],
  kubernetes: [
    { title: 'Read: workloads (Deploy/StatefulSet/Job) + probes', kind: 'read', budgetHours: 3, why: 'readiness/liveness contracts trip everyone once' },
    { title: 'Build: deploy a stateful app, then break a probe & fix it', kind: 'build', budgetHours: 4, why: 'the pain memory is worth 100 pages of docs' },
  ],
  terraform: [
    { title: 'Read: state file, backends, modules', kind: 'read', budgetHours: 2, why: 'state is where operators fight each other' },
    { title: 'Build: import an existing resource into a module', kind: 'build', budgetHours: 3, why: 'proves you can talk to the state file' },
  ],
  graphql: [
    { title: 'Read: N+1 patterns + dataloader', kind: 'read', budgetHours: 2, why: 'we ship with dataloaders on every resolver' },
    { title: 'Build: add a field + resolver + tests to our schema', kind: 'build', budgetHours: 3, why: 'closes the loop on schema-first workflow' },
  ],
  rest: [
    { title: 'Read: HTTP semantics + idempotency keys', kind: 'read', budgetHours: 2, why: 'our retry contract lives on those keys' },
    { title: 'Build: add a versioned endpoint + contract tests', kind: 'build', budgetHours: 3, why: 'contract tests are how we prevent regressions' },
  ],
  ml: [
    { title: 'Read: our model card + eval harness', kind: 'read_repo', budgetHours: 2, why: 'you inherit the metric before the model' },
    { title: 'Build: run the eval harness end-to-end and swap one baseline', kind: 'build', budgetHours: 4, why: 'muscle memory for what "improved" means' },
  ],
  llm: [
    { title: 'Read: our prompt registry + eval JSONL', kind: 'read_repo', budgetHours: 2, why: 'prompts live in git; edits go through PR' },
    { title: 'Build: add a new prompt + eval case + regression check', kind: 'build', budgetHours: 3, why: 'first patch, safe, shippable' },
  ],
};

/** Category-level fallback rung for skills we don't have a bespoke rung
 *  for. Deterministic per category, no LLM. */
export const CATEGORY_RUNG: Record<SkillCategory, LearningRung> = {
  language: [
    { title: 'Read: language spec section that covers the ownership / typing model', kind: 'read', budgetHours: 3, why: 'shortest path to writing idiomatic code' },
    { title: 'Build: port a small utility from your prior stack to ours', kind: 'build', budgetHours: 3, why: 'transferring instincts is the whole task' },
  ],
  frontend: [
    { title: 'Read: our design-system README + storybook', kind: 'read_repo', budgetHours: 2, why: 'we compose, not restyle' },
    { title: 'Build: ship one componentised card in a real page', kind: 'build', budgetHours: 4, why: 'proves you can read our styling contract' },
  ],
  backend: [
    { title: 'Read: our service layout doc + boundary conventions', kind: 'read_repo', budgetHours: 2, why: 'service seams are the hardest thing to unlearn' },
    { title: 'Build: add a new endpoint with validation, tests, and error shape', kind: 'build', budgetHours: 4, why: 'small, safe, teaches the shape' },
  ],
  data: [
    { title: 'Read: our schema + migration patterns', kind: 'read_repo', budgetHours: 2, why: 'we do zero-downtime migrations weekly' },
    { title: 'Build: write a slow query, fix with an index, benchmark', kind: 'build', budgetHours: 3, why: 'closes the loop on the "why"' },
  ],
  infra: [
    { title: 'Read: our infra README + on-call runbook', kind: 'read_repo', budgetHours: 3, why: 'you inherit our patterns by seeing them' },
    { title: 'Build: shadow one deploy and one rollback in staging', kind: 'pair', budgetHours: 4, why: 'the muscle memory for the button' },
  ],
  ml: [
    { title: 'Read: our model card + eval harness', kind: 'read_repo', budgetHours: 2, why: 'you inherit the metric before the model' },
    { title: 'Build: swap one baseline and re-run eval', kind: 'build', budgetHours: 4, why: 'grounds you in what "improved" means' },
  ],
  cross: [
    { title: 'Read: our engineering handbook + code-review guide', kind: 'read_repo', budgetHours: 2, why: 'our review ritual is where mid-level engineers get made' },
    { title: 'Build: land one docs PR fixing something you tripped on', kind: 'build', budgetHours: 2, why: 'first PR = smallest, highest-signal patch' },
  ],
};

export function learningRung(skill: string): LearningRung {
  const rung = LEARNING[skill];
  if (rung && rung.length) return rung;
  const cat = skillCategory(skill);
  return CATEGORY_RUNG[cat];
}

// ─────────────────── week theme sequence ───────────────────

export const WEEK_THEME_BY_WEEK: readonly string[] = [
  'Land: environment, buddies, calendar', // 1
  'Trace: read one request end to end',   // 2
  'Ship: first small PR under supervision', // 3
  'Read: onboarding docs + on-call ramp',   // 4
  'Own: pick up first small ticket',        // 5
  'Extend: touch a new service',            // 6
  'Review: give first code-review',         // 7
  'Design: sketch a feature, walk the RFC', // 8
  'Deliver: land a mid-sized feature',      // 9
  'Handoff: rotate on-call under mentorship', // 10
  'Lead: run one design review',            // 11
  'Compress: retro + own one KPI dial',     // 12
  'Steady state: 90-day self-review',       // 13
];

/** Which window a week (1-indexed) belongs to. */
export function weekWindow(week: number): WindowLabel {
  if (week <= 4) return 'm30';
  if (week <= 8) return 'm60';
  return 'm90';
}

// ─────────────────── input & output types ───────────────────

export type RampInput = {
  roleId: string;
  candidateId: number;
  plan: QueryPlan;
  candidate: CandidateLike;
  /** Optional signal source from the interview loop. */
  interview?: InterviewRecord;
  /** Optional start date (ISO or ms). Defaults to today. */
  startAt?: number;
  /** If true, mark this as a stretch role (level bump). */
  stretchUp?: boolean;
};

export type SkillGap = {
  skill: string;
  category: SkillCategory;
  targetHours: number;        // total hours to close the gap
  rung: LearningResource[];   // ordered curriculum
  window: WindowLabel;        // window the study is anchored in
};

export type LoopSignal = {
  strengths: string[];        // dim keys with rating >=4
  weaknesses: string[];       // dim keys with rating <=2
  loopComposite: number | null; // 0..100 or null if no ratings
};

export type Milestone = {
  window: WindowLabel;
  title: string;
  outcomes: string[];        // 3–4 measurable outcomes
  focus: string[];           // skill / dim keys to invest in
  meetings: number;          // meetings/week for the window
  weekRange: [number, number];
};

export type WeekPlan = {
  week: number;              // 1..13
  window: WindowLabel;
  theme: string;
  objectives: string[];      // 2–3
  activities: string[];      // 3–5 concrete steps
  deliverables: string[];    // 1–2
  meetings: number;          // meetings this week
  hoursStudy: number;
  hoursShipping: number;
  spotlightSkill?: string;   // one gap this week emphasises
};

export type BuddySlot = {
  role: 'mentor' | 'buddy' | 'skip_level' | 'on_call_pair';
  focus: string;             // what they cover
  hoursPerWeek: number;
  windows: WindowLabel[];    // when they're active
  why: string;
};

export type Watchpoint = {
  week: number;
  category: 'engagement' | 'progress' | 'load' | 'ownership';
  signal: string;            // observable symptom
  action: string;            // what the manager does
};

export type CadenceItem = {
  ritual: string;
  frequency: string;
  window: WindowLabel[];
  minutes: number;
  purpose: string;
};

export type RampCost = {
  candidateStudyHours: number;
  candidateShippingHours: number;
  mentorHours: number;
  buddyHours: number;
  totalOnboardingHours: number;
};

export type RampHealth = {
  readiness: number;          // 0..100
  tier: ReadinessTier;
  stretchScore: number;       // 0..100 — how much stretch this role is
  coveragePct: number;        // % of role-plan skills already matched
  loopComposite: number | null;
  meetingLoadIndex: number;   // 0..100
};

export type RampSummary = {
  input: {
    roleId: string;
    candidateId: number;
    candidateName?: string;
    seniority?: SeniorityTier;
    location?: string;
    stretchUp: boolean;
    startAt: number;
  };
  health: RampHealth;
  loop: LoopSignal;
  gaps: SkillGap[];
  milestones: Milestone[];
  weeks: WeekPlan[];
  buddies: BuddySlot[];
  cadence: CadenceItem[];
  watchpoints: Watchpoint[];
  cost: RampCost;
  cost_ratio: number;         // study : ship ratio, 0..1 lower = shipper
  narrative: string;          // one-paragraph headline
};

// ─────────────────── deterministic helpers ───────────────────

/** Deterministic 32-bit hash of a string (djb2). Used only where we
 *  need small variation between candidates without any RNG. */
function hash32(s: string): number {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
  return h >>> 0;
}

/** Clamp to [lo, hi]. */
function clamp(x: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, x));
}

/** Round to 1 decimal for user-facing hours. */
function round1(x: number): number { return Math.round(x * 10) / 10; }

// ─────────────────── loop signal harvest ───────────────────

/** From a rated InterviewRecord, extract dim strengths (rating >=4) and
 *  weaknesses (rating <=2). Returns loopComposite from `summarise`. */
export function harvestLoopSignal(record?: InterviewRecord): LoopSignal {
  if (!record) return { strengths: [], weaknesses: [], loopComposite: null };
  const latest: Record<string, number | null> = {};
  for (const dim of record.rubric) latest[dim.key] = null;
  for (const stage of record.stages) {
    for (const score of stage.scores) {
      if (score.rating != null) latest[score.key] = score.rating;
    }
  }
  const strengths: string[] = [];
  const weaknesses: string[] = [];
  for (const [k, v] of Object.entries(latest)) {
    if (v == null) continue;
    if (v >= 4) strengths.push(k);
    else if (v <= 2) weaknesses.push(k);
  }
  strengths.sort();
  weaknesses.sort();
  const s = summariseInterview(record);
  const loopComposite = s.ratedCount > 0 ? Math.round(s.composite) : null;
  return { strengths, weaknesses, loopComposite };
}

// ─────────────────── seniority coercion ───────────────────

export function coerceSeniority(s?: string): SeniorityTier | undefined {
  if (!s) return undefined;
  const k = s.toLowerCase();
  if (k in SENIORITY_RANK) return k as SeniorityTier;
  return undefined;
}

/** Seniority factor between wanted (role) and candidate. Returns:
 *   1.00  when tiers align,
 *   0.85  when candidate is one tier above (stretch down — over-tenured),
 *   0.75  when candidate is one tier below (stretch up — learn on job),
 *   0.55  when > 1 tier apart. */
export function seniorityFactor(wanted?: SeniorityTier, candidate?: SeniorityTier): number {
  if (!wanted || !candidate) return 0.85;
  const w = SENIORITY_RANK[wanted];
  const c = SENIORITY_RANK[candidate];
  const diff = c - w;
  if (diff === 0) return 1.00;
  if (diff === 1) return 0.85;
  if (diff === -1) return 0.75;
  return 0.55;
}

// ─────────────────── skill gap synthesis ───────────────────

/** Convert missing skills into a gap ladder anchored on the right
 *  window. First 2 gaps drop into m30, next 2 into m60, rest into m90. */
export function synthesiseGaps(missing: string[]): SkillGap[] {
  const out: SkillGap[] = [];
  const uniq = Array.from(new Set(missing));
  for (let i = 0; i < uniq.length; i++) {
    const skill = uniq[i];
    const category = skillCategory(skill);
    const baseHours = SKILL_STUDY_HOURS[category];
    const rung = learningRung(skill);
    const window: WindowLabel = i < 2 ? 'm30' : i < 4 ? 'm60' : 'm90';
    out.push({ skill, category, targetHours: baseHours, rung, window });
  }
  return out;
}

// ─────────────────── milestones ───────────────────

/** Pick the 3–4 measurable outcomes per window. Deterministic template
 *  seeded on role skills + candidate profile. */
function milestonesFor(
  plan: QueryPlan,
  candidate: CandidateLike,
  gaps: SkillGap[],
  loop: LoopSignal,
  seniority?: SeniorityTier,
): Milestone[] {
  const skillsHead = plan.skills.slice(0, 3);
  const primary = skillsHead[0] ?? 'the stack';
  const secondary = skillsHead[1] ?? 'the codebase';
  const tertiary = skillsHead[2] ?? 'the team';
  const gapCount = gaps.length;
  const strongestLoop = loop.strengths[0];

  const m30: Milestone = {
    window: 'm30',
    title: WINDOW_TITLE.m30,
    weekRange: [1, 4],
    meetings: MEETING_BUDGET_PER_WINDOW.m30,
    focus: [
      ...skillsHead,
      ...gaps.filter(g => g.window === 'm30').map(g => g.skill),
    ].slice(0, 4),
    outcomes: [
      `Land: dev env + docs + calendar + buddies signed off by end of week 1`,
      `Trace one request end-to-end through ${primary} → ${secondary} and write a public note`,
      `Ship first PR (docs fix or small refactor) with two reviewers signing off`,
      gapCount > 0
        ? `Complete study ladder for ${gaps.filter(g => g.window === 'm30').map(g => g.skill).slice(0, 2).join(' + ') || 'the top skill gap'}`
        : `Present the on-call runbook back to the mentor in own words`,
    ],
  };

  const m60: Milestone = {
    window: 'm60',
    title: WINDOW_TITLE.m60,
    weekRange: [5, 8],
    meetings: MEETING_BUDGET_PER_WINDOW.m60,
    focus: [
      ...skillsHead,
      ...gaps.filter(g => g.window === 'm60').map(g => g.skill),
      strongestLoop ?? '',
    ].filter(Boolean).slice(0, 4),
    outcomes: [
      `Own and land a first mid-sized ticket in ${secondary} with a mentor doing code-review`,
      `Give first code-review on someone else's PR (comment on design, not style)`,
      seniority && SENIORITY_RANK[seniority] >= 3
        ? `Draft a small RFC for a scoped change to ${tertiary} and get one round of feedback`
        : `Pair with mentor on one on-call rotation (secondary responder)`,
      gapCount > 2
        ? `Close remaining ${gapCount - 2} skill gap(s) with hands-on build tasks`
        : `Take secondary ownership of one existing feature dial (metric or SLA)`,
    ],
  };

  const m90: Milestone = {
    window: 'm90',
    title: WINDOW_TITLE.m90,
    weekRange: [9, 13],
    meetings: MEETING_BUDGET_PER_WINDOW.m90,
    focus: [
      ...skillsHead,
      ...gaps.filter(g => g.window === 'm90').map(g => g.skill),
    ].slice(0, 4),
    outcomes: [
      `Lead one design review or RFC for a feature landing in the next quarter`,
      `Land a mid- to large-sized feature end-to-end (design → ship → measure)`,
      seniority && SENIORITY_RANK[seniority] >= 3
        ? `Take primary ownership of a metric dial and drive one measurable move`
        : `Rotate to primary on-call responder for a week with mentor shadow`,
      `Write a 90-day self-review + retro; identify 2 things to do differently next quarter`,
    ],
  };

  return [m30, m60, m90];
}

// ─────────────────── weekly plan ───────────────────

function buildWeeks(
  plan: QueryPlan,
  gaps: SkillGap[],
  loop: LoopSignal,
  seniority?: SeniorityTier,
  stretch: boolean = false,
): WeekPlan[] {
  const studyMult = (seniority && SENIORITY_STUDY_MULT[seniority]) ?? 1.0;
  const stretchAdd = stretch ? 4 : 0; // stretch roles add 4h/wk study

  const skillsHead = plan.skills.slice(0, 3);
  const gapByWindow = {
    m30: gaps.filter(g => g.window === 'm30'),
    m60: gaps.filter(g => g.window === 'm60'),
    m90: gaps.filter(g => g.window === 'm90'),
  };

  const weeks: WeekPlan[] = [];
  for (let w = 1; w <= RAMP_WEEKS; w++) {
    const window = weekWindow(w);
    const budget = MEETING_BUDGET_PER_WINDOW[window];
    // Meetings taper *within* a window too — first week of a window is
    // heavier than the last.
    const posInWindow =
      window === 'm30' ? (w - 1) / 3 :
      window === 'm60' ? (w - 5) / 3 :
                        (w - 9) / 4;
    const meetings = Math.round(budget - posInWindow * (budget * 0.35));
    const gapPool = gapByWindow[window];
    const spotlight = gapPool[w % Math.max(gapPool.length, 1)]?.skill;
    const theme = WEEK_THEME_BY_WEEK[w - 1];

    const baseStudy =
      window === 'm30' ? 16 :
      window === 'm60' ? 10 :
                        6;
    const hoursStudy = round1(clamp((baseStudy + stretchAdd) * studyMult, 3, 28));
    const hoursShipping = round1(clamp(WORK_DAYS_PER_WEEK * HOURS_PER_DAY - hoursStudy - meetings, 6, 40));

    const objectives = objectivesForWeek(w, skillsHead, gapPool, loop);
    const activities = activitiesForWeek(w, spotlight, loop);
    const deliverables = deliverablesForWeek(w);

    weeks.push({
      week: w,
      window,
      theme,
      objectives,
      activities,
      deliverables,
      meetings,
      hoursStudy,
      hoursShipping,
      spotlightSkill: spotlight,
    });
  }
  return weeks;
}

function objectivesForWeek(
  week: number,
  skillsHead: string[],
  gapPool: SkillGap[],
  loop: LoopSignal,
): string[] {
  const first = skillsHead[0] ?? 'the stack';
  const gap = gapPool[week % Math.max(gapPool.length, 1)]?.skill;
  switch (week) {
    case 1:
      return [
        'Complete dev-env setup, access, and calendar',
        `Meet buddy + mentor + manager 1:1 by EOW`,
        'Ship a "hello world" PR (docs typo counts)',
      ];
    case 2:
      return [
        `Trace one full user request through ${first}`,
        gap ? `Start ladder for ${gap} (read section)` : 'Read on-call runbook end to end',
        'Attend all team rituals as observer',
      ];
    case 3:
      return [
        'Pick up a first small ticket (< 1 day of shipping work)',
        gap ? `Ladder for ${gap} — pair with mentor` : 'Shadow one on-call primary',
        'Give first thumbs-up on a peer\'s PR',
      ];
    case 4:
      return [
        'Land the small ticket, close 30-day check-in',
        loop.weaknesses[0]
          ? `Deliberate practice on: ${loop.weaknesses[0]}`
          : 'Recap 30d learnings in a public note',
        'Confirm 60-day scope with manager',
      ];
    case 5:
      return [
        'Take first mid-sized ticket (2–3 days)',
        gap ? `Build task for ${gap}` : 'Design-review a peer\'s RFC',
        'Attend design review, ask one question',
      ];
    case 6:
      return [
        'Ship the mid-sized ticket',
        gap ? `Close ladder for ${gap}` : 'Pick one metric dial to shadow',
        'Give a real code-review (not just approve)',
      ];
    case 7:
      return [
        'Take secondary on-call rotation',
        'Draft an RFC or design sketch',
        'Present one lesson to the team (15 minutes)',
      ];
    case 8:
      return [
        'Close 60-day check-in',
        'Own one small feature dial (metric or SLA)',
        'Retro: what to change for M90',
      ];
    case 9:
      return [
        'Start the M90 anchor feature (design phase)',
        'Rotate on-call primary with shadow',
        'First 1:1 skip-level',
      ];
    case 10:
      return [
        'Continue anchor feature (build phase)',
        'Lead one design review',
        'Handoff one earlier surface to next-onboarder',
      ];
    case 11:
      return [
        'Ship anchor feature to staging',
        'Own the roll-out plan for the feature',
        'Retro on one thing that broke early ramp',
      ];
    case 12:
      return [
        'Ship anchor feature to production',
        'Take primary ownership of the metric dial',
        'Write 90-day self-review',
      ];
    case 13:
      return [
        'Close 90-day check-in with manager',
        'Present retro to team + manager',
        'Set Q+1 goals with manager',
      ];
    default:
      return ['Sync with mentor', 'Land pending work'];
  }
}

function activitiesForWeek(week: number, spotlight: string | undefined, loop: LoopSignal): string[] {
  const out: string[] = [];
  const s = spotlight ?? 'the primary stack';
  if (week <= 2) {
    out.push(`Read: architecture doc + folder tour with buddy`);
    out.push(`Pair: one 2-hour session on ${s} with mentor`);
    out.push(`Build: fork the repo, run tests locally, break one on purpose`);
  } else if (week <= 4) {
    out.push(`Read: on-call runbook + last 4 incident postmortems`);
    out.push(`Ship: land the "first PR" and the "first small ticket"`);
    out.push(`Shadow: attend the on-call rotation as observer`);
  } else if (week <= 6) {
    out.push(`Build: complete build-task from ${s} ladder`);
    out.push(`Review: post one substantive design comment on a peer PR`);
    out.push(`Write: 60d note — what surprised you, what you'd change`);
  } else if (week <= 8) {
    out.push(`Own: draft an RFC on a scoped change`);
    out.push(`Rotate: secondary on-call for one week`);
    if (loop.weaknesses[0]) out.push(`Practice: deliberate work on ${loop.weaknesses[0]}`);
    else out.push(`Teach: 15-min lesson on something you now know`);
  } else if (week <= 10) {
    out.push(`Design: RFC review for anchor feature`);
    out.push(`Build: implement the anchor feature`);
    out.push(`Handoff: pair with next new-hire on their week-1`);
  } else if (week <= 12) {
    out.push(`Ship: stage → prod rollout with feature flag`);
    out.push(`Measure: watch the metric dial for 48h post-launch`);
    out.push(`Retro: write and share the retro doc`);
  } else {
    out.push(`Present: 90-day retro + Q+1 plan`);
    out.push(`Ceremony: skip-level 1:1 to close ramp`);
    out.push(`Reset: switch to team-standard cadence`);
  }
  return out;
}

function deliverablesForWeek(week: number): string[] {
  switch (week) {
    case 1: return ['Signed-off dev env + first PR merged'];
    case 2: return ['Public trace note for one request path'];
    case 3: return ['First small ticket landed'];
    case 4: return ['30d check-in signed by manager'];
    case 5: return ['First code review with substantive feedback'];
    case 6: return ['Mid-sized ticket landed', 'Ladder close-out note'];
    case 7: return ['RFC draft in the repo', 'On-call shadow signed off'];
    case 8: return ['60d check-in signed by manager'];
    case 9: return ['RFC review meeting on calendar'];
    case 10: return ['Anchor feature in review'];
    case 11: return ['Anchor feature in staging'];
    case 12: return ['Anchor feature in production'];
    case 13: return ['90d self-review + retro doc'];
    default: return ['—'];
  }
}

// ─────────────────── buddies ───────────────────

function buildBuddies(plan: QueryPlan, seniority?: SeniorityTier, stretchUp = false): BuddySlot[] {
  const primarySkill = plan.skills[0] ?? 'the stack';
  const secondarySkill = plan.skills[1] ?? 'the codebase';
  const buddyHours = seniority && SENIORITY_RANK[seniority] <= 1 ? 4 : 2;
  const mentorHours = stretchUp ? 4 : 3;
  return [
    {
      role: 'buddy',
      focus: `Day-to-day questions, environment, team norms`,
      hoursPerWeek: buddyHours,
      windows: ['m30'],
      why: 'Cuts the "is it dumb to ask?" hesitation in the first two weeks',
    },
    {
      role: 'mentor',
      focus: `Technical depth in ${primarySkill}; pairs on hard PRs`,
      hoursPerWeek: mentorHours,
      windows: ['m30', 'm60', 'm90'],
      why: 'Owns the technical calibration and code-review pattern',
    },
    {
      role: 'skip_level',
      focus: `Career direction, blockers not visible to the manager`,
      hoursPerWeek: 1,
      windows: ['m60', 'm90'],
      why: 'The one relationship a new hire can\'t self-schedule but always needs',
    },
    {
      role: 'on_call_pair',
      focus: `Shadow primary responder, then pair as secondary on ${secondarySkill}`,
      hoursPerWeek: 2,
      windows: ['m60', 'm90'],
      why: 'On-call is the fastest reality-check on the mental model',
    },
  ];
}

// ─────────────────── cadence ───────────────────

function buildCadence(seniority?: SeniorityTier): CadenceItem[] {
  const isSenior = seniority && SENIORITY_RANK[seniority] >= 3;
  return [
    {
      ritual: '1:1 with manager',
      frequency: 'Daily in week 1 → 3×/wk in M30 → weekly through M90',
      window: ['m30', 'm60', 'm90'],
      minutes: 30,
      purpose: 'Front-loads blockers, protects manager time later',
    },
    {
      ritual: 'Buddy sync',
      frequency: '3×/wk in M30, then optional',
      window: ['m30'],
      minutes: 20,
      purpose: 'Cuts small-friction cost in the first month',
    },
    {
      ritual: 'Mentor pair session',
      frequency: `1× 2h/wk in M30 · 1× 1h/wk in M60+M90`,
      window: ['m30', 'm60', 'm90'],
      minutes: 60,
      purpose: 'Technical calibration + code-review pattern',
    },
    {
      ritual: 'Skip-level',
      frequency: 'Bi-weekly in M60, monthly in M90',
      window: ['m60', 'm90'],
      minutes: 30,
      purpose: 'Catches things a manager 1:1 won\'t surface',
    },
    {
      ritual: 'Team standup',
      frequency: 'Team default cadence',
      window: ['m30', 'm60', 'm90'],
      minutes: 15,
      purpose: 'Baseline visibility on team work',
    },
    {
      ritual: isSenior ? 'RFC review' : 'Design review',
      frequency: isSenior ? 'Owned in M60' : 'Attended in M30, co-drives in M90',
      window: isSenior ? ['m60', 'm90'] : ['m30', 'm60', 'm90'],
      minutes: 60,
      purpose: isSenior ? 'Anchor for early scope handoff' : 'Learn our design bar by proximity',
    },
    {
      ritual: 'On-call rotation',
      frequency: 'Shadow in M30, secondary in M60, primary in M90',
      window: ['m30', 'm60', 'm90'],
      minutes: 0,
      purpose: 'Fastest reality-check on the operational model',
    },
  ];
}

// ─────────────────── watchpoints ───────────────────

function buildWatchpoints(
  gaps: SkillGap[],
  loop: LoopSignal,
  seniority?: SeniorityTier,
  match?: { score: number },
): Watchpoint[] {
  const out: Watchpoint[] = [];
  out.push({
    week: 1,
    category: 'engagement',
    signal: 'Buddy has not been engaged (no message in Slack)',
    action: 'Ping the buddy directly, hold a 15-min intro yourself',
  });
  out.push({
    week: 2,
    category: 'progress',
    signal: 'No PR opened by EOW-2 (not even docs)',
    action: 'Sit with them to unblock the environment or scope',
  });
  if (gaps.length >= 2) {
    out.push({
      week: 3,
      category: 'load',
      signal: `Study progress on ${gaps[0].skill} + ${gaps[1].skill} is < 50% of ladder`,
      action: 'Cut a ticket, protect study time on the calendar',
    });
  }
  if (loop.weaknesses.length > 0) {
    out.push({
      week: 4,
      category: 'progress',
      signal: `Weak loop dim (${loop.weaknesses[0]}) has not shown up in code-review notes`,
      action: 'Deliberately assign a task that surfaces that dim; observe',
    });
  }
  if (match && match.score < 60) {
    out.push({
      week: 5,
      category: 'ownership',
      signal: `Composite match was ${match.score} — thin fit; watch for hesitation on first ticket`,
      action: 'Rebalance the mid-sized ticket into two smaller ones',
    });
  }
  out.push({
    week: 6,
    category: 'engagement',
    signal: 'No code-review comments given on peer PRs',
    action: 'Pair with mentor on one review, then have them do the next solo',
  });
  out.push({
    week: 8,
    category: 'progress',
    signal: '60d check-in slips more than 3 days',
    action: 'Absolute reset — cut everything else, run the check-in this week',
  });
  if (seniority && SENIORITY_RANK[seniority] >= 3) {
    out.push({
      week: 9,
      category: 'ownership',
      signal: 'No draft RFC by W9 for a senior+ hire',
      action: 'Nominate a scoped project, block a 4h RFC session',
    });
  }
  out.push({
    week: 11,
    category: 'load',
    signal: 'Study/shipping ratio is still > 40% at W11',
    action: 'Move gap-closing to background; foreground shipping',
  });
  out.push({
    week: 12,
    category: 'ownership',
    signal: 'No metric dial owned; anchor feature not landed',
    action: 'Hold; extend M90 by 2 weeks; re-plan',
  });
  return out;
}

// ─────────────────── readiness score ───────────────────

export function readinessScore(args: {
  matchScore: number;
  loopComposite: number | null;
  seniorityFactor: number;
  matchedCount: number;
  missingCount: number;
}): { readiness: number; components: Record<string, number> } {
  const matchN = clamp(args.matchScore / 100, 0, 1);
  const loopN = args.loopComposite == null ? 0.5 : clamp(args.loopComposite / 100, 0, 1);
  const seniorN = clamp(args.seniorityFactor, 0, 1);
  const total = args.matchedCount + args.missingCount;
  const gapsN = total > 0 ? args.matchedCount / total : 0.7;

  const readiness =
    matchN * READINESS_WEIGHTS.match +
    loopN * READINESS_WEIGHTS.loop +
    seniorN * READINESS_WEIGHTS.senior +
    gapsN * READINESS_WEIGHTS.gaps;

  const scaled = Math.round(clamp(readiness, 0, 1) * 100);

  return {
    readiness: scaled,
    components: {
      match: Math.round(matchN * 100),
      loop: Math.round(loopN * 100),
      senior: Math.round(seniorN * 100),
      gaps: Math.round(gapsN * 100),
    },
  };
}

export function readinessTier(readiness: number): ReadinessTier {
  if (readiness >= 82) return 'strong';
  if (readiness >= 65) return 'nominal';
  if (readiness >= 48) return 'watch';
  return 'guarded';
}

// ─────────────────── cost roll-up ───────────────────

function costRollup(
  weeks: WeekPlan[],
  buddies: BuddySlot[],
): RampCost {
  let candidateStudyHours = 0;
  let candidateShippingHours = 0;
  for (const w of weeks) {
    candidateStudyHours += w.hoursStudy;
    candidateShippingHours += w.hoursShipping;
  }
  // Mentor & buddy hours summed across the 13-week ramp based on which
  // windows each role is active in.
  const windowsWeeks: Record<WindowLabel, number> = { m30: 4, m60: 4, m90: 5 };
  let mentorHours = 0;
  let buddyHours = 0;
  for (const b of buddies) {
    const activeWeeks = b.windows.reduce((s, w) => s + windowsWeeks[w], 0);
    const h = activeWeeks * b.hoursPerWeek;
    if (b.role === 'mentor') mentorHours += h;
    else buddyHours += h;
  }
  const totalOnboardingHours =
    candidateStudyHours + candidateShippingHours + mentorHours + buddyHours;
  return {
    candidateStudyHours: round1(candidateStudyHours),
    candidateShippingHours: round1(candidateShippingHours),
    mentorHours: round1(mentorHours),
    buddyHours: round1(buddyHours),
    totalOnboardingHours: round1(totalOnboardingHours),
  };
}

// ─────────────────── narrative ───────────────────

function makeNarrative(
  input: RampInput,
  health: RampHealth,
  loop: LoopSignal,
  gaps: SkillGap[],
  match: { score: number; matched: string[]; missing: string[] },
  seniority?: SeniorityTier,
): string {
  const first = input.candidate.name?.split(/\s+/)[0] ?? 'the hire';
  const primary = input.plan.skills[0] ?? 'the stack';
  const tierBlurb = READINESS_TIER_BLURB[health.tier];
  const gapPhrase = gaps.length === 0
    ? 'No named skill gap on paper'
    : `Named gaps: ${gaps.slice(0, 3).map(g => g.skill).join(', ')}${gaps.length > 3 ? `, +${gaps.length - 3}` : ''}`;
  const loopPhrase = loop.loopComposite == null
    ? 'no loop signal yet'
    : `loop composite ${loop.loopComposite}/100${loop.strengths[0] ? `, strongest dim: ${loop.strengths[0]}` : ''}`;
  const seniorPhrase = seniority ? `${seniority} tier` : 'tier unset';
  const stretchNote = input.stretchUp ? ' (stretch role — level bump)' : '';
  return `${first} · match ${match.score}/100 on ${primary} · ${loopPhrase} · ${seniorPhrase}${stretchNote}. ${gapPhrase}. Readiness ${health.readiness}/100 · ${READINESS_TIER_LABEL[health.tier]} — ${tierBlurb}`;
}

// ─────────────────── main entry ───────────────────

export function composeRamp(input: RampInput): RampSummary {
  const seniority = coerceSeniority(input.plan.seniority) ?? coerceSeniority(input.candidate.role);
  const stretch = input.stretchUp === true;

  const match = matchCandidate(input.plan, input.candidate);
  const loop = harvestLoopSignal(input.interview);
  const senFactor = seniorityFactor(
    coerceSeniority(input.plan.seniority),
    coerceSeniority(input.candidate.role) ?? seniority,
  );

  const gaps = synthesiseGaps(match.missingSkills);

  const { readiness } = readinessScore({
    matchScore: match.score,
    loopComposite: loop.loopComposite,
    seniorityFactor: senFactor,
    matchedCount: match.matchedSkills.length,
    missingCount: match.missingSkills.length,
  });
  const tier = readinessTier(readiness);

  const totalSkills = match.matchedSkills.length + match.missingSkills.length;
  const coveragePct = totalSkills > 0
    ? Math.round((match.matchedSkills.length / totalSkills) * 100)
    : 100;

  const stretchScore = Math.round(clamp(
    (1 - senFactor) * 60 + (match.missingSkills.length * 8) + (stretch ? 25 : 0),
    0, 100,
  ));

  const milestones = milestonesFor(input.plan, input.candidate, gaps, loop, seniority);
  const weeks = buildWeeks(input.plan, gaps, loop, seniority, stretch);
  const buddies = buildBuddies(input.plan, seniority, stretch);
  const cadence = buildCadence(seniority);
  const watchpoints = buildWatchpoints(gaps, loop, seniority, { score: match.score });
  const cost = costRollup(weeks, buddies);
  const cost_ratio = cost.candidateStudyHours + cost.candidateShippingHours > 0
    ? cost.candidateStudyHours / (cost.candidateStudyHours + cost.candidateShippingHours)
    : 0;

  const meetingLoadIndex = Math.round(clamp(
    weeks.reduce((s, w) => s + w.meetings, 0) / (RAMP_WEEKS * 8) * 100,
    0, 100,
  ));

  const health: RampHealth = {
    readiness,
    tier,
    stretchScore,
    coveragePct,
    loopComposite: loop.loopComposite,
    meetingLoadIndex,
  };

  const narrative = makeNarrative(
    input,
    health,
    loop,
    gaps,
    { score: match.score, matched: match.matchedSkills, missing: match.missingSkills },
    seniority,
  );

  const startAt = input.startAt ?? 0;

  return {
    input: {
      roleId: input.roleId,
      candidateId: input.candidateId,
      candidateName: input.candidate.name,
      seniority,
      location: input.candidate.location,
      stretchUp: stretch,
      startAt,
    },
    health,
    loop,
    gaps,
    milestones,
    weeks,
    buddies,
    cadence,
    watchpoints,
    cost,
    cost_ratio: Math.round(cost_ratio * 1000) / 1000,
    narrative,
  };
}

// ─────────────────── markdown export ───────────────────

export function toMarkdown(summary: RampSummary): string {
  const lines: string[] = [];
  const inp = summary.input;
  const h = summary.health;

  lines.push(`# Ramp plan · ${inp.candidateName ?? `Candidate #${inp.candidateId}`}`);
  lines.push('');
  lines.push(`> ${summary.narrative}`);
  lines.push('');
  lines.push(`**Readiness** ${h.readiness}/100 · **Tier** ${READINESS_TIER_LABEL[h.tier]} · **Stretch** ${h.stretchScore}/100 · **Coverage** ${h.coveragePct}% · **Meeting load** ${h.meetingLoadIndex}/100`);
  lines.push('');

  // Milestones
  for (const m of summary.milestones) {
    lines.push(`## ${m.title}`);
    lines.push(`_Weeks ${m.weekRange[0]}–${m.weekRange[1]} · ${m.meetings} meetings/wk_`);
    lines.push('');
    lines.push('**Outcomes**');
    for (const o of m.outcomes) lines.push(`- ${o}`);
    lines.push('');
    if (m.focus.length) {
      lines.push(`**Focus**: ${m.focus.join(', ')}`);
      lines.push('');
    }
  }

  // Weekly plan
  lines.push('## Week-by-week');
  lines.push('');
  lines.push('| Week | Window | Theme | Objectives | Deliverable | Meetings | Study h | Ship h |');
  lines.push('|---:|---|---|---|---|---:|---:|---:|');
  for (const w of summary.weeks) {
    const objs = w.objectives.slice(0, 2).map(o => `• ${o}`).join('<br>');
    const del = w.deliverables[0] ?? '—';
    lines.push(`| ${w.week} | ${WINDOW_SHORT[w.window]} | ${w.theme} | ${objs} | ${del} | ${w.meetings} | ${w.hoursStudy} | ${w.hoursShipping} |`);
  }
  lines.push('');

  // Skill gaps
  if (summary.gaps.length) {
    lines.push('## Skill-gap ladders');
    lines.push('');
    for (const g of summary.gaps) {
      lines.push(`### ${g.skill} · ${CATEGORY_LABEL[g.category]} · ~${g.targetHours}h · anchored in ${WINDOW_SHORT[g.window]}`);
      for (const r of g.rung) {
        lines.push(`- **${r.kind}** (${r.budgetHours}h) — ${r.title}. *${r.why}*`);
      }
      lines.push('');
    }
  }

  // Buddies
  lines.push('## Support graph');
  lines.push('');
  for (const b of summary.buddies) {
    const wins = b.windows.map(w => WINDOW_SHORT[w]).join(' · ');
    lines.push(`- **${b.role}** — ${b.focus} _(${b.hoursPerWeek}h/wk in ${wins})_. ${b.why}`);
  }
  lines.push('');

  // Cadence
  lines.push('## Meeting cadence');
  lines.push('');
  for (const c of summary.cadence) {
    const wins = c.window.map(w => WINDOW_SHORT[w]).join(' · ');
    lines.push(`- **${c.ritual}** — ${c.frequency} _(${c.minutes} min, ${wins})_. ${c.purpose}`);
  }
  lines.push('');

  // Watchpoints
  lines.push('## Watchpoints for the manager');
  lines.push('');
  lines.push('| W | Category | Signal | Action |');
  lines.push('|---:|---|---|---|');
  for (const w of summary.watchpoints) {
    lines.push(`| ${w.week} | ${w.category} | ${w.signal} | ${w.action} |`);
  }
  lines.push('');

  // Cost
  lines.push('## Onboarding cost');
  lines.push('');
  lines.push(`- Candidate study: **${summary.cost.candidateStudyHours}h**`);
  lines.push(`- Candidate shipping: **${summary.cost.candidateShippingHours}h**`);
  lines.push(`- Mentor time: **${summary.cost.mentorHours}h**`);
  lines.push(`- Buddy time: **${summary.cost.buddyHours}h**`);
  lines.push(`- **Total: ${summary.cost.totalOnboardingHours}h** across 13 weeks · study:ship ${(summary.cost_ratio * 100).toFixed(0)}%`);
  lines.push('');

  return lines.join('\n');
}

// ─────────────────── ring atom (score dial) ───────────────────

/** Dash-pair for a conic score ring — same primitive used in Anchor. */
export function ringDashPair(pct: number, r: number): { dashArray: string; dashOffset: number } {
  const c = 2 * Math.PI * r;
  const p = clamp(pct, 0, 100) / 100;
  return { dashArray: `${p * c} ${c}`, dashOffset: 0 };
}

// ─────────────────── stable-id for tests ───────────────────

export function stableId(input: RampInput): string {
  return `ramp_${input.roleId}_${input.candidateId}_${hash32(input.plan.text).toString(16)}`;
}

// Public constants surface used by the UI without deep imports.
export const DEFAULTS = {
  RAMP_WEEKS,
  WINDOW_DAYS,
  WORK_DAYS_PER_WEEK,
  HOURS_PER_DAY,
  READINESS_WEIGHTS,
  SKILL_STUDY_HOURS,
  MEETING_BUDGET_PER_WINDOW,
  SENIORITY_STUDY_MULT,
  WINDOW_TITLE,
  WINDOW_SHORT,
  WINDOW_HEX,
  READINESS_TIER_LABEL,
  READINESS_TIER_HEX,
  READINESS_TIER_BLURB,
  CATEGORY_LABEL,
  CATEGORY_HEX,
  WEEK_THEME_BY_WEEK,
} as const;
