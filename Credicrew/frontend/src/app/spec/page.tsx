'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState, useRef, type CSSProperties } from 'react';

import { candidates as CANDIDATES } from '@/data/candidates';
import {
  audit,
  LENS_HEX,
  LENS_LABEL,
  LENS_ORDER,
  TIER_HEX,
  TIER_LABEL,
  SPEC_SEEDS,
  ringDashPair,
  severityHex,
  severityLabel,
  type LensKey,
  type Severity,
  type SpecAudit,
  type SpecInput,
  type Tier,
} from '@/lib/spec';

// ─────────── helpers ───────────

function copyToClipboard(s: string): Promise<void> {
  if (typeof navigator !== 'undefined' && navigator.clipboard) {
    return navigator.clipboard.writeText(s);
  }
  return new Promise((res) => {
    const ta = document.createElement('textarea');
    ta.value = s;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    ta.remove();
    res();
  });
}

function downloadFile(name: string, content: string, mime = 'text/markdown'): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

const EMPTY_INPUT: SpecInput = {
  title: '',
  body: '',
  mustHaves: [],
  niceToHaves: [],
  seniority: 'mid',
  location: 'bengaluru',
  compMinLPA: null,
  compMaxLPA: null,
  candidates: [],
};

const SENIORITIES: Array<{ v: string; label: string }> = [
  { v: 'intern', label: 'Intern' },
  { v: 'junior', label: 'Junior' },
  { v: 'mid',    label: 'Mid' },
  { v: 'senior', label: 'Senior' },
  { v: 'lead',   label: 'Lead' },
  { v: 'staff',  label: 'Staff' },
  { v: 'principal', label: 'Principal' },
];

const LOCATIONS: Array<{ v: string; label: string }> = [
  { v: 'bengaluru', label: 'Bengaluru' },
  { v: 'mumbai',    label: 'Mumbai' },
  { v: 'delhi',     label: 'Delhi' },
  { v: 'hyderabad', label: 'Hyderabad' },
  { v: 'chennai',   label: 'Chennai' },
  { v: 'pune',      label: 'Pune' },
  { v: 'gurgaon',   label: 'Gurgaon' },
  { v: 'noida',     label: 'Noida' },
  { v: 'remote',    label: 'Remote' },
  { v: 'hybrid',    label: 'Hybrid' },
];

// ─────────── atoms ───────────

function ScoreRing({
  score,
  tierHex,
  size = 148,
  stroke = 10,
  label = 'health',
}: {
  score: number; tierHex: string; size?: number; stroke?: number; label?: string;
}) {
  const r = (size - stroke) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const { dashArray, dashOffset } = ringDashPair(score, r);
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={stroke} />
        <circle
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke={tierHex}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={dashArray}
          strokeDashoffset={dashOffset}
          style={{
            filter: `drop-shadow(0 0 12px ${tierHex}70)`,
            transition: 'stroke-dashoffset .6s ease, stroke .6s ease',
          }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center">
        <div className="text-center">
          <div className="text-4xl font-semibold text-white leading-none tabular-nums">{score}</div>
          <div className="mt-2 text-[10px] uppercase tracking-[0.22em] text-white/60">{label}</div>
        </div>
      </div>
    </div>
  );
}

function TierBadge({ tier }: { tier: Tier }) {
  const hex = TIER_HEX[tier];
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-semibold uppercase tracking-widest"
      style={{ color: hex, background: `${hex}18`, border: `1px solid ${hex}55` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: hex, boxShadow: `0 0 8px ${hex}` }} />
      {TIER_LABEL[tier]}
    </span>
  );
}

function SevPill({ sev }: { sev: Severity }) {
  const hex = severityHex(sev);
  return (
    <span
      className="rounded-md px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider"
      style={{ color: hex, background: `${hex}18`, border: `1px solid ${hex}44` }}
    >
      {severityLabel(sev)}
    </span>
  );
}

