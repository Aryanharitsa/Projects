"use client";

/*
 * Docket — TITAN's cross-jurisdictional filing clock & dispatcher (round-20, day-95).
 *
 * Every prior surface tells the analyst *what is going on*. Docket tells
 * the compliance-ops function *when the filing has to be out the door,
 * to which regulator, and who owns the next hand-off* — with every
 * deadline pinned back to the statute clause that put it there.
 *
 * Layout — hand-rolled SVG + CSS, zero charting libs:
 *
 *   1. Hero — worst-band radial banner, headline counts, jurisdiction
 *      chip cluster, sample-seed control, refresh.
 *   2. Aggregate tiles — total dockets, breach/red/amber/green counts,
 *      hottest campaign, next-hour deadline.
 *   3. Filter bar — jurisdiction, band, state; text search.
 *   4. Two-column grid:
 *        LEFT: priority queue (docket cards with SLA-burn ring, next
 *              action, workflow gantt strip).
 *        RIGHT: detail pane for the selected docket — statute citation,
 *              trigger provenance, full workflow, audit log, receipt
 *              form, extension form, markdown export link.
 *   5. Campaigns section — multi-jurisdictional filings clustered by
 *      case, side-by-side burn bars.
 *   6. Rules footer — jurisdictional registry table + escalation
 *      cutoffs + workflow-step catalogue.
 */

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import {
  advanceDocket,
  DocketBand,
  DocketCampaign,
  DocketJurisdiction,
  DocketReport,
  DocketRules,
  docketExportUrl,
  extendDocket,
  getDocketCampaigns,
  getDocketQueue,
  getDocketRules,
  getDocketSample,
  receiptDocket,
  withdrawDocket,
} from "../../lib/api";

// ---------------------------------------------------------------------------
// Palette — band drives every burn indicator; jurisdiction drives the
// header chip so multi-filing campaigns are readable at a glance.
// ---------------------------------------------------------------------------

const BAND_ACCENT: Record<DocketBand, string> = {
  green: "#22d3a8",
  amber: "#fbbf24",
  red: "#f97316",
  breach: "#f43f5e",
};

const BAND_BG: Record<DocketBand, string> = {
  green:
    "radial-gradient(130% 100% at 50% -10%, rgba(34,211,168,0.24) 0%, rgba(7,11,20,0) 65%)",
  amber:
    "radial-gradient(130% 100% at 50% -10%, rgba(251,191,36,0.24) 0%, rgba(7,11,20,0) 65%)",
  red:
    "radial-gradient(130% 100% at 50% -10%, rgba(249,115,22,0.28) 0%, rgba(7,11,20,0) 65%)",
  breach:
    "radial-gradient(130% 100% at 50% -10%, rgba(244,63,94,0.32) 0%, rgba(7,11,20,0) 65%)",
};

const URGENCY_ACCENT: Record<string, string> = {
  low: "#22d3a8",
  medium: "#a5b4fc",
  high: "#f97316",
  critical: "#f43f5e",
};

// ---------------------------------------------------------------------------
// Page state.
// ---------------------------------------------------------------------------

type FilterState = {
  jurisdiction: string;
  band: string;
  state: string;
  query: string;
};

const DEFAULT_FILTERS: FilterState = {
  jurisdiction: "",
  band: "",
  state: "",
  query: "",
};

