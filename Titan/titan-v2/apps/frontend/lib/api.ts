// Single source of truth for the gateway base URL. Reads NEXT_PUBLIC_API_BASE
// at build time (set by docker-compose) and falls back to localhost for `next
// dev`. AML calls go through the gateway, not the AML service directly, so the
// frontend has one origin to talk to.

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export type Tx = {
  account_id: string;
  counterparty: string;
  amount: number;
  timestamp: string;
  channel?: string;
  geo?: string;
  subject?: string;
  subject_name?: string;
  counterparty_name?: string;
};

export type Factor = {
  name: string;
  points: number;
  weight: number;
  detail: string;
  evidence?: any[];
};

export type SanctionsHit = {
  entity_id: string;
  name: string;
  type: "entity" | "individual";
  matched_alias: string;
  alias_index: number;
  jurisdiction: string;
  list: string;
  added: string;
  reason: string;
  similarity: number;
  grade: "exact" | "strong" | "medium" | "weak" | "none";
  components: {
    token_set: number;
    ngram: number;
    contain: number;
    blended: number;
    jurisdiction_bonus?: number;
  };
  queried_name?: string;
  queried_party?: string;
  queried_role?: "subject" | "counterparty";
};

export type TypologyCode =
  | "SMURF"
  | "LAYER"
  | "TBML"
  | "MULE"
  | "SANCEV"
  | "INTEG";

export type TypologyEvidence = {
  key: string;
  label: string;
  kind: "detector" | "structure" | "sanctions";
  signal: number;
  contribution: number;
  weight: number;
  detail: string;
};

export type TypologyMatch = {
  code: TypologyCode;
  name: string;
  summary: string;
  icon: string;
  accent: string; // hex
  confidence: number; // 0..1
  severity_floor: "low" | "medium" | "high" | "critical";
  evidence: TypologyEvidence[];
  narrative: string;
  recommended_action: string;
  contributing_factors: string[];
};

export type AccountReport = {
  account_id: string;
  display_name?: string;
  risk_score: number;
  band: "low" | "medium" | "high" | "critical";
  factors: Factor[];
  edges: { from: string; to: string; amount: number; timestamp: string; channel?: string }[];
  counterparty_count: number;
  inbound_total: number;
  outbound_total: number;
  sanctions_hits: SanctionsHit[];
  typologies?: TypologyMatch[];
  adverse_media?: AdverseMediaAccountReport | null;
};

export type WeightOverrides = Partial<Record<
  | "structuring"
  | "velocity_spike"
  | "round_trip"
  | "sanctions_hit"
  | "adverse_media"
  | "fan_in"
  | "fan_out"
  | "high_risk_geo"
  | "round_amount",
  number
>>;

export type ScoreResponse = {
  ok: boolean;
  engine: string;
  accounts: AccountReport[];
  summary: {
    total_transactions: number;
    total_accounts: number;
    alerted: number;
    sanctions_alerted?: number;
    media_alerted?: number;
    highest_score: number;
    average_score: number;
  };
  effective_weights: Record<string, number>;
  sanctions_threshold: number;
  rules_version: string;
};

export type ScreenResult = {
  query: string;
  normalized?: string;
  threshold: number;
  matches: SanctionsHit[];
  best: SanctionsHit | null;
  graded: "exact" | "strong" | "medium" | "weak" | "none";
};

export type ScreenResponse = {
  ok: boolean;
  engine: string;
  watchlist: WatchlistMeta;
  queried: number;
  matched: number;
  by_grade: Record<string, number>;
  results: ScreenResult[];
};

export type WatchlistMeta = {
  version: string;
  source?: string;
  note?: string;
  issued?: string;
  size: number;
  by_list: Record<string, number>;
  by_jurisdiction: Record<string, number>;
  by_type: Record<string, number>;
  weights: {
    token_set: number;
    ngram: number;
    contain: number;
    ngram_n: number;
    jurisdiction_bonus: number;
  };
  grades: { min: number; label: string }[];
};

export type WatchlistEntry = {
  id: string;
  name: string;
  type: "entity" | "individual";
  aliases: string[];
  jurisdiction: string;
  list: string;
  added: string;
  reason: string;
};

export type Attestation = {
  docHash: string;
  subject: string;
  verifierId: string;
  timestamp: number;
  timestampIso: string;
  found: boolean;
  blockNumber?: number | null;
  txHash?: string | null;
};

async function jsonOrThrow(r: Response) {
  if (!r.ok) {
    let detail = `${r.status} ${r.statusText}`;
    try {
      const body = await r.json();
      if (body?.detail) detail = body.detail;
    } catch {}
    throw new Error(detail);
  }
  return r.json();
}

