// Spec — JD Pre-Flight Auditor (browser-side mirror of backend/app/services/spec.py).
//
// Byte-identical audits: every constant, regex, and score-arithmetic block
// below matches the Python module. The frontend can run the audit offline
// so the studio feels instant; the backend runs the same math so an API
// consumer sees the exact same numbers.
//
// The audit runs eight independent lenses and rolls the per-lens scores
// into a single 0-100 spec-health score using weighted average. See the
// docstring in spec.py for the full rationale on each lens.

export type Severity = 'critical' | 'warn' | 'info';
export type Tier = 'excellent' | 'good' | 'warning' | 'critical';
export type LensKey =
  | 'inclusion'
  | 'bloat'
  | 'impossibility'
  | 'comp_reality'
  | 'readability'
  | 'completeness'
  | 'market_tam'
  | 'fluff';

export const WEIGHTS: Record<LensKey, number> = {
  inclusion:     0.16,
  bloat:         0.14,
  impossibility: 0.14,
  comp_reality:  0.12,
  readability:   0.08,
  completeness:  0.14,
  market_tam:    0.12,
  fluff:         0.10,
};

export const LENS_LABEL: Record<LensKey, string> = {
  inclusion:     'Inclusive language',
  bloat:         'Requirement bloat',
  impossibility: 'Impossible experience',
  comp_reality:  'Compensation reality',
  readability:   'Readability',
  completeness:  'Completeness',
  market_tam:    'Market TAM',
  fluff:         'Buzzword / fluff',
};

export const LENS_HEX: Record<LensKey, string> = {
  inclusion:     '#f472b6',
  bloat:         '#f43f5e',
  impossibility: '#f59e0b',
  comp_reality:  '#10b981',
  readability:   '#38bdf8',
  completeness:  '#a78bfa',
  market_tam:    '#818cf8',
  fluff:         '#fbbf24',
};

export const LENS_ORDER: LensKey[] = [
  'inclusion',
  'completeness',
  'bloat',
  'impossibility',
  'comp_reality',
  'market_tam',
  'readability',
  'fluff',
];

export const TIER_ORDER: Tier[] = ['excellent', 'good', 'warning', 'critical'];

export const TIER_HEX: Record<Tier, string> = {
  excellent: '#10b981',
  good:      '#38bdf8',
  warning:   '#f59e0b',
  critical:  '#f43f5e',
};

export const TIER_LABEL: Record<Tier, string> = {
  excellent: 'Ship-ready',
  good:      'Ship with polish',
  warning:   'Needs rework',
  critical:  'Do not publish',
};

export const TIER_BLURB: Record<Tier, string> = {
  excellent: 'Spec passes every lens above the healthy floor. Publish.',
  good:      'A few polish signals — accept the rewrite and ship.',
  warning:   'Multiple lenses failed. Apply the rewrite before matching.',
  critical:  'Do not publish. The spec will torch your pool.',
};

const TIER_EXCELLENT = 85;
const TIER_GOOD = 70;
const TIER_WARNING = 50;

const SEV_HEX: Record<Severity, string> = {
  critical: '#f43f5e',
  warn: '#f59e0b',
  info: '#38bdf8',
};

const SEV_LABEL: Record<Severity, string> = {
  critical: 'Critical',
  warn: 'Warn',
  info: 'Info',
};

export function severityHex(sev: Severity): string { return SEV_HEX[sev]; }
export function severityLabel(sev: Severity): string { return SEV_LABEL[sev]; }

// ─────────── inclusion dictionary ───────────

type InclusionTerm = { pattern: RegExp; severity: Severity; why: string; replacement: string };

const INCLUSION_TERMS: InclusionTerm[] = [
  { pattern: /\brockstar\b/gi,         severity: 'critical', why: 'Masc-coded; deters women applicants',       replacement: 'senior engineer' },
  { pattern: /\bninja\b/gi,            severity: 'critical', why: 'Masc-coded fluff; carries no signal',       replacement: 'expert' },
  { pattern: /\bguru\b/gi,             severity: 'critical', why: 'Masc-coded fluff; carries no signal',       replacement: 'specialist' },
  { pattern: /\bwizard\b/gi,           severity: 'warn',     why: 'Masc-coded fluff',                          replacement: 'specialist' },
  { pattern: /\bhacker\b/gi,           severity: 'warn',     why: 'Ambiguous, culturally loaded',              replacement: 'builder' },
  { pattern: /\baggressive\b/gi,       severity: 'warn',     why: 'Masc-coded personality signal',             replacement: 'driven' },
  { pattern: /\bdominant\b/gi,         severity: 'warn',     why: 'Masc-coded personality signal',             replacement: 'leading' },
  { pattern: /\bfearless\b/gi,         severity: 'warn',     why: 'Masc-coded personality signal',             replacement: 'resilient' },
  { pattern: /\bcompetitive\b/gi,      severity: 'warn',     why: 'Masc-coded; deters women applicants',       replacement: 'collaborative' },
  { pattern: /\bmanpower\b/gi,         severity: 'warn',     why: 'Gendered; use gender-neutral',              replacement: 'workforce' },
  { pattern: /\bchairman\b/gi,         severity: 'warn',     why: 'Gendered title',                            replacement: 'chair' },
  { pattern: /\bhe\/she\b/gi,          severity: 'warn',     why: 'Binary pronoun list; use they',             replacement: 'they' },
  { pattern: /\bhis\/her\b/gi,         severity: 'warn',     why: 'Binary pronoun list; use their',            replacement: 'their' },
  { pattern: /\bdigital native\b/gi,   severity: 'critical', why: 'Ageist coding; excludes older applicants',  replacement: 'comfortable online' },
  { pattern: /\byoung team\b/gi,       severity: 'critical', why: 'Ageist; explicit age preference',           replacement: 'team' },
  { pattern: /\byoung and dynamic\b/gi,severity: 'critical', why: 'Ageist coding',                             replacement: 'dynamic' },
  { pattern: /\brecent graduate\b/gi,  severity: 'warn',     why: 'Age-tied; unless truly entry-level, drop',  replacement: 'early-career' },
  { pattern: /\bnew grad\b/gi,         severity: 'warn',     why: 'Age-tied; unless truly entry-level, drop',  replacement: 'early-career' },
  { pattern: /\bmillennial\b/gi,       severity: 'critical', why: 'Explicit generational filter',              replacement: 'early-career' },
  { pattern: /\benergetic\b/gi,        severity: 'warn',     why: "Ageist coding when paired with 'young'",    replacement: 'motivated' },
  { pattern: /\bnative english\b/gi,   severity: 'critical', why: 'Nationality/first-language filter; illegal in many jurisdictions', replacement: 'professional english' },
  { pattern: /\bmother tongue\b/gi,    severity: 'warn',     why: 'Language-fluency shortcut; prefer proficiency', replacement: 'fluent' },
  { pattern: /\brelocate on your dime\b/gi, severity: 'critical', why: 'Cost-shift to candidate; drops offers', replacement: 'relocation supported' },
  { pattern: /\bunpaid\b/gi,           severity: 'critical', why: 'Do not describe work as unpaid',            replacement: 'compensated' },
  { pattern: /\brelentless\b/gi,       severity: 'warn',     why: 'Culture signal — burnout tell',             replacement: 'persistent' },
  { pattern: /\bhustle\b/gi,           severity: 'warn',     why: 'Culture signal — burnout tell',             replacement: 'focus' },
  { pattern: /\bwork hard, play hard\b/gi, severity: 'warn', why: 'Burnout tell; drop or replace',             replacement: 'healthy pace' },
  { pattern: /\bfamily\b/gi,           severity: 'info',     why: "'Family' framing — some read as coercive",  replacement: 'team' },
  { pattern: /\bwe are looking for a rock ?star\b/gi, severity: 'critical', why: 'Combined masc-coded fluff', replacement: 'we are hiring a senior engineer' },
];

