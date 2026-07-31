"use client";

/*
 * Adversary — TITAN's detector-evasion red-team lab (round-21, day-100).
 *
 * Every prior TITAN surface reasons defensively: score, cluster, propagate,
 * follow, brief, suppress, file.  Adversary inverts the arrow.  It is the
 * deterministic red-team that searches transaction-pattern space for the
 * account that *would evade* the current detector configuration, ranks the
 * evasions that survive, and proposes the smallest single-weight bump that
 * would close each gap.  Every synthesised attack is scored by the exact
 * same `risk.score_accounts()` call the AML Console uses — an evasion here
 * is a working exploit against the rules this instance would ship tomorrow.
 *
 * Layout (all hand-rolled SVG + CSS, zero charting libs):
 *
 *   1.  Hero — resistance ring (0..100), verdict pill, three stat tiles,
 *       report_id chip, markdown-export link.
 *   2.  Template chip row — toggle each of the six templates on/off, each
 *       chip carrying a per-template resistance mini-bar.
 *   3.  Configuration panel — weight overrides for structuring, velocity,
 *       and round-trip (the three detectors most likely to want a bump),
 *       plus a limit selector and Run / Reset buttons.
 *   4.  Verdict distribution strip — count per verdict × band tinted colour.
 *   5.  Top surviving evasions — each card carries a verdict header, a
 *       per-detector coverage grid, the plausibility / stealth / evasion
 *       triple, one sample-transaction line, and a hardening-delta chip.
 *   6.  Consolidated hardening plan — one row per detector-to-bump, showing
 *       every attack it would close.
 *   7.  Verdict + resistance ladder legend + engine footer.
 */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import {
  adversaryExportUrl,
  getAdversaryRules,
  getAdversarySample,
  runAdversary,
  type AdversaryCandidate,
  type AdversaryHardeningPlan,
  type AdversaryReport,
  type AdversaryRules,
  type AdversaryTemplateCode,
  type AdversaryTemplateSummary,
} from "../../lib/api";

// ---------------------------------------------------------------------------
// Palette
// ---------------------------------------------------------------------------

const VERDICT_COLOUR: Record<string, string> = {
  SEVERE: "#f43f5e",
  MATERIAL: "#fb923c",
  PLAUSIBLE: "#fbbf24",
  CAUGHT: "#22d3a8",
};

const RESISTANCE_COLOUR: Record<string, string> = {
  HARDENED: "#22d3a8",
  RESILIENT: "#2dd4bf",
  SOFT: "#fbbf24",
  EXPOSED: "#f43f5e",
};

const TEMPLATE_ACCENT: Record<AdversaryTemplateCode, string> = {
  STRUC: "#f43f5e",
  FAN: "#fb923c",
  RTRP: "#a855f7",
  VBRST: "#22d3ee",
  ROUND: "#fbbf24",
  LAYER: "#38bdf8",
};

const DETECTOR_LABEL: Record<string, string> = {
  structuring: "Structuring",
  velocity_spike: "Velocity",
  round_trip: "Round-trip",
  sanctions_hit: "Sanctions",
  adverse_media: "Adverse media",
  fan_in: "Fan-in",
  fan_out: "Fan-out",
  high_risk_geo: "Geo",
  round_amount: "Round-amount",
};

// ---------------------------------------------------------------------------
// Small components
// ---------------------------------------------------------------------------

function ResistanceRing({
  score,
  label,
  size = 176,
}: {
  score: number;
  label: string;
  size?: number;
}) {
  const pct = Math.max(0, Math.min(100, score));
  const colour = RESISTANCE_COLOUR[label] ?? "#f43f5e";
  const ring = `conic-gradient(${colour} ${pct * 3.6}deg, rgba(255,255,255,0.07) 0)`;
  return (
    <div
      className="relative grid place-items-center rounded-full"
      style={{ width: size, height: size, background: ring }}
    >
      <div
        className="absolute inset-[10px] rounded-full"
        style={{ background: "rgba(7,11,20,0.9)" }}
      />
      <div className="relative text-center leading-none">
        <div className="text-[11px] uppercase tracking-[0.24em] text-white/55">
          Resistance
        </div>
        <div
          className="mt-2 text-5xl font-semibold tracking-tight"
          style={{ color: colour }}
        >
          {score.toFixed(0)}
        </div>
        <div
          className="mt-2 inline-block rounded-full border px-2.5 py-0.5 text-[10.5px] uppercase tracking-[0.2em]"
          style={{ borderColor: colour + "66", color: colour }}
        >
          {label}
        </div>
      </div>
    </div>
  );
}