export async function health() {
  const r = await fetch(`${API_BASE}/healthz`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function score(
  transactions: Tx[],
  opts: { weights?: WeightOverrides; sanctionsThreshold?: number } = {},
): Promise<ScoreResponse> {
  const body: any = { transactions };
  if (opts.weights && Object.keys(opts.weights).length) body.weights = opts.weights;
  if (typeof opts.sanctionsThreshold === "number")
    body.sanctions_threshold = opts.sanctionsThreshold;
  const r = await fetch(`${API_BASE}/aml/score`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function screenSanctions(
  names: string[],
  opts: { jurisdiction?: string; threshold?: number; topK?: number } = {},
): Promise<ScreenResponse> {
  const body: any = { names };
  if (opts.jurisdiction) body.jurisdiction = opts.jurisdiction;
  if (typeof opts.threshold === "number") body.threshold = opts.threshold;
  if (typeof opts.topK === "number") body.top_k = opts.topK;
  const r = await fetch(`${API_BASE}/aml/sanctions/screen`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function listWatchlist(
  limit = 50,
): Promise<{ ok: boolean; watchlist: WatchlistMeta; entries: WatchlistEntry[] }> {
  const r = await fetch(`${API_BASE}/aml/sanctions/list?limit=${limit}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export async function generateSar(account_report: AccountReport, analyst = "TITAN-AUTOMATED") {
  const r = await fetch(`${API_BASE}/aml/sar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ account_report, analyst }),
  });
  return jsonOrThrow(r);
}

export async function getRules() {
  const r = await fetch(`${API_BASE}/aml/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Typology library (round-6, day-30)
// ---------------------------------------------------------------------------

export type TypologyContributorMeta = {
  key: string;
  label: string;
  kind: "detector" | "structure" | "sanctions";
  weight: number;
};

export type TypologyLibraryEntry = {
  code: TypologyCode;
  name: string;
  summary: string;
  icon: string;
  accent: string;
  severity_floor: "low" | "medium" | "high" | "critical";
  recommended_action: string;
  contributors: TypologyContributorMeta[];
  max_score: number;
};

export type TypologyLibrary = {
  ok: boolean;
  engine: string;
  version: string;
  confidence_floor: number;
  max_reported: number;
  typologies: TypologyLibraryEntry[];
};

export async function getTypologyLibrary(): Promise<TypologyLibrary> {
  const r = await fetch(`${API_BASE}/aml/typologies`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function classifyTypologies(account_report: AccountReport): Promise<{
  ok: boolean;
  engine: string;
  typology_engine: string;
  account_id: string;
  typologies: TypologyMatch[];
}> {
  const r = await fetch(`${API_BASE}/aml/typologies/classify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ account_report }),
  });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Model validation / backtest (round-7, day-35)
// ---------------------------------------------------------------------------

export type ConfusionPoint = {
  threshold: number;
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  alerts: number;
  alert_rate: number;
  precision: number;
  recall: number;
  specificity: number;
  fpr: number;
  tpr: number;
  f1: number;
  fbeta: number;
  accuracy: number;
  balanced_accuracy: number;
  youden_j: number;
};

export type DetectorDiscrimination = {
  key: string;
  label: string;
  weight: number;
  auc: number;
  lift: number;
  mean_pos: number;
  mean_neg: number;
  fired_pos: number;
  fired_neg: number;
  n_pos: number;
  n_neg: number;
  strength: "strong" | "moderate" | "weak" | "noise";
  note: string;
};

export type BacktestAccount = {
  account_id: string;
  display_name: string;
  score: number;
  label: 0 | 1;
  predicted: 0 | 1;
  outcome: "tp" | "fp" | "fn" | "tn";
  intensities: Record<string, number>;
};

export type BacktestResult = {
  ok: boolean;
  engine: string;
  labels: {
    positives: string[];
    n_pos: number;
    n_neg: number;
    n_total: number;
    base_rate: number;
    mode: "dict" | "positive-list";
  };
  beta: number;
  operating_threshold: number;
  effective_weights: Record<string, number>;
  sanctions_threshold: number;
  metrics_at: {
    current: ConfusionPoint;
    recommended: ConfusionPoint;
    youden: ConfusionPoint;
  };
  roc: { auc: number; points: { fpr: number; tpr: number; threshold: number }[] };
  pr: {
    average_precision: number;
    points: { recall: number; precision: number; threshold: number }[];
  };
  sweep: ConfusionPoint[];
  detectors: DetectorDiscrimination[];
  accounts: BacktestAccount[];
  verdict: { grade: "strong" | "fair" | "marginal" | "poor"; headline: string; notes: string[] };
};

export async function getBacktestSample(): Promise<{
  ok: boolean;
  engine: string;
  transactions: Tx[];
  labels: string[];
  note: string;
}> {
  const r = await fetch(`${API_BASE}/aml/backtest/sample`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function runBacktest(
  transactions: Tx[],
  labels: string[] | Record<string, boolean | number>,
  opts: {
    weights?: WeightOverrides;
    beta?: number;
    operating_threshold?: number;
    sanctions_threshold?: number;
  } = {},
): Promise<BacktestResult> {
  const body: any = { transactions, labels };
  if (opts.weights && Object.keys(opts.weights).length) body.weights = opts.weights;
  if (typeof opts.beta === "number") body.beta = opts.beta;
  if (typeof opts.operating_threshold === "number")
    body.operating_threshold = opts.operating_threshold;
  if (typeof opts.sanctions_threshold === "number")
    body.sanctions_threshold = opts.sanctions_threshold;
  const r = await fetch(`${API_BASE}/aml/backtest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Behavioral drift (round-8, day-40)
// ---------------------------------------------------------------------------

export type DriftVerdict =
  | "stable"
  | "mild"
  | "drifting"
  | "erratic"
  | "transformed";

export type DriftDimensionKey =
  | "amount"
  | "hour"
  | "dow"
  | "direction"
  | "velocity"
  | "cparty_diversity"
  | "cparty_novelty"
  | "geo"
  | "round_rate"
  | "median_shift";

export type DriftDimension = {
  key: DriftDimensionKey;
  label: string;
  score: number;
  weight: number;
  contribution: number;
  baseline: Record<string, any>;
  current: Record<string, any>;
  detail: string;
};

export type DriftCounterparty = {
  counterparty: string;
  baseline_count: number;
  current_count: number;
  baseline_volume: number;
  current_volume: number;
  is_new: boolean;
  activity_lift: number | null;
  volume_lift: number | null;
};

export type DriftChangePoint = {
  detected: boolean;
  onset_iso: string | null;
  days_ago: number | null;
  rolling_ks: { day: string; ks: number; n: number }[];
};

export type DriftWindow = {
  tx_count: number;
  start_iso: string | null;
  end_iso: string | null;
  span_days: number;
  active_days: number;
  volume_total: number;
  median_amount: number;
  inflow_share: number;
  unique_counterparties: number;
};

export type DriftReport = {
  account_id: string;
  display_name: string;
  overall: number;
  verdict: DriftVerdict;
  headline: string;
  drivers: string[];
  narrative: string;
  baseline_window: DriftWindow;
  current_window: DriftWindow;
  dimensions: DriftDimension[];
  counterparties: DriftCounterparty[];
  change_point: DriftChangePoint;
  suggested_action: string;
};

export type DriftPortfolioSummary = {
  total_accounts: number;
  by_verdict: Record<DriftVerdict, number>;
  drifters: number;
  avg_overall: number;
  top_account_id: string | null;
  top_overall: number;
};

export type DriftResponse =
  | {
      ok: true;
      engine: string;
      scope: "single";
      account_id: string;
      split_mode: "explicit" | "fraction";
      baseline_fraction: number;
      split_at: string | null;
      report: DriftReport | null;
      reason: string | null;
    }
  | {
      ok: true;
      engine: string;
      scope: "portfolio";
      split_mode: "explicit" | "fraction";
      baseline_fraction: number;
      split_at: string | null;
      summary: DriftPortfolioSummary;
      reports: DriftReport[];
      skipped: { account_id: string; reason: string }[];
    };

export type DriftRules = {
  ok: boolean;
  engine: string;
  weights: Record<string, number>;
  bands: { floor: number; verdict: DriftVerdict }[];
  dim_labels: Record<string, string>;
  min_baseline_txs: number;
  min_current_txs: number;
  default_baseline_fraction: number;
  driver_floor: number;
  change_point_ks_floor: number;
};

export type DriftSample = {
  ok: boolean;
  engine: string;
  transactions: Tx[];
  highlight_account: string;
  recommended_split_at: string;
  note: string;
};

export async function getDriftRules(): Promise<DriftRules> {
  const r = await fetch(`${API_BASE}/aml/drift/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getDriftSample(): Promise<DriftSample> {
  const r = await fetch(`${API_BASE}/aml/drift/sample`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function runDrift(
  transactions: Tx[],
  opts: {
    account_id?: string;
    baseline_fraction?: number;
    split_at?: string;
  } = {},
): Promise<DriftResponse> {
  const body: any = { transactions };
  if (opts.account_id) body.account_id = opts.account_id;
  if (typeof opts.baseline_fraction === "number")
    body.baseline_fraction = opts.baseline_fraction;
  if (opts.split_at) body.split_at = opts.split_at;
  const r = await fetch(`${API_BASE}/aml/drift`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function uploadKyc(file: File, subject: string, verifier = "VERIFIER-1") {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("subject_wallet", subject);
  fd.append("verifier_id", verifier);
  const r = await fetch(`${API_BASE}/kyc/verify`, { method: "POST", body: fd });
  return jsonOrThrow(r);
}

export async function lookupAttestation(docHash: string): Promise<Attestation> {
  const r = await fetch(`${API_BASE}/attest/${docHash}`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function recentAttestations(limit = 25) {
  const r = await fetch(`${API_BASE}/attestations/recent?limit=${limit}`, { cache: "no-store" });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Case management (round-3, day-15)
// ---------------------------------------------------------------------------

export type CaseStatus =
  | "open"
  | "review"
  | "cleared"
  | "escalated"
  | "sar_filed";

export type CasePriority = "critical" | "high" | "medium" | "low";

export type CaseSla = "ok" | "warn" | "breach";

export type CaseEventType =
  | "opened"
  | "assigned"
  | "note"
  | "status"
  | "sar"
  | "reopened"
  | "typology_assigned";

export type CaseEvent = {
  id: number;
  case_id: string;
  type: CaseEventType;
  actor: string;
  body: string | null;
  from_status: CaseStatus | null;
  to_status: CaseStatus | null;
  payload: any;
  created_at: number;
  created_at_iso: string;
};

export type CaseSummary = {
  id: string;
  account_id: string;
  display_name: string;
  status: CaseStatus;
  priority: CasePriority;
  risk_score: number;
  band: "low" | "medium" | "high" | "critical";
  alert_score: number;
  sanctions_count: number;
  fired_count: number;
  assignee: string | null;
  opened_by: string;
  opened_at: number;
  opened_at_iso: string;
  last_event_at: number;
  last_event_at_iso: string;
  closed_at: number | null;
  closed_at_iso: string | null;
  sar_id: string | null;
  sar_filed_at: number | null;
  sar_filed_at_iso: string | null;
  summary: string;
  age_hours: number;
  sla: CaseSla;
  typology_code: TypologyCode | null;
  typology_confidence: number | null;
};

export type CaseSnapshot = {
  account_id: string;
  display_name?: string;
  risk_score: number;
  band: "low" | "medium" | "high" | "critical";
  factors: Factor[];
  sanctions_hits: SanctionsHit[];
  edges: { from: string; to: string; amount: number; timestamp?: string; channel?: string }[];
  counterparty_count: number;
  inbound_total: number;
  outbound_total: number;
  typologies?: TypologyMatch[];
};

export type CaseDetail = CaseSummary & {
  snapshot: CaseSnapshot;
  events: CaseEvent[];
};

export type CaseStats = {
  ok: boolean;
  engine: string;
  total: number;
  open_total: number;
  closed_total: number;
  by_status: Record<CaseStatus, number>;
  by_priority: Record<CasePriority, number>;
  by_sla: Record<CaseSla, number>;
  avg_open_age_hours: number;
  by_assignee: Record<string, number>;
  sla_thresholds: { warn_hours: number; breach_hours: number };
};

export type ListCasesFilters = {
  status?: CaseStatus;
  priority?: CasePriority;
  assignee?: string;
  account_id?: string;
  q?: string;
  sla?: CaseSla;
  include_closed?: boolean;
  limit?: number;
  offset?: number;
};

export async function listCases(
  f: ListCasesFilters = {},
): Promise<{ cases: CaseSummary[]; count: number; limit: number; offset: number }> {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) {
    if (v === undefined || v === null || v === "") continue;
    qs.set(k, String(v));
  }
  const r = await fetch(`${API_BASE}/aml/cases?${qs.toString()}`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getCase(id: string): Promise<{ ok: boolean; case: CaseDetail }> {
  const r = await fetch(`${API_BASE}/aml/cases/${id}`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function casesStats(): Promise<CaseStats> {
  const r = await fetch(`${API_BASE}/aml/cases/stats`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function casesAssignees(): Promise<{ ok: boolean; assignees: string[] }> {
  const r = await fetch(`${API_BASE}/aml/cases/assignees`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function openCase(
  account_report: AccountReport,
  opts: {
    opened_by?: string;
    note?: string;
    transactions?: Tx[];
    weights?: WeightOverrides;
    sanctions_threshold?: number;
  } = {},
): Promise<{ ok: boolean; case: CaseSummary }> {
  const body: any = { account_report };
  if (opts.opened_by) body.opened_by = opts.opened_by;
  if (opts.note) body.note = opts.note;
  if (opts.transactions && opts.transactions.length) body.transactions = opts.transactions;
  if (opts.weights && Object.keys(opts.weights).length) body.weights = opts.weights;
  if (typeof opts.sanctions_threshold === "number")
    body.sanctions_threshold = opts.sanctions_threshold;
  const r = await fetch(`${API_BASE}/aml/cases/open`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function bulkOpenCases(
  score_response: ScoreResponse,
  opts: {
    min_priority?: CasePriority;
    opened_by?: string;
    transactions?: Tx[];
    weights?: WeightOverrides;
    sanctions_threshold?: number;
  } = {},
): Promise<{
  ok: boolean;
  opened: CaseSummary[];
  skipped: any[];
  total_accounts: number;
  snapshotted?: number;
}> {
  const body: any = { score_response };
  if (opts.min_priority) body.min_priority = opts.min_priority;
  if (opts.opened_by) body.opened_by = opts.opened_by;
  if (opts.transactions && opts.transactions.length) body.transactions = opts.transactions;
  if (opts.weights && Object.keys(opts.weights).length) body.weights = opts.weights;
  if (typeof opts.sanctions_threshold === "number")
    body.sanctions_threshold = opts.sanctions_threshold;
  const r = await fetch(`${API_BASE}/aml/cases/bulk_open`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function transitionCase(
  id: string,
  to_status: CaseStatus | "reopen",
  opts: { actor?: string; note?: string } = {},
): Promise<{ ok: boolean; case: CaseSummary }> {
  const r = await fetch(`${API_BASE}/aml/cases/${id}/transition`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      to_status,
      actor: opts.actor || "TITAN-ANALYST",
      note: opts.note,
    }),
  });
  return jsonOrThrow(r);
}

export async function assignCase(
  id: string,
  assignee: string,
  actor = "TITAN-ANALYST",
): Promise<{ ok: boolean; case: CaseSummary }> {
  const r = await fetch(`${API_BASE}/aml/cases/${id}/assign`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ assignee, actor }),
  });
  return jsonOrThrow(r);
}

export async function noteCase(
  id: string,
  body: string,
  actor = "TITAN-ANALYST",
): Promise<{ ok: boolean; event: CaseEvent }> {
  const r = await fetch(`${API_BASE}/aml/cases/${id}/note`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ body, actor }),
  });
  return jsonOrThrow(r);
}

export async function fileSarOnCase(
  id: string,
  opts: { actor?: string; analyst?: string; note?: string } = {},
): Promise<{ ok: boolean; case: CaseSummary; sar: { sar_id: string; narrative_md: string; filed_at: string } }> {
  const r = await fetch(`${API_BASE}/aml/cases/${id}/sar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      actor: opts.actor || "TITAN-ANALYST",
      analyst: opts.analyst,
      note: opts.note,
    }),
  });
  return jsonOrThrow(r);
}

export async function deleteCase(id: string): Promise<{ ok: boolean }> {
  const r = await fetch(`${API_BASE}/aml/cases/${id}`, { method: "DELETE" });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Network intelligence (day-20)
// ---------------------------------------------------------------------------

export type NetEntity = {
  id: string;
  members: string[];
  display_name: string;
  is_aggregate: boolean;
  risk_score: number;
  network_risk: number;
  network_delta: number;
  band: "low" | "medium" | "high" | "critical";
  sanctioned: boolean;
  flags: string[];
  inbound_total: number;
  outbound_total: number;
  member_count: number;
  x: number;
  y: number;
};

export type NetEdge = {
  src: string;
  dst: string;
  amount: number;
  tx_count: number;
  last_ts: string;
};

export type NetworkAnalyze = {
  ok: boolean;
  entities: NetEntity[];
  edges: NetEdge[];
  summary: {
    total_parties: number;
    total_clusters: number;
    multi_member_clusters: number;
    avg_network_lift: number;
    top_lift_entity_id: string | null;
    top_central_entity_id: string | null;
    density: number;
    components: number;
  };
  score_response: ScoreResponse;
  params: { name_tau: number; counterparty_tau: number; pr_alpha: number; layout_size: number };
  engine: string;
};

export type NetworkDelta = {
  entity_id: string;
  display_name: string;
  risk_before: number;
  risk_after: number;
  risk_delta: number;
  network_before: number;
  network_after: number;
  network_delta: number;
};

export type NetworkCounterfactual = {
  ok: boolean;
  ablated: string[];
  removed_parties: string[];
  txs_removed: number;
  deltas: NetworkDelta[];
  summary: {
    network_avg_before: number;
    network_avg_after: number;
    network_avg_change: number;
    alerted_before: number;
    alerted_after: number;
  };
};

export type AttributionContribution = {
  counterparty: string;
  tx_count: number;
  amount_total: number;
  score_with: number;
  score_without: number;
  lift: number;
};

export type NetworkAttribution = {
  ok: boolean;
  account_id: string;
  display_name: string;
  baseline_score: number;
  baseline_band: "low" | "medium" | "high" | "critical";
  counterparties: AttributionContribution[];
};

export async function analyzeNetwork(
  transactions: Tx[],
  opts: {
    weights?: WeightOverrides;
    sanctions_threshold?: number;
    name_tau?: number;
    counterparty_tau?: number;
    score_response?: ScoreResponse;
  } = {},
): Promise<NetworkAnalyze> {
  const r = await fetch(`${API_BASE}/aml/network/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ transactions, ...opts }),
  });
  return jsonOrThrow(r);
}

export async function counterfactualNetwork(
  transactions: Tx[],
  ablate: string[],
  opts: { weights?: WeightOverrides; sanctions_threshold?: number } = {},
): Promise<NetworkCounterfactual> {
  const r = await fetch(`${API_BASE}/aml/network/counterfactual`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ transactions, ablate, ...opts }),
  });
  return jsonOrThrow(r);
}

export async function attributionNetwork(
  transactions: Tx[],
  account_id: string,
  opts: { weights?: WeightOverrides; sanctions_threshold?: number; max_report?: number } = {},
): Promise<NetworkAttribution> {
  const r = await fetch(`${API_BASE}/aml/network/attribution`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ transactions, account_id, ...opts }),
  });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Case-aware network panel (day-25)
// ---------------------------------------------------------------------------

export type EntityAttributionMember = {
  member_id: string;
  baseline_score: number;
  band: "low" | "medium" | "high" | "critical";
};

export type EntityAttribution = {
  account_id: string;
  entity_id: string;
  display_name: string;
  members?: string[];
  is_aggregate?: boolean;
  per_member?: EntityAttributionMember[];
  baseline_score: number;
  baseline_band: "low" | "medium" | "high" | "critical";
  counterparties: AttributionContribution[];
};

export type CaseClearingPanel = {
  ablated_entity_id: string;
  subject_self_delta: NetworkDelta | null;
  peer_lifts: NetworkDelta[];
  summary: NetworkCounterfactual["summary"];
  txs_removed: number;
};

export type CaseNetworkPanel =
  | {
      ok: true;
      available: false;
      reason: string;
      account_id: string;
      case_id?: string;
    }
  | {
      ok: true;
      available: true;
      account_id: string;
      case_id?: string;
      subject: NetEntity;
      subgraph: {
        entities: NetEntity[];
        edges: NetEdge[];
        node_count: number;
        edge_count: number;
        truncated_nodes: boolean;
      };
      attribution: EntityAttribution;
      clearing: CaseClearingPanel;
      full_summary: NetworkAnalyze["summary"];
      params?: NetworkAnalyze["params"];
      snapshot_meta?: {
        tx_count: number;
        counterparty_count: number;
        created_at_iso: string;
      };
      source?: "client-supplied";
      engine: string;
    };

export async function getCaseNetwork(
  case_id: string,
  opts: { hops?: number } = {},
): Promise<CaseNetworkPanel> {
  const qs = new URLSearchParams();
  if (typeof opts.hops === "number") qs.set("hops", String(opts.hops));
  const url = qs.toString()
    ? `${API_BASE}/aml/cases/${case_id}/network?${qs.toString()}`
    : `${API_BASE}/aml/cases/${case_id}/network`;
  const r = await fetch(url, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function runCaseNetworkClearing(
  case_id: string,
  transactions: Tx[],
  opts: { hops?: number; weights?: WeightOverrides; sanctions_threshold?: number } = {},
): Promise<CaseNetworkPanel> {
  const body: any = { transactions };
  if (typeof opts.hops === "number") body.hops = opts.hops;
  if (opts.weights && Object.keys(opts.weights).length) body.weights = opts.weights;
  if (typeof opts.sanctions_threshold === "number")
    body.sanctions_threshold = opts.sanctions_threshold;
  const r = await fetch(`${API_BASE}/aml/cases/${case_id}/network/clearing`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Adverse-media OSINT (round-9, day-45)
// ---------------------------------------------------------------------------

export type MediaGrade = "clear" | "elevated" | "material" | "severe";

export type MediaCategory = {
  key: string;
  label: string;
  severity: number;
  accent: string;
};

export type MediaTier = {
  tier: number;
  label: string;
  weight: number;
};

export type MediaCorpus = {
  version: string;
  source?: string;
  note?: string;
  issued?: string;
  size: number;
  by_category: Record<string, number>;
  by_tier: Record<string, number>;
  by_year: Record<string, number>;
  categories: MediaCategory[];
  tiers: MediaTier[];
  weights: {
    token_set: number;
    ngram: number;
    contain: number;
    ngram_n: number;
  };
  tuning: {
    similarity_floor: number;
    half_life_days: number;
    top_k: number;
    composite_k: number;
  };
  grades: { min: number; label: MediaGrade }[];
};

export type MediaArticleSummary = {
  id: string;
  headline: string;
  snippet: string;
  url: string;
  source: string;
  source_tier: number;
  published: string;
  category: string;
  entities_mentioned: string[];
};

export type MediaArticleDetail = MediaArticleSummary & {
  category_severity: number;
  source_tier_weight: number;
  category_accent: string;
};

export type MediaHit = {
  article_id: string;
  headline: string;
  snippet: string;
  url: string;
  source: string;
  source_tier: number;
  source_tier_weight: number;
  published: string;
  category: string;
  category_severity: number;
  category_accent: string;
  matched_mention: string;
  similarity: number;
  components: {
    token_set: number;
    ngram: number;
    contain: number;
    blended: number;
  };
  recency_decay: number;
  age_days: number | null;
  hit_strength: number;
};

export type MediaCategoryRollup = {
  category: string;
  label: string;
  accent: string;
  severity: number;
  count: number;
  strength: number;
};

export type MediaRecencyBucket = {
  count: number;
  strength: number;
};

export type MediaScreenResult = {
  query: string;
  normalized: string;
  jurisdiction?: string | null;
  similarity_floor: number;
  half_life_days: number;
  top_k: number;
  composite: number;
  grade: MediaGrade;
  hit_count: number;
  raw_strength: number;
  hits: MediaHit[];
  top_hits: MediaHit[];
  categories: MediaCategoryRollup[];
  recency: Record<"last_30d" | "last_90d" | "last_year" | "older", MediaRecencyBucket>;
  tiers: Record<string, number>;
  headline_hit: MediaHit | null;
};

export type MediaScreenResponse = {
  ok: boolean;
  engine: string;
  corpus: MediaCorpus;
  queried: number;
  screened: number;
  matched: number;
  by_grade: Record<string, number>;
  results: MediaScreenResult[];
};

export type AdverseMediaAccountReport = {
  composite: number;
  grade: MediaGrade;
  hit_count: number;
  names_screened: number;
  per_name: {
    name: string;
    composite: number;
    grade: MediaGrade;
    hit_count: number;
    headline_hit: MediaHit | null;
  }[];
  top_articles: (MediaHit & { queried_name?: string })[];
};

export async function getMediaRules(): Promise<{
  ok: boolean;
  engine: string;
  corpus: MediaCorpus;
}> {
  const r = await fetch(`${API_BASE}/aml/media/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function screenMedia(
  names: string[],
  opts: {
    jurisdiction?: string;
    similarity_floor?: number;
    half_life_days?: number;
    top_k?: number;
  } = {},
): Promise<MediaScreenResponse> {
  const body: any = { names };
  if (opts.jurisdiction) body.jurisdiction = opts.jurisdiction;
  if (typeof opts.similarity_floor === "number") body.similarity_floor = opts.similarity_floor;
  if (typeof opts.half_life_days === "number") body.half_life_days = opts.half_life_days;
  if (typeof opts.top_k === "number") body.top_k = opts.top_k;
  const r = await fetch(`${API_BASE}/aml/media/screen`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function listMediaArticles(
  opts: { category?: string; tier?: number; q?: string; limit?: number } = {},
): Promise<{
  ok: boolean;
  engine: string;
  count: number;
  filters: { category: string | null; tier: number | null; q: string | null; limit: number };
  articles: MediaArticleSummary[];
}> {
  const qs = new URLSearchParams();
  if (opts.category) qs.set("category", opts.category);
  if (typeof opts.tier === "number") qs.set("tier", String(opts.tier));
  if (opts.q) qs.set("q", opts.q);
  if (typeof opts.limit === "number") qs.set("limit", String(opts.limit));
  const r = await fetch(`${API_BASE}/aml/media/articles?${qs.toString()}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export async function getMediaArticle(id: string): Promise<{
  ok: boolean;
  engine: string;
  article: MediaArticleDetail;
}> {
  const r = await fetch(`${API_BASE}/aml/media/articles/${id}`, { cache: "no-store" });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Customer Risk Profile (round-10, day-50)
// ---------------------------------------------------------------------------

export type ProfileBucket = "low" | "medium" | "high" | "critical";
export type ProfileRefreshLabel = "current" | "due_soon" | "overdue" | "unscheduled";
export type ProfileSurfaceKey =
  | "transaction"
  | "sanctions"
  | "media"
  | "typology"
  | "drift"
  | "network";

export type ProfileCustomer = {
  customer_id: string;
  display_name?: string;
  customer_type?: "individual" | "entity";
  domicile?: string | null;
  pep?: boolean;
  products?: string[];
  accounts?: string[];
  kyc_anchor?: string | null;
};

export type ProfileFactor = {
  key: ProfileSurfaceKey;
  label: string;
  accent: string;
  weight: number;
  intensity: number;
  points: number;
  detail: string;
  evidence: Record<string, any>;
};

export type ProfileModifier = {
  key: "geo" | "pep" | "product" | string;
  label: string;
  points: number;
  detail: string;
};

export type ProfileRefresh = {
  label: ProfileRefreshLabel;
  days_to_due: number | null;
  tone: "teal" | "amber" | "rose" | "muted";
};

export type ProfileOverride = {
  locked_bucket: ProfileBucket;
  justification: string;
  actor: string;
  set_at: string;
  expires_iso?: string | null;
};

export type ProfileHistoryEntry = {
  id: number;
  composite: number;
  engine_composite: number;
  bucket: ProfileBucket;
  refresh_kind: "refresh" | "override" | "clear_override" | "seed";
  override: ProfileOverride | null;
  actor: string | null;
  note: string | null;
  refreshed_at: string;
};

export type Profile = {
  engine: string;
  rules_version: string;
  computed_at: string;
  customer: ProfileCustomer;
  composite: number;
  bucket: ProfileBucket;
  bucket_accent: string;
  bucket_blurb: string;
  recommended_action: string;
  engine_composite: number;
  engine_bucket: ProfileBucket;
  factors: ProfileFactor[];
  modifiers: ProfileModifier[];
  modifier_total: number;
  weights: Record<ProfileSurfaceKey, number>;
  kyc_anchor: string | null;
  kyc_due: string | null;
  refresh: ProfileRefresh;
  narrative: string;
  override: ProfileOverride | null;
  evidence?: Record<string, any>;
  history?: ProfileHistoryEntry[];
};

export type ProfileSurfaceMeta = {
  key: ProfileSurfaceKey;
  label: string;
  accent: string;
  source: string;
  icon: string;
  weight: number;
};

export type ProfileBucketMeta = {
  accent: string;
  blurb: string;
  action: string;
};

export type ProfileRules = {
  ok: boolean;
  engine: string;
  version: string;
  weights: Record<ProfileSurfaceKey, number>;
  surface_order: ProfileSurfaceKey[];
  surfaces: ProfileSurfaceMeta[];
  buckets: { label: ProfileBucket; min: number; max: number }[];
  bucket_meta: Record<ProfileBucket, ProfileBucketMeta>;
  refresh_days: Record<ProfileBucket, number>;
  due_soon_days: number;
  modifiers: {
    geo_modifier: number;
    pep_modifier: number;
    high_risk_product_modifier: number;
    modifier_cap: number;
    high_risk_geos: string[];
    high_risk_products: string[];
  };
  typology_severity_multipliers: Record<string, number>;
};

export type ProfilePortfolioStats = {
  total: number;
  by_bucket: Record<ProfileBucket, number>;
  by_refresh: Record<ProfileRefreshLabel, number>;
  by_domicile: Record<string, number>;
  average_composite: number;
  highest_composite: number;
  due_within_30d: number;
  overdue_count: number;
};

export type ProfilePortfolio = {
  ok: boolean;
  engine: string;
  total: number;
  count: number;
  limit: number;
  offset: number;
  profiles: Profile[];
  stats: ProfilePortfolioStats;
};

export type ProfileSample = {
  ok: boolean;
  engine: string;
  $schema?: string;
  name: string;
  version: string;
  published: string;
  description: string;
  customers: { customer: ProfileCustomer; evidence?: Record<string, any> }[];
};

export async function getProfileRules(): Promise<ProfileRules> {
  const r = await fetch(`${API_BASE}/aml/profile/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getProfileSample(): Promise<ProfileSample> {
  const r = await fetch(`${API_BASE}/aml/profile/sample`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function seedProfiles(force = false): Promise<{
  ok: boolean;
  created: number;
  refreshed: number;
  skipped: number;
  total_in_sample: number;
}> {
  const r = await fetch(
    `${API_BASE}/aml/profile/seed?force=${force}`,
    { method: "POST", cache: "no-store" },
  );
  return jsonOrThrow(r);
}

export async function getProfile(customer_id: string): Promise<{ ok: boolean; profile: Profile }> {
  const r = await fetch(`${API_BASE}/aml/profile/${encodeURIComponent(customer_id)}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export async function listProfiles(
  opts: {
    bucket?: ProfileBucket;
    refresh_label?: ProfileRefreshLabel;
    domicile?: string;
    q?: string;
    limit?: number;
    offset?: number;
  } = {},
): Promise<ProfilePortfolio> {
  const qs = new URLSearchParams();
  if (opts.bucket) qs.set("bucket", opts.bucket);
  if (opts.refresh_label) qs.set("refresh_label", opts.refresh_label);
  if (opts.domicile) qs.set("domicile", opts.domicile);
  if (opts.q) qs.set("q", opts.q);
  if (typeof opts.limit === "number") qs.set("limit", String(opts.limit));
  if (typeof opts.offset === "number") qs.set("offset", String(opts.offset));
  const r = await fetch(`${API_BASE}/aml/profile/portfolio?${qs.toString()}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export async function computeProfile(
  customer: ProfileCustomer,
  evidence?: Record<string, any>,
  opts: { transactions?: Tx[]; weights?: Partial<Record<ProfileSurfaceKey, number>> } = {},
): Promise<Profile & { ok: boolean }> {
  const body: Record<string, any> = { customer };
  if (evidence) body.evidence = evidence;
  if (opts.transactions) body.transactions = opts.transactions;
  if (opts.weights) body.weights = opts.weights;
  const r = await fetch(`${API_BASE}/aml/profile/compute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function refreshProfile(
  customer: ProfileCustomer,
  evidence?: Record<string, any>,
  opts: {
    transactions?: Tx[];
    weights?: Partial<Record<ProfileSurfaceKey, number>>;
    refreshed_by?: string;
    note?: string;
  } = {},
): Promise<{ ok: boolean; profile: Profile }> {
  const body: Record<string, any> = { customer };
  if (evidence) body.evidence = evidence;
  if (opts.transactions) body.transactions = opts.transactions;
  if (opts.weights) body.weights = opts.weights;
  if (opts.refreshed_by) body.refreshed_by = opts.refreshed_by;
  if (opts.note) body.note = opts.note;
  const r = await fetch(`${API_BASE}/aml/profile/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function setProfileOverride(
  customer_id: string,
  body: { locked_bucket: ProfileBucket; justification: string; actor?: string; expires_iso?: string },
): Promise<{ ok: boolean; profile: Profile }> {
  const r = await fetch(
    `${API_BASE}/aml/profile/${encodeURIComponent(customer_id)}/override`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return jsonOrThrow(r);
}

export async function clearProfileOverride(
  customer_id: string,
  body: { actor?: string; note?: string } = {},
): Promise<{ ok: boolean; profile: Profile }> {
  const r = await fetch(
    `${API_BASE}/aml/profile/${encodeURIComponent(customer_id)}/clear_override`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Peer Lens (round-12, day-55)
// ---------------------------------------------------------------------------

export type PeerBucket = "aligned" | "drifting" | "outlier" | "severe";
export type PeerCohortLevel = "full" | "medium" | "loose" | "global";
export type PeerDirection = "high" | "both";

export type PeerMetricMeta = {
  key: string;
  label: string;
  unit: "USD" | "%" | "txs" | "cps";
  accent: string;
  direction: PeerDirection;
};

export type PeerBucketMeta = {
  accent: string;
  blurb: string;
  action: string;
};

export type PeerRules = {
  ok: boolean;
  engine: string;
  version: string;
  lookback_days: number;
  min_cohort_size: number;
  size_bands: string[];
  size_band_partition: string;
  night_hours: { start: number; end: number };
  metrics: PeerMetricMeta[];
  buckets: { min: number; label: PeerBucket }[];
  bucket_meta: Record<PeerBucket, PeerBucketMeta>;
  scoring: {
    per_max_z: number;
    per_extreme: number;
    extreme_z_floor: number;
    max_score: number;
    mad_k: number;
    robust_first: string;
  };
  fallback_chain: string[];
};

export type PeerCustomerIn = {
  customer_id: string;
  display_name?: string;
  industry?: string;
  domicile?: string;
  accounts?: string[];
};

export type PeerSample = {
  ok: boolean;
  engine: string;
  $schema?: string;
  name: string;
  version: string;
  published: string;
  description: string;
  customers: PeerCustomerIn[];
  transactions: Tx[];
};

export type PeerMetricEval = {
  key: string;
  label: string;
  accent: string;
  unit: "USD" | "%" | "txs" | "cps";
  value: number;
  cohort_median: number;
  cohort_mad: number;
  cohort_p25: number;
  cohort_p75: number;
  cohort_min: number;
  cohort_max: number;
  z: number;
  abs_z: number;
  gated_z: number;
  direction: PeerDirection;
  basis: "mad" | "std" | "flat";
  extreme: boolean;
};

export type PeerCustomerReport = {
  customer_id: string;
  display_name: string;
  industry: string;
  domicile: string;
  size_band: string;
  cohort_id: string;
  cohort_level: PeerCohortLevel;
  cohort_size: number;
  outlier_score: number;
  bucket: PeerBucket;
  bucket_accent: string;
  bucket_blurb: string;
  recommended_action: string;
  max_gated_z: number;
  extreme_count: number;
  metrics: PeerMetricEval[];
  top_drivers: PeerMetricEval[];
  headline: string;
};

export type PeerCohort = {
  cohort_id: string;
  level: PeerCohortLevel;
  industry: string | null;
  domicile: string | null;
  size_band: string | null;
  size: number;
  member_ids: string[];
  per_metric: Record<string, {
    n: number; median: number; mad: number; mean: number; std: number;
    min: number; max: number; p25: number; p75: number;
  }>;
};

export type PeerPortfolio = {
  customers: number;
  cohorts: number;
  outliers: number;
  severe: number;
  drifting: number;
  aligned: number;
  average_score: number;
  by_cohort_level: Record<PeerCohortLevel, number>;
  size_band_cuts: number[];
};

export type PeerAnalyzeResponse = {
  ok: boolean;
  engine: string;
  rules_version: string;
  lookback_days: number;
  min_cohort_size: number;
  portfolio: PeerPortfolio;
  cohorts: PeerCohort[];
  customers: PeerCustomerReport[];
  by_bucket: Record<PeerBucket, number>;
};

export async function getPeerRules(): Promise<PeerRules> {
  const r = await fetch(`${API_BASE}/aml/peer/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getPeerSample(): Promise<PeerSample> {
  const r = await fetch(`${API_BASE}/aml/peer/sample`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function analyzePeers(
  customers: PeerCustomerIn[],
  transactions: Tx[],
): Promise<PeerAnalyzeResponse> {
  const r = await fetch(`${API_BASE}/aml/peer/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ customers, transactions }),
  });
  return jsonOrThrow(r);
}

// ---------------------------------------------------------------------------
// Pulse — compliance officer's morning brief (round-13, day-60)
// ---------------------------------------------------------------------------

export type PulseMood = "calm" | "watch" | "active" | "critical";

export type PulseActionKind =
  | "case"
  | "profile"
  | "sanctions"
  | "media"
  | "refresh"
  | "escalate";

export type PulseAction = {
  kind: PulseActionKind;
  priority: CasePriority;
  body: string;
  customer_id: string | null;
  href: string | null;
};

export type PulseCustomer = {
  customer_id: string;
  display_name: string;
  domicile: string | null;
  bucket: ProfileBucket;
  bucket_prior: ProfileBucket | null;
  bucket_accent: string;
  composite: number;
  composite_prior: number | null;
  composite_delta: number | null;
  refresh_label: ProfileRefreshLabel;
  refresh_days_to_due: number | null;
  open_case_count: number;
  new_case_count: number;
  new_case_critical: number;
  new_case_high: number;
  open_breach_count: number;
  pep: boolean;
  products: string[];
  headline: string;
  change_lines: string[];
  signal: number;
  band_shift_direction: "up" | "down" | "";
  is_biggest_mover: boolean;
};

export type PulseSparkPoint = {
  date: string;
  new_cases: number;
  sla_breaches: number;
};

export type PulseHistogramBucket = {
  min: number;
  max: number;
  count: number;
  label: string;
};

export type PulseReport = {
  ok: boolean;
  source?: "live" | "sample";
  schema: "titan.pulse.v1";
  engine: string;
  rules_version: string;
  computed_at: string;
  window_days: number;
  window_start: string;
  now: string;
  mood: PulseMood;
  mood_accent: string;
  mood_label: string;
  mood_blurb: string;
  headline: string;
  advisory: string;
  portfolio_size: number;
  movers_count: number;
  new_cases_total: number;
  new_cases_critical: number;
  open_breaches: number;
  open_cases_total: number;
  refresh_overdue: number;
  refresh_due_soon: number;
  by_bucket: Record<ProfileBucket, number>;
  by_bucket_prior: Record<ProfileBucket, number>;
  bucket_drift: Record<ProfileBucket, number>;
  activity_sparkline: PulseSparkPoint[];
  score_histogram: PulseHistogramBucket[];
  biggest_movers: PulseCustomer[];
  change_log: string[];
  plan_of_day: PulseAction[];
  customers: PulseCustomer[];
};

export type PulseRules = {
  ok: boolean;
  engine: string;
  version: string;
  default_window_days: number;
  min_window_days: number;
  max_window_days: number;
  composite_delta_floor: number;
  critical_composite_floor: number;
  active_big_shift_floor: number;
  active_big_shift_min_customers: number;
  active_new_cases_floor: number;
  watch_shift_floor: number;
  change_log_cap: number;
  plan_of_day_cap: number;
  top_movers_cap: number;
  signal_weights: Record<string, number>;
  mood_order: PulseMood[];
  mood_meta: Record<PulseMood, { accent: string; label: string; blurb: string }>;
  fresh_case_priorities: string[];
};

export async function getPulseRules(): Promise<PulseRules> {
  const r = await fetch(`${API_BASE}/aml/pulse/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getPulse(window_days = 1): Promise<PulseReport> {
  const r = await fetch(`${API_BASE}/aml/pulse?window_days=${window_days}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export async function getPulseSample(window_days = 1): Promise<PulseReport> {
  const r = await fetch(`${API_BASE}/aml/pulse/sample?window_days=${window_days}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export function pulseExportUrl(opts: { window_days?: number; source?: "auto" | "live" | "sample" } = {}) {
  const qs = new URLSearchParams();
  qs.set("window_days", String(opts.window_days ?? 1));
  qs.set("source", opts.source ?? "auto");
  return `${API_BASE}/aml/pulse/export.md?${qs.toString()}`;
}

// =====================================================================
// Lineage — temporal fund-flow tracer (round-14, day-65)
// =====================================================================

export type LineageDirection = "forward" | "backward" | "both";

export type LineageMood = "calm" | "watch" | "active" | "critical";

export type LineageNode = {
  account_id: string;
  display_name: string;
  depth: number;
  direction: "seed" | "downstream" | "upstream" | "both";
  geo: string;
  role_tags: string[];
  in_count: number;
  out_count: number;
  in_amount: number;
  out_amount: number;
  distinct_inflows: number;
  distinct_outflows: number;
  retention: number;
  first_seen: string | null;
  last_seen: string | null;
  provenance: Array<{
    source_id: string;
    source_label: string;
    depth: number;
    share: number;
    via_hops: number;
  }>;
  suspicion_score: number;
};

export type LineageEdge = {
  tx_id: string;
  src: string;
  dst: string;
  amount: number;
  timestamp: string;
  channel: string;
  geo_src: string;
  geo_dst: string;
  src_depth: number;
  dst_depth: number;
  traceable_fraction: number;
  pattern_tags: string[];
};

export type LineagePattern = {
  code:
    | "smurf_chain"
    | "round_trip"
    | "pass_through"
    | "integration"
    | "velocity_ramp"
    | "geo_hopping";
  label: string;
  accent: string;
  confidence: number;
  severity: "low" | "medium" | "high" | "critical";
  action: string;
  contributing_nodes: string[];
  evidence: string[];
};

export type LineageFactor = {
  key: "depth" | "amount" | "pattern" | "geo" | "suspicious_node";
  value: number;
  normalised: number;
  weight: number;
  contribution: number;
};

export type LineagePlanAction = {
  kind: string;
  priority: "critical" | "high" | "medium" | "low";
  body: string;
  href: string | null;
};

export type LineageReport = {
  envelope: "titan.lineage.v1";
  composed_at: string;
  engine: string;
  seed: string;
  seed_label: string;
  direction: LineageDirection;
  max_depth: number;
  window_days: number;
  window_start: string;
  window_end: string;
  nodes: LineageNode[];
  edges: LineageEdge[];
  patterns: LineagePattern[];
  trail_score: number;
  mood: LineageMood;
  headline: string;
  advisory: string;
  factors: LineageFactor[];
  total_amount_traced: number;
  distinct_geos: string[];
  longest_path: string[];
  plan_of_action: LineagePlanAction[];
  source?: "live" | "sample";
};

export type LineageSeed = {
  id: string;
  label: string;
  context: string;
};

export async function getLineageRules(): Promise<any> {
  const r = await fetch(`${API_BASE}/aml/lineage/rules`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getLineageSeeds(): Promise<{ ok: boolean; engine: string; seeds: LineageSeed[] }> {
  const r = await fetch(`${API_BASE}/aml/lineage/seeds`, { cache: "no-store" });
  return jsonOrThrow(r);
}

export async function getLineageSample(opts: {
  seed?: string;
  direction?: LineageDirection;
  max_depth?: number;
  window_days?: number;
} = {}): Promise<LineageReport> {
  const qs = new URLSearchParams();
  if (opts.seed) qs.set("seed", opts.seed);
  qs.set("direction", opts.direction ?? "both");
  qs.set("max_depth", String(opts.max_depth ?? 4));
  qs.set("window_days", String(opts.window_days ?? 30));
  const r = await fetch(`${API_BASE}/aml/lineage/sample?${qs.toString()}`, {
    cache: "no-store",
  });
  return jsonOrThrow(r);
}

export async function traceLineage(payload: {
  transactions: any[];
  seed: string;
  direction?: LineageDirection;
  max_depth?: number;
  window_days?: number;
}): Promise<LineageReport> {
  const r = await fetch(`${API_BASE}/aml/lineage/trace`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  return jsonOrThrow(r);
}

export function lineageExportUrl(opts: {
  seed?: string;
  direction?: LineageDirection;
  max_depth?: number;
  window_days?: number;
} = {}): string {
  const qs = new URLSearchParams();
  if (opts.seed) qs.set("seed", opts.seed);
  qs.set("direction", opts.direction ?? "both");
  qs.set("max_depth", String(opts.max_depth ?? 4));
  qs.set("window_days", String(opts.window_days ?? 30));
  return `${API_BASE}/aml/lineage/export.md?${qs.toString()}`;
}

// ---------------------------------------------------------------------------
// Precedent — case-similarity kNN + Bayesian disposition prior (round-15, day-70)
// ---------------------------------------------------------------------------

export type PrecedentDisposition = "sar_filed" | "cleared" | "in_flight";

export type PrecedentRecommendationCode =
  | "file_sar_probable"
  | "expedite_clearance"
  | "weigh_evidence"
  | "novel_investigate"
  | "insufficient_precedent";

export type PrecedentDriver = {
  block: "factor" | "typology" | "amount" | "posture" | string;
  weight: number;
  cosine: number;
  contribution: number;
};

export type PrecedentDelta = {
  axis: string;
  query: number;
  candidate: number;
  delta: number;
};

export type PrecedentMatch = {
  case_id: string;
  account_id: string;
  similarity: number;
  status: string;
  disposition: PrecedentDisposition;
  band: "low" | "medium" | "high" | "critical" | string;
  priority: string;
  typology_code: string | null;
  typology_name: string | null;
  opened_at_iso: string | null;
  closed_at_iso: string | null;
  resolution_hours: number | null;
  summary: string;
  top_factors: string[];
  drivers: PrecedentDriver[];
  deltas: PrecedentDelta[];
};

export type PrecedentQuery = {
  case_id: string;
  account_id: string;
  display_name: string;
  summary: string;
  status: string;
  priority: string;
  band: string;
  typology_code: string | null;
  typology_name: string | null;
};

export type PrecedentRecommendation = {
  code: PrecedentRecommendationCode;
  label: string;
  accent: string;
  rationale: string;
};

export type PrecedentRules = {
  ok: boolean;
  engine: string;
  defaults: Record<string, number>;
  blocks: { block: string; weight: number; size: number }[];
  detectors: string[];
  typologies: string[];
  recommendations: { code: PrecedentRecommendationCode; label: string; accent: string }[];
};

export type PrecedentReport = {
  ok: boolean;
  engine: string;
  query: PrecedentQuery;
  corpus_size: number;
  considered: number;
  matches: PrecedentMatch[];
  disposition_counts: Record<PrecedentDisposition, number>;
  posterior: Record<"sar_filed" | "cleared", number>;
  median_resolution_hours: number | null;
  p95_resolution_hours: number | null;
  in_flight_median_hours: number | null;
  recommendation: PrecedentRecommendation;
  generated_at_iso: string;
  rules: PrecedentRules;
};

export type PrecedentCandidate = {
  case_id: string;
  account_id: string;
  display_name: string;
  status: string;
  priority: string;
  band: string;
  opened_at_iso: string | null;
  typology_code: string | null;
  summary: string;
};

export async function getPrecedentRules(): Promise<PrecedentRules> {
  const r = await fetch(`${API_BASE}/aml/precedent/rules`);
  return jsonOrThrow(r);
}

export async function listPrecedentCandidates(opts: {
  limit?: number;
  include_closed?: boolean;
} = {}): Promise<{ ok: boolean; engine: string; count: number; include_closed: boolean; candidates: PrecedentCandidate[] }> {
  const qs = new URLSearchParams();
  qs.set("limit", String(opts.limit ?? 100));
  qs.set("include_closed", String(opts.include_closed ?? false));
  const r = await fetch(`${API_BASE}/aml/precedent/candidates?${qs.toString()}`);
  return jsonOrThrow(r);
}

export async function getPrecedentForCase(
  case_id: string,
  opts: { k?: number; min_sim?: number } = {},
): Promise<PrecedentReport> {
  const qs = new URLSearchParams();
  qs.set("k", String(opts.k ?? 8));
  qs.set("min_sim", String(opts.min_sim ?? 0.5));
  const r = await fetch(
    `${API_BASE}/aml/precedent/case/${encodeURIComponent(case_id)}?${qs.toString()}`,
  );
  return jsonOrThrow(r);
}

export async function seedPrecedentSamples(force = false): Promise<{
  ok: boolean;
  engine: string;
  seeded: number;
  families?: string[];
  reason?: string;
  terminal_count?: number;
  terminal_count_after?: number;
}> {
  const qs = new URLSearchParams();
  qs.set("force", String(force));
  const r = await fetch(`${API_BASE}/aml/precedent/seed?${qs.toString()}`, {
    method: "POST",
  });
  return jsonOrThrow(r);
}

export function precedentExportUrl(opts: { case_id: string; k?: number; min_sim?: number }): string {
  const qs = new URLSearchParams();
  qs.set("case_id", opts.case_id);
  qs.set("k", String(opts.k ?? 8));
  qs.set("min_sim", String(opts.min_sim ?? 0.5));
  return `${API_BASE}/aml/precedent/export.md?${qs.toString()}`;
}


// ---------------------------------------------------------------------------
// Triage — cleared-case suppression + FP mining (round-16, day-75)
// ---------------------------------------------------------------------------

export type TriageVerdictCode =
  | "suppress_high_confidence"
  | "suppress_review_lightly"
  | "no_prior_signal"
  | "elevate_review"
  | "escalate_critical"
  | "insufficient_history";

export type TriageDetector = {
  name: string;
  label: string;
};

export type TriageRules = {
  ok?: boolean;
  engine: string;
  constants: {
    signature_top_k: number;
    laplace_alpha: number;
    min_support_strong: number;
    min_support_any: number;
    sanctions_s_ceiling: number;
    s_suppress_high: number;
    s_suppress_light: number;
    s_elevate_review: number;
    s_escalate: number;
    max_lift_strong_min: number;
    max_evidence_per_side: number;
  };
  detectors: TriageDetector[];
  verdict_ladder: {
    code: TriageVerdictCode;
    label: string;
    accent: string;
    tone: string;
  }[];
};

export type TriageFactorRow = {
  name: string;
  label: string;
  n_seen: number;
  n_cleared: number;
  n_sar: number;
  p_clear: number;
  lift: number;
  supported: boolean;
  strongly_supported: boolean;
};

export type TriageMatrixCell = {
  a: string;
  b: string;
  n_seen: number;
  n_cleared: number;
  n_sar: number;
  p_clear: number;
  lift: number;
  supported: boolean;
};

export type TriageComboRow = {
  combo: string[];
  labels?: string[];
  key: string;
  size?: number;
  n_seen: number;
  n_cleared: number;
  n_sar: number;
  p_clear: number;
  lift: number;
  weight?: number;
  supported?: boolean;
  strongly_supported: boolean;
};

export type TriageProfile = {
  ok?: boolean;
  engine: string;
  corpus: {
    closed_total: number;
    cleared_total: number;
    sar_total: number;
    p_clear_prior: number;
  };
  per_factor: TriageFactorRow[];
  matrix: TriageMatrixCell[][];
  detectors: string[];
  detector_labels: Record<string, string>;
  top_noise_combos: TriageComboRow[];
  top_signal_combos: TriageComboRow[];
};

export type TriageCandidate = {
  id: string;
  account_id: string;
  display_name: string;
  band: string;
  priority: string;
  status: string;
  typology_code?: string | null;
  typology_confidence?: number | null;
  risk_score: number;
  signature: string[];
  signature_labels: string[];
  summary: string;
  opened_at_iso?: string | null;
  has_sanctions: boolean;
};

export type TriagePrecedent = {
  id: string;
  account_id: string;
  display_name: string;
  band: string;
  priority: string;
  typology_code?: string | null;
  disposition: "cleared" | "sar_filed";
  signature: string[];
  shared_factors: string[];
  risk_score: number;
  opened_at_iso?: string | null;
  closed_at_iso?: string | null;
  summary: string;
};

export type TriageReport = {
  ok?: boolean;
  engine: string;
  query: {
    case_id: string;
    account_id: string;
    display_name: string;
    band: string;
    priority: string;
    risk_score: number;
    status: string;
    typology_code?: string | null;
    typology_confidence?: number | null;
    signature: string[];
    signature_labels: string[];
    top_factors: { name: string; label: string; points: number; weight: number }[];
    summary: string;
    has_sanctions: boolean;
    opened_at_iso?: string | null;
  };
  corpus: {
    closed_total: number;
    cleared_total: number;
    sar_total: number;
    p_clear_prior: number;
  };
  score: {
    raw_sum: number;
    raw_s: number;
    s: number;
    suppression: number;
    scored_combos: number;
    strongly_supported_combos: number;
    max_supported_lift: number | null;
    sanctions_veto_applied: boolean;
  };
  verdict: {
    code: TriageVerdictCode;
    label: string;
    accent: string;
    tone: string;
    reason: string;
  };
  combos: TriageComboRow[];
  evidence: {
    cleared: TriagePrecedent[];
    sar_filed: TriagePrecedent[];
  };
  rules: TriageRules;
};

export async function getTriageRules(): Promise<TriageRules> {
  const r = await fetch(`${API_BASE}/aml/triage/rules`);
  return jsonOrThrow(r);
}

export async function getTriageProfile(): Promise<TriageProfile> {
  const r = await fetch(`${API_BASE}/aml/triage/profile`);
  return jsonOrThrow(r);
}

export async function listTriageCandidates(opts: {
  limit?: number;
  include_closed?: boolean;
} = {}): Promise<{
  ok: boolean;
  engine: string;
  count: number;
  include_closed: boolean;
  candidates: TriageCandidate[];
}> {
  const qs = new URLSearchParams();
  qs.set("limit", String(opts.limit ?? 100));
  qs.set("include_closed", String(!!opts.include_closed));
  const r = await fetch(`${API_BASE}/aml/triage/candidates?${qs.toString()}`);
  return jsonOrThrow(r);
}

export async function getTriageForCase(case_id: string): Promise<TriageReport> {
  const r = await fetch(
    `${API_BASE}/aml/triage/case/${encodeURIComponent(case_id)}`,
  );
  return jsonOrThrow(r);
}

export async function seedTriageSamples(force = false): Promise<{
  ok: boolean;
  engine: string;
  seeded: number;
  families?: string[];
  terminal_count_after?: number;
  terminal_count?: number;
  reason?: string;
}> {
  const qs = new URLSearchParams();
  qs.set("force", String(force));
  const r = await fetch(`${API_BASE}/aml/triage/seed?${qs.toString()}`, {
    method: "POST",
  });
  return jsonOrThrow(r);
}

export function triageExportUrl(case_id: string): string {
  const qs = new URLSearchParams();
  qs.set("case_id", case_id);
  return `${API_BASE}/aml/triage/export.md?${qs.toString()}`;
}

// ---------------------------------------------------------------------------
// Nexus — beneficial ownership + sanctions/PEP reach (round-17, day-80)
// ---------------------------------------------------------------------------

export type NexusVerdictCode =
  | "blocked_by_sanctions"
  | "sanctions_exposed"
  | "pep_edd_required"
  | "opaque_structure"
  | "transparent_structure";

export type NexusPathEdge = {
  parent: string;
  child: string;
  pct: number;
  type: string;
};

export type NexusPath = {
  root: string;
  target: string;
  chain: string[];
  weight: number;
  depth: number;
  edges: NexusPathEdge[];
};

export type NexusUboCode =
  | "beneficial_owner"
  | "screening_required"
  | "corporate_owner"
  | "de_minimis";

export type NexusController = {
  root: string;
  aggregate: number;
  path_count: number;
  max_path_weight: number;
  shortest_depth: number;
  paths: NexusPath[];
  name?: string;
  kind?: string;
  jurisdiction?: string;
  sanctioned?: boolean;
  pep?: boolean;
  role?: string | null;
  pep_position?: string | null;
  sanctions_list?: string | null;
  substantial_control?: boolean;
  ubo?: { code: NexusUboCode; reason: string; threshold: number | null };
};

export type NexusSanctionsHit = NexusController & {
  reach_code: "BLOCKED_REACH" | "REPORTABLE_REACH" | "EXPOSED_LINK";
};

export type NexusPepHit = NexusController & {
  reach_code: "EDD_REQUIRED" | "PEP_LINKED" | "PEP_NEXUS";
};

export type NexusOpacity = {
  score: number;
  band: "clean" | "moderate" | "layered" | "opaque";
  components: Record<
    "depth" | "shell" | "offshore" | "nominee" | "dispersal" | "cycle" | "thinness",
    number
  >;
  max_depth?: number;
};

export type NexusTargetReport = {
  target: {
    id: string;
    name: string;
    kind: string;
    jurisdiction: string;
    jurisdiction_risk: number;
    incorporation_year?: number | null;
    shell_indicators: string[];
  };
  controllers: NexusController[];
  ubos: {
    id: string;
    name: string;
    aggregate: number;
    kind: string;
    jurisdiction: string;
    sanctioned: boolean;
    pep: boolean;
    substantial_control: boolean;
  }[];
  sanctions: {
    aggregate: number;
    verdict: "BLOCKED" | "REPORTABLE" | "EXPOSED" | "CLEAN";
    hits: NexusSanctionsHit[];
  };
  pep: {
    count: number;
    max_aggregate: number;
    hits: NexusPepHit[];
  };
  opacity: NexusOpacity;
  path_count: number;
  verdict: {
    code: NexusVerdictCode;
    label: string;
    tone: string;
    reason: string;
  };
  cycles_touching: string[][];
};

export type NexusRules = {
  ok?: boolean;
  engine: string;
  thresholds: {
    ubo: number;
    ubo_screen: number;
    ofac_block: number;
    ofac_report: number;
    pep_edd: number;
    pep_link: number;
    opacity_opaque_band: number;
  };
  traversal: { max_depth: number; max_paths_per_target: number };
  opacity_weights: Record<string, number>;
  jurisdiction_risk: Record<string, number>;
  default_jurisdiction_risk: number;
  verdict_ladder: { code: NexusVerdictCode; label: string; tone: string }[];
  entity_kinds: string[];
  edge_types: string[];
  shell_indicators: string[];
};

export type NexusPortfolio = {
  entities: number;
  edges: number;
  individuals: number;
  offshore: number;
  shell_flagged: number;
  targets: number;
  verdict_hist: Record<NexusVerdictCode, number>;
  opacity_avg: number;
  sanctioned_hits: number;
  pep_hits: number;
};

export type NexusSampleReport = {
  ok?: boolean;
  engine: string;
  corpus_hash: string;
  portfolio: NexusPortfolio;
  reports: NexusTargetReport[];
  highlight_target_id: string | null;
  cycles: string[][];
  rules: NexusRules;
};

export type NexusEntityResponse = {
  ok?: boolean;
  engine: string;
  corpus_hash: string;
  report: NexusTargetReport;
  rules: NexusRules;
};

export type NexusCandidate = {
  id: string;
  name: string;
  kind: string;
  jurisdiction: string;
  sanctioned: boolean;
  pep: boolean;
  role?: string | null;
  sanctions_list?: string | null;
  pep_position?: string | null;
  child_count: number;
};

export type NexusReachRow = {
  target: string;
  name?: string;
  kind?: string;
  jurisdiction?: string;
  sanctioned?: boolean;
  pep?: boolean;
  aggregate: number;
  shortest_depth: number;
  path_count: number;
  paths: NexusPath[];
};

export type NexusReachReport = {
  ok?: boolean;
  engine: string;
  corpus_hash: string;
  root: {
    id: string;
    name: string;
    kind: string;
    jurisdiction: string;
    sanctioned: boolean;
    pep: boolean;
    role?: string | null;
    pep_position?: string | null;
    sanctions_list?: string | null;
    listed_on?: string | null;
  };
  root_kind: "sanctioned" | "pep" | "controller";
  thresholds: { block: number | null; report: number };
  reach: NexusReachRow[];
  counts: { blocked: number; reportable: number; exposed: number };
};

export async function getNexusRules(): Promise<NexusRules> {
  const r = await fetch(`${API_BASE}/aml/nexus/rules`);
  return jsonOrThrow(r);
}

export async function getNexusSample(): Promise<NexusSampleReport> {
  const r = await fetch(`${API_BASE}/aml/nexus/sample`);
  return jsonOrThrow(r);
}

export async function getNexusEntity(
  entity_id: string,
): Promise<NexusEntityResponse> {
  const r = await fetch(
    `${API_BASE}/aml/nexus/entity/${encodeURIComponent(entity_id)}`,
  );
  return jsonOrThrow(r);
}

export async function getNexusReach(
  root_id: string,
): Promise<NexusReachReport> {
  const r = await fetch(
    `${API_BASE}/aml/nexus/reach/${encodeURIComponent(root_id)}`,
  );
  return jsonOrThrow(r);
}

export async function listNexusCandidates(): Promise<{
  ok: boolean;
  engine: string;
  candidates: NexusCandidate[];
}> {
  const r = await fetch(`${API_BASE}/aml/nexus/candidates`);
  return jsonOrThrow(r);
}

export function nexusExportUrl(entity_id: string): string {
  const qs = new URLSearchParams();
  qs.set("entity_id", entity_id);
  return `${API_BASE}/aml/nexus/export.md?${qs.toString()}`;
}


// ---------------------------------------------------------------------------
// Horizon — regulatory-change impact simulator (round-18, day-85)
// ---------------------------------------------------------------------------

export type HorizonVerdictCode =
  | "material_flip"
  | "band_shift"
  | "touched"
  | "stable";

export type HorizonBand = "low" | "medium" | "high" | "critical";

export type HorizonAlertFlip =
  | "cleared_to_alert"
  | "alert_to_cleared"
  | "still_alert"
  | "still_cleared";

export type HorizonActionCode = "defer" | "pilot" | "roll_out" | "investigate";

export type HorizonSanctionSeed = {
  name: string;
  aliases: string[];
  list?: string;
  list_name?: string;
  jurisdiction?: string;
  reason?: string;
};

export type HorizonProposal = {
  name: string;
  summary: string;
  author: string;
  weights: Record<string, number>;
  disabled_detectors: string[];
  sanctions_threshold: number | null;
  additional_sanctions: HorizonSanctionSeed[];
  jurisdiction_uplift: string[];
  jurisdiction_relief: string[];
  band_cutoffs: number[] | null;
  alert_threshold: number | null;
  effective_weights: Record<string, number>;
  effective_cutoffs: number[];
  effective_alert_threshold: number;
  effective_sanctions_threshold: number;
};

export type HorizonDetectorDelta = {
  name: string;
  old_points: number;
  new_points: number;
  delta: number;
  old_weight: number;
  new_weight: number;
  intensity: number;
  reason: string;
};

export type HorizonFiredSanction = {
  name?: string;
  list?: string;
  jurisdiction?: string;
  matched_alias?: string;
  subject_name?: string;
  similarity?: number;
  reason?: string;
  source?: "proposal" | "snapshot";
};

export type HorizonImpact = {
  case_id: string;
  account_id: string;
  display_name: string;
  status: string;
  priority: string;
  assignee: string | null;
  old_score: number;
  new_score: number;
  score_delta: number;
  old_band: HorizonBand;
  new_band: HorizonBand;
  band_step: number;
  old_alerted: boolean;
  new_alerted: boolean;
  alert_flip: HorizonAlertFlip;
  verdict: HorizonVerdictCode;
  verdict_label: string;
  verdict_accent: string;
  detectors: HorizonDetectorDelta[];
  fired_sanctions: HorizonFiredSanction[];
  dropped_sanctions: HorizonFiredSanction[];
  driver_note: string;
};

export type HorizonSummary = {
  total_cases: number;
  by_verdict: Record<HorizonVerdictCode, number>;
  alert_flip: Record<HorizonAlertFlip, number>;
  band_matrix: Record<HorizonBand, Record<HorizonBand, number>>;
  detector_contribution: Array<{ name: string; abs_delta: number }>;
  avg_abs_score_delta: number;
  max_score_up: number;
  max_score_down: number;
  action_code: HorizonActionCode;
  action_label: string;
};

export type HorizonReport = {
  ok: boolean;
  engine: string;
  proposal: HorizonProposal;
  generated_at: string;
  rules_version: string;
  engine_version: string;
  summary: HorizonSummary;
  cases: HorizonImpact[];
  source?: "fixture" | "store" | "cases";
  cases_source?: "fixture" | "store" | "cases";
  available_presets?: Array<{ name: string; summary: string }>;
};

export type HorizonVerdictLadderEntry = {
  code: HorizonVerdictCode;
  label: string;
  accent: string;
};

export type HorizonRules = {
  ok: boolean;
  engine: string;
  engine_version: string;
  baseline_weights: Record<string, number>;
  max_weight: number;
  detector_order: string[];
  default_band_cutoffs: number[];
  default_alert_threshold: number;
  default_sanctions_threshold: number;
  new_sanctions_intensity_floor: number;
  jurisdiction_uplift_per_hit: number;
  score_touch_epsilon: number;
  band_order: HorizonBand[];
  verdict_ladder: HorizonVerdictLadderEntry[];
  presets: HorizonProposal[];
};

export type HorizonCaseDetail = {
  ok: boolean;
  engine: string;
  source: "fixture" | "store";
  impact: HorizonImpact;
  snapshot: {
    account_id?: string;
    display_name?: string;
    risk_score?: number;
    band?: HorizonBand;
    factors?: Array<{
      name: string;
      points: number;
      weight: number;
      detail?: string;
      evidence?: any[];
    }>;
    sanctions_hits?: HorizonFiredSanction[];
    edges?: Array<Record<string, any>>;
  };
  proposal: HorizonProposal;
};

// Simulate source selector — matches the FastAPI union.
export type HorizonSource = "fixture" | "store" | "cases";

export async function getHorizonRules(): Promise<HorizonRules> {
  const r = await fetch(`${API_BASE}/aml/horizon/rules`);
  return jsonOrThrow(r);
}

export async function getHorizonSample(preset?: string): Promise<HorizonReport> {
  const qs = new URLSearchParams();
  if (preset) qs.set("preset", preset);
  const q = qs.toString();
  const r = await fetch(`${API_BASE}/aml/horizon/sample${q ? `?${q}` : ""}`);
  return jsonOrThrow(r);
}

export async function simulateHorizon(
  proposal: Partial<HorizonProposal> & { name?: string },
  opts: { source?: HorizonSource; include_closed?: boolean; limit?: number; cases?: any[] } = {},
): Promise<HorizonReport> {
  const body = {
    proposal: {
      name: proposal.name || "Custom proposal",
      summary: proposal.summary || "",
      author: proposal.author || "compliance",
      weights: proposal.weights || {},
      disabled_detectors: proposal.disabled_detectors || [],
      sanctions_threshold: proposal.sanctions_threshold ?? null,
      additional_sanctions: proposal.additional_sanctions || [],
      jurisdiction_uplift: proposal.jurisdiction_uplift || [],
      jurisdiction_relief: proposal.jurisdiction_relief || [],
      band_cutoffs: proposal.band_cutoffs ?? null,
      alert_threshold: proposal.alert_threshold ?? null,
    },
    source: opts.source || "fixture",
    include_closed: opts.include_closed ?? true,
    limit: opts.limit ?? 400,
    cases: opts.cases,
  };
  const r = await fetch(`${API_BASE}/aml/horizon/simulate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export async function getHorizonCase(
  case_id: string,
  preset?: string,
): Promise<HorizonCaseDetail> {
  const qs = new URLSearchParams();
  if (preset) qs.set("preset", preset);
  const q = qs.toString();
  const r = await fetch(
    `${API_BASE}/aml/horizon/case/${encodeURIComponent(case_id)}${q ? `?${q}` : ""}`,
  );
  return jsonOrThrow(r);
}

export async function explainHorizonCase(
  case_id: string,
  proposal: Partial<HorizonProposal> & { name?: string },
): Promise<HorizonCaseDetail> {
  const body = {
    case_id,
    proposal: {
      name: proposal.name || "Custom proposal",
      summary: proposal.summary || "",
      author: proposal.author || "compliance",
      weights: proposal.weights || {},
      disabled_detectors: proposal.disabled_detectors || [],
      sanctions_threshold: proposal.sanctions_threshold ?? null,
      additional_sanctions: proposal.additional_sanctions || [],
      jurisdiction_uplift: proposal.jurisdiction_uplift || [],
      jurisdiction_relief: proposal.jurisdiction_relief || [],
      band_cutoffs: proposal.band_cutoffs ?? null,
      alert_threshold: proposal.alert_threshold ?? null,
    },
  };
  const r = await fetch(`${API_BASE}/aml/horizon/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return jsonOrThrow(r);
}

export function horizonExportUrl(preset?: string): string {
  const qs = new URLSearchParams();
  if (preset) qs.set("preset", preset);
  const q = qs.toString();
  return `${API_BASE}/aml/horizon/export.md${q ? `?${q}` : ""}`;
}

// ---------------------------------------------------------------------------
// Codex — evidence-cited SAR narrative composer (round-19, day-90)
// ---------------------------------------------------------------------------

export type CodexEvidenceKind =
  | "subject"
  | "counterparty"
  | "transaction"
  | "factor"
  | "typology"
  | "sanctions"
  | "media"
  | "period"
  | "geo"
  | "channel"
  | "totals"
  | "band";

export type CodexCitation = {
  kind: CodexEvidenceKind | string;
  ref: string;
  label: string;
  detail?: string;
};

export type CodexBlock = {
  text: string;
  citations: CodexCitation[];
  kind: "para" | "bullet_list" | "table" | string;
  items: string[];
  columns: string[];
  rows: string[][];
};

export type CodexSection = {
  id: "who" | "what" | "when" | "where" | "why" | "how" | "action" | string;
  number: number;
  title: string;
  prompt: string;
  blocks: CodexBlock[];
  citation_count: number;
  word_count: number;
};

export type CodexQualityCheck = {
  id: string;
  section: string;
  label: string;
  passed: boolean;
  weight: number;
  detail: string;
  hint: string;
};

export type CodexQualityGrade =
  | "publish_ready"
  | "acceptable"
  | "needs_work"
  | "unfilable"
  | string;

export type CodexQuality = {
  score: number;
  grade: CodexQualityGrade;
  grade_label: string;
  grade_accent: string;
  grade_action: string;
  grade_detail: string;
  passed: number;
  failed: number;
  checks: CodexQualityCheck[];
  missing_evidence_kinds: string[];
};

export type CodexNarrative = {
  codex_id: string;
  engine: string;
  generated_at: string;
  analyst: string;
  account_id: string;
  display_name: string;
  risk_score: number;
  band: string;
  redacted: boolean;
  sections: CodexSection[];
  quality: CodexQuality;
  evidence_index: CodexCitation[];
  totals: {
    inbound: number;
    outbound: number;
    counterparty_count: number;
    transactions_in_scope: number;
  };
  period: { start: string; end: string };
};

export type CodexRules = {
  ok: boolean;
  engine: string;
  typology_confidence_floor: number;
  factor_point_floor: number;
  max_transactions_cited: number;
  max_counterparties_cited: number;
  max_typology_evidence: number;
  grade_ladder: Array<{
    min_score: number;
    grade: CodexQualityGrade;
    label: string;
    accent: string;
    action: string;
    detail: string;
  }>;
  sections: Array<{
    id: string;
    number: number;
    title: string;
    prompt: string;
  }>;
  evidence_kinds: Array<{ kind: string; label: string }>;
  checks: Array<{
    id: string;
    label: string;
    weight: number;
    section: string;
  }>;
};

export type CodexSampleResponse = {
  ok: boolean;
  engine: string;
  account_report: Record<string, unknown>;
  codex: CodexNarrative;
  codex_redacted: CodexNarrative;
};

export type CodexComposeResponse = {
  ok: boolean;
  engine: string;
  codex: CodexNarrative;
};

export async function getCodexRules(): Promise<CodexRules> {
  const r = await fetch(`${API_BASE}/aml/codex/rules`);
  return jsonOrThrow(r);
}

export async function getCodexSample(): Promise<CodexSampleResponse> {
  const r = await fetch(`${API_BASE}/aml/codex/sample`);
  return jsonOrThrow(r);
}

export async function composeCodex(
  account_report: Record<string, unknown>,
  opts: { analyst?: string; redact?: boolean; include_zero_factors?: boolean } = {},
): Promise<CodexComposeResponse> {
  const r = await fetch(`${API_BASE}/aml/codex/compose`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      account_report,
      analyst: opts.analyst || "TITAN-AUTOMATED",
      redact: !!opts.redact,
      include_zero_factors: !!opts.include_zero_factors,
    }),
  });
  return jsonOrThrow(r);
}

export async function getCodexForCase(
  case_id: string,
  opts: { analyst?: string; redact?: boolean } = {},
): Promise<CodexComposeResponse & { case_id: string; case: Record<string, unknown> }> {
  const qs = new URLSearchParams();
  if (opts.analyst) qs.set("analyst", opts.analyst);
  qs.set("redact", opts.redact ? "true" : "false");
  const r = await fetch(
    `${API_BASE}/aml/codex/case/${encodeURIComponent(case_id)}?${qs.toString()}`,
  );
  return jsonOrThrow(r);
}

export function codexExportUrl(opts: {
  case_id?: string;
  redact?: boolean;
  analyst?: string;
} = {}): string {
  const qs = new URLSearchParams();
  if (opts.case_id) qs.set("case_id", opts.case_id);
  if (opts.analyst) qs.set("analyst", opts.analyst);
  qs.set("redact", opts.redact ? "true" : "false");
  return `${API_BASE}/aml/codex/export.md?${qs.toString()}`;
}


// ---------------------------------------------------------------------------
// Docket — cross-jurisdictional filing clock & dispatcher (round-20, day-95)
// ---------------------------------------------------------------------------

export type DocketBand = "green" | "amber" | "red" | "breach";
export type DocketState = "active" | "filed" | "closed" | "withdrawn" | "breach";
export type DocketStepStatus = "pending" | "in_progress" | "completed" | "skipped";

export type DocketDispatchTrigger = {
  kind: string;
  value: string;
  reason: string;
  source: string;
};

export type DocketWorkflowStep = {
  name: string;
  role: string;
  label: string;
  detail: string;
  window_share: number;
  started_at?: string | null;
  completed_at?: string | null;
  attester?: string | null;
  note?: string | null;
  status: DocketStepStatus;
};

export type DocketReceipt = {
  ack_id: string;
  filed_at: string;
  channel: string;
  officer: string;
  payload_hash: string;
  note?: string;
};

export type DocketPayload = {
  id: string;
  case_id: string;
  campaign_id: string;
  jurisdiction: string;
  subject_name: string;
  subject_id: string;
  risk_score: number;
  band_risk: string;
  typology?: string | null;
  discovered_at: string;
  filing_form: string;
  citation: string;
  initial_deadline: string;
  effective_deadline: string;
  extension_used: boolean;
  extension_days: number;
  state: DocketState;
  triggers: DocketDispatchTrigger[];
  workflow: DocketWorkflowStep[];
  receipt: DocketReceipt | null;
  hash: string;
  created_at: string;
  audit: Array<{ at: string; actor: string; action: string; detail?: string; note?: string }>;
};

export type DocketBurn = {
  burn: number;
  band: DocketBand;
  band_meta: { label: string; accent: string; action: string; detail: string };
  hours_remaining: number;
  days_remaining: number;
  workflow_progress: number;
  escalation_path: string[];
};

export type DocketNextAction = {
  step: string;
  role: string;
  reason: string;
  urgency: "low" | "medium" | "high" | "critical";
  due_iso: string;
};

export type DocketReport = {
  docket: DocketPayload;
  burn: DocketBurn;
  next_action: DocketNextAction;
  priority_score: number;
};

export type DocketCampaign = {
  campaign_id: string;
  subject_name: string;
  worst_band: DocketBand;
  total_priority: number;
  jurisdictions: string[];
  dockets: DocketReport[];
};

export type DocketJurisdiction = {
  code: string;
  label: string;
  regulator: string;
  country: string;
  flag: string;
  form: string;
  filing_window_days: number;
  business_days_only: boolean;
  extension_days: number;
  extension_conditions: string;
  citation: string;
  workflow: string[];
  priority_weight: number;
  geo_triggers: string[];
  currency_triggers: string[];
  sanctions_list_triggers: string[];
  accent: string;
};

export type DocketRules = {
  engine: string;
  escalation_cutoffs: Record<string, number>;
  band_meta: Record<DocketBand, { label: string; accent: string; action: string; detail: string }>;
  workflow_steps: Record<string, {
    label: string;
    role: string;
    window_share: number;
    detail: string;
  }>;
  jurisdictions: DocketJurisdiction[];
  sanctions_dispatch: Record<string, string>;
  priority_weights: {
    band: Record<DocketBand, number>;
    band_scalar: number;
    jurisdiction_scalar: number;
    workflow_backlog_scalar: number;
    campaign_scalar: number;
    risk_scalar: number;
  };
};

export type DocketSampleResponse = {
  ok: boolean;
  engine: string;
  queue: DocketReport[];
  campaigns: DocketCampaign[];
  counts: {
    dockets: number;
    campaigns: number;
    bands: Record<DocketBand, number>;
  };
};

export async function getDocketRules(): Promise<DocketRules> {
  const r = await fetch(`${API_BASE}/aml/docket/rules`);
  const j = await r.json();
  return j;
}

export async function getDocketSample(seed = true): Promise<DocketSampleResponse> {
  const r = await fetch(`${API_BASE}/aml/docket/sample?seed=${seed ? "true" : "false"}`);
  return r.json();
}

export async function getDocketQueue(opts: {
  jurisdiction?: string;
  band?: string;
  state?: string;
} = {}): Promise<{ ok: boolean; count: number; queue: DocketReport[] }> {
  const qs = new URLSearchParams();
  if (opts.jurisdiction) qs.set("jurisdiction", opts.jurisdiction);
  if (opts.band) qs.set("band", opts.band);
  if (opts.state) qs.set("state", opts.state);
  const r = await fetch(`${API_BASE}/aml/docket/queue?${qs.toString()}`);
  return r.json();
}

export async function getDocketCampaigns(): Promise<{ ok: boolean; count: number; campaigns: DocketCampaign[] }> {
  const r = await fetch(`${API_BASE}/aml/docket/campaigns`);
  return r.json();
}

export async function advanceDocket(docketId: string, body: {
  step: string;
  attester: string;
  note?: string;
}): Promise<{ ok: boolean; report: DocketReport }> {
  const r = await fetch(`${API_BASE}/aml/docket/${docketId}/advance`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.detail || `advance failed (${r.status})`);
  }
  return r.json();
}

export async function extendDocket(docketId: string, body: {
  reason: string;
  attester: string;
}): Promise<{ ok: boolean; report: DocketReport }> {
  const r = await fetch(`${API_BASE}/aml/docket/${docketId}/extend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.detail || `extension failed (${r.status})`);
  }
  return r.json();
}

export async function receiptDocket(docketId: string, body: {
  ack_id: string;
  officer: string;
  channel?: string;
  note?: string;
}): Promise<{ ok: boolean; report: DocketReport }> {
  const r = await fetch(`${API_BASE}/aml/docket/${docketId}/receipt`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.detail || `receipt failed (${r.status})`);
  }
  return r.json();
}

export async function withdrawDocket(docketId: string, body: {
  reason: string;
  attester: string;
}): Promise<{ ok: boolean; report: DocketReport }> {
  const r = await fetch(`${API_BASE}/aml/docket/${docketId}/withdraw`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.detail || `withdraw failed (${r.status})`);
  }
  return r.json();
}

export function docketExportUrl(docketId: string): string {
  return `${API_BASE}/aml/docket/${docketId}/export.md`;
}


// ---------------------------------------------------------------------------
// Adversary — detector-evasion red-team lab (round-21, day-100)
// ---------------------------------------------------------------------------

export type AdversaryVerdict = "SEVERE" | "MATERIAL" | "PLAUSIBLE" | "CAUGHT";
export type AdversaryResistance = "HARDENED" | "RESILIENT" | "SOFT" | "EXPOSED";
export type AdversaryTemplateCode =
  | "STRUC"
  | "FAN"
  | "RTRP"
  | "VBRST"
  | "ROUND"
  | "LAYER";

export type AdversaryParam = {
  key: string;
  label: string;
  unit: string;
  values: (string | number)[];
  plausibility: number[];
};

export type AdversaryTemplateInfo = {
  code: AdversaryTemplateCode;
  label: string;
  typology: string;
  tagline: string;
  description: string;
  params: AdversaryParam[];
  counterparty_pool: string[];
  channels: string[];
  geo_pool: string[];
  combinations: number;
};

export type AdversaryHardening =
  | {
      hardenable: true;
      already_flagged: false;
      detector: string;
      current_weight: number;
      proposed_weight: number;
      multiplier: number;
      current_points: number;
      projected_points: number;
      projected_score: number;
      projected_band: string;
    }
  | { hardenable: false; already_flagged: true; reason: string }
  | { hardenable: false; already_flagged: false; reason: string };

export type AdversaryFactor = {
  name: string;
  points: number;
  weight: number;
  detail: string;
};

export type AdversaryCandidate = {
  attack_id: string;
  template_code: AdversaryTemplateCode;
  template_label: string;
  typology: string;
  tagline: string;
  params: Record<string, string | number>;
  risk_score: number;
  band: string;
  band_gap: number;
  evasion: number;
  stealth: number;
  plausibility: number;
  composite: number;
  verdict: AdversaryVerdict;
  verdict_colour: string;
  verdict_blurb: string;
  max_factor_points: number;
  factors: AdversaryFactor[];
  tx_count: number;
  tx_gross: number;
  counterparty_distinct: number;
  sample_transactions: {
    account_id: string;
    counterparty: string;
    amount: number;
    timestamp: string;
    channel: string;
    geo: string;
  }[];
  hardening: AdversaryHardening;
};

export type AdversaryTemplateSummary = {
  code: AdversaryTemplateCode;
  label: string;
  typology: string;
  attempts: number;
  evasions: number;
  evasion_rate?: number;
  top_composite: number;
  top_attack_id?: string;
  top_verdict?: AdversaryVerdict;
  top_verdict_colour?: string;
  mean_composite?: number;
  resistance: number;
  best_verdict: AdversaryVerdict;
  best_verdict_colour: string;
};

export type AdversaryHardeningPlan = {
  detector: string;
  current_weight: number;
  attacks_closed: {
    attack_id: string;
    template_code: AdversaryTemplateCode;
    template_label: string;
    composite: number;
    verdict: AdversaryVerdict;
    multiplier: number;
  }[];
  min_multiplier: number;
  max_multiplier: number;
  max_proposed_weight: number;
  coverage_count: number;
  templates_covered: AdversaryTemplateCode[];
  recommended_weight: number;
  recommended_multiplier: number;
};

export type AdversaryReport = {
  engine: string;
  version: string;
  report_id: string;
  anchor_ts: string;
  target: { account_id: string; display_name: string };
  config: {
    templates_active: AdversaryTemplateCode[];
    limit: number;
    weights_override: Record<string, number>;
    effective_weights: Record<string, number>;
  };
  summary: {
    total_attacks: number;
    evasions: number;
    evasion_rate: number;
    severe: number;
    hardenable: number;
    structural: number;
    resistance: number;
    resistance_label: AdversaryResistance;
    resistance_colour: string;
    band_distribution: Record<string, number>;
    verdict_distribution: Record<AdversaryVerdict, number>;
  };
  templates: AdversaryTemplateSummary[];
  top: AdversaryCandidate[];
  hardening_plan: AdversaryHardeningPlan[];
};

export type AdversaryRules = {
  engine: string;
  version: string;
  target: { account_id: string; display_name: string };
  band_thresholds: Record<string, number>;
  composite_weights: Record<string, number>;
  verdict_ladder: { threshold: number; label: string; colour: string; blurb: string }[];
  resistance_ladder: { threshold: number; label: string; colour: string }[];
  max_hardening_multiplier: number;
  default_limit: number;
  max_limit: number;
  templates: AdversaryTemplateInfo[];
};

export async function getAdversaryRules(): Promise<AdversaryRules> {
  const r = await fetch(`${API_BASE}/aml/adversary/rules`);
  if (!r.ok) throw new Error(`adversary rules failed (${r.status})`);
  return r.json();
}

export async function getAdversarySample(limit?: number): Promise<AdversaryReport> {
  const qs = new URLSearchParams();
  if (limit) qs.set("limit", String(limit));
  const url = qs.toString()
    ? `${API_BASE}/aml/adversary/sample?${qs}`
    : `${API_BASE}/aml/adversary/sample`;
  const r = await fetch(url);
  if (!r.ok) throw new Error(`adversary sample failed (${r.status})`);
  return r.json();
}

export async function runAdversary(payload: {
  templates?: AdversaryTemplateCode[];
  weights_override?: Record<string, number>;
  limit?: number;
}): Promise<AdversaryReport> {
  const r = await fetch(`${API_BASE}/aml/adversary/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.detail || `adversary run failed (${r.status})`);
  }
  return r.json();
}

export function adversaryExportUrl(opts: {
  templates?: AdversaryTemplateCode[];
  limit?: number;
} = {}): string {
  const qs = new URLSearchParams();
  if (opts.templates && opts.templates.length) qs.set("templates", opts.templates.join(","));
  if (opts.limit) qs.set("limit", String(opts.limit));
  return qs.toString()
    ? `${API_BASE}/aml/adversary/export.md?${qs}`
    : `${API_BASE}/aml/adversary/export.md`;
}