function KpiTile({ label, value, sub, accent = '#818cf8' }: {
  label: string; value: string; sub?: string; accent?: string;
}) {
  const style: CSSProperties = {
    background: `linear-gradient(140deg, ${accent}18 0%, transparent 60%), rgba(255,255,255,0.02)`,
    borderColor: `${accent}45`,
  };
  return (
    <div className="rounded-2xl border p-4" style={style}>
      <div className="text-[10px] uppercase tracking-widest text-white/60">{label}</div>
      <div className="mt-1 text-2xl font-semibold text-white leading-tight tabular-nums">{value}</div>
      {sub && <div className="mt-1 text-xs text-white/60">{sub}</div>}
    </div>
  );
}

// ─────────── lens card ───────────

function LensCard({
  lensKey, score, weight, signals, extra,
}: {
  lensKey: LensKey;
  score: number;
  weight: number;
  signals: Array<{ severity: Severity; label: string; detail: string }>;
  extra?: React.ReactNode;
}) {
  const hex = LENS_HEX[lensKey];
  const bar = `${Math.max(2, score)}%`;
  const health =
    score >= 85 ? '#10b981' :
    score >= 70 ? '#38bdf8' :
    score >= 50 ? '#f59e0b' : '#f43f5e';
  const contribution = Math.round(score * weight * 10) / 10;
  return (
    <div
      className="rounded-2xl border p-4"
      style={{
        borderColor: `${hex}30`,
        background: `linear-gradient(155deg, ${hex}0d 0%, transparent 60%), rgba(255,255,255,0.02)`,
      }}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full" style={{ background: hex, boxShadow: `0 0 6px ${hex}` }} />
            <div className="text-[13px] font-semibold text-white">{LENS_LABEL[lensKey]}</div>
          </div>
          <div className="mt-0.5 text-[10px] uppercase tracking-widest text-white/50">
            weight {Math.round(weight * 100)}% · contributes {contribution}pt
          </div>
        </div>
        <div className="text-right">
          <div className="text-2xl font-semibold tabular-nums" style={{ color: health }}>{score}</div>
          <div className="text-[9px] uppercase tracking-widest text-white/40">score</div>
        </div>
      </div>
      <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-white/5">
        <div className="h-full rounded-full transition-all" style={{ width: bar, background: `linear-gradient(90deg, ${health}, ${health}80)` }} />
      </div>
      {extra && <div className="mt-3">{extra}</div>}
      {signals.length > 0 && (
        <div className="mt-3 space-y-1.5">
          {signals.slice(0, 3).map((s, i) => (
            <div key={i} className="flex items-start gap-2 rounded-lg bg-white/[0.02] p-2">
              <SevPill sev={s.severity} />
              <div>
                <div className="text-[11px] text-white/85">{s.label}</div>
                <div className="text-[10px] text-white/50">{s.detail}</div>
              </div>
            </div>
          ))}
          {signals.length > 3 && (
            <div className="pt-0.5 text-[10px] text-white/50">
              +{signals.length - 3} more signal{signals.length - 3 === 1 ? '' : 's'} in the full stream below.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ─────────── chip editor ───────────

function ChipEditor({ label, values, onChange, accent, placeholder }: {
  label: string;
  values: string[];
  onChange: (next: string[]) => void;
  accent: string;
  placeholder: string;
}) {
  const [draft, setDraft] = useState('');
  const commit = () => {
    const parts = draft.split(/[,]/).map(p => p.trim()).filter(Boolean);
    if (parts.length) onChange([...values, ...parts.filter(p => !values.includes(p))]);
    setDraft('');
  };
  const remove = (v: string) => onChange(values.filter(x => x !== v));
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between">
        <label className="text-[10px] uppercase tracking-widest text-white/60">{label}</label>
        <span className="text-[10px] text-white/40">{values.length}</span>
      </div>
      <div className="flex flex-wrap gap-1.5 rounded-lg border border-white/10 bg-black/20 p-2">
        {values.map(v => (
          <span
            key={v}
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px]"
            style={{ color: accent, background: `${accent}15`, border: `1px solid ${accent}40` }}
          >
            {v}
            <button
              type="button"
              className="rounded px-1 text-white/50 hover:bg-white/10 hover:text-white"
              onClick={() => remove(v)}
              aria-label={`Remove ${v}`}
            >
              ×
            </button>
          </span>
        ))}
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); commit(); }
            else if (e.key === 'Backspace' && !draft && values.length) remove(values[values.length - 1]);
          }}
          onBlur={commit}
          placeholder={placeholder}
          className="flex-1 min-w-[100px] bg-transparent text-[12px] text-white placeholder:text-white/30 outline-none"
        />
      </div>
    </div>
  );
}