export type InclusionHit = {
  severity: Severity; start: number; end: number; matched: string;
  label: string; detail: string; replacement: string; pattern: string;
};

export function scoreInclusion(body: string): {
  score: number; signals: InclusionHit[]; summary: string;
} {
  const hits: InclusionHit[] = [];
  const seen: Array<[number, number]> = [];
  let penalty = 0;
  for (const t of INCLUSION_TERMS) {
    t.pattern.lastIndex = 0;
    let m: RegExpExecArray | null;
    while ((m = t.pattern.exec(body)) !== null) {
      const start = m.index;
      const end = start + m[0].length;
      const overlap = seen.some(([s, e]) => !(end <= s || start >= e));
      if (overlap) continue;
      seen.push([start, end]);
      hits.push({
        severity: t.severity, start, end, matched: m[0],
        label: `Biased term: “${m[0]}”`,
        detail: t.why, replacement: t.replacement, pattern: t.pattern.source,
      });
      penalty += t.severity === 'critical' ? 22 : t.severity === 'warn' ? 10 : 3;
      if (!t.pattern.global) break;
    }
  }
  const score = Math.max(0, Math.round(100 - penalty));
  const c = hits.filter(h => h.severity === 'critical').length;
  const w = hits.filter(h => h.severity === 'warn').length;
  const i = hits.filter(h => h.severity === 'info').length;
  return { score, signals: hits, summary: `${c} critical · ${w} warn · ${i} info` };
}

// ─────────── bloat ───────────

const BLOAT_FLOOR = 6;
const BLOAT_PENALTY_PER_EXTRA = 12;
const BLOAT_NICE_TO_HAVE_CAP = 10;

export type BloatSignal = {
  severity: Severity; label: string; detail: string; suggestion: string; count: number;
};

export function scoreBloat(mustHaves: string[], niceToHaves: string[]): {
  score: number; must_count: number; nice_count: number; healthy_floor: number;
  signals: BloatSignal[]; healthy_hint: string | null;
} {
  const nMust = mustHaves.length;
  const nNice = niceToHaves.length;
  const signals: BloatSignal[] = [];
  let penalty = 0;
  if (nMust > BLOAT_FLOOR) {
    const extra = nMust - BLOAT_FLOOR;
    penalty += extra * BLOAT_PENALTY_PER_EXTRA;
    signals.push({
      severity: extra >= 3 ? 'critical' : 'warn',
      label: `${nMust} must-haves — ${extra} over the healthy ceiling of ${BLOAT_FLOOR}`,
      detail: `Every must-have past ${BLOAT_FLOOR} cuts your pool by ~35%. Move the bottom ${extra} to nice-to-have.`,
      suggestion: 'demote-must', count: extra,
    });
  } else if (nMust === 0) {
    penalty += 20;
    signals.push({
      severity: 'warn',
      label: 'Zero must-haves listed',
      detail: 'Spec has no hard requirements — match will be noisy. Add 3-5 must-haves.',
      suggestion: 'add-must', count: 0,
    });
  }
  if (nNice > BLOAT_NICE_TO_HAVE_CAP) {
    penalty += (nNice - BLOAT_NICE_TO_HAVE_CAP) * 3;
    signals.push({
      severity: 'info',
      label: `${nNice} nice-to-haves — over the ${BLOAT_NICE_TO_HAVE_CAP} readable cap`,
      detail: 'Long nice-to-have lists read as unfocused. Trim to what matters.',
      suggestion: 'trim-nice', count: nNice - BLOAT_NICE_TO_HAVE_CAP,
    });
  }
  const score = Math.max(0, Math.round(100 - penalty));
  const healthyHint = nMust <= 5 && nMust >= 3
    ? `${nMust} must-haves — right in the sweet spot (3-5).`
    : null;
  return {
    score, must_count: nMust, nice_count: nNice, healthy_floor: BLOAT_FLOOR,
    signals, healthy_hint: healthyHint,
  };
}

// ─────────── impossibility ───────────

const CURRENT_YEAR = 2026;