export default function DocketPage() {
  const [rules, setRules] = useState<DocketRules | null>(null);
  const [queue, setQueue] = useState<DocketReport[]>([]);
  const [campaigns, setCampaigns] = useState<DocketCampaign[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [counts, setCounts] = useState<Record<DocketBand, number>>({
    green: 0,
    amber: 0,
    red: 0,
    breach: 0,
  });
  const [flashMsg, setFlashMsg] = useState<string | null>(null);
  const [nowTick, setNowTick] = useState(0);

  // A five-second interval keeps burn labels moving in real time on the
  // demo without hammering the backend.
  useEffect(() => {
    const id = window.setInterval(() => setNowTick((t) => t + 1), 5000);
    return () => window.clearInterval(id);
  }, []);

  const loadAll = useCallback(async (seed = false) => {
    setLoading(true);
    setError(null);
    try {
      const [rulesResp, sampleResp] = await Promise.all([
        getDocketRules(),
        getDocketSample(seed),
      ]);
      setRules(rulesResp);
      setQueue(sampleResp.queue);
      setCampaigns(sampleResp.campaigns);
      setCounts(sampleResp.counts.bands);
      if (!selected && sampleResp.queue.length > 0) {
        setSelected(sampleResp.queue[0].docket.id);
      }
    } catch (e: any) {
      setError(e?.message ?? String(e));
    } finally {
      setLoading(false);
    }
  }, [selected]);

  const refreshQueue = useCallback(async () => {
    try {
      const [qr, cr] = await Promise.all([
        getDocketQueue({
          jurisdiction: filters.jurisdiction || undefined,
          band: filters.band || undefined,
          state: filters.state || undefined,
        }),
        getDocketCampaigns(),
      ]);
      setQueue(qr.queue);
      setCampaigns(cr.campaigns);
      const b: Record<DocketBand, number> = { green: 0, amber: 0, red: 0, breach: 0 };
      qr.queue.forEach((r) => {
        b[r.burn.band] = (b[r.burn.band] || 0) + 1;
      });
      setCounts(b);
    } catch (e: any) {
      setError(e?.message ?? String(e));
    }
  }, [filters]);

  useEffect(() => {
    loadAll(true);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!rules) return;
    refreshQueue();
  }, [filters, rules, refreshQueue]);

  // -----------------------------------------------------------------------
  // Derived state.
  // -----------------------------------------------------------------------

  const juriMeta = useMemo(() => {
    const m: Record<string, DocketJurisdiction> = {};
    (rules?.jurisdictions ?? []).forEach((j) => (m[j.code] = j));
    return m;
  }, [rules]);

  const filteredQueue = useMemo(() => {
    const q = filters.query.trim().toLowerCase();
    return queue.filter((r) => {
      if (!q) return true;
      const hay = `${r.docket.subject_name} ${r.docket.case_id} ${r.docket.id} ${r.docket.jurisdiction}`.toLowerCase();
      return hay.includes(q);
    });
  }, [queue, filters.query]);

  const selectedReport = useMemo(() => {
    if (!selected) return null;
    return filteredQueue.find((r) => r.docket.id === selected)
      ?? queue.find((r) => r.docket.id === selected)
      ?? null;
  }, [selected, queue, filteredQueue]);

  const worstBand = useMemo<DocketBand>(() => {
    const order: DocketBand[] = ["breach", "red", "amber", "green"];
    for (const b of order) {
      if ((counts[b] ?? 0) > 0) return b;
    }
    return "green";
  }, [counts]);

  const hottestCampaign = useMemo(() => {
    if (campaigns.length === 0) return null;
    return campaigns[0];
  }, [campaigns]);

  const nextHourFilings = useMemo(() => {
    return queue.filter((r) => r.burn.hours_remaining <= 1 && r.burn.hours_remaining >= 0).length;
  }, [queue, nowTick]);

  // -----------------------------------------------------------------------
  // Actions.
  // -----------------------------------------------------------------------

  const flash = (msg: string) => {
    setFlashMsg(msg);
    window.setTimeout(() => setFlashMsg(null), 2400);
  };

  const doAdvance = async (docketId: string, step: string) => {
    try {
      const attester = window.prompt(`Attester for ${step}?`, "analyst.smith") ?? "";
      if (!attester) return;
      const note = window.prompt("Optional note (leave blank to skip):", "") ?? "";
      await advanceDocket(docketId, { step, attester, note });
      flash(`✓ Advanced ${step}`);
      await refreshQueue();
    } catch (e: any) {
      setError(e?.message ?? String(e));
    }
  };

  const doExtend = async (docketId: string) => {
    try {
      const reason = window.prompt("Reason for statutory extension?", "Awaiting KYC refresh from correspondent bank");
      if (!reason) return;
      const attester = window.prompt("Attester?", "mlro.jones") ?? "";
      if (!attester) return;
      await extendDocket(docketId, { reason, attester });
      flash("✓ Extension applied");
      await refreshQueue();
    } catch (e: any) {
      setError(e?.message ?? String(e));
    }
  };

  const doReceipt = async (docketId: string) => {
    try {
      const ack_id = window.prompt("Regulator ack ID?", `ACK-${Date.now()}`) ?? "";
      if (!ack_id) return;
      const officer = window.prompt("Filing officer?", "filer.wong") ?? "";
      if (!officer) return;
      const note = window.prompt("Optional filing note:", "") ?? "";
      await receiptDocket(docketId, { ack_id, officer, note });
      flash("✓ Receipt attached · docket closed");
      await refreshQueue();
    } catch (e: any) {
      setError(e?.message ?? String(e));
    }
  };

  const doWithdraw = async (docketId: string) => {
    try {
      const reason = window.prompt("Reason for withdrawal?", "Duplicate of earlier docket");
      if (!reason) return;
      const attester = window.prompt("Attester?", "mlro.jones") ?? "";
      if (!attester) return;
      await withdrawDocket(docketId, { reason, attester });
      flash("Docket withdrawn");
      await refreshQueue();
    } catch (e: any) {
      setError(e?.message ?? String(e));
    }
  };

  // -----------------------------------------------------------------------
  // Render.
  // -----------------------------------------------------------------------

  return (
    <div className="space-y-8">
      {/* Hero banner */}
      <section
        className="glass-strong relative overflow-hidden p-8 md:p-10"
        style={{ backgroundImage: BAND_BG[worstBand] }}
      >
        <div className="grid gap-6 md:grid-cols-[1.4fr_1fr] md:items-center">
          <div>
            <span className="pill" style={{ borderColor: BAND_ACCENT[worstBand], color: BAND_ACCENT[worstBand] }}>
              Round-20 · Day 95
            </span>
            <h1 className="mt-4 text-3xl font-semibold leading-tight tracking-tight md:text-4xl">
              <span className="grad-text">Docket.</span>{" "}
              <span className="text-white/90">Statute-driven filing clock</span>{" "}
              <span className="text-white/60">across nine regulators.</span>
            </h1>
            <p className="mt-3 max-w-2xl text-[14.5px] leading-relaxed text-white/65">
              Every SAR / STR / SMR must land inside a statutory window that varies
              by regulator. Docket infers which windows apply, computes each
              deadline against the specific clause it derives from, walks the
              workflow through QC → Legal → MLRO → Filed → Receipted, and
              escalates the moment the clock crosses amber. Cross-jurisdictional
              cases roll up into one campaign so two filings from the same
              evidence never disagree.
            </p>
            <div className="mt-5 flex flex-wrap items-center gap-2">
              <button className="btn-primary" onClick={() => loadAll(true)} disabled={loading}>
                {loading ? "Loading…" : "Reseed demo"}
              </button>
              <button className="btn" onClick={() => refreshQueue()}>
                Refresh queue
              </button>
              <Link className="btn-ghost" href="/codex">
                Codex →
              </Link>
              <Link className="btn-ghost" href="/cases">
                Cases →
              </Link>
            </div>
          </div>

          <div className="grid gap-3">
            <BandTile label="Breach" count={counts.breach} band="breach" />
            <BandTile label="Red" count={counts.red} band="red" />
            <BandTile label="Amber" count={counts.amber} band="amber" />
            <BandTile label="Green" count={counts.green} band="green" />
          </div>
        </div>

        {flashMsg && (
          <div className="mt-6 rounded-lg border border-emerald-400/40 bg-emerald-500/10 px-4 py-2 text-sm text-emerald-200">
            {flashMsg}
          </div>
        )}
        {error && (
          <div className="mt-6 rounded-lg border border-rose-400/40 bg-rose-500/10 px-4 py-2 text-sm text-rose-200">
            {error}
          </div>
        )}
      </section>

      {/* Aggregate tiles */}
      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile
          label="Active dockets"
          value={String(queue.length)}
          detail={`${campaigns.length} campaigns`}
        />
        <StatTile
          label="Jurisdictions in play"
          value={String(new Set(queue.map((r) => r.docket.jurisdiction)).size)}
          detail={`of ${rules?.jurisdictions.length ?? 0} configured`}
        />
        <StatTile
          label="Filing due < 1h"
          value={String(nextHourFilings)}
          detail={nextHourFilings > 0 ? "MLRO attention" : "queue calm"}
          accent={nextHourFilings > 0 ? "#f97316" : "#22d3a8"}
        />
        <StatTile
          label="Hottest campaign"
          value={
            hottestCampaign
              ? `#${hottestCampaign.campaign_id.slice(-4)}`
              : "—"
          }
          detail={
            hottestCampaign
              ? `${hottestCampaign.subject_name} · ${hottestCampaign.jurisdictions.length}× filings`
              : "no campaigns"
          }
          accent={hottestCampaign ? BAND_ACCENT[hottestCampaign.worst_band] : "#22d3a8"}
        />
      </section>

      {/* Filter bar */}
      <section className="glass p-4">
        <div className="flex flex-wrap items-center gap-3">
          <FilterSelect
            label="Jurisdiction"
            value={filters.jurisdiction}
            onChange={(v) => setFilters((f) => ({ ...f, jurisdiction: v }))}
            options={[{ value: "", label: "All" }, ...(rules?.jurisdictions ?? []).map((j) => ({
              value: j.code,
              label: `${j.flag} ${j.label}`,
            }))]}
          />
          <FilterSelect
            label="Band"
            value={filters.band}
            onChange={(v) => setFilters((f) => ({ ...f, band: v }))}
            options={[
              { value: "", label: "All" },
              { value: "breach", label: "Breach" },
              { value: "red", label: "Red" },
              { value: "amber", label: "Amber" },
              { value: "green", label: "Green" },
            ]}
          />
          <FilterSelect
            label="State"
            value={filters.state}
            onChange={(v) => setFilters((f) => ({ ...f, state: v }))}
            options={[
              { value: "", label: "All" },
              { value: "active", label: "Active" },
              { value: "filed", label: "Filed" },
              { value: "closed", label: "Closed" },
              { value: "withdrawn", label: "Withdrawn" },
            ]}
          />
          <div className="ml-auto flex items-center gap-2">
            <input
              className="input min-w-[220px]"
              placeholder="Search subject / case / docket ID"
              value={filters.query}
              onChange={(e) => setFilters((f) => ({ ...f, query: e.target.value }))}
            />
            {filters.query || filters.jurisdiction || filters.band || filters.state ? (
              <button className="btn-ghost" onClick={() => setFilters(DEFAULT_FILTERS)}>
                Clear
              </button>
            ) : null}
          </div>
        </div>
      </section>

      {/* Main two-column grid */}
      <section className="grid gap-5 lg:grid-cols-[1.15fr_1fr]">
        {/* Queue */}
        <div className="space-y-3">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-semibold">Priority queue</h2>
            <span className="text-xs text-white/45">
              {filteredQueue.length} of {queue.length}
            </span>
          </div>
          {filteredQueue.length === 0 ? (
            <div className="glass p-6 text-center text-sm text-white/60">
              No dockets match the current filters.
            </div>
          ) : (
            filteredQueue.map((r) => (
              <DocketCard
                key={r.docket.id}
                report={r}
                juri={juriMeta[r.docket.jurisdiction]}
                selected={selected === r.docket.id}
                onSelect={() => setSelected(r.docket.id)}
              />
            ))
          )}
        </div>

        {/* Detail pane */}
        <div className="space-y-3">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-semibold">Docket detail</h2>
            {selectedReport && (
              <a
                className="text-xs text-teal-400 hover:underline"
                href={docketExportUrl(selectedReport.docket.id)}
                target="_blank"
                rel="noreferrer"
              >
                Download memo ↗
              </a>
            )}
          </div>
          {selectedReport ? (
            <DocketDetail
              report={selectedReport}
              juri={juriMeta[selectedReport.docket.jurisdiction]}
              onAdvance={(step) => doAdvance(selectedReport.docket.id, step)}
              onExtend={() => doExtend(selectedReport.docket.id)}
              onReceipt={() => doReceipt(selectedReport.docket.id)}
              onWithdraw={() => doWithdraw(selectedReport.docket.id)}
            />
          ) : (
            <div className="glass p-6 text-center text-sm text-white/60">
              Select a docket from the queue to see workflow, statute
              citation, dispatch triggers, and the audit log.
            </div>
          )}
        </div>
      </section>

      {/* Campaigns */}
      <section className="space-y-3">
        <div className="flex items-baseline justify-between">
          <h2 className="text-lg font-semibold">Campaigns · multi-jurisdictional filings</h2>
          <span className="text-xs text-white/45">{campaigns.length} campaigns</span>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          {campaigns.map((c) => (
            <CampaignCard
              key={c.campaign_id}
              campaign={c}
              juriMeta={juriMeta}
              onSelectDocket={(id) => setSelected(id)}
            />
          ))}
        </div>
      </section>

      {/* Rules footer */}
      {rules && <RulesFooter rules={rules} />}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Small stateless building blocks.
// ---------------------------------------------------------------------------

function BandTile({ label, count, band }: { label: string; count: number; band: DocketBand }) {
  return (
    <div
      className="glass flex items-center justify-between rounded-xl border-l-4 px-4 py-3"
      style={{ borderColor: BAND_ACCENT[band] }}
    >
      <div>
        <div className="text-[11px] uppercase tracking-wider text-white/45">
          {label}
        </div>
        <div className="text-2xl font-semibold tracking-tight text-white/90">
          {count}
        </div>
      </div>
      <div
        className="text-[10px] font-mono uppercase tracking-widest"
        style={{ color: BAND_ACCENT[band] }}
      >
        {band}
      </div>
    </div>
  );
}

function StatTile({
  label,
  value,
  detail,
  accent = "#a5b4fc",
}: {
  label: string;
  value: string;
  detail: string;
  accent?: string;
}) {
  return (
    <div className="glass px-4 py-3">
      <div className="text-[11px] uppercase tracking-wider text-white/45">
        {label}
      </div>
      <div className="mt-1 text-2xl font-semibold tracking-tight" style={{ color: accent }}>
        {value}
      </div>
      <div className="mt-0.5 text-[12px] text-white/55">{detail}</div>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <label className="flex items-center gap-2 text-[12px] text-white/60">
      <span className="uppercase tracking-wider">{label}</span>
      <select
        className="input"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

// ---------------------------------------------------------------------------
// Docket card — queue row.
// ---------------------------------------------------------------------------

function DocketCard({
  report,
  juri,
  selected,
  onSelect,
}: {
  report: DocketReport;
  juri?: DocketJurisdiction;
  selected: boolean;
  onSelect: () => void;
}) {
  const { docket, burn, next_action, priority_score } = report;
  return (
    <button
      onClick={onSelect}
      className={`glass block w-full rounded-xl border p-4 text-left transition ${
        selected
          ? "border-teal-400/50 bg-white/[0.06]"
          : "border-white/5 hover:border-white/10 hover:bg-white/[0.03]"
      }`}
      style={selected ? { boxShadow: `0 0 0 1px ${BAND_ACCENT[burn.band]}30 inset` } : {}}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-[18px]">{juri?.flag ?? "🌐"}</span>
            <span className="truncate text-[15px] font-semibold text-white/90">
              {docket.subject_name}
            </span>
            <span className="pill" style={{ borderColor: BAND_ACCENT[burn.band], color: BAND_ACCENT[burn.band] }}>
              {burn.band.toUpperCase()}
            </span>
            {docket.state !== "active" && (
              <span className="pill">{docket.state}</span>
            )}
          </div>
          <div className="mt-1 text-[12px] text-white/55">
            {juri?.label ?? docket.jurisdiction} · {docket.filing_form}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-[11.5px] text-white/50">
            <span>Case <code className="text-white/70">{docket.case_id}</code></span>
            <span>·</span>
            <span>Docket <code className="text-white/70">{docket.id.slice(-8)}</code></span>
            <span>·</span>
            <span>Risk <code className="text-white/70">{docket.risk_score.toFixed(1)}</code></span>
            {docket.typology && (
              <>
                <span>·</span>
                <span className="pill">{docket.typology}</span>
              </>
            )}
          </div>
        </div>
        <BurnRing burn={burn.burn} band={burn.band} />
      </div>

      <WorkflowStrip steps={docket.workflow} band={burn.band} />

      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <MiniStat
          label="Effective deadline"
          value={new Date(docket.effective_deadline).toLocaleString(undefined, {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          })}
          extra={docket.extension_used ? "extension taken" : ""}
        />
        <MiniStat
          label="Time remaining"
          value={
            burn.hours_remaining > 48
              ? `${burn.days_remaining.toFixed(1)}d`
              : `${burn.hours_remaining.toFixed(1)}h`
          }
          extra={`priority ${priority_score.toFixed(0)}`}
          accent={BAND_ACCENT[burn.band]}
        />
        <MiniStat
          label="Next action"
          value={next_action.step}
          extra={next_action.role}
          accent={URGENCY_ACCENT[next_action.urgency]}
        />
      </div>
    </button>
  );
}

function BurnRing({ burn, band }: { burn: number; band: DocketBand }) {
  const r = 22;
  const c = 2 * Math.PI * r;
  const clamped = Math.min(1, Math.max(0, burn));
  const dash = clamped * c;
  const label = `${Math.round(clamped * 100)}%`;
  return (
    <svg viewBox="0 0 60 60" className="h-14 w-14 shrink-0">
      <circle cx={30} cy={30} r={r} stroke="rgba(255,255,255,0.10)" strokeWidth={4} fill="none" />
      <circle
        cx={30}
        cy={30}
        r={r}
        stroke={BAND_ACCENT[band]}
        strokeWidth={4}
        strokeLinecap="round"
        fill="none"
        strokeDasharray={`${dash} ${c}`}
        transform="rotate(-90 30 30)"
      />
      <text
        x={30}
        y={34}
        textAnchor="middle"
        style={{ fontSize: 12, fontWeight: 600 }}
        className="fill-white"
      >
        {label}
      </text>
    </svg>
  );
}

function WorkflowStrip({
  steps,
  band,
}: {
  steps: DocketReport["docket"]["workflow"];
  band: DocketBand;
}) {
  return (
    <div className="mt-3 flex gap-1.5">
      {steps.map((s, i) => {
        const active = s.status === "in_progress";
        const done = s.status === "completed";
        return (
          <div
            key={i}
            className="group relative flex-1 rounded-md"
            title={`${s.label} · ${s.status}${s.attester ? ` · ${s.attester}` : ""}`}
            style={{
              height: 8,
              background: done
                ? BAND_ACCENT[band]
                : active
                ? `${BAND_ACCENT[band]}55`
                : "rgba(255,255,255,0.06)",
              boxShadow: active ? `0 0 0 1px ${BAND_ACCENT[band]}80 inset` : undefined,
            }}
          />
        );
      })}
    </div>
  );
}

function MiniStat({
  label,
  value,
  extra,
  accent = "#e6edf6",
}: {
  label: string;
  value: string;
  extra?: string;
  accent?: string;
}) {
  return (
    <div>
      <div className="text-[10.5px] uppercase tracking-wider text-white/40">
        {label}
      </div>
      <div className="text-[13.5px] font-semibold" style={{ color: accent }}>
        {value}
      </div>
      {extra && <div className="text-[11px] text-white/45">{extra}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Detail pane.
// ---------------------------------------------------------------------------

function DocketDetail({
  report,
  juri,
  onAdvance,
  onExtend,
  onReceipt,
  onWithdraw,
}: {
  report: DocketReport;
  juri?: DocketJurisdiction;
  onAdvance: (step: string) => void;
  onExtend: () => void;
  onReceipt: () => void;
  onWithdraw: () => void;
}) {
  const { docket, burn, next_action, priority_score } = report;
  const canExtend = juri && juri.extension_days > 0 && !docket.extension_used && docket.state === "active";
  const canReceipt = docket.state === "active" || docket.state === "filed";
  const activeStep = docket.workflow.find((s) => s.status === "in_progress");

  return (
    <div className="glass space-y-5 p-5">
      <div>
        <div className="flex items-center gap-2 text-[12px] uppercase tracking-wider text-white/50">
          <span className="text-lg">{juri?.flag ?? "🌐"}</span>
          <span>{juri?.regulator}</span>
        </div>
        <div className="mt-1 text-xl font-semibold">{docket.subject_name}</div>
        <div className="text-[13px] text-white/55">
          {docket.filing_form} · Docket <code className="text-white/80">{docket.id}</code>
        </div>
      </div>

      {/* Statute citation */}
      <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
        <div className="text-[10.5px] uppercase tracking-wider text-white/40">
          Statute clause
        </div>
        <div className="mt-1 text-[13.5px] leading-relaxed text-white/85">
          {docket.citation}
        </div>
      </div>

      {/* Clock */}
      <div className="grid gap-3 md:grid-cols-3">
        <MiniStat
          label="Discovered"
          value={new Date(docket.discovered_at).toLocaleString(undefined, {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          })}
        />
        <MiniStat
          label="Effective deadline"
          value={new Date(docket.effective_deadline).toLocaleString(undefined, {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          })}
          extra={docket.extension_used ? "extension taken" : "no extension"}
        />
        <MiniStat
          label="Burn"
          value={`${Math.round(burn.burn * 100)}%`}
          extra={`${BAND_ACCENT[burn.band] ? burn.band : ""} · priority ${priority_score.toFixed(0)}`}
          accent={BAND_ACCENT[burn.band]}
        />
      </div>

      {/* Next action */}
      <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
        <div className="flex items-center justify-between">
          <div className="text-[10.5px] uppercase tracking-wider text-white/40">
            Next action
          </div>
          <span
            className="pill"
            style={{ borderColor: URGENCY_ACCENT[next_action.urgency], color: URGENCY_ACCENT[next_action.urgency] }}
          >
            {next_action.urgency}
          </span>
        </div>
        <div className="mt-1 text-[14px] font-semibold text-white/90">
          {next_action.step} <span className="text-white/50">by</span> {next_action.role}
        </div>
        <div className="mt-1 text-[12.5px] leading-relaxed text-white/70">
          {next_action.reason}
        </div>
      </div>

      {/* Triggers */}
      <div>
        <div className="text-[10.5px] uppercase tracking-wider text-white/40">
          Dispatch triggers
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {docket.triggers.length === 0 && (
            <span className="pill">default fallback</span>
          )}
          {docket.triggers.map((t, i) => (
            <span
              key={i}
              className="pill"
              title={t.reason}
            >
              {t.kind}: <code className="ml-1 text-white/80">{t.value}</code>
            </span>
          ))}
        </div>
      </div>

      {/* Workflow gantt */}
      <div>
        <div className="mb-2 flex items-center justify-between">
          <div className="text-[10.5px] uppercase tracking-wider text-white/40">
            Workflow
          </div>
          <div className="text-[11px] text-white/50">
            {Math.round(burn.workflow_progress * 100)}% complete
          </div>
        </div>
        <div className="space-y-1.5">
          {docket.workflow.map((s, i) => (
            <StepRow key={i} step={s} band={burn.band} isActive={s === activeStep} />
          ))}
        </div>
      </div>

      {/* Actions */}
      <div className="flex flex-wrap gap-2">
        {activeStep && docket.state === "active" && (
          <button className="btn-primary" onClick={() => onAdvance(activeStep.name)}>
            Advance «{activeStep.label}»
          </button>
        )}
        {canExtend && (
          <button className="btn" onClick={onExtend}>
            Take statutory extension (+{juri!.extension_days}d)
          </button>
        )}
        {canReceipt && (
          <button className="btn" onClick={onReceipt}>
            Attach regulator receipt
          </button>
        )}
        {docket.state === "active" && (
          <button className="btn-ghost" onClick={onWithdraw}>
            Withdraw docket
          </button>
        )}
      </div>

      {/* Receipt */}
      {docket.receipt && (
        <div className="rounded-lg border border-emerald-400/30 bg-emerald-500/5 p-3">
          <div className="text-[10.5px] uppercase tracking-wider text-emerald-300/80">
            Regulator receipt
          </div>
          <div className="mt-1 text-[13.5px] font-semibold text-white/90">
            Ack {docket.receipt.ack_id}
          </div>
          <div className="text-[12px] text-white/60">
            filed at {new Date(docket.receipt.filed_at).toLocaleString()} · {docket.receipt.channel}
          </div>
          <div className="mt-1 font-mono text-[10.5px] text-white/40">
            payload-hash · {docket.receipt.payload_hash.slice(0, 20)}…
          </div>
        </div>
      )}

      {/* Escalation path */}
      <div>
        <div className="text-[10.5px] uppercase tracking-wider text-white/40">
          Escalation path
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-1 text-[12px] text-white/70">
          {burn.escalation_path.map((role, i) => (
            <span key={i} className="flex items-center gap-1">
              <span className="pill">{role}</span>
              {i < burn.escalation_path.length - 1 && (
                <span className="text-white/30">→</span>
              )}
            </span>
          ))}
        </div>
      </div>

      {/* Audit trail */}
      <div>
        <div className="text-[10.5px] uppercase tracking-wider text-white/40">
          Audit trail
        </div>
        <div className="mt-2 max-h-64 space-y-1.5 overflow-y-auto pr-1">
          {docket.audit.map((entry, i) => (
            <div
              key={i}
              className="rounded-md border border-white/5 bg-white/[0.02] p-2 text-[12px]"
            >
              <div className="flex items-center justify-between text-[10.5px] text-white/45">
                <span className="font-mono">{entry.action}</span>
                <span>{new Date(entry.at).toLocaleString()}</span>
              </div>
              <div className="mt-0.5 text-white/80">{entry.detail}</div>
              <div className="text-[10.5px] text-white/40">by {entry.actor}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Chain-of-custody */}
      <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
        <div className="text-[10.5px] uppercase tracking-wider text-white/40">
          Chain-of-custody hash
        </div>
        <div className="mt-1 font-mono text-[11px] text-white/60 break-all">
          {docket.hash}
        </div>
      </div>
    </div>
  );
}

function StepRow({
  step,
  band,
  isActive,
}: {
  step: DocketReport["docket"]["workflow"][number];
  band: DocketBand;
  isActive: boolean;
}) {
  const status = step.status;
  const color = status === "completed" ? BAND_ACCENT[band] : status === "in_progress" ? "#a5b4fc" : "rgba(255,255,255,0.35)";
  return (
    <div className="flex items-center gap-3 rounded-md border border-white/5 bg-white/[0.02] px-3 py-2">
      <div
        className="h-2.5 w-2.5 rounded-full"
        style={{
          background: color,
          boxShadow: isActive ? `0 0 0 3px ${color}22` : undefined,
        }}
      />
      <div className="flex-1">
        <div className="flex items-center gap-2 text-[13px] text-white/85">
          <span className="font-medium">{step.label}</span>
          <span className="pill text-[10px]">{step.role}</span>
          <span className="pill text-[10px]">{status}</span>
        </div>
        {(step.attester || step.completed_at || step.started_at) && (
          <div className="mt-0.5 text-[11px] text-white/50">
            {step.attester ? `${step.attester} · ` : ""}
            {step.completed_at
              ? `done ${new Date(step.completed_at).toLocaleString(undefined, {
                  month: "short",
                  day: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}`
              : step.started_at
              ? `started ${new Date(step.started_at).toLocaleString(undefined, {
                  month: "short",
                  day: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}`
              : ""}
            {step.note ? ` · ${step.note}` : ""}
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Campaign card — one card per (case_id, subject) with N burn bars.
// ---------------------------------------------------------------------------

function CampaignCard({
  campaign,
  juriMeta,
  onSelectDocket,
}: {
  campaign: DocketCampaign;
  juriMeta: Record<string, DocketJurisdiction>;
  onSelectDocket: (id: string) => void;
}) {
  return (
    <div
      className="glass overflow-hidden p-4"
      style={{ backgroundImage: BAND_BG[campaign.worst_band] }}
    >
      <div className="flex items-start justify-between">
        <div>
          <div className="text-[11px] uppercase tracking-wider text-white/45">
            Campaign #{campaign.campaign_id.slice(-6)}
          </div>
          <div className="mt-0.5 text-[15px] font-semibold text-white/90">
            {campaign.subject_name}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            {campaign.jurisdictions.map((j) => (
              <span key={j} className="pill">
                {juriMeta[j]?.flag ?? "🌐"} {j}
              </span>
            ))}
          </div>
        </div>
        <span
          className="pill"
          style={{ borderColor: BAND_ACCENT[campaign.worst_band], color: BAND_ACCENT[campaign.worst_band] }}
        >
          worst {campaign.worst_band}
        </span>
      </div>

      <div className="mt-3 space-y-1.5">
        {campaign.dockets.map((r) => (
          <button
            key={r.docket.id}
            className="flex w-full items-center gap-2 rounded-md border border-white/5 bg-white/[0.03] px-2 py-1.5 text-left transition hover:border-white/15 hover:bg-white/[0.06]"
            onClick={() => onSelectDocket(r.docket.id)}
          >
            <span className="text-sm">{juriMeta[r.docket.jurisdiction]?.flag ?? "🌐"}</span>
            <span className="min-w-[80px] text-[11.5px] font-mono text-white/70">
              {r.docket.jurisdiction}
            </span>
            <div className="relative flex-1 h-2 rounded-full bg-white/[0.05]">
              <div
                className="absolute inset-y-0 left-0 rounded-full"
                style={{
                  width: `${Math.min(100, Math.round(r.burn.burn * 100))}%`,
                  background: BAND_ACCENT[r.burn.band],
                }}
              />
            </div>
            <span
              className="w-14 text-right text-[11px] font-mono"
              style={{ color: BAND_ACCENT[r.burn.band] }}
            >
              {Math.round(r.burn.burn * 100)}%
            </span>
          </button>
        ))}
      </div>

      <div className="mt-2 flex items-center justify-between text-[11px] text-white/50">
        <span>total priority · {campaign.total_priority.toFixed(0)}</span>
        <span>{campaign.dockets.length} filings</span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Rules footer.
// ---------------------------------------------------------------------------

function RulesFooter({ rules }: { rules: DocketRules }) {
  return (
    <section className="glass space-y-4 p-5">
      <div className="flex items-baseline justify-between">
        <h2 className="text-lg font-semibold">Statute registry · every window pinned to its clause</h2>
        <span className="font-mono text-[11px] text-white/40">{rules.engine}</span>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full text-[12.5px]">
          <thead>
            <tr className="border-b border-white/10 text-left text-[11px] uppercase tracking-wider text-white/40">
              <th className="py-2 pr-3">Regulator</th>
              <th className="py-2 pr-3">Window</th>
              <th className="py-2 pr-3">Extension</th>
              <th className="py-2 pr-3">Workflow</th>
              <th className="py-2 pr-3">Triggers</th>
              <th className="py-2 pr-3">Citation</th>
            </tr>
          </thead>
          <tbody>
            {rules.jurisdictions.map((j) => (
              <tr key={j.code} className="border-b border-white/5 align-top">
                <td className="py-2 pr-3">
                  <div className="flex items-center gap-1.5">
                    <span>{j.flag}</span>
                    <span className="font-medium text-white/90">{j.label}</span>
                  </div>
                  <div className="text-[11px] text-white/45">{j.regulator}</div>
                </td>
                <td className="py-2 pr-3 text-white/80">
                  {j.filing_window_days}
                  {j.business_days_only ? " bd" : "d"}
                </td>
                <td className="py-2 pr-3 text-white/70">
                  {j.extension_days > 0 ? `+${j.extension_days}d` : "—"}
                </td>
                <td className="py-2 pr-3 text-[11px] text-white/60">
                  {j.workflow.join(" → ")}
                </td>
                <td className="py-2 pr-3 text-[11px] text-white/60">
                  {[...j.geo_triggers, ...j.currency_triggers, ...j.sanctions_list_triggers]
                    .filter(Boolean)
                    .join(" · ") || "(inherit)"}
                </td>
                <td className="py-2 pr-3 text-[11px] text-white/55">
                  {j.citation}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <div className="text-[10.5px] uppercase tracking-wider text-white/40">
            Escalation cutoffs
          </div>
          <ul className="mt-1 space-y-1 text-[12px] text-white/70">
            {Object.entries(rules.escalation_cutoffs).map(([k, v]) => (
              <li key={k}>
                <code className="text-white/85">{k}</code> · burn &lt; {(v as number).toFixed(2)}
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <div className="text-[10.5px] uppercase tracking-wider text-white/40">
            Workflow step catalogue
          </div>
          <ul className="mt-1 space-y-1 text-[12px] text-white/70">
            {Object.entries(rules.workflow_steps).map(([k, s]) => (
              <li key={k}>
                <code className="text-white/85">{k}</code> · {s.role} · {(s.window_share * 100).toFixed(0)}%
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <div className="text-[10.5px] uppercase tracking-wider text-white/40">
            Sanctions → dispatch
          </div>
          <ul className="mt-1 space-y-1 text-[12px] text-white/70">
            {Object.entries(rules.sanctions_dispatch).map(([k, v]) => (
              <li key={k}>
                <code className="text-white/85">{k}</code> → {v}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