// ─────────── highlighted body view ───────────

function HighlightedBody({
  body, hits, activeIndex, onHover,
}: {
  body: string;
  hits: Array<{ start: number; end: number; severity: Severity; label: string; lens: LensKey; detail: string }>;
  activeIndex: number | null;
  onHover: (i: number | null) => void;
}) {
  if (!body) return <div className="p-4 text-xs text-white/40">Draft is empty. Paste in a JD or pick a seed to get started.</div>;
  const sorted = [...hits].sort((a, b) => a.start - b.start).filter((h, i, arr) => {
    if (i === 0) return true;
    return h.start >= arr[i - 1].end;
  });
  if (sorted.length === 0) {
    return (
      <pre className="whitespace-pre-wrap break-words font-sans text-[12px] leading-relaxed text-white/70 p-4">
        {body}
      </pre>
    );
  }
  const nodes: React.ReactNode[] = [];
  let cursor = 0;
  sorted.forEach((h, i) => {
    if (h.start > cursor) nodes.push(<span key={`t${i}`}>{body.slice(cursor, h.start)}</span>);
    const hex = severityHex(h.severity);
    const active = activeIndex === i;
    nodes.push(
      <span
        key={`h${i}`}
        onMouseEnter={() => onHover(i)}
        onMouseLeave={() => onHover(null)}
        className="cursor-help rounded px-0.5 transition-colors"
        style={{
          background: active ? `${hex}55` : `${hex}22`,
          color: active ? '#fff' : hex,
          borderBottom: `1.5px solid ${hex}`,
        }}
        title={`${h.label} — ${h.detail}`}
      >
        {body.slice(h.start, h.end)}
      </span>
    );
    cursor = h.end;
  });
  if (cursor < body.length) nodes.push(<span key="tail">{body.slice(cursor)}</span>);
  return (
    <div className="p-4">
      <pre className="whitespace-pre-wrap break-words font-sans text-[12px] leading-relaxed text-white/70">
        {nodes}
      </pre>
    </div>
  );
}

// ─────────── diff view ───────────

function DiffView({ before, after }: { before: string; after: string }) {
  const [tab, setTab] = useState<'after' | 'before'>('after');
  return (
    <div className="rounded-2xl border border-white/10 bg-black/20">
      <div className="flex items-center gap-1 border-b border-white/10 p-2">
        <button
          type="button"
          onClick={() => setTab('after')}
          className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
            tab === 'after' ? 'bg-emerald-400/15 text-emerald-300' : 'text-white/50 hover:bg-white/5 hover:text-white/80'
          }`}
        >
          After rewrite
        </button>
        <button
          type="button"
          onClick={() => setTab('before')}
          className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
            tab === 'before' ? 'bg-rose-400/15 text-rose-300' : 'text-white/50 hover:bg-white/5 hover:text-white/80'
          }`}
        >
          Before
        </button>
        <div className="ml-auto text-[10px] text-white/40">
          Δ {after.length - before.length >= 0 ? '+' : ''}{after.length - before.length} chars
        </div>
      </div>
      <pre className="max-h-[420px] overflow-auto whitespace-pre-wrap break-words p-4 font-sans text-[12px] leading-relaxed text-white/80">
        {tab === 'after' ? after : before}
      </pre>
    </div>
  );
}

// ─────────── funnel row ───────────