const TECH_BIRTH_YEAR: Record<string, number> = {
  kubernetes: 2014, k8s: 2014, docker: 2013,
  react: 2013, reactjs: 2013, 'next.js': 2016, nextjs: 2016,
  vue: 2014, 'vue.js': 2014, svelte: 2016, angular: 2016,
  typescript: 2012, rust: 2015, go: 2012, swift: 2014, kotlin: 2016,
  fastapi: 2018, flutter: 2017, graphql: 2015, terraform: 2014,
  tailwind: 2017, tailwindcss: 2017, prisma: 2019,
  pytorch: 2016, tensorflow: 2015, grpc: 2015,
  webassembly: 2017, wasm: 2017,
  playwright: 2020, cypress: 2017, solidjs: 2021, astro: 2021,
  'rust wasm': 2018, vite: 2020, biome: 2023, bun: 2022, deno: 2018,
  trpc: 2020, remix: 2021, shadcn: 2023, 'shadcn/ui': 2023,
  'gpt-4': 2023, gpt4: 2023, llm: 2022, langchain: 2022,
  'vercel ai': 2023, supabase: 2020, planetscale: 2021, neon: 2022,
  duckdb: 2019, polars: 2020,
};

const YEARS_OF_PAT =
  /(\d{1,2})\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:hands[- ]on\s+)?(?:experience\s+with\s+|experience\s+in\s+|with\s+)?([A-Za-z0-9\.\+/# ]{2,30}?)(?=[.,;\n\r)]|$|\s+(?:and|or|preferred|required|is|are|must|nice))/gi;

export type ImpossibilityHit = {
  severity: Severity; start: number; end: number; matched: string;
  label: string; detail: string;
  years_asked: number; years_possible: number; tech: string; replacement: string;
};

export function scoreImpossibility(body: string): { score: number; signals: ImpossibilityHit[] } {
  const hits: ImpossibilityHit[] = [];
  YEARS_OF_PAT.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = YEARS_OF_PAT.exec(body)) !== null) {
    const years = parseInt(m[1], 10);
    const techRaw = m[2].trim().toLowerCase();
    const techClean = techRaw.replace(/[^\w+.\- ]/g, '').trim();
    const keys: string[] = [techClean];
    const parts = techClean.split(/\s+/).filter(Boolean);
    if (parts.length) {
      keys.push(parts[parts.length - 1]);
      if (parts.length >= 2) keys.push(parts.slice(-2).join(' '));
    }
    let birth: number | null = null;
    let matchedKey = '';
    for (const k of keys) {
      if (TECH_BIRTH_YEAR[k] !== undefined) {
        birth = TECH_BIRTH_YEAR[k];
        matchedKey = k;
        break;
      }
    }
    if (birth === null) continue;
    const maxPossible = CURRENT_YEAR - birth;
    if (years > maxPossible) {
      const gap = years - maxPossible;
      hits.push({
        severity: gap >= 3 ? 'critical' : 'warn',
        start: m.index, end: m.index + m[0].length, matched: m[0],
        label: `${years} years of ${matchedKey} — impossible; only ~${maxPossible} years exist`,
        detail: `${matchedKey} first shipped in ${birth}. Anyone claiming ${years} years is padding — you're selecting for dishonesty.`,
        years_asked: years, years_possible: maxPossible, tech: matchedKey,
        replacement: `${Math.max(1, maxPossible - 2)}+ years of ${matchedKey}`,
      });
    }
  }
  const penalty = hits.reduce((a, h) => a + (h.severity === 'critical' ? 25 : 12), 0);
  return { score: Math.max(0, Math.round(100 - penalty)), signals: hits };
}

// ─────────── comp reality ───────────

const MARKET_BASE_LPA: Record<string, [number, number]> = {
  intern: [0.3, 1.2], junior: [6, 14], mid: [14, 26],
  senior: [26, 45], lead: [32, 55], staff: [45, 75], principal: [65, 110],
};

const HOT_SKILL_UPLIFT: Record<string, number> = {
  kubernetes: 0.08, rust: 0.10, ml: 0.12, llm: 0.15,
  pytorch: 0.10, tensorflow: 0.08, go: 0.06, graphql: 0.04,
  terraform: 0.05, typescript: 0.03,
};

const LOCATION_MULT: Record<string, number> = {
  bengaluru: 1.10, mumbai: 1.05, delhi: 1.02, gurgaon: 1.05,
  hyderabad: 1.00, pune: 1.00, chennai: 0.95, noida: 0.95,
  kolkata: 0.90, ahmedabad: 0.90, kochi: 0.90,
  remote: 1.00, hybrid: 1.03, onsite: 1.00,
};

export function marketBand(
  seniority: string | null,
  skills: string[],
  location: string | null,
): { p25: number; p50: number; p75: number } {
  const [baseLo, baseHi] = MARKET_BASE_LPA[seniority ?? 'mid'] ?? MARKET_BASE_LPA['mid'];
  const uplift = 1 + skills.reduce((a, s) => a + (HOT_SKILL_UPLIFT[s.toLowerCase()] ?? 0), 0);
  const locMult = LOCATION_MULT[(location ?? '').toLowerCase()] ?? 1;
  const p25 = baseLo * uplift * locMult;
  const p75 = baseHi * uplift * locMult;
  return {
    p25: Math.round(p25 * 10) / 10,
    p50: Math.round(((p25 + p75) / 2) * 10) / 10,
    p75: Math.round(p75 * 10) / 10,
  };
}

export type CompPosture = 'aligned' | 'underpriced' | 'overpriced' | 'unstated';

export type CompSignal = {
  severity: Severity; label: string; detail: string;
  suggestion?: string; replacement?: string;
};