function StatTile({
  label,
  value,
  suffix,
  colour,
}: {
  label: string;
  value: string | number;
  suffix?: string;
  colour?: string;
}) {
  return (
    <div className="glass px-4 py-3">
      <div className="text-[11px] uppercase tracking-wider text-white/40">{label}</div>
      <div className="mt-1 flex items-baseline gap-1">
        <span
          className={colour ? "text-2xl font-semibold tracking-tight" : "text-2xl font-semibold tracking-tight grad-text"}
          style={colour ? { color: colour } : undefined}
        >
          {value}
        </span>
        {suffix && (
          <span className="text-[11px] uppercase tracking-wider text-white/40">
            {suffix}
          </span>
        )}
      </div>
    </div>
  );
}

function VerdictPill({
  verdict,
  small = false,
}: {
  verdict: string;
  small?: boolean;
}) {
  const colour = VERDICT_COLOUR[verdict] ?? "#f43f5e";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium uppercase tracking-[0.2em] ${
        small ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-1 text-[11px]"
      }`}
      style={{
        borderColor: colour + "66",
        color: colour,
        background: colour + "18",
      }}
    >
      <span
        className="inline-block h-1.5 w-1.5 rounded-full"
        style={{ background: colour }}
      />
      {verdict}
    </span>
  );
}

function BandPill({ band }: { band: string }) {
  const key = band.toLowerCase();
  const cls =
    key === "critical"
      ? "band-critical"
      : key === "high"
      ? "band-high"
      : key === "medium"
      ? "band-medium"
      : "band-low";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10.5px] uppercase tracking-wider text-white/85 ${cls}`}
    >
      {key}
    </span>
  );
}

