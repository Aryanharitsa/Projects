import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Wallet,
  Sparkles,
  DollarSign,
  Coins,
  TrendingUp,
  TrendingDown,
  Timer,
  Gauge,
  Users,
  Activity,
  Copy,
  Download,
  ClipboardCheck,
  Cog,
  ShieldAlert,
  Zap,
  Fingerprint,
  Percent,
  ChevronRight,
  BadgeDollarSign,
  Building2,
  ArrowDownRight,
} from "lucide-react";
import ApiService from "../services/api";

// ── Palette ──────────────────────────────────────────────────────────────
const WORKLOAD_HUE = {
  sky:     { hue: "#38bdf8", ring: "sky-500",     text: "text-sky-200",     bg: "bg-sky-500/15",     border: "border-sky-500/40",     gradient: "from-sky-500/25 via-blue-500/15 to-transparent" },
  violet:  { hue: "#a78bfa", ring: "violet-500",  text: "text-violet-200",  bg: "bg-violet-500/15",  border: "border-violet-500/40",  gradient: "from-violet-500/25 via-fuchsia-500/15 to-transparent" },
  amber:   { hue: "#f59e0b", ring: "amber-500",   text: "text-amber-200",   bg: "bg-amber-500/15",   border: "border-amber-500/40",   gradient: "from-amber-500/25 via-orange-500/15 to-transparent" },
  emerald: { hue: "#34d399", ring: "emerald-500", text: "text-emerald-200", bg: "bg-emerald-500/15", border: "border-emerald-500/40", gradient: "from-emerald-500/25 via-teal-500/15 to-transparent" },
  rose:    { hue: "#fb7185", ring: "rose-500",    text: "text-rose-200",    bg: "bg-rose-500/15",    border: "border-rose-500/40",    gradient: "from-rose-500/25 via-pink-500/15 to-transparent" },
};

const TIER_HUE = {
  flagship: { hue: "#e879f9", text: "text-fuchsia-200", bg: "bg-fuchsia-500/15", border: "border-fuchsia-500/40" },
  mid:      { hue: "#38bdf8", text: "text-sky-200",     bg: "bg-sky-500/15",     border: "border-sky-500/40" },
  cheap:    { hue: "#34d399", text: "text-emerald-200", bg: "bg-emerald-500/15", border: "border-emerald-500/40" },
};

const PICK_HUE = {
  conservative: { hue: "#10b981", text: "text-emerald-200", border: "border-emerald-500/50", bg: "bg-emerald-500/10", icon: TrendingDown, label: "Conservative", blurb: "Cheapest model that still clears the workload's quality floor." },
  balanced:     { hue: "#38bdf8", text: "text-sky-200",     border: "border-sky-500/50",     bg: "bg-sky-500/10",     icon: Gauge,        label: "Balanced",     blurb: "Best cost/quality ratio under the monthly cap." },
  aggressive:   { hue: "#e879f9", text: "text-fuchsia-200", border: "border-fuchsia-500/50", bg: "bg-fuchsia-500/10", icon: TrendingUp,   label: "Aggressive",   blurb: "Highest-quality model that still fits the cap." },
};

const BAND_STYLE = {
  green: { text: "text-emerald-200", bg: "bg-emerald-500/15", border: "border-emerald-500/40", label: "Green" },
  amber: { text: "text-amber-200",   bg: "bg-amber-500/15",   border: "border-amber-500/40",   label: "Amber" },
  red:   { text: "text-rose-200",    bg: "bg-rose-500/15",    border: "border-rose-500/40",    label: "Red" },
};

const hueFor = (h) => WORKLOAD_HUE[h] || WORKLOAD_HUE.sky;
const tierHueFor = (t) => TIER_HUE[t] || TIER_HUE.mid;
const pickHueFor = (k) => PICK_HUE[k] || PICK_HUE.balanced;

const fmtUSD = (n, d = 2) => {
  const v = Number(n) || 0;
  if (Math.abs(v) >= 1_000_000) return `$${(v / 1_000_000).toFixed(d === 0 ? 1 : 2)}M`;
  if (Math.abs(v) >= 10_000)    return `$${(v / 1_000).toFixed(1)}k`;
  return `$${v.toFixed(d)}`;
};
const fmtUSDlong = (n, d = 2) => `$${(Number(n) || 0).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d })}`;
const fmtPct = (n, d = 1) => `${(Number(n) || 0).toFixed(d)}%`;
const fmtInt = (n) => `${(Number(n) || 0).toLocaleString()}`;

// ── Reusable atoms ───────────────────────────────────────────────────────
function ScoreRing({ pct = 0, size = 132, stroke = 10, hue = "#f59e0b", subLabel = "headroom", label }) {
  const dashLen = 2 * Math.PI * ((size - stroke) / 2);
  const clamped = Math.max(0, Math.min(100, pct));
  const filled = (clamped / 100) * dashLen;
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={(size - stroke) / 2} fill="none"
          stroke="rgba(255,255,255,0.06)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={(size - stroke) / 2} fill="none"
          stroke={hue} strokeWidth={stroke}
          strokeDasharray={`${filled} ${dashLen}`} strokeLinecap="round"
          style={{ transition: "stroke-dasharray 400ms cubic-bezier(0.22,0.61,0.36,1)" }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="text-3xl font-bold text-white tabular-nums">{label ?? `${clamped.toFixed(0)}%`}</div>
        <div className="text-[10px] uppercase tracking-widest text-white/50 mt-1">{subLabel}</div>
      </div>
    </div>
  );
}