export function scoreCompReality(
  compMin: number | null,
  compMax: number | null,
  seniority: string | null,
  skills: string[],
  location: string | null,
): {
  score: number; market: { p25: number; p50: number; p75: number };
  ask?: { min: number; max: number; mid: number };
  posture: CompPosture; signals: CompSignal[];
} {
  const market = marketBand(seniority, skills, location);
  const signals: CompSignal[] = [];
  let score = 100;
  let posture: CompPosture = 'aligned';
  if (compMin === null && compMax === null) {
    return {
      score: 55, market, posture: 'unstated',
      signals: [{
        severity: 'warn',
        label: 'No compensation range disclosed',
        detail: `Market P50 for this ask is ₹${market.p50}L. Publishing a range lifts apply-rate ~30% and is legally required in NY/CA/CO.`,
        suggestion: 'add-comp',
        replacement: `₹${market.p25}L–₹${market.p75}L`,
      }],
    };
  }
  const askLo = compMin ?? compMax ?? 0;
  const askHi = compMax ?? compMin ?? 0;
  const askMid = (askLo + askHi) / 2;
  if (askMid < market.p25) {
    const gapPct = Math.round((market.p25 - askMid) / market.p25 * 100);
    score -= Math.min(70, gapPct * 2);
    posture = 'underpriced';
    signals.push({
      severity: gapPct >= 20 ? 'critical' : 'warn',
      label: `Underpriced by ~${gapPct}% vs market P25`,
      detail: `Market P25 is ₹${market.p25}L; your midpoint is ₹${Math.round(askMid * 10) / 10}L. Expect low apply-rate and high renege.`,
      suggestion: 'lift-comp',
      replacement: `₹${market.p25}L–₹${market.p75}L`,
    });
  } else if (askMid > market.p75 * 1.15) {
    const gapPct = Math.round((askMid - market.p75) / market.p75 * 100);
    score -= Math.min(30, gapPct);
    posture = 'overpriced';
    signals.push({
      severity: 'warn',
      label: `~${gapPct}% above market P75`,
      detail: `Market P75 is ₹${market.p75}L; your midpoint is ₹${Math.round(askMid * 10) / 10}L. Fine if intentional; check peer parity.`,
      suggestion: 'review-comp',
    });
  } else {
    signals.push({
      severity: 'info',
      label: 'Range aligned with market',
      detail: `Market P50 ₹${market.p50}L falls inside your ₹${Math.round(askLo * 10) / 10}L–₹${Math.round(askHi * 10) / 10}L band.`,
    });
  }
  if (askHi - askLo < 2) {
    score -= 8;
    signals.push({
      severity: 'info',
      label: 'Comp band is unusually tight',
      detail: 'A range narrower than ₹2L reads as posted-for-compliance-only; widen for real signal.',
    });
  }
  return {
    score: Math.max(0, Math.round(score)),
    market,
    ask: { min: askLo, max: askHi, mid: Math.round(askMid * 10) / 10 },
    posture, signals,
  };
}

// ─────────── readability (Flesch-Kincaid) ───────────

const VOWELS = new Set(['a', 'e', 'i', 'o', 'u', 'y', 'A', 'E', 'I', 'O', 'U', 'Y']);

function syllableCount(word: string): number {
  let w = word.toLowerCase().trim();
  if (!w) return 0;
  if (w.endsWith('e') && w.length > 2) w = w.slice(0, -1);
  let count = 0;
  let prev = false;
  for (const ch of w) {
    const v = VOWELS.has(ch);
    if (v && !prev) count += 1;
    prev = v;
  }
  return Math.max(1, count);
}