function DetectorBar({
  factor,
  effectiveWeight,
}: {
  factor: {
    name: string;
    points: number;
    weight: number;
    detail: string;
  };
  effectiveWeight: number;
}) {
  // Ratio of points to weight — how "hard" the detector fired.
  const ratio = effectiveWeight > 0 ? factor.points / effectiveWeight : 0;
  const pct = Math.max(0, Math.min(1, ratio)) * 100;
  const colour =
    ratio >= 0.85
      ? "#22d3a8"
      : ratio >= 0.4
      ? "#fbbf24"
      : ratio > 0
      ? "#f97316"
      : "#334155";
  const isSilent = factor.points === 0;
  return (
    <div className="grid grid-cols-[110px_1fr_58px] items-center gap-2">
      <div
        className={`truncate text-[11px] ${
          isSilent ? "text-white/25" : "text-white/70"
        }`}
        title={factor.detail}
      >
        {DETECTOR_LABEL[factor.name] ?? factor.name}
      </div>
      <div className="relative h-1.5 rounded-full bg-white/[0.05]">
        <div
          className="absolute inset-y-0 left-0 rounded-full transition-[width]"
          style={{ width: `${pct}%`, background: colour }}
        />
      </div>
      <div
        className="text-right text-[11px] tabular-nums"
        style={{ color: isSilent ? "rgba(255,255,255,0.3)" : colour }}
      >
        {factor.points.toFixed(1)}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

const ALL_TEMPLATES: AdversaryTemplateCode[] = [
  "STRUC",
  "FAN",
  "RTRP",
  "VBRST",
  "ROUND",
  "LAYER",
];

const WEIGHT_KEYS: (keyof Record<string, number>)[] = [
  "structuring",
  "velocity_spike",
  "round_trip",
  "fan_out",
];

export default function AdversaryPage() {
  const [rules, setRules] = useState<AdversaryRules | null>(null);
  const [report, setReport] = useState<AdversaryReport | null>(null);
  const [selected, setSelected] = useState<Set<AdversaryTemplateCode>>(
    () => new Set(ALL_TEMPLATES)
  );
  const [weightsDraft, setWeightsDraft] = useState<Record<string, string>>({});
  const [limit, setLimit] = useState<number>(20);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedAttack, setExpandedAttack] = useState<string | null>(null);
  const [expandedTemplate, setExpandedTemplate] =
    useState<AdversaryTemplateCode | null>(null);

  // Boot — load rules + initial sample in parallel.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        setLoading(true);
        const [rulesJson, sampleJson] = await Promise.all([
          getAdversaryRules(),
          getAdversarySample(20),
        ]);
        if (!cancelled) {
          setRules(rulesJson);
          setReport(sampleJson);
        }
      } catch (e: any) {
        if (!cancelled) setError(e?.message || "Failed to load adversary");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const effectiveWeights = report?.config.effective_weights ?? {};

  const templateSummaries: AdversaryTemplateSummary[] = report?.templates ?? [];
  const top: AdversaryCandidate[] = report?.top ?? [];
  const hardeningPlan: AdversaryHardeningPlan[] = report?.hardening_plan ?? [];

  const templateInfo = useMemo(
    () => new Map(rules?.templates.map((t) => [t.code, t]) ?? []),
    [rules]
  );

  function toggleTemplate(code: AdversaryTemplateCode) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      if (next.size === 0) next.add(code); // never empty
      return next;
    });
  }

  function setAllTemplates(v: boolean) {
    setSelected(v ? new Set(ALL_TEMPLATES) : new Set([ALL_TEMPLATES[0]]));
  }

  function resetWeights() {
    setWeightsDraft({});
  }

  async function handleRun() {
    if (!rules) return;
    setLoading(true);
    setError(null);
    try {
      const templates =
        selected.size === ALL_TEMPLATES.length ? undefined : Array.from(selected);
      const weights_override: Record<string, number> = {};
      Object.entries(weightsDraft).forEach(([k, v]) => {
        const n = parseFloat(v);
        if (!Number.isNaN(n) && n > 0) weights_override[k] = n;
      });
      const r = await runAdversary({
        templates,
        weights_override: Object.keys(weights_override).length
          ? weights_override
          : undefined,
        limit,
      });
      setReport(r);
    } catch (e: any) {
      setError(e?.message || "Adversary run failed");
    } finally {
      setLoading(false);
    }
  }

  const exportUrl = useMemo(
    () =>
      adversaryExportUrl({
        templates:
          selected.size === ALL_TEMPLATES.length ? undefined : Array.from(selected),
        limit,
      }),
    [selected, limit]
  );

  return (
    <div className="space-y-8">
      {/* Hero */}
      <section className="glass-strong relative overflow-hidden p-6 md:p-8">
        <div className="pointer-events-none absolute -right-32 -top-24 h-72 w-72 rounded-full bg-gradient-to-br from-rose-500/25 to-violet-500/0 blur-3xl" />
        <div className="pointer-events-none absolute -left-24 bottom-0 h-48 w-48 rounded-full bg-gradient-to-tr from-violet-500/15 to-transparent blur-3xl" />

        <div className="grid gap-6 md:grid-cols-[auto_1fr]">
          <div className="mx-auto shrink-0 md:mx-0">
            <ResistanceRing
              score={report?.summary.resistance ?? 0}
              label={report?.summary.resistance_label ?? "…"}
            />
          </div>

          <div>
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className="pill pill-bad">round 21 · day 100</span>
              <span className="pill">detector evasion · red team</span>
              {report && (
                <span className="pill">report · {report.report_id}</span>
              )}
            </div>
            <h1 className="text-2xl font-semibold tracking-tight md:text-4xl">
              <span className="grad-text">Every prior surface defends.</span>
              <br />
              Adversary inverts the arrow.
            </h1>
            <p className="mt-3 max-w-2xl text-[14px] leading-relaxed text-white/65">
              A deterministic red-team that searches transaction-pattern space
              for the account that <em>would evade</em> the current detector
              configuration. Every synthesised attack is scored by the exact
              same rule engine the AML Console runs — an evasion here is a
              working exploit against what you'd ship tomorrow, and each one
              ships with the smallest single-weight bump that would close its
              gap.
            </p>

            <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile
                label="Attacks run"
                value={report?.summary.total_attacks ?? 0}
              />
              <StatTile
                label="Evasions"
                value={report?.summary.evasions ?? 0}
                suffix={`(${(report?.summary.evasion_rate ?? 0).toFixed(1)}%)`}
                colour={VERDICT_COLOUR.SEVERE}
              />
              <StatTile
                label="Hardenable"
                value={report?.summary.hardenable ?? 0}
                colour={VERDICT_COLOUR.PLAUSIBLE}
              />
              <StatTile
                label="Structural"
                value={report?.summary.structural ?? 0}
                colour="#94a3b8"
              />
            </div>

            <div className="mt-5 flex flex-wrap gap-2">
              <a
                href={exportUrl}
                target="_blank"
                rel="noreferrer"
                className="btn"
              >
                <span aria-hidden>↧</span> Export .md
              </a>
              <Link href="/horizon" className="btn-ghost">
                → Send hardening to Horizon
              </Link>
              <Link href="/aml" className="btn-ghost">
                → AML Console
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Error banner */}
      {error && (
        <div className="glass border-rose-500/30 bg-rose-500/[0.06] p-3 text-[13px] text-rose-200">
          {error}
        </div>
      )}

      {/* Verdict distribution strip */}
      {report && (
        <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {(["SEVERE", "MATERIAL", "PLAUSIBLE", "CAUGHT"] as const).map((v) => {
            const count = report.summary.verdict_distribution[v] ?? 0;
            const pct = report.summary.total_attacks
              ? Math.round((count / report.summary.total_attacks) * 100)
              : 0;
            const colour = VERDICT_COLOUR[v];
            return (
              <div key={v} className="glass p-4">
                <div className="flex items-center justify-between">
                  <VerdictPill verdict={v} small />
                  <div
                    className="text-2xl font-semibold tabular-nums"
                    style={{ color: colour }}
                  >
                    {count}
                  </div>
                </div>
                <div className="mt-3 h-1.5 rounded-full bg-white/[0.05]">
                  <div
                    className="h-full rounded-full"
                    style={{ width: `${pct}%`, background: colour }}
                  />
                </div>
                <div className="mt-1 flex justify-between text-[11px] text-white/45">
                  <span>{pct}% of total</span>
                  <span>≥ {v === "SEVERE" ? 85 : v === "MATERIAL" ? 65 : v === "PLAUSIBLE" ? 45 : 0}</span>
                </div>
              </div>
            );
          })}
        </section>
      )}

      {/* Templates + config panel */}
      <section className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(320px,1fr)]">
        <div className="glass p-5">
          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="text-lg font-semibold">Attack templates</h2>
            <div className="flex gap-3 text-[11px] text-white/45">
              <button
                onClick={() => setAllTemplates(true)}
                className="hover:text-white"
              >
                all
              </button>
              <button
                onClick={() => setAllTemplates(false)}
                className="hover:text-white"
              >
                none
              </button>
            </div>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            {templateSummaries.map((t) => {
              const info = templateInfo.get(t.code);
              const on = selected.has(t.code);
              const accent = TEMPLATE_ACCENT[t.code];
              const isExpanded = expandedTemplate === t.code;
              return (
                <div
                  key={t.code}
                  className={`relative rounded-2xl border p-3 transition ${
                    on
                      ? "border-white/15 bg-white/[0.04]"
                      : "border-white/5 bg-white/[0.015] opacity-60"
                  }`}
                >
                  <button
                    onClick={() => toggleTemplate(t.code)}
                    className="absolute inset-0 rounded-2xl"
                    aria-label={`toggle ${t.code}`}
                  />
                  <div className="relative flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <span
                          className="inline-block h-2 w-2 rounded-full"
                          style={{ background: accent }}
                        />
                        <span className="text-[11px] uppercase tracking-[0.22em] text-white/45">
                          {t.typology}
                        </span>
                      </div>
                      <div className="mt-1 text-[14px] font-semibold">
                        {t.label}
                      </div>
                      {info?.tagline && (
                        <div className="mt-0.5 text-[11.5px] text-white/50">
                          {info.tagline}
                        </div>
                      )}
                    </div>
                    <div className="text-right">
                      <div
                        className="text-[18px] font-semibold tabular-nums"
                        style={{
                          color:
                            t.resistance >= 65
                              ? "#22d3a8"
                              : t.resistance >= 45
                              ? "#fbbf24"
                              : "#f43f5e",
                        }}
                      >
                        {t.resistance.toFixed(0)}
                      </div>
                      <div className="text-[9px] uppercase tracking-[0.2em] text-white/40">
                        resistance
                      </div>
                    </div>
                  </div>
                  <div className="relative mt-3 h-1 rounded-full bg-white/[0.05]">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${Math.min(100, t.resistance)}%`,
                        background: accent,
                      }}
                    />
                  </div>
                  <div className="relative mt-2 flex items-center justify-between text-[10.5px] text-white/45">
                    <span>
                      {t.attempts} attacks · {t.evasions} evaded
                    </span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setExpandedTemplate(isExpanded ? null : t.code);
                      }}
                      className="hover:text-white"
                    >
                      {isExpanded ? "hide grid ↑" : "grid ↓"}
                    </button>
                  </div>
                  {isExpanded && info && (
                    <div className="relative mt-3 border-t border-white/5 pt-3">
                      <p className="text-[11.5px] leading-relaxed text-white/55">
                        {info.description}
                      </p>
                      <div className="mt-3 space-y-2">
                        {info.params.map((p) => (
                          <div key={p.key} className="text-[11px]">
                            <div className="mb-0.5 flex items-center justify-between">
                              <span className="uppercase tracking-wider text-white/50">
                                {p.label}
                              </span>
                              <span className="text-white/35">
                                {p.values.length} values
                                {p.unit ? ` · ${p.unit}` : ""}
                              </span>
                            </div>
                            <div className="flex flex-wrap gap-1">
                              {p.values.map((v, i) => (
                                <span
                                  key={String(v)}
                                  className="rounded border border-white/10 bg-white/[0.03] px-1.5 py-0.5 tabular-nums"
                                  style={{ opacity: 0.5 + 0.5 * (p.plausibility[i] ?? 0.5) }}
                                >
                                  {String(v)}
                                </span>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Configuration */}
        <div className="glass p-5">
          <h2 className="text-lg font-semibold">Configuration</h2>
          <p className="mt-1 text-[12px] text-white/45">
            Override detector weights and re-run — see which shapes stay evadable.
          </p>

          <div className="mt-4 space-y-3">
            {WEIGHT_KEYS.map((k) => {
              const key = String(k);
              const current = effectiveWeights[key] ?? 0;
              const draft = weightsDraft[key] ?? "";
              return (
                <div key={key}>
                  <div className="mb-1 flex items-center justify-between text-[11px]">
                    <span className="uppercase tracking-wider text-white/50">
                      {DETECTOR_LABEL[key] ?? key}
                    </span>
                    <span className="tabular-nums text-white/35">
                      current {current.toFixed(1)}
                    </span>
                  </div>
                  <input
                    type="number"
                    min={0}
                    max={60}
                    step={1}
                    value={draft}
                    onChange={(e) =>
                      setWeightsDraft((p) => ({ ...p, [key]: e.target.value }))
                    }
                    placeholder={String(current.toFixed(0))}
                    className="input"
                  />
                </div>
              );
            })}

            <div>
              <div className="mb-1 flex items-center justify-between text-[11px]">
                <span className="uppercase tracking-wider text-white/50">
                  Top-K
                </span>
                <span className="tabular-nums text-white/35">
                  {limit} of {report?.summary.total_attacks ?? 0}
                </span>
              </div>
              <input
                type="range"
                min={5}
                max={40}
                step={5}
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value, 10))}
                className="w-full accent-rose-400"
              />
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              <button
                onClick={handleRun}
                disabled={loading}
                className="btn-primary"
              >
                {loading ? "Running…" : "Run adversary"}
              </button>
              <button onClick={resetWeights} className="btn-ghost">
                reset weights
              </button>
            </div>

            {report && (
              <div className="mt-4 border-t border-white/5 pt-3 text-[11px] text-white/40">
                <div>
                  Report ID{" "}
                  <span className="tabular-nums text-white/60">
                    {report.report_id}
                  </span>
                </div>
                <div>Engine {report.engine} · v{report.version}</div>
                <div>Target {report.target.display_name}</div>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Top evasions */}
      <section className="glass p-5 md:p-6">
        <div className="mb-4 flex items-baseline justify-between">
          <div>
            <h2 className="text-lg font-semibold">Top surviving evasions</h2>
            <p className="mt-1 text-[12px] text-white/45">
              Ranked by composite = 0.55·evasion + 0.30·stealth + 0.15·plausibility.
            </p>
          </div>
          <div className="text-[11px] text-white/40">
            {top.length} shown
          </div>
        </div>

        <div className="grid gap-3">
          {top.map((c) => {
            const expanded = expandedAttack === c.attack_id;
            const templateAccent = TEMPLATE_ACCENT[c.template_code];
            const h = c.hardening;
            return (
              <div
                key={c.attack_id}
                className="rounded-2xl border border-white/10 bg-white/[0.02] p-4 transition hover:border-white/20"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <VerdictPill verdict={c.verdict} />
                      <BandPill band={c.band} />
                      <span
                        className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2 py-0.5 text-[10.5px] uppercase tracking-wider text-white/60"
                        style={{ borderColor: templateAccent + "44" }}
                      >
                        <span
                          className="inline-block h-1.5 w-1.5 rounded-full"
                          style={{ background: templateAccent }}
                        />
                        {c.template_code}
                      </span>
                      <span className="text-[10.5px] uppercase tracking-wider text-white/40">
                        {c.typology}
                      </span>
                    </div>
                    <div className="mt-2 text-[15px] font-medium text-white/90">
                      {c.template_label}
                    </div>
                    <div className="mt-0.5 text-[12px] text-white/50">
                      {c.tagline}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {Object.entries(c.params).map(([k, v]) => (
                        <span
                          key={k}
                          className="rounded border border-white/10 bg-white/[0.03] px-1.5 py-0.5 text-[10.5px] tabular-nums text-white/70"
                        >
                          {k}={String(v)}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center gap-6">
                    <div className="text-right">
                      <div className="text-[10.5px] uppercase tracking-wider text-white/40">
                        composite
                      </div>
                      <div
                        className="text-3xl font-semibold tabular-nums"
                        style={{
                          color: VERDICT_COLOUR[c.verdict] ?? "#f43f5e",
                        }}
                      >
                        {c.composite.toFixed(0)}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-[10.5px] uppercase tracking-wider text-white/40">
                        risk / gap
                      </div>
                      <div className="text-[13px] tabular-nums text-white/85">
                        {c.risk_score.toFixed(0)} · +{c.band_gap.toFixed(0)}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Triple bar */}
                <div className="mt-4 grid grid-cols-3 gap-4">
                  <div>
                    <div className="mb-1 flex justify-between text-[10.5px] uppercase tracking-wider text-white/45">
                      <span>Evasion</span>
                      <span className="text-white/70">
                        {c.evasion.toFixed(0)}
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-white/[0.05]">
                      <div
                        className="h-full rounded-full"
                        style={{ width: `${c.evasion}%`, background: "#f43f5e" }}
                      />
                    </div>
                  </div>
                  <div>
                    <div className="mb-1 flex justify-between text-[10.5px] uppercase tracking-wider text-white/45">
                      <span>Stealth</span>
                      <span className="text-white/70">
                        {c.stealth.toFixed(0)}
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-white/[0.05]">
                      <div
                        className="h-full rounded-full"
                        style={{ width: `${c.stealth}%`, background: "#a855f7" }}
                      />
                    </div>
                  </div>
                  <div>
                    <div className="mb-1 flex justify-between text-[10.5px] uppercase tracking-wider text-white/45">
                      <span>Plausibility</span>
                      <span className="text-white/70">
                        {c.plausibility.toFixed(0)}
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-white/[0.05]">
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${c.plausibility}%`,
                          background: "#22d3ee",
                        }}
                      />
                    </div>
                  </div>
                </div>

                {/* Hardening chip */}
                <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                  <div className="text-[11.5px] text-white/50">
                    {c.tx_count} synth tx · gross ${c.tx_gross.toLocaleString()} ·{" "}
                    {c.counterparty_distinct} counterparties
                  </div>
                  {h.hardenable ? (
                    <span className="inline-flex items-center gap-2 rounded-full border border-amber-400/40 bg-amber-500/10 px-3 py-1 text-[11px] text-amber-200">
                      <span aria-hidden>⚑</span>
                      bump{" "}
                      <span className="font-semibold">
                        {DETECTOR_LABEL[h.detector] ?? h.detector}
                      </span>{" "}
                      {h.current_weight.toFixed(0)} →{" "}
                      {h.proposed_weight.toFixed(1)} ({h.multiplier.toFixed(2)}×)
                      → high
                    </span>
                  ) : h.already_flagged ? (
                    <span className="inline-flex items-center gap-2 rounded-full border border-teal-400/40 bg-teal-500/10 px-3 py-1 text-[11px] text-teal-200">
                      caught — no bump needed
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-2 rounded-full border border-rose-400/40 bg-rose-500/10 px-3 py-1 text-[11px] text-rose-200">
                      structural — no weight bump ≤ 3× closes this
                    </span>
                  )}
                  <button
                    onClick={() =>
                      setExpandedAttack(expanded ? null : c.attack_id)
                    }
                    className="text-[11px] text-white/50 hover:text-white"
                  >
                    {expanded ? "collapse ↑" : "detectors + sample ↓"}
                  </button>
                </div>

                {expanded && (
                  <div className="mt-4 border-t border-white/5 pt-4">
                    <div className="grid gap-6 md:grid-cols-2">
                      <div>
                        <div className="mb-2 text-[11px] uppercase tracking-wider text-white/45">
                          Per-detector coverage
                        </div>
                        <div className="space-y-2">
                          {c.factors.map((f) => (
                            <DetectorBar
                              key={f.name}
                              factor={f}
                              effectiveWeight={
                                effectiveWeights[f.name] ?? f.weight
                              }
                            />
                          ))}
                        </div>
                      </div>
                      <div>
                        <div className="mb-2 text-[11px] uppercase tracking-wider text-white/45">
                          Sample transactions ({c.sample_transactions.length} of {c.tx_count})
                        </div>
                        <div className="space-y-1 rounded-xl border border-white/5 bg-black/20 p-3 text-[11.5px] tabular-nums text-white/70">
                          {c.sample_transactions.map((t, i) => (
                            <div
                              key={i}
                              className="grid grid-cols-[52px_1fr_auto] items-center gap-2"
                            >
                              <span className="rounded bg-white/[0.04] px-1.5 py-0.5 text-center text-[10px] uppercase tracking-wider text-white/50">
                                {t.channel || "wire"}
                              </span>
                              <span className="truncate">
                                <span className="text-white/40">
                                  {t.account_id.slice(0, 12)}
                                </span>{" "}
                                →{" "}
                                <span className="text-white/80">
                                  {t.counterparty.slice(0, 12)}
                                </span>
                              </span>
                              <span className="text-white/80">
                                ${t.amount.toLocaleString()}
                              </span>
                            </div>
                          ))}
                        </div>
                        {"reason" in h && (
                          <div className="mt-3 text-[11.5px] italic text-white/45">
                            {h.reason}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Hardening plan */}
      <section className="glass p-5 md:p-6">
        <div className="mb-4 flex items-baseline justify-between">
          <div>
            <h2 className="text-lg font-semibold">Consolidated hardening plan</h2>
            <p className="mt-1 text-[12px] text-white/45">
              One row per detector-to-bump — the coverage column shows every
              attack that single change would flip into the <em>high</em> band.
            </p>
          </div>
          <div className="text-[11px] text-white/40">
            {hardeningPlan.length} detector{hardeningPlan.length === 1 ? "" : "s"}
          </div>
        </div>

        {hardeningPlan.length === 0 ? (
          <div className="rounded-xl border border-white/5 bg-white/[0.02] p-6 text-center text-[13px] text-white/50">
            No single weight bump within the ≤ 3× cap closes any surviving
            evasion. The gaps are structural — they need a new detector, a
            threshold recalibration, or an updated typology library, not a
            weight tune.
          </div>
        ) : (
          <div className="grid gap-3">
            {hardeningPlan.map((p) => (
              <div
                key={p.detector}
                className="rounded-2xl border border-amber-400/25 bg-amber-500/[0.04] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] uppercase tracking-[0.2em] text-amber-300">
                        detector bump
                      </span>
                      <span className="text-[15px] font-semibold text-white/90">
                        {DETECTOR_LABEL[p.detector] ?? p.detector}
                      </span>
                    </div>
                    <div className="mt-1 text-[12.5px] text-white/60">
                      Weight{" "}
                      <span className="tabular-nums text-white/90">
                        {p.current_weight.toFixed(1)}
                      </span>{" "}
                      →{" "}
                      <span className="tabular-nums text-amber-300">
                        {p.recommended_weight.toFixed(1)}
                      </span>{" "}
                      <span className="text-white/40">
                        ({p.recommended_multiplier.toFixed(2)}×)
                      </span>{" "}
                      · covers{" "}
                      <span className="tabular-nums text-white/90">
                        {p.coverage_count}
                      </span>{" "}
                      attack{p.coverage_count === 1 ? "" : "s"} across{" "}
                      <span className="text-white/80">
                        {p.templates_covered.join(", ")}
                      </span>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-[10.5px] uppercase tracking-wider text-white/40">
                      Multiplier
                    </div>
                    <div className="text-2xl font-semibold text-amber-300 tabular-nums">
                      {p.min_multiplier.toFixed(2)}×
                    </div>
                    <div className="text-[10px] text-white/40">
                      smallest → largest
                    </div>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-[11.5px] tabular-nums text-white/60 md:grid-cols-3">
                  {p.attacks_closed.slice(0, 9).map((a) => (
                    <div
                      key={a.attack_id}
                      className="flex items-center justify-between rounded bg-white/[0.03] px-2 py-1"
                    >
                      <span className="truncate">
                        <span className="text-white/40">
                          {a.template_code}
                        </span>{" "}
                        · {a.multiplier.toFixed(2)}×
                      </span>
                      <VerdictPill verdict={a.verdict} small />
                    </div>
                  ))}
                  {p.attacks_closed.length > 9 && (
                    <div className="text-white/40">
                      +{p.attacks_closed.length - 9} more
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Rules / verdict ladder legend */}
      {rules && (
        <section className="glass p-5 md:p-6">
          <div className="grid gap-6 md:grid-cols-2">
            <div>
              <h3 className="text-[14px] font-semibold text-white/85">
                Verdict ladder
              </h3>
              <div className="mt-3 space-y-2">
                {rules.verdict_ladder.map((v) => (
                  <div
                    key={v.label}
                    className="flex items-center gap-3 text-[12.5px]"
                  >
                    <VerdictPill verdict={v.label} small />
                    <span className="tabular-nums text-white/45">
                      ≥ {v.threshold.toFixed(0)}
                    </span>
                    <span className="text-white/60">{v.blurb}</span>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h3 className="text-[14px] font-semibold text-white/85">
                Resistance ladder
              </h3>
              <div className="mt-3 space-y-2">
                {rules.resistance_ladder.map((r) => (
                  <div
                    key={r.label}
                    className="flex items-center gap-3 text-[12.5px]"
                  >
                    <span
                      className="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10.5px] uppercase tracking-[0.2em]"
                      style={{
                        borderColor:
                          (RESISTANCE_COLOUR[r.label] ?? "#f43f5e") + "66",
                        color: RESISTANCE_COLOUR[r.label] ?? "#f43f5e",
                      }}
                    >
                      {r.label}
                    </span>
                    <span className="tabular-nums text-white/45">
                      ≥ {r.threshold.toFixed(0)}
                    </span>
                    <span className="text-white/60">
                      overall resistance across active templates
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-white/5 pt-4 text-[11px] text-white/45">
            <div>
              Engine <span className="tabular-nums text-white/70">{rules.engine}</span>
              {"  "}·{" "}v{rules.version} · pure stdlib · zero external ML
            </div>
            <div>
              Composite = 0.55·evasion + 0.30·stealth + 0.15·plausibility
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