function StatTile({ icon: Icon, label, value, hint, hue = "text-white/85" }) {
  return (
    <Card className="bg-white/[0.03] border-white/10">
      <CardContent className="p-3">
        <div className="flex items-center gap-2 text-[10px] uppercase tracking-widest text-white/50">
          {Icon && <Icon className="w-3.5 h-3.5" />}
          {label}
        </div>
        <div className={`text-xl font-bold tabular-nums mt-1 ${hue}`}>{value}</div>
        {hint && <div className="text-[11px] text-white/50 mt-0.5">{hint}</div>}
      </CardContent>
    </Card>
  );
}

function WorkloadCard({ workload, active, onClick }) {
  const h = hueFor(workload.hue);
  return (
    <button onClick={onClick}
      className={`text-left rounded-lg border p-3 w-full transition
        ${active ? `${h.border} ${h.bg}` : "border-white/10 bg-white/[0.02] hover:bg-white/[0.05]"}`}>
      <div className="flex items-center justify-between">
        <div className={`text-[11px] uppercase tracking-widest font-semibold ${h.text}`}>{workload.name}</div>
        {active && <ClipboardCheck className={`w-3.5 h-3.5 ${h.text}`} />}
      </div>
      <div className="text-[11px] text-white/60 mt-1">{workload.blurb}</div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        <span className="text-[9px] uppercase tracking-widest text-white/50 bg-white/5 border border-white/10 px-1.5 py-0.5 rounded">
          {fmtInt(workload.requests_per_day_base)}/day
        </span>
        <span className="text-[9px] uppercase tracking-widest text-white/50 bg-white/5 border border-white/10 px-1.5 py-0.5 rounded">
          {workload.median_input_tokens}·{workload.median_output_tokens} tok
        </span>
        <span className="text-[9px] uppercase tracking-widest text-white/50 bg-white/5 border border-white/10 px-1.5 py-0.5 rounded">
          qf {workload.quality_floor}
        </span>
      </div>
    </button>
  );
}

function ModelChip({ model, active, onClick, disabled }) {
  const th = tierHueFor(model.tier);
  return (
    <button onClick={onClick} disabled={disabled}
      className={`text-left rounded border px-2 py-1.5 transition
        ${active ? `${th.border} ${th.bg}` : "border-white/10 bg-white/[0.02] hover:bg-white/[0.05]"}
        ${disabled ? "opacity-40 cursor-not-allowed" : ""}`}
      title={`${model.name} · ${model.provider} · ${model.tier} · quality ${model.quality}`}>
      <div className="flex items-center justify-between gap-2">
        <div className={`text-[11px] font-semibold ${active ? th.text : "text-white/80"}`}>{model.name}</div>
        <span className={`text-[9px] uppercase tracking-widest ${th.text}`}>{model.tier}</span>
      </div>
      <div className="text-[10px] text-white/50 mt-0.5 tabular-nums">
        ${model.input_usd_per_m.toFixed(2)}·${model.output_usd_per_m.toFixed(2)}/M · q{model.quality}
      </div>
    </button>
  );
}