function FunnelStrip({ funnel, projected, current }: {
  funnel: SpecAudit['funnel']; projected: number; current: number;
}) {
  const delta = projected - current;
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">
      <KpiTile
        label="Days-to-hire"
        value={funnel.days_to_hire >= 180 ? '180+' : String(funnel.days_to_hire)}
        sub={`with ${funnel.tam_in_pool} in-pool`}
        accent="#10b981"
      />
      <KpiTile
        label="Applicants / wk"
        value={`${funnel.expected_applicants_week}`}
        sub={`${funnel.apply_rate}% apply-rate`}
        accent="#38bdf8"
      />
      <KpiTile
        label="Onsites / wk"
        value={`${funnel.expected_onsites_week}`}
        sub={`${funnel.screen_pass_pct}% screen · ${funnel.interview_pass_pct}% onsite`}
        accent="#a78bfa"
      />
      <KpiTile
        label="Hires / month"
        value={`${funnel.expected_hires_month}`}
        sub={`${funnel.accept_rate}% accept`}
        accent="#f472b6"
      />
      <KpiTile
        label="Views / day"
        value={`${funnel.views_per_day}`}
        sub="modeled from completeness"
        accent="#818cf8"
      />
      <KpiTile
        label="Post-rewrite"
        value={`${projected}`}
        sub={delta > 0 ? `+${delta} pts if you accept` : delta < 0 ? `${delta} pts` : 'already applied'}
        accent="#fbbf24"
      />
    </div>
  );
}

// ─────────── page ───────────

const STORAGE_KEY = 'credicrew:spec:draft:v1';