export function fleschKincaid(text: string): {
  grade: number; sentences: number; words: number; syllables: number;
} {
  const sentences = text.split(/[.!?]+/).filter(s => s.trim()).length;
  const words = (text.match(/[A-Za-z']+/g) || []);
  if (!sentences || !words.length) return { grade: 0, sentences: 0, words: 0, syllables: 0 };
  const syllables = words.reduce((a, w) => a + syllableCount(w), 0);
  const grade = 0.39 * (words.length / sentences) + 11.8 * (syllables / words.length) - 15.59;
  return { grade: Math.round(grade * 10) / 10, sentences, words: words.length, syllables };
}

export type ReadabilitySignal = { severity: Severity; label: string; detail: string };

export function scoreReadability(body: string): {
  score: number; grade: number; stats: { sentences: number; words: number; syllables: number };
  signals: ReadabilitySignal[];
} {
  const fk = fleschKincaid(body);
  const signals: ReadabilitySignal[] = [];
  const stats = { sentences: fk.sentences, words: fk.words, syllables: fk.syllables };
  if (fk.grade === 0) {
    return { score: 40, grade: 0, stats, signals: [{
      severity: 'warn', label: 'Body is empty or unparseable',
      detail: 'Add prose — a JD with just bullets reads as a checklist.',
    }] };
  }
  let score = 95;
  if (fk.grade <= 8) {
    score = 85;
    signals.push({ severity: 'info', label: `Grade ${fk.grade} — under-detailed`,
      detail: 'Body reads as too simple; add specifics about the work.' });
  } else if (fk.grade <= 14) {
    score = 95;
  } else if (fk.grade <= 17) {
    score = 70;
    signals.push({ severity: 'warn', label: `Grade ${fk.grade} — dense for a JD`,
      detail: 'Target grade 12-14. Shorten sentences; drop nested clauses.' });
  } else {
    score = 40;
    signals.push({ severity: 'critical', label: `Grade ${fk.grade} — very dense`,
      detail: 'This reads like an academic paper. Rewrite as bullets + short sentences.' });
  }
  const avg = stats.words / Math.max(1, stats.sentences);
  if (avg > 30) {
    score = Math.max(0, score - 15);
    signals.push({ severity: 'warn', label: `Avg sentence length ${Math.round(avg)} words`,
      detail: 'Sentences over 25 words drop comprehension. Split them.' });
  }
  return { score, grade: fk.grade, stats, signals };
}

// ─────────── completeness ───────────

type SectionSpec = { key: string; label: string; cues: string[]; severity: Severity };

const SECTIONS: SectionSpec[] = [
  { key: 'responsibilities', label: 'Responsibilities',
    cues: ['responsibilities', 'you will', "you'll", 'your role', "what you'll do", 'day to day'], severity: 'critical' },
  { key: 'requirements', label: 'Requirements',
    cues: ['requirements', 'must have', 'must-have', 'you have', 'we expect', 'qualifications'], severity: 'critical' },
  { key: 'nice_to_have', label: 'Nice-to-haves',
    cues: ['nice to have', 'nice-to-have', 'bonus', 'preferred', 'plus'], severity: 'info' },
  { key: 'team', label: "Team / who you'll work with",
    cues: ['team', 'team size', "you'll work with", 'reports to', 'manager'], severity: 'warn' },
  { key: 'stack', label: 'Tech stack',
    cues: ['stack', 'we use', 'we work with', 'tools', 'our tech'], severity: 'warn' },
  { key: 'comp', label: 'Compensation',
    cues: ['salary', 'compensation', 'comp', 'package', 'ctc', '₹', 'lpa', 'lakhs'], severity: 'warn' },
  { key: 'location', label: 'Location model',
    cues: ['remote', 'hybrid', 'onsite', 'office', 'hq', 'location', 'work from'], severity: 'warn' },
  { key: 'benefits', label: 'Benefits',
    cues: ['benefits', 'perks', 'insurance', 'leave', 'wellness', 'pto'], severity: 'info' },
  { key: 'growth', label: 'Growth path',
    cues: ['growth', 'learning', 'career', 'promotion', 'ladder', 'level up', 'mentor'], severity: 'info' },
  { key: 'about', label: 'About the company',
    cues: ['about us', 'who we are', 'our mission', 'what we do'], severity: 'info' },
];

const SECTION_WEIGHTS: Record<Severity, number> = { critical: 20, warn: 10, info: 5 };

export type CompletenessSignal = {
  severity: Severity; key: string; label: string; detail: string; suggestion: string;
};

export function scoreCompleteness(body: string): {
  score: number; present: string[]; missing: CompletenessSignal[]; signals: CompletenessSignal[];
} {
  const low = body.toLowerCase();
  const present: string[] = [];
  const missing: CompletenessSignal[] = [];
  let maxPoints = 0;
  let earned = 0;
  for (const s of SECTIONS) {
    const w = SECTION_WEIGHTS[s.severity];
    maxPoints += w;
    if (s.cues.some(cue => low.includes(cue))) {
      present.push(s.key);
      earned += w;
    } else {
      missing.push({
        severity: s.severity, key: s.key,
        label: `Missing section: ${s.label}`,
        detail: `Add a section covering ${s.label.toLowerCase()}. Cues: ${s.cues.slice(0, 3).join(', ')}.`,
        suggestion: 'add-section',
      });
    }
  }
  const score = Math.round(earned / Math.max(1, maxPoints) * 100);
  return { score, present, missing, signals: missing };
}

// ─────────── market TAM ───────────

const TAM_MIN_HEALTHY = 8;
const TAM_MIN_CRITICAL = 3;

export type TamSignal = { severity: Severity; label: string; detail: string };

export function scoreMarketTam(
  planSkills: string[],
  planLocation: string | null,
  _planSeniority: string | null,
  candidates: Array<{ tags?: string[]; keywords?: string[]; role?: string; location?: string }>,
): { score: number; in_pool: number; signals: TamSignal[] } {
  const inPool = candidates.filter(c => {
    const src = [...(c.tags ?? []), ...(c.keywords ?? []), ...(c.role ?? '').split(' ')];
    const bag = new Set(src.map(t => t.trim().toLowerCase()).filter(Boolean));
    const matched = planSkills.filter(s => bag.has(s.toLowerCase())).length;
    const ratio = planSkills.length ? matched / planSkills.length : 1;
    let locOk = true;
    if (planLocation && planLocation.toLowerCase() !== 'remote') {
      const candLoc = (c.location ?? '').split('(')[0].trim().toLowerCase();
      locOk = candLoc.includes(planLocation.toLowerCase()) || candLoc.includes('remote');
    }
    return ratio >= 0.5 && locOk;
  }).length;
  let score = 100;
  let sev: Severity | null = null;
  if (inPool >= 20) { score = 100; }
  else if (inPool >= TAM_MIN_HEALTHY) { score = 85; }
  else if (inPool >= TAM_MIN_CRITICAL) { score = 55; sev = 'warn'; }
  else { score = 25; sev = 'critical'; }
  const signals: TamSignal[] = sev ? [{
    severity: sev,
    label: `Only ~${inPool} plausible candidates in the modeled pool`,
    detail: 'Loosen skills (demote must-haves) or open the location model. Below ~8 in-pool matches you\'ll struggle to hit a shortlist.',
  }] : [];
  return { score, in_pool: inPool, signals };
}

// ─────────── fluff ───────────

const FLUFF_TERMS: Array<{ pattern: RegExp; why: string }> = [
  { pattern: /\bworld[- ]class\b/gi,       why: 'vague marketing' },
  { pattern: /\bbest[- ]in[- ]class\b/gi,  why: 'vague marketing' },
  { pattern: /\bcutting[- ]edge\b/gi,      why: 'vague; say the tech instead' },
  { pattern: /\bbleeding[- ]edge\b/gi,     why: 'vague; say the tech instead' },
  { pattern: /\bnext[- ]gen(?:eration)?\b/gi, why: 'vague marketing' },
  { pattern: /\bstate[- ]of[- ]the[- ]art\b/gi, why: 'vague marketing' },
  { pattern: /\bsynergy\b/gi,              why: 'consultant jargon' },
  { pattern: /\bsynergies\b/gi,            why: 'consultant jargon' },
  { pattern: /\bthought leader(?:ship)?\b/gi, why: 'consultant jargon' },
  { pattern: /\bunicorn\b/gi,              why: 'empty marketing' },
  { pattern: /\bmove(?:s|d)? fast\b/gi,    why: 'burnout tell if unpaired with detail' },
  { pattern: /\bpassionate\b/gi,           why: 'empty adjective' },
  { pattern: /\bgo[- ]getter\b/gi,         why: 'empty adjective' },
  { pattern: /\bself[- ]starter\b/gi,      why: 'empty adjective' },
  { pattern: /\bteam player\b/gi,          why: 'empty adjective' },
  { pattern: /\bmission[- ]driven\b/gi,    why: 'empty adjective unless you name the mission' },
  { pattern: /\bimpact(?:ful)?\b/gi,       why: 'vague — quantify the impact' },
  { pattern: /\bdisrupt(?:ive|ing)?\b/gi,  why: 'vague marketing' },
  { pattern: /\brevolutionize\b/gi,        why: 'vague marketing' },
  { pattern: /\b10x (?:engineer|developer|dev|team)\b/gi, why: 'myth; drop' },
];

export type FluffHit = {
  severity: Severity; start: number; end: number; matched: string;
  label: string; detail: string; replacement: string; pattern: string;
};

export function scoreFluff(body: string): { score: number; signals: FluffHit[]; summary: string } {
  const hits: FluffHit[] = [];
  for (const t of FLUFF_TERMS) {
    t.pattern.lastIndex = 0;
    let m: RegExpExecArray | null;
    while ((m = t.pattern.exec(body)) !== null) {
      hits.push({
        severity: hits.length < 3 ? 'warn' : 'info',
        start: m.index, end: m.index + m[0].length, matched: m[0],
        label: `Buzzword: “${m[0]}”`,
        detail: t.why, replacement: '', pattern: t.pattern.source,
      });
      if (!t.pattern.global) break;
    }
  }
  const penalty = Math.min(70, hits.length * 7);
  return { score: Math.max(0, Math.round(100 - penalty)), signals: hits, summary: `${hits.length} buzzword hit${hits.length === 1 ? '' : 's'}` };
}

// ─────────── funnel forecast ───────────

const BASE_VIEWS_PER_DAY = 60;
const BASE_APPLY_RATE = 0.028;
const BASE_SCREEN_PASS = 0.35;
const BASE_INTERVIEW_PASS = 0.40;
const BASE_OFFER_ACCEPT = 0.62;
const BUSINESS_DAYS_PER_WEEK = 5;

export function forecastFunnel(
  specScore: number, tamInPool: number, posture: CompPosture, completenessScore: number,
) {
  const qualityMult = Math.max(0.35, specScore / 100);
  const applyRate = BASE_APPLY_RATE * qualityMult;
  const acceptRate = BASE_OFFER_ACCEPT * (posture === 'underpriced' ? 0.7 : 1.0);
  const viewsPerDay = Math.round(BASE_VIEWS_PER_DAY * (0.5 + completenessScore / 200));
  const dailyApply = viewsPerDay * applyRate;
  const dailyScreen = dailyApply * BASE_SCREEN_PASS;
  const dailyInterview = dailyScreen * BASE_INTERVIEW_PASS;
  const dailyOffer = dailyInterview;
  const dailyHire = dailyOffer * acceptRate;
  let daysToHire = dailyHire > 1e-4 ? Math.round(1 / dailyHire) : 180;
  daysToHire = Math.min(daysToHire, 180);
  return {
    views_per_day: viewsPerDay,
    apply_rate: Math.round(applyRate * 100 * 100) / 100,
    screen_pass_pct: Math.round(BASE_SCREEN_PASS * 100),
    interview_pass_pct: Math.round(BASE_INTERVIEW_PASS * 100),
    accept_rate: Math.round(acceptRate * 100),
    expected_applicants_week: Math.round(dailyApply * BUSINESS_DAYS_PER_WEEK * 10) / 10,
    expected_shortlist_week: Math.round(dailyScreen * BUSINESS_DAYS_PER_WEEK * 10) / 10,
    expected_onsites_week: Math.round(dailyInterview * BUSINESS_DAYS_PER_WEEK * 10) / 10,
    expected_hires_month: Math.round(dailyHire * 22 * 100) / 100,
    days_to_hire: daysToHire,
    tam_in_pool: tamInPool,
  };
}

// ─────────── rewrite ───────────

const SECTION_STUBS: Record<string, string> = {
  responsibilities:
    '## Responsibilities\n\n' +
    '- Ship a first meaningful change in week 2.\n' +
    '- Own one area end-to-end after the first quarter.\n' +
    '- Partner with product + design on scoping and reviews.',
  requirements:
    '## Requirements\n\n' +
    '- Strong core stack fluency (see above).\n' +
    '- Comfort partnering with product + design.\n' +
    '- Track record of shipping in small teams.',
  team:
    "## Team\n\nYou'll join a small pod (5-8 engineers) reporting to the engineering lead. Weekly demos, pair-review culture.",
  stack:
    '## Stack\n\nThe core stack is listed in Requirements. We prefer boring, battle-tested tools and adopt new ones with intent.',
  comp: '',
  location:
    '## Location\n\nHybrid — 2 days on-site per week from our office. Full remote considered for standout candidates.',
  benefits:
    '## Benefits\n\n- Health cover for you + dependents.\n- Learning budget (₹40k/yr).\n- Flexible time off.',
  growth:
    '## Growth\n\nQuarterly growth conversations. Clear ladder from Mid → Staff. One conference per year on us.',
  about:
    "## About us\n\nWe're a small, product-led team building for [describe your users]. One-line mission goes here.",
};

export type RewriteEdit = { from: string; to: string; lens: LensKey; why: string; severity: Severity };
export type Rewrite = {
  before: string; after: string; edits: RewriteEdit[];
  added_sections: Array<{ key: string; stub: string }>; net_char_delta: number;
};

export function buildRewrite(
  body: string,
  inclusionSignals: InclusionHit[],
  impossibilitySignals: ImpossibilityHit[],
  fluffSignals: FluffHit[],
  completenessMissing: CompletenessSignal[],
  compSignals: CompSignal[],
): Rewrite {
  type Edit = { start: number; end: number; from: string; to: string; lens: LensKey; why: string; severity: Severity };
  const edits: Edit[] = [];
  for (const s of inclusionSignals) {
    if (s.severity === 'info') continue;
    edits.push({ start: s.start, end: s.end, from: s.matched, to: s.replacement || '', lens: 'inclusion', why: s.detail, severity: s.severity });
  }
  for (const s of impossibilitySignals) {
    edits.push({ start: s.start, end: s.end, from: s.matched, to: s.replacement, lens: 'impossibility', why: s.detail, severity: s.severity });
  }
  for (const s of fluffSignals) {
    if (s.severity === 'info') continue;
    edits.push({ start: s.start, end: s.end, from: s.matched, to: '', lens: 'fluff', why: s.detail, severity: s.severity });
  }
  edits.sort((a, b) => b.start - a.start);
  let newBody = body;
  const applied: RewriteEdit[] = [];
  for (const e of edits) {
    if (newBody.slice(e.start, e.end).toLowerCase() !== e.from.toLowerCase()) continue;
    const replacement = e.to;
    if (replacement === '') {
      let left = e.start;
      let right = e.end;
      while (left > 0 && newBody[left - 1] === ' ') left -= 1;
      while (right < newBody.length && newBody[right] === ' ') right += 1;
      newBody = newBody.slice(0, left) + ' ' + newBody.slice(right);
    } else {
      newBody = newBody.slice(0, e.start) + replacement + newBody.slice(e.end);
    }
    applied.push({ from: e.from, to: replacement, lens: e.lens, why: e.why, severity: e.severity });
  }
  const addedSections: Array<{ key: string; stub: string }> = [];
  for (const m of completenessMissing) {
    if (m.severity !== 'critical' && m.severity !== 'warn') continue;
    const stub = SECTION_STUBS[m.key];
    if (stub) {
      newBody = newBody.replace(/\s+$/, '') + '\n\n' + stub;
      addedSections.push({ key: m.key, stub });
    }
  }
  for (const s of compSignals) {
    if (s.suggestion === 'add-comp' && s.replacement) {
      newBody = newBody.replace(/\s+$/, '') + `\n\n**Compensation:** ${s.replacement} (market-aligned)`;
      applied.push({
        from: '(no compensation stated)', to: s.replacement,
        lens: 'comp_reality', why: s.detail, severity: s.severity,
      });
      break;
    }
  }
  const tidied = tidy(newBody);
  return { before: body, after: tidied, edits: applied, added_sections: addedSections, net_char_delta: tidied.length - body.length };
}

function tidy(s: string): string {
  let out = s.replace(/[ \t]{2,}/g, ' ');
  out = out.replace(/\n{3,}/g, '\n\n');
  out = out.replace(/\s+([,.;:!?])/g, '$1');
  return out.trim() + '\n';
}

// ─────────── composite ───────────

export function tierFor(score: number): Tier {
  if (score >= TIER_EXCELLENT) return 'excellent';
  if (score >= TIER_GOOD) return 'good';
  if (score >= TIER_WARNING) return 'warning';
  return 'critical';
}

export type SpecInput = {
  title: string;
  body: string;
  mustHaves: string[];
  niceToHaves: string[];
  seniority: string | null;
  location: string | null;
  compMinLPA: number | null;
  compMaxLPA: number | null;
  candidates: Array<{ tags?: string[]; keywords?: string[]; role?: string; location?: string }>;
};

export type LensOutput = {
  score: number;
  weight: number;
  label: string;
  hex: string;
  signals: Array<{ severity: Severity; label: string; detail: string; [k: string]: unknown }>;
  [k: string]: unknown;
};

export type SpecAudit = {
  spec_score: number;
  tier: Tier;
  tier_label: string;
  tier_blurb: string;
  tier_hex: string;
  lenses: Record<LensKey, LensOutput>;
  signals: Array<{ severity: Severity; lens: LensKey; label: string; detail: string; [k: string]: unknown }>;
  counts: { critical: number; warn: number; info: number };
  rewrite: Rewrite;
  funnel: ReturnType<typeof forecastFunnel>;
  projected_after_rewrite: number;
};

export function audit(input: SpecInput): SpecAudit {
  const lenses = {
    inclusion:     scoreInclusion(input.body),
    bloat:         scoreBloat(input.mustHaves, input.niceToHaves),
    impossibility: scoreImpossibility(input.body),
    comp_reality:  scoreCompReality(input.compMinLPA, input.compMaxLPA, input.seniority, [...input.mustHaves, ...input.niceToHaves], input.location),
    readability:   scoreReadability(input.body),
    completeness:  scoreCompleteness(input.body),
    market_tam:    scoreMarketTam(input.mustHaves, input.location, input.seniority, input.candidates),
    fluff:         scoreFluff(input.body),
  };
  let composite = 0;
  (Object.keys(WEIGHTS) as LensKey[]).forEach(k => {
    composite += (lenses[k] as { score: number }).score * WEIGHTS[k];
  });
  composite = Math.round(composite);
  const tier = tierFor(composite);
  const allSignals: SpecAudit['signals'] = [];
  (Object.keys(lenses) as LensKey[]).forEach(k => {
    const out = lenses[k] as { signals?: Array<{ severity: Severity; label: string; detail: string }> };
    for (const sig of out.signals ?? []) {
      allSignals.push({ ...(sig as object), lens: k } as SpecAudit['signals'][number]);
    }
  });
  const sevRank: Record<Severity, number> = { critical: 0, warn: 1, info: 2 };
  allSignals.sort((a, b) => sevRank[a.severity] - sevRank[b.severity]);
  const rewrite = buildRewrite(
    input.body,
    lenses.inclusion.signals,
    lenses.impossibility.signals,
    lenses.fluff.signals,
    lenses.completeness.missing,
    lenses.comp_reality.signals,
  );
  const funnel = forecastFunnel(
    composite, lenses.market_tam.in_pool, lenses.comp_reality.posture, lenses.completeness.score,
  );
  const projected = projectAfterRewrite(composite, allSignals);
  const lensRollup = {} as Record<LensKey, LensOutput>;
  (Object.keys(lenses) as LensKey[]).forEach(k => {
    const raw = lenses[k] as Record<string, unknown> & { score: number; signals: Array<{ severity: Severity; label: string; detail: string }> };
    lensRollup[k] = {
      ...raw,
      weight: WEIGHTS[k],
      label: LENS_LABEL[k],
      hex: LENS_HEX[k],
    } as LensOutput;
  });
  return {
    spec_score: composite,
    tier,
    tier_label: TIER_LABEL[tier],
    tier_blurb: TIER_BLURB[tier],
    tier_hex: TIER_HEX[tier],
    lenses: lensRollup,
    signals: allSignals,
    counts: {
      critical: allSignals.filter(s => s.severity === 'critical').length,
      warn:     allSignals.filter(s => s.severity === 'warn').length,
      info:     allSignals.filter(s => s.severity === 'info').length,
    },
    rewrite,
    funnel,
    projected_after_rewrite: projected,
  };
}

function projectAfterRewrite(current: number, signals: SpecAudit['signals']): number {
  const recoverable = signals.reduce((a, s) =>
    a + (s.severity === 'critical' ? 8 : s.severity === 'warn' ? 4 : 0), 0);
  return Math.min(100, Math.round(current + recoverable * 0.7));
}

// ─────────── seeds ───────────

export type SpecSeed = {
  id: string; label: string; blurb: string;
  input: SpecInput;
};

export const SPEC_SEEDS: SpecSeed[] = [
  {
    id: 'rockstar-jd',
    label: 'The rockstar JD',
    blurb: 'Bias-heavy, over-required, no comp. The worst case — but common.',
    input: {
      title: 'Senior Frontend Rockstar Wanted',
      body:
        'We are looking for a rockstar frontend ninja to join our young and dynamic team!\n\n' +
        'You will be a self-starter with 12 years of React experience, comfortable in a competitive, aggressive environment. ' +
        'Native english is required. Digital natives preferred.\n\n' +
        'You will build cutting-edge, best-in-class products with our synergistic team of go-getters. ' +
        'We work hard and play hard — hustle is our middle name.\n\n' +
        'This is a chance to be part of a passionate family of thought leaders disrupting the space.',
      mustHaves: ['react', 'next.js', 'typescript', 'tailwind', 'graphql', 'node.js', 'python', 'docker', 'kubernetes', 'aws'],
      niceToHaves: ['rust'],
      seniority: 'senior',
      location: 'bengaluru',
      compMinLPA: 10,
      compMaxLPA: 12,
      candidates: [],
    },
  },
  {
    id: 'sensible-jd',
    label: 'The clean JD',
    blurb: 'Aligned comp, 4 must-haves, all sections present. Ship-ready baseline.',
    input: {
      title: 'Senior Backend Engineer',
      body:
        '## About us\n\nWe build tooling for high-growth product teams.\n\n' +
        '## Responsibilities\n\n- Own the core API surface end-to-end.\n- Ship a first meaningful change in week 2.\n- Partner with product + design on scoping.\n\n' +
        '## Requirements\n\n- 4+ years of Python.\n- Comfort with FastAPI or Django.\n- Postgres in production.\n- Experience with observability.\n\n' +
        '## Nice-to-have\n\n- Kubernetes.\n- Terraform.\n\n' +
        '## Team\n\nYou will join a pod of 6 engineers reporting to the engineering lead.\n\n' +
        '## Stack\n\nPython, FastAPI, Postgres, Redis, Kubernetes.\n\n' +
        '## Compensation\n\n₹32L–₹42L base + ESOPs.\n\n' +
        '## Location\n\nHybrid — 2 days on-site from Bengaluru.\n\n' +
        '## Benefits\n\n- Health cover for you + dependents.\n- ₹40k/yr learning budget.\n- Flexible time off.\n\n' +
        '## Growth\n\nQuarterly growth conversations. Clear ladder from Mid → Staff.',
      mustHaves: ['python', 'fastapi', 'postgres', 'redis'],
      niceToHaves: ['kubernetes', 'terraform'],
      seniority: 'senior',
      location: 'bengaluru',
      compMinLPA: 32,
      compMaxLPA: 42,
      candidates: [],
    },
  },
  {
    id: 'underpriced-jd',
    label: 'The underpriced JD',
    blurb: 'Clean prose, but comp is 30% below market. Funnel will stall.',
    input: {
      title: 'Staff ML Engineer',
      body:
        '## Responsibilities\n\n- Own our ML platform end-to-end.\n- Partner with data + product on model reliability.\n- Design offline + online eval systems.\n\n' +
        '## Requirements\n\n- 5+ years of Python.\n- Deep PyTorch fluency.\n- LLM systems experience.\n\n' +
        '## Team\n\nSmall applied-ML team of 4, reports to CTO.\n\n' +
        '## Stack\n\nPython, PyTorch, LangChain, Postgres.\n\n' +
        '## Location\n\nHybrid — Bengaluru HQ, 2 days on-site.',
      mustHaves: ['python', 'pytorch', 'llm'],
      niceToHaves: ['ml', 'langchain'],
      seniority: 'staff',
      location: 'bengaluru',
      compMinLPA: 30,
      compMaxLPA: 38,
      candidates: [],
    },
  },
  {
    id: 'impossible-jd',
    label: 'The impossible-years JD',
    blurb: 'Asks for 10 yrs of Kubernetes. Selects for CV liars.',
    input: {
      title: 'Principal SRE',
      body:
        '## Responsibilities\n\n- Own the SRE org.\n- Drive incident response + on-call culture.\n\n' +
        '## Requirements\n\n- 15 years of Kubernetes.\n- 12+ years of Terraform in production.\n- 10 years of Rust.\n- Deep GCP + AWS experience.\n\n' +
        '## Compensation\n\n₹70L–₹95L.\n\n## Location\n\nBengaluru HQ.',
      mustHaves: ['kubernetes', 'terraform', 'rust', 'aws', 'gcp'],
      niceToHaves: [],
      seniority: 'principal',
      location: 'bengaluru',
      compMinLPA: 70,
      compMaxLPA: 95,
      candidates: [],
    },
  },
];

// ─────────── ring helper (matches ramp.ts signature) ───────────

export function ringDashPair(percent: number, radius: number): { dashArray: string; dashOffset: number } {
  const circumference = 2 * Math.PI * radius;
  const filled = Math.max(0, Math.min(100, percent)) / 100 * circumference;
  return { dashArray: `${filled} ${circumference - filled}`, dashOffset: 0 };
}