function RecCard({ kind, pick, active, onClick, budget }) {
  const h = pickHueFor(kind);
  const Icon = h.icon;
  if (!pick) {
    return (
      <Card className="bg-white/[0.02] border-white/10">
        <CardContent className="p-4 text-white/50 text-sm">
          {h.label}: no candidate met the constraints.
        </CardContent>
      </Card>
    );
  }
  const th = tierHueFor(pick.model_tier);
  const overCap = pick.headroom_pct !== null && pick.headroom_pct < 0;
  return (
    <button onClick={onClick}
      className={`text-left rounded-lg border p-4 w-full transition
        ${active ? `${h.border} ${h.bg}` : "border-white/10 bg-white/[0.02] hover:bg-white/[0.05]"}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Icon className={`w-4 h-4 ${h.text}`} />
          <div className={`text-[11px] uppercase tracking-widest font-semibold ${h.text}`}>{h.label}</div>
        </div>
        {active && <ClipboardCheck className={`w-4 h-4 ${h.text}`} />}
      </div>
      <div className="mt-1 text-white/85 text-sm">{h.blurb}</div>
      <div className="mt-2 flex items-center gap-2">
        <span className={`text-[11px] font-semibold ${th.text}`}>{pick.model_name}</span>
        <span className="text-[10px] text-white/50">·</span>
        <span className="text-[10px] text-white/60">{pick.model_provider}</span>
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2">
        <div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">Quality</div>
          <div className={`text-xs font-semibold tabular-nums ${th.text}`}>{pick.quality}/100</div>
        </div>
        <div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">Monthly</div>
          <div className="text-xs font-semibold text-white/85 tabular-nums">{fmtUSD(pick.monthly_usd)}</div>
        </div>
        <div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">Headroom</div>
          <div className={`text-xs font-semibold tabular-nums ${overCap ? "text-rose-200" : "text-emerald-200"}`}>
            {pick.headroom_pct === null ? "—" : `${pick.headroom_pct.toFixed(1)}%`}
          </div>
        </div>
        <div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">Annual</div>
          <div className="text-xs font-semibold text-white/85 tabular-nums">{fmtUSD(pick.annual_usd)}</div>
        </div>
        <div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">$ / 1k req</div>
          <div className="text-xs font-semibold text-white/85 tabular-nums">${pick.cost_per_1k_requests_usd.toFixed(3)}</div>
        </div>
        <div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">Recipe</div>
          <div className="text-[10px] font-mono text-white/60 truncate">{pick.recipe_id}</div>
        </div>
      </div>
    </button>
  );
}

// ── 30-day cost forecast SVG (stacked bars) ──────────────────────────────
function DailyCostChart({ days, budget, hue = "#f59e0b" }) {
  const width = 720, height = 240, padL = 56, padR = 12, padT = 20, padB = 28;
  if (!days || days.length === 0) {
    return <div className="text-white/40 text-sm">No forecast yet.</div>;
  }
  const totals = days.map(d => d.total_cost_usd);
  const maxCost = Math.max(...totals, budget ? budget / 30 * 1.4 : 0);
  const yMax = Math.max(1, maxCost * 1.08);
  const sx = (i) => padL + (i * (width - padL - padR)) / days.length;
  const bw = Math.max(6, (width - padL - padR) / days.length - 3);
  const sy = (v) => padT + (1 - Math.max(0, v / yMax)) * (height - padT - padB);

  const dailyBudget = budget ? budget / 30 : null;

  const grid = [0, 0.25, 0.5, 0.75, 1].map(g => g * yMax);

  return (
    <div className="w-full overflow-x-auto">
      <svg width={width} height={height} className="text-white/60">
        {grid.map((v, i) => (
          <g key={i}>
            <line x1={padL} x2={width - padR} y1={sy(v)} y2={sy(v)}
                  stroke="rgba(255,255,255,0.06)" strokeDasharray="2 2" />
            <text x={padL - 8} y={sy(v) + 3} textAnchor="end" fontSize="9"
                  fill="rgba(255,255,255,0.45)" fontFamily="monospace">
              ${v >= 1000 ? `${(v / 1000).toFixed(1)}k` : v.toFixed(0)}
            </text>
          </g>
        ))}
        {dailyBudget !== null && dailyBudget < yMax && (
          <g>
            <line x1={padL} x2={width - padR} y1={sy(dailyBudget)} y2={sy(dailyBudget)}
                  stroke="rgba(248, 113, 113, 0.75)" strokeWidth={1.2} strokeDasharray="4 3" />
            <text x={width - padR - 4} y={sy(dailyBudget) - 4} textAnchor="end" fontSize="9"
                  fill="rgba(248, 113, 113, 0.85)" fontFamily="monospace">
              daily cap ${dailyBudget.toFixed(0)}
            </text>
          </g>
        )}
        {days.map((d, i) => {
          const x = sx(i);
          const inH = (height - padT - padB) * (d.input_cost_usd / yMax);
          const outH = (height - padT - padB) * (d.output_cost_usd / yMax);
          const retryH = (height - padT - padB) * (d.retry_cost_usd / yMax);
          const y0 = height - padB;
          return (
            <g key={i}>
              <rect x={x} y={y0 - inH} width={bw} height={inH}
                    fill="rgba(56, 189, 248, 0.85)" />
              <rect x={x} y={y0 - inH - outH} width={bw} height={outH}
                    fill={hue} opacity={0.9} />
              <rect x={x} y={y0 - inH - outH - retryH} width={bw} height={retryH}
                    fill="rgba(251, 113, 133, 0.85)" />
              {i % 5 === 0 && (
                <text x={x + bw / 2} y={height - padB + 14} textAnchor="middle"
                      fontSize="9" fill="rgba(255,255,255,0.5)" fontFamily="monospace">
                  d{d.day + 1}
                </text>
              )}
            </g>
          );
        })}
        {/* Legend */}
        <g transform={`translate(${padL + 4}, ${padT - 4})`}>
          <rect x={0} y={-8} width={10} height={6} fill="rgba(56, 189, 248, 0.85)" />
          <text x={14} y={-3} fontSize="10" fill="rgba(255,255,255,0.7)">input tokens</text>
          <rect x={92} y={-8} width={10} height={6} fill={hue} opacity={0.9} />
          <text x={106} y={-3} fontSize="10" fill="rgba(255,255,255,0.7)">output tokens</text>
          <rect x={192} y={-8} width={10} height={6} fill="rgba(251, 113, 133, 0.85)" />
          <text x={206} y={-3} fontSize="10" fill="rgba(255,255,255,0.7)">retry surcharge</text>
        </g>
      </svg>
    </div>
  );
}

// ── Workload × model heatmap ─────────────────────────────────────────────
function CostHeatmap({ matrix, activeWorkloadId, activeModelId, onPick, budget }) {
  if (!matrix) return null;
  const workloads = matrix.workloads || [];
  const models = matrix.models || [];
  const cells = matrix.cells || [];
  const byKey = useMemo(() => {
    const m = new Map();
    cells.forEach(c => m.set(`${c.workload_id}::${c.model_id}`, c));
    return m;
  }, [cells]);
  const dailyBudget = budget || 25000;
  const scale = (v) => Math.max(0, Math.min(1, v / (dailyBudget * 2)));
  const cellFor = (v, meets) => {
    if (!meets) return "rgba(148, 163, 184, 0.15)"; // dim slate for below-quality
    const c = scale(v);
    if (c < 0.15) return `rgba(16, 185, 129, ${0.35 + c * 2})`;      // emerald
    if (c < 0.45) return `rgba(56, 189, 248, ${0.35 + (c - 0.15) * 1.5})`;   // sky
    if (c < 0.85) return `rgba(245, 158, 11, ${0.35 + (c - 0.45) * 1.2})`;   // amber
    return `rgba(244, 63, 94, ${0.35 + Math.min(0.55, (c - 0.85) * 2.5)})`;   // rose
  };
  return (
    <div className="w-full overflow-x-auto">
      <div className="min-w-[820px]">
        <div className="grid" style={{ gridTemplateColumns: `160px repeat(${models.length}, minmax(58px, 1fr))` }}>
          <div className="text-[10px] uppercase tracking-widest text-white/50 py-2">Workload \ Model</div>
          {models.map(m => (
            <div key={m.id} className="text-[9px] uppercase tracking-widest text-white/50 py-2 text-center"
                 title={`${m.name} · ${m.provider}`}>
              <div className="truncate">{m.name.replace(/Claude |Gemini /g, "")}</div>
              <div className="text-[8px] text-white/35">{m.tier}</div>
            </div>
          ))}
        </div>
        {workloads.map(w => {
          const h = hueFor(w.hue);
          return (
            <div key={w.id} className="grid items-center gap-0.5"
                 style={{ gridTemplateColumns: `160px repeat(${models.length}, minmax(58px, 1fr))` }}>
              <div className="flex items-center gap-2 py-1">
                <span className="inline-block w-2 h-2 rounded-full" style={{ background: h.hue }} />
                <span className={`text-[11px] font-semibold ${h.text} truncate`}>{w.name}</span>
              </div>
              {models.map(m => {
                const cell = byKey.get(`${w.id}::${m.id}`);
                if (!cell) return <div key={m.id} className="h-12" />;
                const isActive = activeWorkloadId === w.id && activeModelId === m.id;
                const meetsQ = cell.meets_quality;
                return (
                  <button key={m.id}
                    className={`h-12 relative text-[10px] font-semibold tabular-nums text-white/90 rounded transition
                      ${isActive ? "ring-2 ring-white" : "ring-1 ring-white/5 hover:ring-white/40"}
                      ${!meetsQ ? "opacity-70" : ""}`}
                    style={{ background: cellFor(cell.monthly_usd, meetsQ) }}
                    title={`${w.name} × ${m.name} = ${fmtUSDlong(cell.monthly_usd)}/mo${meetsQ ? "" : " (below quality floor)"}`}
                    onClick={() => onPick && onPick(w.id, m.id)}>
                    <div>{fmtUSD(cell.monthly_usd, 0).replace("$", "")}</div>
                    <div className="text-[8px] text-white/60">q{cell.quality}</div>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>
      <div className="text-[10px] text-white/40 mt-2 flex items-center gap-3">
        <span>Cell shade = monthly cost (green low → red high). Dim cells = model below workload's quality floor. Click any cell to snap the studio.</span>
      </div>
    </div>
  );
}

// ── Tenant explorer (bars) ────────────────────────────────────────────────
function TenantBars({ tenants, top = 14 }) {
  if (!tenants || tenants.length === 0) return <div className="text-white/40 text-sm">No tenants yet.</div>;
  const sample = tenants.slice(0, top);
  const max = Math.max(...sample.map(t => t.monthly_usd));
  return (
    <div className="space-y-1.5">
      {sample.map((t) => (
        <div key={t.tenant_id} className="flex items-center gap-3">
          <div className="w-40 text-[11px] text-white/85 truncate flex items-center gap-2">
            <Building2 className="w-3 h-3 text-white/40 shrink-0" />
            <span className="truncate">{t.name}</span>
            {t.noisy && (
              <span className="text-[9px] uppercase tracking-widest bg-rose-500/15 text-rose-200 border border-rose-500/40 px-1 py-0.5 rounded shrink-0">
                noisy
              </span>
            )}
          </div>
          <div className="flex-1 min-w-0">
            <div className="h-1.5 rounded-full bg-white/5 overflow-hidden">
              <div className="h-full rounded-full"
                   style={{
                     width: `${(t.monthly_usd / max) * 100}%`,
                     background: t.noisy
                       ? "linear-gradient(90deg, #f59e0b 0%, #fb7185 100%)"
                       : "linear-gradient(90deg, #38bdf8 0%, #a78bfa 100%)",
                   }} />
            </div>
          </div>
          <div className="w-28 text-right text-[11px] font-mono text-white/80 tabular-nums shrink-0">
            {fmtUSDlong(t.monthly_usd, 0)}
          </div>
          <div className="w-14 text-right text-[10px] font-mono text-white/50 shrink-0 tabular-nums">
            {t.share_pct.toFixed(2)}%
          </div>
        </div>
      ))}
    </div>
  );
}

// ── Downgrade paths panel ────────────────────────────────────────────────
function DowngradePaths({ paths, budget, onPick }) {
  if (!paths || paths.length === 0) return null;
  return (
    <div className="space-y-2">
      {paths.map((p) => (
        <div key={p.model_id}
             className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ArrowDownRight className="w-3.5 h-3.5 text-sky-300" />
              <span className="text-[11px] uppercase tracking-widest text-white/70 font-semibold">{p.model_name}</span>
              <span className="text-[10px] text-white/50">q{p.quality}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[10px] text-white/50">alt monthly</span>
              <span className="text-xs font-mono text-white/85 tabular-nums">{fmtUSDlong(p.alt_monthly_usd, 0)}</span>
            </div>
          </div>
          {p.shift_to_cap_pct !== null && p.shift_to_cap_pct !== undefined && (
            <div className="text-[11px] text-emerald-200 mt-1.5">
              Shift <span className="font-bold tabular-nums">{p.shift_to_cap_pct.toFixed(0)}%</span> of traffic to bring blended monthly under cap.
            </div>
          )}
          <div className="mt-2 grid grid-cols-4 gap-1.5">
            {p.blends.map((b) => (
              <button key={b.shift_pct} onClick={() => onPick && onPick(p.model_id, b.shift_pct)}
                className={`rounded border px-2 py-1.5 text-left transition
                  ${b.headroom_pct >= 0
                    ? "border-emerald-500/30 bg-emerald-500/5 hover:bg-emerald-500/10"
                    : "border-rose-500/30 bg-rose-500/5 hover:bg-rose-500/10"}`}>
                <div className="text-[9px] uppercase tracking-widest text-white/50">shift {b.shift_pct}%</div>
                <div className="text-[11px] font-mono text-white/85 tabular-nums">{fmtUSDlong(b.blended_monthly_usd, 0)}</div>
                <div className={`text-[10px] font-mono tabular-nums ${b.headroom_pct >= 0 ? "text-emerald-300" : "text-rose-300"}`}>
                  hr {b.headroom_pct >= 0 ? "+" : ""}{b.headroom_pct.toFixed(1)}%
                </div>
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

// ═════════════════════════════════════════════════════════════════════════
// Main
// ═════════════════════════════════════════════════════════════════════════
export default function LedgerStudio() {
  const [defaultsCfg, setDefaultsCfg] = useState(null);
  const [workloads, setWorkloads] = useState([]);
  const [catalog, setCatalog] = useState([]);

  const [workloadId, setWorkloadId] = useState("dev_copilot");
  const [modelId, setModelId] = useState("opus-5");
  const [budget, setBudget] = useState(25000);
  const [growth, setGrowth] = useState(8.0);
  const [horizon, setHorizon] = useState(30);
  const [volume, setVolume] = useState(1.0);

  const [downgradeModelId, setDowngradeModelId] = useState("");
  const [downgradeShiftPct, setDowngradeShiftPct] = useState(40);

  const [forecast, setForecast] = useState(null);
  const [plan, setPlan] = useState(null);
  const [opt, setOpt] = useState(null);
  const [tenants, setTenants] = useState(null);
  const [matrix, setMatrix] = useState(null);
  const [compiled, setCompiled] = useState(null);
  const [markdown, setMarkdown] = useState("");
  const [activePick, setActivePick] = useState(null);
  const [busy, setBusy] = useState(false);
  const [copyState, setCopyState] = useState(null);

  const debounceRef = useRef(null);
  const initedRef = useRef(false);

  // Initial hydrate — one API call to /seed
  useEffect(() => {
    if (initedRef.current) return;
    initedRef.current = true;
    (async () => {
      try {
        const s = await ApiService.ledgerSeed();
        const seed = s.seed;
        setDefaultsCfg(seed.defaults);
        setWorkloads(seed.workloads);
        setCatalog(seed.catalog);
        setWorkloadId(seed.workload_id);
        setModelId(seed.model_id);
        setBudget(seed.monthly_budget_usd);
        setForecast(seed.forecast);
        setPlan(seed.plan);
        setOpt(seed.optimize);
        setTenants(seed.tenants);
        setMatrix(seed.matrix);
        setCompiled(seed.compiled);
        setMarkdown(seed.markdown);
        // Prime the downgrade fields from balanced pick
        const balanced = seed.optimize?.picks?.balanced;
        if (balanced && balanced.model_id !== seed.model_id) {
          setDowngradeModelId(balanced.model_id);
          setDowngradeShiftPct(40);
        }
      } catch (e) {
        console.error("ledger seed failed", e);
      }
    })();
  }, []);

  const runAll = useCallback(async () => {
    setBusy(true);
    try {
      const common = {
        workload_id: workloadId,
        model_id: modelId,
        monthly_budget_usd: budget,
        growth_pct_per_month: growth,
        horizon_days: horizon,
        volume_multiplier: volume,
      };
      const [f, p, o, t, cp] = await Promise.all([
        ApiService.ledgerForecast(common),
        ApiService.ledgerPlan(common),
        ApiService.ledgerOptimize({
          workload_id: workloadId,
          monthly_budget_usd: budget,
          growth_pct_per_month: growth,
          horizon_days: horizon,
          volume_multiplier: volume,
        }),
        ApiService.ledgerTenants(common),
        ApiService.ledgerCompile({
          ...common,
          downgrade_model_id: downgradeModelId || null,
          downgrade_shift_pct: downgradeModelId ? downgradeShiftPct : 0,
        }),
      ]);
      setForecast(f.forecast);
      setPlan(p.plan);
      setOpt(o.optimize);
      setTenants(t.tenants);
      setCompiled(cp.compiled);
      setMarkdown(cp.markdown);
    } catch (e) {
      console.error("ledger runAll failed", e);
    } finally {
      setBusy(false);
    }
  }, [workloadId, modelId, budget, growth, horizon, volume, downgradeModelId, downgradeShiftPct]);

  // Debounced re-run whenever any control changes (after seed lands)
  useEffect(() => {
    if (!defaultsCfg) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => { runAll(); }, 240);
    return () => debounceRef.current && clearTimeout(debounceRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workloadId, modelId, budget, growth, horizon, volume, downgradeModelId, downgradeShiftPct]);

  // Re-fetch matrix only when growth / horizon / volume change
  useEffect(() => {
    if (!defaultsCfg) return;
    (async () => {
      try {
        const m = await ApiService.ledgerMatrix({
          growth_pct_per_month: growth,
          horizon_days: horizon,
          volume_multiplier: volume,
        });
        setMatrix(m.matrix);
      } catch (e) {
        console.error("ledger matrix failed", e);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [growth, horizon, volume]);

  const currentWorkload = useMemo(
    () => workloads.find(w => w.id === workloadId),
    [workloads, workloadId]
  );
  const currentModel = useMemo(
    () => catalog.find(m => m.id === modelId),
    [catalog, modelId]
  );
  const activeHue = hueFor(currentWorkload?.hue || "amber");

  const applyPick = useCallback((kind) => {
    const pick = opt?.picks?.[kind];
    if (!pick) return;
    setModelId(pick.model_id);
    setActivePick(kind);
    // If picking away from an over-cap model, clear downgrade blend
    setDowngradeModelId("");
    setDowngradeShiftPct(40);
  }, [opt]);

  const snapTo = useCallback((wId, mId) => {
    setWorkloadId(wId);
    setModelId(mId);
    setActivePick(null);
  }, []);

  const copy = useCallback(async (text, key) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopyState(key);
      setTimeout(() => setCopyState(null), 1400);
    } catch (e) {
      console.warn("clipboard failed", e);
    }
  }, []);

  const download = useCallback((filename, text, mime = "text/markdown") => {
    const blob = new Blob([text], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.click();
    URL.revokeObjectURL(url);
  }, []);

  const headroomPct = forecast?.budget?.headroom_pct;
  const band = forecast?.budget?.band || "green";
  const bandStyle = BAND_STYLE[band] || BAND_STYLE.green;
  const monthly = forecast?.runrate?.monthly_usd || 0;
  const projected12mo = forecast?.projected?.["12mo_usd"] || 0;
  const daysToExhaust = forecast?.budget?.days_to_exhaust;
  const ringPct = headroomPct === null || headroomPct === undefined
    ? 100
    : Math.max(0, Math.min(100, headroomPct));
  const ringHue = band === "red" ? "#fb7185" : band === "amber" ? "#f59e0b" : "#34d399";

  return (
    <div className="w-full space-y-4">
      {/* ─── Hero ────────────────────────────────────────────────────── */}
      <Card className="border-white/10 overflow-hidden">
        <div className={`bg-gradient-to-br ${activeHue.gradient} p-5`}>
          <div className="flex items-center justify-between mb-4">
            <div>
              <div className="flex items-center gap-2">
                <Wallet className="w-4 h-4 text-white/70" />
                <span className="text-[10px] uppercase tracking-widest text-white/60">Studio</span>
                <span className="text-[10px] uppercase tracking-widest text-white/40">·</span>
                <span className="text-[10px] uppercase tracking-widest text-white/60">Multi-workload cost forecast & budget guard</span>
                <span className="text-[9px] uppercase tracking-widest bg-gradient-to-r from-amber-500 via-orange-500 to-rose-500 text-white px-1.5 py-0.5 rounded ml-1">new</span>
              </div>
              <h2 className="text-white text-2xl font-bold tracking-tight mt-1">
                Ledger <span className="text-white/50 text-lg font-medium">— know the bill before it's the news</span>
              </h2>
              <p className="text-white/60 text-sm mt-1 max-w-3xl">
                Simulate any workload against any model. Forecast monthly / annual spend, pin a budget
                cap, see the downgrade path that keeps you under it, and ship a JSON config
                a middleware can enforce byte-for-byte.
              </p>
            </div>
            <div className="flex items-center gap-3">
              <ScoreRing pct={ringPct} hue={ringHue} subLabel={band === "red" ? "over cap" : "headroom"}
                label={`${headroomPct === null || headroomPct === undefined ? "—" : (headroomPct >= 0 ? "" : "") + headroomPct.toFixed(0) + "%"}`} />
              <div className="flex flex-col gap-1">
                <span className={`inline-flex items-center gap-1.5 px-2 py-1 rounded text-[10px] uppercase tracking-widest font-semibold border ${bandStyle.border} ${bandStyle.bg} ${bandStyle.text} w-fit`}>
                  <Activity className="w-3 h-3" />
                  {bandStyle.label} band
                </span>
                {daysToExhaust !== null && daysToExhaust !== undefined && (
                  <span className="text-[10px] text-white/70">
                    <span className="tabular-nums font-mono">{daysToExhaust.toFixed(1)}</span> days to exhaust @ current burn
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <StatTile icon={DollarSign} label="Monthly cost"
              value={fmtUSDlong(monthly, 0)}
              hint={`vs $${(budget || 0).toLocaleString()} cap`}
              hue={band === "red" ? "text-rose-200" : "text-amber-200"} />
            <StatTile icon={TrendingUp} label="12-month projection"
              value={fmtUSDlong(projected12mo, 0)}
              hint={`growth ${growth}%/mo compounded`}
              hue="text-fuchsia-200" />
            <StatTile icon={Percent} label="Headroom"
              value={headroomPct === null || headroomPct === undefined ? "—" : `${headroomPct.toFixed(1)}%`}
              hint={forecast?.confidence ? `daily p90 ${fmtUSDlong(forecast.confidence.p90_daily_usd, 0)}` : ""}
              hue={ringHue === "#fb7185" ? "text-rose-200" : ringHue === "#f59e0b" ? "text-amber-200" : "text-emerald-200"} />
            <StatTile icon={Zap} label="Peak concurrency"
              value={`${forecast?.totals?.peak_concurrency ?? 0} rps`}
              hint={currentModel ? `${currentModel.median_latency_ms} ms median` : ""}
              hue="text-sky-200" />
          </div>
        </div>
      </Card>

      {/* ─── Recommendations ─────────────────────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <CardTitle className="text-white text-base flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-fuchsia-300" />
              Three shippable picks
              <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1">
                @ ${(budget || 0).toLocaleString()} cap · quality floor {currentWorkload?.quality_floor ?? "—"}
              </span>
            </CardTitle>
            <div className="text-[10px] text-white/50">
              {opt?.eligible_count ?? "—"} of {opt?.total_count ?? "—"} models pass the quality floor
            </div>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {["conservative", "balanced", "aggressive"].map((kind) => (
            <RecCard key={kind} kind={kind}
              pick={opt?.picks?.[kind]}
              active={activePick === kind}
              budget={budget}
              onClick={() => applyPick(kind)} />
          ))}
        </CardContent>
      </Card>

      {/* ─── Config panel ────────────────────────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <CardTitle className="text-white text-base flex items-center gap-2">
            <Cog className="w-4 h-4 text-white/60" />
            Configuration
            {busy && (
              <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1 animate-pulse">
                running…
              </span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <Label className="text-[10px] uppercase tracking-widest text-white/50 mb-2 block">Workload</Label>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-2">
              {workloads.map(w => (
                <WorkloadCard key={w.id} workload={w}
                  active={workloadId === w.id}
                  onClick={() => setWorkloadId(w.id)} />
              ))}
            </div>
          </div>

          <div>
            <Label className="text-[10px] uppercase tracking-widest text-white/50 mb-2 block">Model</Label>
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-1.5">
              {catalog.map(m => (
                <ModelChip key={m.id} model={m}
                  active={modelId === m.id}
                  disabled={currentWorkload && m.quality < currentWorkload.quality_floor}
                  onClick={() => currentWorkload && m.quality >= currentWorkload.quality_floor && setModelId(m.id)} />
              ))}
            </div>
            {currentWorkload && (
              <div className="text-[10px] text-white/40 mt-2">
                Dim chips fall below this workload's quality floor ({currentWorkload.quality_floor}).
              </div>
            )}
          </div>

          <Separator className="bg-white/10" />

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <Label className="text-[10px] uppercase tracking-widest text-white/50 mb-1 block">Monthly budget (USD)</Label>
              <Input value={budget}
                onChange={(e) => setBudget(Math.max(100, parseInt(e.target.value.replace(/[^0-9]/g, "") || "0", 10)))}
                className="bg-white/[0.03] border-white/10 text-white h-9" />
            </div>
            <div>
              <Label className="text-[10px] uppercase tracking-widest text-white/50 mb-1 flex items-center justify-between">
                <span>Growth</span>
                <span className="text-white/70 font-mono tabular-nums">{growth.toFixed(1)}%/mo</span>
              </Label>
              <Slider value={[growth]} onValueChange={([v]) => setGrowth(v)}
                min={0} max={30} step={0.5} />
            </div>
            <div>
              <Label className="text-[10px] uppercase tracking-widest text-white/50 mb-1 flex items-center justify-between">
                <span>Horizon</span>
                <span className="text-white/70 font-mono tabular-nums">{horizon} days</span>
              </Label>
              <Slider value={[horizon]} onValueChange={([v]) => setHorizon(v)}
                min={7} max={90} step={1} />
            </div>
            <div>
              <Label className="text-[10px] uppercase tracking-widest text-white/50 mb-1 flex items-center justify-between">
                <span>Volume</span>
                <span className="text-white/70 font-mono tabular-nums">{volume.toFixed(2)}×</span>
              </Label>
              <Slider value={[volume]} onValueChange={([v]) => setVolume(v)}
                min={0.25} max={4.0} step={0.05} />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* ─── Forecast chart ─────────────────────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <CardTitle className="text-white text-base flex items-center gap-2">
              <BadgeDollarSign className="w-4 h-4 text-amber-300" />
              Daily cost forecast
              <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1">
                {horizon}-day horizon
              </span>
            </CardTitle>
            <div className="flex items-center gap-3 text-[11px] text-white/60">
              <span>Daily p50 <span className="font-mono text-white/85 tabular-nums">{fmtUSDlong(forecast?.confidence?.p50_daily_usd ?? 0, 0)}</span></span>
              <span>p90 <span className="font-mono text-white/85 tabular-nums">{fmtUSDlong(forecast?.confidence?.p90_daily_usd ?? 0, 0)}</span></span>
              <span>p99 <span className="font-mono text-white/85 tabular-nums">{fmtUSDlong(forecast?.confidence?.p99_daily_usd ?? 0, 0)}</span></span>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <DailyCostChart days={forecast?.days || []} budget={budget} hue={activeHue.hue} />
        </CardContent>
      </Card>

      {/* ─── Budget plan / downgrade paths ─────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <CardTitle className="text-white text-base flex items-center gap-2">
              <ShieldAlert className={`w-4 h-4 ${band === "red" ? "text-rose-300" : band === "amber" ? "text-amber-300" : "text-emerald-300"}`} />
              Budget plan
              <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1">
                {plan?.over_budget_by_usd ? `over cap by ${fmtUSDlong(plan.over_budget_by_usd, 0)}` : "under cap"}
              </span>
            </CardTitle>
            <div className="text-[10px] text-white/50">
              Click a shift chip to lock a downgrade blend into the compiled config.
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <DowngradePaths paths={plan?.downgrade_paths || []} budget={budget}
            onPick={(mId, pct) => { setDowngradeModelId(mId); setDowngradeShiftPct(pct); }} />
          {downgradeModelId && (
            <div className="mt-3 flex items-center gap-2 text-[11px] text-white/60">
              <ClipboardCheck className="w-3.5 h-3.5 text-emerald-300" />
              Downgrade blend locked: <span className="font-semibold text-white/85">{catalog.find(m => m.id === downgradeModelId)?.name}</span> @ <span className="font-mono tabular-nums">{downgradeShiftPct}%</span>
              <button className="text-[10px] uppercase tracking-widest text-white/50 hover:text-white/80 underline ml-2"
                onClick={() => setDowngradeModelId("")}>
                clear
              </button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* ─── Comparison matrix ──────────────────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <CardTitle className="text-white text-base flex items-center gap-2">
            <Coins className="w-4 h-4 text-sky-300" />
            Workload × model cost heatmap
            <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1">
              {matrix ? `${matrix.workloads.length}×${matrix.models.length} = ${matrix.cells.length} cells` : ""}
            </span>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <CostHeatmap matrix={matrix} activeWorkloadId={workloadId} activeModelId={modelId}
            budget={budget} onPick={snapTo} />
        </CardContent>
      </Card>

      {/* ─── Tenant guard ───────────────────────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <CardTitle className="text-white text-base flex items-center gap-2">
              <Users className="w-4 h-4 text-violet-300" />
              Tenant guard
              <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1">
                {tenants?.tenant_count ?? "—"} tenants ·
                {tenants?.noisy_tenants?.length ?? 0} noisy neighbor{(tenants?.noisy_tenants?.length ?? 0) === 1 ? "" : "s"}
              </span>
            </CardTitle>
            <div className="text-[10px] text-white/50">
              {tenants?.reallocation_moves_usd
                ? `Fair-share would reallocate ${fmtUSDlong(tenants.reallocation_moves_usd, 0)}/mo`
                : "No fair-share reallocation needed"}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <TenantBars tenants={tenants?.tenants || []} />
        </CardContent>
      </Card>

      {/* ─── Compiled ledger ───────────────────────────────────────── */}
      <Card className="bg-white/[0.02] border-white/10">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <CardTitle className="text-white text-base flex items-center gap-2">
              <Fingerprint className="w-4 h-4 text-emerald-300" />
              Compiled ledger
              <span className="text-[10px] uppercase tracking-widest text-white/40 ml-1 font-mono">
                {compiled?.ledger_id || "—"}
              </span>
            </CardTitle>
            <div className="flex items-center gap-1.5">
              <Button size="sm" variant="ghost"
                className="h-7 gap-1.5 text-[11px] text-white/70 hover:text-white hover:bg-white/[0.05]"
                onClick={() => compiled && copy(JSON.stringify(compiled, null, 2), "json")}>
                {copyState === "json" ? <ClipboardCheck className="w-3.5 h-3.5 text-emerald-300" /> : <Copy className="w-3.5 h-3.5" />}
                Copy JSON
              </Button>
              <Button size="sm" variant="ghost"
                className="h-7 gap-1.5 text-[11px] text-white/70 hover:text-white hover:bg-white/[0.05]"
                onClick={() => markdown && copy(markdown, "md")}>
                {copyState === "md" ? <ClipboardCheck className="w-3.5 h-3.5 text-emerald-300" /> : <Copy className="w-3.5 h-3.5" />}
                Copy MD
              </Button>
              <Button size="sm" variant="ghost"
                className="h-7 gap-1.5 text-[11px] text-white/70 hover:text-white hover:bg-white/[0.05]"
                onClick={() => compiled && download(`ledger-${compiled.ledger_id}.json`,
                                                     JSON.stringify(compiled, null, 2), "application/json")}>
                <Download className="w-3.5 h-3.5" />
                Download
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {compiled && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-5 gap-2">
                {compiled.pipeline.map((s, i) => (
                  <div key={i}
                    className="rounded border border-white/10 bg-white/[0.03] px-2.5 py-2">
                    <div className="text-[9px] uppercase tracking-widest text-white/50 flex items-center gap-1">
                      <span className="tabular-nums">{i + 1}</span>
                      <ChevronRight className="w-3 h-3 text-white/30" />
                      <span className="text-white/70">{s.step}</span>
                    </div>
                    <div className="text-[11px] text-white/80 mt-0.5 leading-tight">{s.detail}</div>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
                <StatTile icon={DollarSign} label="Monthly (blended)"
                  value={fmtUSDlong(compiled.expected.monthly_usd, 0)}
                  hue={compiled.expected.over_budget ? "text-rose-200" : "text-amber-200"} />
                <StatTile icon={TrendingUp} label="Annual"
                  value={fmtUSDlong(compiled.expected.annual_usd, 0)}
                  hue="text-fuchsia-200" />
                <StatTile icon={Percent} label="Headroom"
                  value={`${compiled.expected.headroom_pct.toFixed(1)}%`}
                  hue={compiled.expected.over_budget ? "text-rose-200" : "text-emerald-200"} />
                <StatTile icon={Zap} label="Peak conc."
                  value={`${compiled.expected.peak_concurrency} rps`}
                  hue="text-sky-200" />
                <StatTile icon={Timer} label="Daily p90"
                  value={fmtUSDlong(compiled.expected.daily_usd_p90, 0)}
                  hue="text-white/85" />
                <StatTile icon={Gauge} label="Growth"
                  value={`${compiled.growth_pct_per_month}%/mo`}
                  hue="text-white/85" />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                <div className="rounded-lg border border-white/10 bg-black/30 p-3">
                  <div className="text-[10px] uppercase tracking-widest text-white/50 mb-2">JSON config</div>
                  <ScrollArea className="h-56">
                    <pre className="text-[10.5px] font-mono text-white/85 whitespace-pre-wrap leading-snug">
                      {JSON.stringify(compiled, null, 2)}
                    </pre>
                  </ScrollArea>
                </div>
                <div className="rounded-lg border border-white/10 bg-black/30 p-3">
                  <div className="text-[10px] uppercase tracking-widest text-white/50 mb-2">Markdown runbook</div>
                  <ScrollArea className="h-56">
                    <pre className="text-[10.5px] font-mono text-white/85 whitespace-pre-wrap leading-snug">
                      {markdown}
                    </pre>
                  </ScrollArea>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