export default function SpecPage() {
  const [input, setInput] = useState<SpecInput>(EMPTY_INPUT);
  const [hydrated, setHydrated] = useState(false);
  const [activeHit, setActiveHit] = useState<number | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Load draft from localStorage (or seed a default) on mount.
  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as SpecInput;
        setInput({ ...EMPTY_INPUT, ...parsed, candidates: CANDIDATES });
      } else {
        setInput({ ...SPEC_SEEDS[1].input, candidates: CANDIDATES });
      }
    } catch {
      setInput({ ...SPEC_SEEDS[1].input, candidates: CANDIDATES });
    }
    setHydrated(true);
  }, []);

  // Persist on change (debounced).
  useEffect(() => {
    if (!hydrated) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      try {
        const persisted = { ...input, candidates: [] };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(persisted));
      } catch { /* ignore quota */ }
    }, 400);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [input, hydrated]);

  const report = useMemo<SpecAudit>(() => audit({ ...input, candidates: CANDIDATES }), [input]);

  const spanHits = useMemo(() => {
    const hits: Array<{ start: number; end: number; severity: Severity; label: string; lens: LensKey; detail: string }> = [];
    (report.lenses.inclusion.signals as Array<{ start?: number; end?: number; severity: Severity; label: string; detail: string }>).forEach(s => {
      if (typeof s.start === 'number' && typeof s.end === 'number') hits.push({ ...s, start: s.start, end: s.end, lens: 'inclusion' });
    });
    (report.lenses.impossibility.signals as Array<{ start?: number; end?: number; severity: Severity; label: string; detail: string }>).forEach(s => {
      if (typeof s.start === 'number' && typeof s.end === 'number') hits.push({ ...s, start: s.start, end: s.end, lens: 'impossibility' });
    });
    (report.lenses.fluff.signals as Array<{ start?: number; end?: number; severity: Severity; label: string; detail: string }>).forEach(s => {
      if (typeof s.start === 'number' && typeof s.end === 'number') hits.push({ ...s, start: s.start, end: s.end, lens: 'fluff' });
    });
    return hits;
  }, [report]);

  const flash = (key: string) => {
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(cur => cur === key ? null : cur), 1400);
  };

  const applyRewrite = () => {
    setInput(prev => ({ ...prev, body: report.rewrite.after }));
    flash('rewrite');
  };

  const loadSeed = (id: string) => {
    const seed = SPEC_SEEDS.find(s => s.id === id);
    if (!seed) return;
    setInput({ ...seed.input, candidates: CANDIDATES });
    flash('seed');
  };

  const exportMarkdown = () => {
    const md =
      `# ${input.title || 'Untitled role'}\n\n` +
      `> Spec Health: **${report.spec_score}/100** — ${report.tier_label}\n\n` +
      `${input.body}\n\n---\n\n` +
      `**Must-haves:** ${input.mustHaves.join(', ') || '—'}\n\n` +
      `**Nice-to-haves:** ${input.niceToHaves.join(', ') || '—'}\n\n` +
      `**Seniority:** ${input.seniority || '—'} · **Location:** ${input.location || '—'} · ` +
      `**Comp:** ${input.compMinLPA ?? '—'}L–${input.compMaxLPA ?? '—'}L\n`;
    downloadFile(`spec-${Date.now()}.md`, md);
    flash('export');
  };

  const copyReport = () => {
    const lines: string[] = [
      `# Spec audit — ${input.title || 'Untitled role'}`,
      ``,
      `**Composite:** ${report.spec_score}/100 — ${report.tier_label}`,
      `**Projected after rewrite:** ${report.projected_after_rewrite}/100`,
      `**Signals:** ${report.counts.critical} critical · ${report.counts.warn} warn · ${report.counts.info} info`,
      ``,
      `## Per-lens`,
    ];
    LENS_ORDER.forEach(k => {
      const l = report.lenses[k];
      lines.push(`- ${LENS_LABEL[k]}: **${l.score}** (weight ${Math.round(l.weight * 100)}%)`);
    });
    lines.push(``, `## Funnel forecast`);
    lines.push(`- Days-to-hire: ${report.funnel.days_to_hire}`);
    lines.push(`- Applicants/wk: ${report.funnel.expected_applicants_week}`);
    lines.push(`- Onsites/wk: ${report.funnel.expected_onsites_week}`);
    lines.push(`- Accept rate: ${report.funnel.accept_rate}%`);
    lines.push(`- Modeled pool: ${report.funnel.tam_in_pool}`);
    copyToClipboard(lines.join('\n'));
    flash('report');
  };

  return (
    <div className="min-h-screen bg-neutral-950 text-white">
      <div className="mx-auto max-w-7xl px-4 pb-24 pt-6">
        {/* Header */}
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="mb-1 flex items-center gap-2">
              <span className="text-[10px] uppercase tracking-[0.28em] text-white/40">Credicrew ·</span>
              <span
                className="rounded-full bg-gradient-to-r from-indigo-400 via-fuchsia-400 to-amber-300 bg-clip-text text-[10px] font-bold uppercase tracking-[0.28em] text-transparent"
              >
                Spec
              </span>
              <span className="rounded-full bg-white/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-widest text-white/70">new</span>
            </div>
            <h1 className="text-2xl font-semibold text-white">JD Pre-Flight Auditor</h1>
            <p className="mt-1 max-w-xl text-sm text-white/60">
              Eight lenses run against your draft: inclusive language, requirement bloat,
              impossible-experience asks, comp reality, readability, completeness, market TAM,
              and buzzword fluff. Fix the signals here — the rest of Credicrew fixes the funnel.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <ScoreRing score={report.spec_score} tierHex={report.tier_hex} />
            <div className="max-w-[220px]">
              <div className="mb-1"><TierBadge tier={report.tier} /></div>
              <div className="text-[11px] text-white/65">{report.tier_blurb}</div>
              <div className="mt-2 flex items-center gap-2 text-[11px]">
                <span className="text-white/50">post-rewrite:</span>
                <span className="font-semibold tabular-nums text-emerald-300">{report.projected_after_rewrite}/100</span>
              </div>
            </div>
          </div>
        </div>

        {/* Toolbar */}
        <div className="mb-5 flex flex-wrap items-center gap-2">
          <label className="text-[11px] text-white/50">Load seed:</label>
          <select
            className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1.5 text-[12px] text-white outline-none"
            onChange={(e) => e.target.value && loadSeed(e.target.value)}
            defaultValue=""
          >
            <option value="" disabled>Pick a JD…</option>
            {SPEC_SEEDS.map(s => (
              <option key={s.id} value={s.id}>{s.label} — {s.blurb}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={applyRewrite}
            className="ml-2 rounded-lg border border-emerald-400/40 bg-emerald-400/10 px-3 py-1.5 text-[12px] font-medium text-emerald-200 transition-colors hover:bg-emerald-400/20"
          >
            {copiedKey === 'rewrite' ? 'Applied ✓' : 'Apply rewrite to draft'}
          </button>
          <button
            type="button"
            onClick={copyReport}
            className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-[12px] text-white/85 transition-colors hover:bg-white/10"
          >
            {copiedKey === 'report' ? 'Copied ✓' : 'Copy audit report'}
          </button>
          <button
            type="button"
            onClick={exportMarkdown}
            className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-[12px] text-white/85 transition-colors hover:bg-white/10"
          >
            {copiedKey === 'export' ? 'Downloaded ✓' : 'Export Markdown'}
          </button>
          <button
            type="button"
            onClick={() => { setInput({ ...EMPTY_INPUT, candidates: CANDIDATES }); flash('reset'); }}
            className="ml-auto rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-[12px] text-white/70 transition-colors hover:bg-white/10 hover:text-white"
          >
            {copiedKey === 'reset' ? 'Cleared ✓' : 'Clear'}
          </button>
        </div>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
          {/* Left column — editor */}
          <div className="space-y-4">
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-4">
              <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-white/60">Title</label>
              <input
                value={input.title}
                onChange={(e) => setInput({ ...input, title: e.target.value })}
                placeholder="e.g. Senior Backend Engineer"
                className="w-full rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-sm text-white placeholder:text-white/30 outline-none focus:border-indigo-400/60"
              />
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-white/60">Seniority</label>
                  <select
                    value={input.seniority || 'mid'}
                    onChange={(e) => setInput({ ...input, seniority: e.target.value })}
                    className="w-full rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-sm text-white outline-none focus:border-indigo-400/60"
                  >
                    {SENIORITIES.map(s => <option key={s.v} value={s.v}>{s.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-white/60">Location model</label>
                  <select
                    value={input.location || 'bengaluru'}
                    onChange={(e) => setInput({ ...input, location: e.target.value })}
                    className="w-full rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-sm text-white outline-none focus:border-indigo-400/60"
                  >
                    {LOCATIONS.map(l => <option key={l.v} value={l.v}>{l.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-white/60">Comp min (LPA)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={input.compMinLPA ?? ''}
                    onChange={(e) => setInput({ ...input, compMinLPA: e.target.value === '' ? null : Number(e.target.value) })}
                    placeholder="e.g. 24"
                    className="w-full rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-sm text-white placeholder:text-white/30 outline-none focus:border-indigo-400/60"
                  />
                </div>
                <div>
                  <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-white/60">Comp max (LPA)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={input.compMaxLPA ?? ''}
                    onChange={(e) => setInput({ ...input, compMaxLPA: e.target.value === '' ? null : Number(e.target.value) })}
                    placeholder="e.g. 38"
                    className="w-full rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-sm text-white placeholder:text-white/30 outline-none focus:border-indigo-400/60"
                  />
                </div>
              </div>
              <div className="mt-4 space-y-3">
                <ChipEditor
                  label="Must-haves"
                  values={input.mustHaves}
                  onChange={(v) => setInput({ ...input, mustHaves: v })}
                  accent="#f43f5e"
                  placeholder="Type a skill, press Enter"
                />
                <ChipEditor
                  label="Nice-to-haves"
                  values={input.niceToHaves}
                  onChange={(v) => setInput({ ...input, niceToHaves: v })}
                  accent="#10b981"
                  placeholder="Type a skill, press Enter"
                />
              </div>
            </div>

            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-4">
              <div className="mb-2 flex items-center justify-between">
                <label className="text-[10px] uppercase tracking-widest text-white/60">JD body</label>
                <div className="text-[10px] text-white/40">
                  {input.body.split(/\s+/).filter(Boolean).length} words · grade{' '}
                  {(report.lenses.readability as { grade?: number }).grade ?? '—'}
                </div>
              </div>
              <textarea
                value={input.body}
                onChange={(e) => setInput({ ...input, body: e.target.value })}
                rows={16}
                placeholder="Paste your JD here…"
                className="w-full resize-y rounded-lg border border-white/10 bg-black/25 p-3 font-mono text-[12px] leading-relaxed text-white placeholder:text-white/30 outline-none focus:border-indigo-400/60"
              />
            </div>

            <div className="rounded-2xl border border-white/10 bg-white/[0.02]">
              <div className="border-b border-white/10 p-3">
                <div className="text-[10px] uppercase tracking-widest text-white/60">Highlighted body</div>
                <div className="text-[10px] text-white/40">Every biased term, impossible ask, and buzzword — inline.</div>
              </div>
              <div className="max-h-[280px] overflow-auto">
                <HighlightedBody body={input.body} hits={spanHits} activeIndex={activeHit} onHover={setActiveHit} />
              </div>
            </div>
          </div>

          {/* Right column — lenses + signals + rewrite + funnel */}
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {LENS_ORDER.map((k) => {
                const l = report.lenses[k];
                const lu = l as unknown as {
                  market?: { p25: number; p50: number; p75: number };
                  must_count?: number; nice_count?: number; healthy_floor?: number;
                  in_pool?: number;
                  grade?: number; stats?: { sentences: number; words: number };
                  present?: string[];
                };
                const extra = k === 'comp_reality' && lu.market ? (
                  <div className="rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-[11px] text-white/70">
                    market P25/P50/P75 · ₹{lu.market.p25}L / ₹{lu.market.p50}L / ₹{lu.market.p75}L
                  </div>
                ) : k === 'bloat' && typeof lu.must_count === 'number' ? (
                  <div className="rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-[11px] text-white/70">
                    {lu.must_count} must · {lu.nice_count ?? 0} nice · healthy ≤ {lu.healthy_floor ?? 6}
                  </div>
                ) : k === 'market_tam' && typeof lu.in_pool === 'number' ? (
                  <div className="rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-[11px] text-white/70">
                    ~{lu.in_pool} plausible candidates in the modeled pool
                  </div>
                ) : k === 'readability' && lu.grade && lu.stats ? (
                  <div className="rounded-lg bg-white/[0.03] px-2.5 py-1.5 text-[11px] text-white/70">
                    Grade {lu.grade} · {lu.stats.sentences} sentences · {lu.stats.words} words
                  </div>
                ) : k === 'completeness' && lu.present ? (
                  <div className="flex flex-wrap gap-1 text-[10px]">
                    {lu.present.map(p => (
                      <span key={p} className="rounded bg-emerald-400/10 px-1.5 py-0.5 text-emerald-300">✓ {p}</span>
                    ))}
                  </div>
                ) : null;
                return (
                  <LensCard
                    key={k}
                    lensKey={k}
                    score={l.score}
                    weight={l.weight}
                    signals={l.signals as Array<{ severity: Severity; label: string; detail: string }>}
                    extra={extra}
                  />
                );
              })}
            </div>

            <FunnelStrip
              funnel={report.funnel}
              projected={report.projected_after_rewrite}
              current={report.spec_score}
            />

            {/* Signals stream */}
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-4">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <div className="text-sm font-semibold text-white">Signals stream</div>
                  <div className="text-[11px] text-white/50">
                    Every warning from every lens, sorted most-severe first.
                  </div>
                </div>
                <div className="flex items-center gap-2 text-[10px]">
                  <span className="rounded-md bg-rose-400/15 px-1.5 py-0.5 text-rose-300">{report.counts.critical} critical</span>
                  <span className="rounded-md bg-amber-400/15 px-1.5 py-0.5 text-amber-300">{report.counts.warn} warn</span>
                  <span className="rounded-md bg-sky-400/15 px-1.5 py-0.5 text-sky-300">{report.counts.info} info</span>
                </div>
              </div>
              {report.signals.length === 0 ? (
                <div className="rounded-xl border border-emerald-400/30 bg-emerald-400/5 p-4 text-center text-[13px] text-emerald-200">
                  Every lens is clean. Ship it.
                </div>
              ) : (
                <div className="max-h-[440px] space-y-1.5 overflow-y-auto pr-1">
                  {report.signals.map((s, i) => {
                    const hex = LENS_HEX[s.lens];
                    return (
                      <div
                        key={i}
                        className="grid grid-cols-[auto_1fr_auto] items-start gap-2 rounded-lg bg-white/[0.02] p-2.5"
                        style={{ borderLeft: `3px solid ${hex}` }}
                      >
                        <SevPill sev={s.severity} />
                        <div>
                          <div className="text-[12px] text-white/85">{s.label}</div>
                          <div className="text-[11px] text-white/50">{s.detail}</div>
                        </div>
                        <span className="rounded-md px-1.5 py-0.5 text-[9px] uppercase tracking-widest" style={{ color: hex, background: `${hex}12` }}>
                          {LENS_LABEL[s.lens]}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Rewrite panel */}
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-4">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <div className="text-sm font-semibold text-white">Rewrite proposal</div>
                  <div className="text-[11px] text-white/50">
                    {report.rewrite.edits.length} edit{report.rewrite.edits.length === 1 ? '' : 's'} ·{' '}
                    {report.rewrite.added_sections.length} section stub{report.rewrite.added_sections.length === 1 ? '' : 's'} added
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => { copyToClipboard(report.rewrite.after); flash('rewrite-copy'); }}
                  className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] text-white/85 transition-colors hover:bg-white/10"
                >
                  {copiedKey === 'rewrite-copy' ? 'Copied ✓' : 'Copy after'}
                </button>
              </div>
              <DiffView before={report.rewrite.before} after={report.rewrite.after} />
              {report.rewrite.edits.length > 0 && (
                <div className="mt-3 space-y-1.5">
                  <div className="text-[10px] uppercase tracking-widest text-white/50">Applied edits</div>
                  {report.rewrite.edits.slice(0, 8).map((e, i) => {
                    const hex = LENS_HEX[e.lens];
                    return (
                      <div key={i} className="grid grid-cols-[auto_1fr] items-start gap-2 rounded-lg bg-black/20 p-2 text-[11px]">
                        <SevPill sev={e.severity} />
                        <div>
                          <div className="flex flex-wrap items-baseline gap-1.5">
                            <span className="rounded-sm bg-rose-400/15 px-1 text-rose-300 line-through">{e.from}</span>
                            <span className="text-white/40">→</span>
                            <span className="rounded-sm bg-emerald-400/15 px-1 text-emerald-300">{e.to || '(deleted)'}</span>
                            <span className="ml-auto rounded-md px-1.5 py-0.5 text-[9px] uppercase tracking-widest" style={{ color: hex, background: `${hex}12` }}>
                              {LENS_LABEL[e.lens]}
                            </span>
                          </div>
                          <div className="mt-0.5 text-[10px] text-white/50">{e.why}</div>
                        </div>
                      </div>
                    );
                  })}
                  {report.rewrite.edits.length > 8 && (
                    <div className="text-[10px] text-white/50">
                      +{report.rewrite.edits.length - 8} more edits applied.
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-4 text-[11px] leading-relaxed text-white/60">
              <div className="mb-1 text-[10px] uppercase tracking-widest text-white/50">How Spec fits</div>
              Every other Credicrew surface starts from a JD — <Link className="text-indigo-300 hover:text-indigo-200" href="/">Discover</Link>{' '}
              runs match against it, <Link className="text-indigo-300 hover:text-indigo-200" href="/verdict">Verdict</Link> analyses the passes,{' '}
              <Link className="text-indigo-300 hover:text-indigo-200" href="/brief">Brief</Link> preps the interviewer. Spec is the pre-flight: fix
              the JD before it reaches the funnel. Match, Verdict, and Forecast will thank you.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
