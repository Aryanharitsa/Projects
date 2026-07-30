'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState, type CSSProperties } from 'react';

import { candidates as CANDIDATES } from '@/data/candidates';
import { listRoles, type Role } from '@/lib/roles';
import { planQuery } from '@/lib/match';
import { getInterview } from '@/lib/interview';
import {
  composeRamp,
  ringDashPair,
  READINESS_TIER_HEX,
  READINESS_TIER_LABEL,
  WINDOW_HEX,
  WINDOW_SHORT,
  WINDOW_TITLE,
  WINDOW_ORDER,
  CATEGORY_HEX,
  CATEGORY_LABEL,
  toMarkdown,
  type RampSummary,
  type WindowLabel,
  type ReadinessTier,
} from '@/lib/ramp';

// ─────────── palette ───────────

const CATEGORY_KIND_HEX: Record<string, string> = {
  read: '#38bdf8',
  watch: '#a78bfa',
  build: '#10b981',
  pair: '#f472b6',
  read_repo: '#fbbf24',
};

const CATEGORY_KIND_LABEL: Record<string, string> = {
  read: 'Read',
  watch: 'Watch',
  build: 'Build',
  pair: 'Pair',
  read_repo: 'Read repo',
};

const WATCH_CATEGORY_HEX: Record<string, string> = {
  engagement: '#f472b6',
  progress: '#38bdf8',
  load: '#f59e0b',
  ownership: '#a78bfa',
};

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

// ─────────── ring atom ───────────

function ReadinessRing({
  readiness,
  tier,
  size = 148,
  stroke = 10,
}: {
  readiness: number;
  tier: ReadinessTier;
  size?: number;
  stroke?: number;
}) {
  const r = (size - stroke) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const { dashArray, dashOffset } = ringDashPair(readiness, r);
  const accent = READINESS_TIER_HEX[tier];
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={stroke} />
        <circle
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke={accent}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={dashArray}
          strokeDashoffset={dashOffset}
          style={{
            filter: `drop-shadow(0 0 12px ${accent}70)`,
            transition: 'stroke-dashoffset .6s ease, stroke .6s ease',
          }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center">
        <div className="text-center">
          <div className="text-3xl font-semibold text-white leading-none">{readiness}</div>
          <div className="text-[9px] uppercase tracking-widest text-white/60 mt-1">readiness</div>
        </div>
      </div>
    </div>
  );
}

function TierBadge({ tier }: { tier: ReadinessTier }) {
  const hex = READINESS_TIER_HEX[tier];
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-semibold uppercase tracking-widest"
      style={{ color: hex, background: `${hex}18`, border: `1px solid ${hex}55` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: hex, boxShadow: `0 0 8px ${hex}` }} />
      {READINESS_TIER_LABEL[tier]}
    </span>
  );
}

function KpiTile({
  label,
  value,
  sub,
  accent = '#a78bfa',
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: string;
}) {
  const style: CSSProperties = {
    background: `linear-gradient(140deg, ${accent}18 0%, transparent 60%), rgba(255,255,255,0.02)`,
    borderColor: `${accent}45`,
  };
  return (
    <div className="rounded-2xl border p-4 transition-transform duration-200 hover:-translate-y-0.5" style={style}>
      <div className="text-[10px] uppercase tracking-widest text-white/60">{label}</div>
      <div className="mt-1 text-2xl font-semibold text-white leading-tight">{value}</div>
      {sub && <div className="mt-1 text-xs text-white/60">{sub}</div>}
    </div>
  );
}

function Chip({ label, hex, tone = 'solid', detail }: { label: string; hex: string; tone?: 'solid' | 'ghost'; detail?: string }) {
  const solid = tone === 'solid';
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-[11px] leading-none"
      style={{
        color: hex,
        background: solid ? `${hex}18` : 'transparent',
        border: `1px solid ${hex}55`,
      }}
      title={detail}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: hex }} />
      {label}
    </span>
  );
}

// ─────────── window switcher ───────────

function WindowSwitcher({
  active,
  onSelect,
}: {
  active: WindowLabel;
  onSelect: (w: WindowLabel) => void;
}) {
  return (
    <div className="inline-flex rounded-xl border border-white/10 bg-white/[0.02] p-1">
      {WINDOW_ORDER.map(w => {
        const isActive = w === active;
        const hex = WINDOW_HEX[w];
        return (
          <button
            key={w}
            onClick={() => onSelect(w)}
            className="rounded-lg px-3 py-1.5 text-xs font-semibold uppercase tracking-widest transition-all"
            style={{
              color: isActive ? '#0a0a0a' : hex,
              background: isActive ? hex : 'transparent',
              boxShadow: isActive ? `0 0 12px ${hex}55` : 'none',
            }}
          >
            {WINDOW_SHORT[w]}
          </button>
        );
      })}
    </div>
  );
}

// ─────────── coverage strip ───────────

function CoverageStrip({ pct, missingCount }: { pct: number; missingCount: number }) {
  if (pct === 100 && missingCount === 0) {
    return (
      <div className="rounded-xl border border-white/5 bg-white/[0.02] p-3 text-center text-xs text-white/50">
        Full skill coverage — no gaps declared on paper
      </div>
    );
  }
  return (
    <div className="rounded-xl border border-white/5 bg-white/[0.02] p-3">
      <div className="flex items-center justify-between text-[11px] text-white/60 mb-2">
        <span>Skill coverage</span>
        <span>{pct}% · {missingCount} gap{missingCount === 1 ? '' : 's'}</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-white/5">
        <div className="h-full" style={{
          width: `${pct}%`,
          background: 'linear-gradient(90deg,#10b981,#22d3ee)',
          boxShadow: '0 0 12px #10b98155',
        }} />
      </div>
    </div>
  );
}

// ─────────── page ───────────

export default function RampPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [roleId, setRoleId] = useState<string>('');
  const [candId, setCandId] = useState<string>(String(CANDIDATES[0]?.id ?? ''));
  const [activeWindow, setActiveWindow] = useState<WindowLabel>('m30');
  const [stretchUp, setStretchUp] = useState(false);
  const [useInterview, setUseInterview] = useState(true);

  useEffect(() => {
    const rs = listRoles();
    setRoles(rs);
    if (rs.length && !roleId) setRoleId(rs[0].id);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const role = useMemo<Role | undefined>(
    () => roles.find(r => r.id === roleId),
    [roles, roleId],
  );

  const candidate = useMemo(
    () => CANDIDATES.find(c => c.id === Number(candId)) ?? CANDIDATES[0],
    [candId],
  );

  const summary: RampSummary | null = useMemo(() => {
    if (!candidate) return null;
    // A role plan is derived from the role JD; if we don't have a role,
    // synthesise a light plan from the candidate's own tags so the page
    // still degrades gracefully.
    const jd = role?.jd ?? '';
    const plan = jd
      ? planQuery(jd)
      : planQuery(
          [
            candidate.role ?? '',
            (candidate.tags ?? []).join(' '),
            (candidate.location ?? '').split('(')[0],
          ].join(' '),
        );
    const rid = role?.id ?? 'no_role';
    const interview = useInterview
      ? (getInterview(rid, candidate.id) ?? undefined)
      : undefined;
    return composeRamp({
      roleId: rid,
      candidateId: candidate.id,
      plan,
      candidate: {
        name: candidate.name,
        role: candidate.role,
        location: candidate.location,
        tags: candidate.tags,
        keywords: candidate.keywords,
        headline: candidate.headline,
      },
      interview,
      stretchUp,
    });
  }, [role, candidate, stretchUp, useInterview]);

  const md = useMemo(() => (summary ? toMarkdown(summary) : ''), [summary]);
  const json = useMemo(() => (summary ? JSON.stringify(summary, null, 2) : ''), [summary]);

  if (!summary || !candidate) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-16 text-center text-white/60">
        Loading ramp plan…
      </div>
    );
  }

  const h = summary.health;
  const tierHex = READINESS_TIER_HEX[h.tier];

  const activeMs = summary.milestones.find(m => m.window === activeWindow) ?? summary.milestones[0];
  const weeksInWindow = summary.weeks.filter(w => w.window === activeWindow);
  const windowHex = WINDOW_HEX[activeWindow];

  return (
    <div className="min-h-screen bg-neutral-950 text-white">
      {/* radial ambient */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-[560px]"
        style={{
          background:
            `radial-gradient(80% 60% at 50% 0%, ${tierHex}22 0%, transparent 65%)`,
        }}
      />

      <div className="relative mx-auto max-w-6xl px-4 py-8">
        {/* breadcrumb */}
        <div className="mb-2 flex items-center gap-2 text-[11px] text-white/40">
          <Link href="/" className="hover:text-white/70">Home</Link>
          <span>›</span>
          <span className="text-white/70">Ramp</span>
        </div>

        {/* selectors */}
        <div className="mb-6 flex flex-wrap items-end gap-3">
          <label className="flex flex-col text-xs text-white/60">
            Role
            <select
              value={roleId}
              onChange={(e) => setRoleId(e.target.value)}
              className="mt-1 min-w-[260px] rounded-lg border border-white/10 bg-neutral-900 px-3 py-2 text-sm text-white"
            >
              {!roles.length && <option value="">— no roles saved —</option>}
              {roles.map(r => (
                <option key={r.id} value={r.id}>{r.name || 'Untitled role'}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col text-xs text-white/60">
            Candidate
            <select
              value={candId}
              onChange={(e) => setCandId(e.target.value)}
              className="mt-1 min-w-[220px] rounded-lg border border-white/10 bg-neutral-900 px-3 py-2 text-sm text-white"
            >
              {CANDIDATES.map(c => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 text-xs text-white/70 pb-2">
            <input
              type="checkbox"
              checked={stretchUp}
              onChange={(e) => setStretchUp(e.target.checked)}
              className="h-4 w-4 accent-fuchsia-400"
            />
            Stretch role
          </label>
          <label className="flex items-center gap-2 text-xs text-white/70 pb-2">
            <input
              type="checkbox"
              checked={useInterview}
              onChange={(e) => setUseInterview(e.target.checked)}
              className="h-4 w-4 accent-emerald-400"
            />
            Use interview signal
          </label>

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <button
              onClick={() => copyToClipboard(md)}
              className="rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-xs text-white/80 hover:bg-white/10 hover:text-white"
            >
              Copy Markdown
            </button>
            <button
              onClick={() => copyToClipboard(json)}
              className="rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-xs text-white/80 hover:bg-white/10 hover:text-white"
            >
              Copy JSON
            </button>
            <button
              onClick={() => downloadFile(`ramp-${(candidate.name || 'candidate').toLowerCase().replace(/\s+/g, '-')}.md`, md)}
              className="rounded-lg border px-3 py-2 text-xs font-semibold"
              style={{ color: tierHex, borderColor: `${tierHex}66`, background: `${tierHex}10` }}
            >
              Download .md
            </button>
          </div>
        </div>

        {/* hero */}
        <section
          className="rounded-3xl border p-6"
          style={{
            borderColor: `${tierHex}44`,
            background:
              `radial-gradient(120% 80% at 0% 0%, ${tierHex}18 0%, transparent 55%), rgba(255,255,255,0.02)`,
          }}
        >
          <div className="grid gap-6 md:grid-cols-[auto_1fr_auto] items-center">
            <ReadinessRing readiness={h.readiness} tier={h.tier} />
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <TierBadge tier={h.tier} />
                <span className="text-[10px] uppercase tracking-widest text-white/60">
                  {WINDOW_SHORT.m30} · {WINDOW_SHORT.m60} · {WINDOW_SHORT.m90} plan
                </span>
                {summary.input.stretchUp && (
                  <Chip label="Stretch role" hex="#f472b6" detail="Level bump — heavier study budget" />
                )}
              </div>
              <h1 className="mt-2 text-2xl font-semibold leading-tight">
                {candidate.name}
                <span className="ml-2 text-base text-white/60 font-normal">
                  · {summary.input.seniority ?? 'tier unset'} · {summary.input.location ?? '—'}
                </span>
              </h1>
              <p className="mt-2 text-sm text-white/70">{summary.narrative}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Chip label={`Coverage ${h.coveragePct}%`} hex="#22d3ee" />
                <Chip label={`Stretch ${h.stretchScore}/100`} hex="#f472b6" />
                <Chip label={`Meeting load ${h.meetingLoadIndex}/100`} hex="#818cf8" />
                {h.loopComposite != null && (
                  <Chip label={`Loop ${h.loopComposite}/100`} hex="#a78bfa" />
                )}
                {summary.gaps.length > 0 && (
                  <Chip label={`${summary.gaps.length} gap${summary.gaps.length === 1 ? '' : 's'}`} hex="#f59e0b" />
                )}
              </div>
            </div>
            <div className="grid gap-2">
              <div className="rounded-xl border border-white/10 bg-white/[0.02] px-4 py-3 text-right">
                <div className="text-[9px] uppercase tracking-widest text-white/50">Study : Ship</div>
                <div className="text-lg font-semibold text-white">{Math.round(summary.cost_ratio * 100)}%</div>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/[0.02] px-4 py-3 text-right">
                <div className="text-[9px] uppercase tracking-widest text-white/50">Total hours</div>
                <div className="text-lg font-semibold text-white">{summary.cost.totalOnboardingHours}</div>
              </div>
            </div>
          </div>
        </section>

        {/* KPI row */}
        <section className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <KpiTile label="Readiness" value={String(h.readiness)} sub={READINESS_TIER_LABEL[h.tier]} accent={tierHex} />
          <KpiTile label="Skill coverage" value={`${h.coveragePct}%`} sub={`${summary.gaps.length} gap(s) to close`} accent="#22d3ee" />
          <KpiTile label="Stretch" value={String(h.stretchScore)} sub={summary.input.stretchUp ? 'Level bump' : 'Standard'} accent="#f472b6" />
          <KpiTile label="Meeting load" value={String(h.meetingLoadIndex)} sub={`${summary.weeks[0]?.meetings ?? 0} in wk 1 → ${summary.weeks[12]?.meetings ?? 0} in wk 13`} accent="#818cf8" />
        </section>

        <div className="mt-3">
          <CoverageStrip pct={h.coveragePct} missingCount={summary.gaps.length} />
        </div>

        {/* windows */}
        <section className="mt-6 rounded-2xl border border-white/10 bg-white/[0.02] p-5">
          <div className="mb-3 flex items-center justify-between flex-wrap gap-3">
            <div>
              <div className="text-xs uppercase tracking-widest text-white/50">Window</div>
              <h2 className="text-lg font-semibold">{WINDOW_TITLE[activeWindow]}</h2>
            </div>
            <WindowSwitcher active={activeWindow} onSelect={setActiveWindow} />
          </div>

          <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
            {/* outcomes */}
            <div>
              <div className="text-[11px] uppercase tracking-widest text-white/60 mb-2">Outcomes</div>
              <ol className="space-y-2">
                {activeMs.outcomes.map((o, i) => (
                  <li key={i} className="flex gap-3 rounded-xl border border-white/5 bg-white/[0.02] p-3">
                    <span
                      className="grid h-6 w-6 shrink-0 place-items-center rounded-full text-[11px] font-bold"
                      style={{ background: `${windowHex}18`, color: windowHex, border: `1px solid ${windowHex}55` }}
                    >
                      {i + 1}
                    </span>
                    <span className="text-sm leading-relaxed text-white/85">{o}</span>
                  </li>
                ))}
              </ol>
            </div>
            {/* focus */}
            <div>
              <div className="text-[11px] uppercase tracking-widest text-white/60 mb-2">Focus</div>
              <div className="flex flex-wrap gap-2">
                {activeMs.focus.length === 0 && <span className="text-xs text-white/40">—</span>}
                {activeMs.focus.map(f => (
                  <Chip key={f} label={f} hex={windowHex} tone="ghost" />
                ))}
              </div>
              <div className="mt-4 text-[11px] uppercase tracking-widest text-white/60 mb-2">Meetings/week</div>
              <div className="text-2xl font-semibold" style={{ color: windowHex }}>{activeMs.meetings}</div>
              <div className="text-[11px] text-white/50">Weeks {activeMs.weekRange[0]}–{activeMs.weekRange[1]}</div>
            </div>
          </div>
        </section>

        {/* weekly table */}
        <section className="mt-6 rounded-2xl border border-white/10 bg-white/[0.02] p-5">
          <div className="mb-3 flex items-baseline justify-between">
            <div>
              <div className="text-sm font-semibold">Week-by-week</div>
              <div className="text-[11px] text-white/50">
                {activeWindow === 'm30' ? 'Weeks 1–4' : activeWindow === 'm60' ? 'Weeks 5–8' : 'Weeks 9–13'} · study & shipping hours per week
              </div>
            </div>
            <div className="text-[11px] uppercase tracking-widest" style={{ color: windowHex }}>
              {WINDOW_SHORT[activeWindow]}
            </div>
          </div>
          <div className="overflow-x-auto -mx-2">
            <table className="w-full min-w-[720px] border-separate border-spacing-y-1.5 px-2 text-sm">
              <thead>
                <tr className="text-[10px] uppercase tracking-widest text-white/50">
                  <th className="w-10 text-left">Wk</th>
                  <th className="text-left">Theme + objectives</th>
                  <th className="text-left">Deliverable</th>
                  <th className="w-14 text-right">Mtgs</th>
                  <th className="w-16 text-right">Study</th>
                  <th className="w-16 text-right">Ship</th>
                </tr>
              </thead>
              <tbody>
                {weeksInWindow.map(w => (
                  <tr key={w.week} className="rounded-xl">
                    <td className="w-10 rounded-l-xl border-y border-l border-white/5 bg-white/[0.015] px-3 py-2 align-top text-sm font-semibold" style={{ color: windowHex }}>
                      {w.week}
                    </td>
                    <td className="border-y border-white/5 bg-white/[0.015] px-3 py-2 align-top">
                      <div className="text-[12px] font-medium text-white">{w.theme}</div>
                      <ul className="mt-1 space-y-1">
                        {w.objectives.map((o, i) => (
                          <li key={i} className="text-[12px] text-white/70">• {o}</li>
                        ))}
                      </ul>
                      {w.spotlightSkill && (
                        <div className="mt-2 inline-flex items-center gap-1 text-[10px] text-fuchsia-300">
                          Spotlight: {w.spotlightSkill}
                        </div>
                      )}
                    </td>
                    <td className="border-y border-white/5 bg-white/[0.015] px-3 py-2 align-top text-[12px] text-white/70">
                      {w.deliverables.map((d, i) => (<div key={i}>{d}</div>))}
                    </td>
                    <td className="border-y border-white/5 bg-white/[0.015] px-3 py-2 align-top text-right text-[12px] text-white/80">
                      {w.meetings}
                    </td>
                    <td className="border-y border-white/5 bg-white/[0.015] px-3 py-2 align-top text-right text-[12px] text-cyan-300">
                      {w.hoursStudy}h
                    </td>
                    <td className="rounded-r-xl border-y border-r border-white/5 bg-white/[0.015] px-3 py-2 align-top text-right text-[12px] text-emerald-300">
                      {w.hoursShipping}h
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* gaps + buddies */}
        <section className="mt-6 grid gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5">
            <div className="mb-3 flex items-baseline justify-between">
              <div>
                <div className="text-sm font-semibold">Skill-gap ladders</div>
                <div className="text-[11px] text-white/50">Curriculum per gap, anchored on its window.</div>
              </div>
              <div className="text-[11px] text-white/50">{summary.gaps.length} total</div>
            </div>
            {summary.gaps.length === 0 && (
              <div className="rounded-xl border border-white/5 bg-white/[0.015] p-4 text-sm text-white/60">
                No named skill gap on paper — plan focuses on codebase & team fluency.
              </div>
            )}
            <div className="space-y-3">
              {summary.gaps.map(g => {
                const catHex = CATEGORY_HEX[g.category];
                const winHex = WINDOW_HEX[g.window];
                return (
                  <div key={g.skill} className="rounded-xl border border-white/5 bg-white/[0.015] p-4">
                    <div className="flex flex-wrap items-baseline gap-2">
                      <div className="text-sm font-semibold text-white">{g.skill}</div>
                      <Chip label={CATEGORY_LABEL[g.category]} hex={catHex} tone="ghost" />
                      <Chip label={`~${g.targetHours}h`} hex="#94a3b8" tone="ghost" />
                      <Chip label={WINDOW_SHORT[g.window]} hex={winHex} />
                    </div>
                    <ul className="mt-2 space-y-1.5">
                      {g.rung.map((r, i) => {
                        const kindHex = CATEGORY_KIND_HEX[r.kind] ?? '#94a3b8';
                        return (
                          <li key={i} className="grid grid-cols-[80px_1fr_auto] items-start gap-2 text-[12px]">
                            <span
                              className="justify-self-start rounded-md px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest"
                              style={{ color: kindHex, background: `${kindHex}15`, border: `1px solid ${kindHex}44` }}
                            >
                              {CATEGORY_KIND_LABEL[r.kind] ?? r.kind}
                            </span>
                            <span className="text-white/80">
                              {r.title}
                              <span className="mt-0.5 block text-[11px] italic text-white/40">{r.why}</span>
                            </span>
                            <span className="text-[11px] text-white/50">{r.budgetHours}h</span>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5">
            <div className="mb-3">
              <div className="text-sm font-semibold">Support graph</div>
              <div className="text-[11px] text-white/50">Buddy, mentor, skip-level, on-call pair — active windows and weekly hours.</div>
            </div>
            <ul className="space-y-2">
              {summary.buddies.map(b => (
                <li key={b.role} className="rounded-xl border border-white/5 bg-white/[0.015] p-3">
                  <div className="flex flex-wrap items-baseline gap-2">
                    <span className="text-sm font-semibold text-white capitalize">{b.role.replace(/_/g, ' ')}</span>
                    <span className="text-[11px] text-white/50">· {b.focus}</span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-white/70">
                    <span className="rounded-md bg-white/5 px-2 py-0.5">{b.hoursPerWeek}h/wk</span>
                    {b.windows.map(w => (
                      <Chip key={w} label={WINDOW_SHORT[w]} hex={WINDOW_HEX[w]} tone="ghost" />
                    ))}
                  </div>
                  <div className="mt-1 text-[11px] italic text-white/45">{b.why}</div>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* cadence + watchpoints */}
        <section className="mt-6 grid gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5">
            <div className="mb-3">
              <div className="text-sm font-semibold">Meeting cadence</div>
              <div className="text-[11px] text-white/50">Rituals across the 13-week ramp.</div>
            </div>
            <ul className="space-y-2">
              {summary.cadence.map(c => (
                <li key={c.ritual} className="rounded-xl border border-white/5 bg-white/[0.015] p-3">
                  <div className="flex items-baseline justify-between gap-3">
                    <div className="text-sm font-medium text-white">{c.ritual}</div>
                    <div className="text-[11px] text-white/50">{c.minutes ? `${c.minutes} min` : '—'}</div>
                  </div>
                  <div className="mt-0.5 text-[11px] text-white/60">{c.frequency}</div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1">
                    {c.window.map(w => (
                      <Chip key={w} label={WINDOW_SHORT[w]} hex={WINDOW_HEX[w]} tone="ghost" />
                    ))}
                  </div>
                  <div className="mt-1 text-[11px] italic text-white/45">{c.purpose}</div>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5">
            <div className="mb-3 flex items-baseline justify-between">
              <div>
                <div className="text-sm font-semibold">Watchpoints for the manager</div>
                <div className="text-[11px] text-white/50">One-line signals with clear next-move.</div>
              </div>
              <div className="text-[11px] text-white/50">{summary.watchpoints.length} rows</div>
            </div>
            <ul className="space-y-2">
              {summary.watchpoints.map((w, i) => {
                const hex = WATCH_CATEGORY_HEX[w.category] ?? '#94a3b8';
                return (
                  <li
                    key={i}
                    className="rounded-xl border border-white/5 bg-white/[0.015] p-3"
                    style={{ borderLeft: `3px solid ${hex}` }}
                  >
                    <div className="flex items-baseline gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-widest" style={{ color: hex }}>
                        W{w.week} · {w.category}
                      </span>
                    </div>
                    <div className="mt-1 text-[12px] text-white/80">{w.signal}</div>
                    <div className="mt-1 text-[11px] text-white/55">→ {w.action}</div>
                  </li>
                );
              })}
            </ul>
          </div>
        </section>

        {/* loop mini card */}
        {(summary.loop.loopComposite != null ||
          summary.loop.strengths.length > 0 ||
          summary.loop.weaknesses.length > 0) && (
          <section className="mt-6 rounded-2xl border border-white/10 bg-white/[0.02] p-5">
            <div className="mb-3 flex items-baseline justify-between">
              <div>
                <div className="text-sm font-semibold">Interview-loop signal</div>
                <div className="text-[11px] text-white/50">Wired into ramp when the interview record is populated.</div>
              </div>
              {summary.loop.loopComposite != null && (
                <div className="text-[12px] text-white/70">Composite {summary.loop.loopComposite}/100</div>
              )}
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <div className="text-[11px] uppercase tracking-widest text-white/60 mb-1.5">Strengths</div>
                <div className="flex flex-wrap gap-1.5">
                  {summary.loop.strengths.length === 0 && <span className="text-xs text-white/40">—</span>}
                  {summary.loop.strengths.map(s => (
                    <Chip key={s} label={s} hex="#10b981" tone="ghost" />
                  ))}
                </div>
              </div>
              <div>
                <div className="text-[11px] uppercase tracking-widest text-white/60 mb-1.5">Weaknesses</div>
                <div className="flex flex-wrap gap-1.5">
                  {summary.loop.weaknesses.length === 0 && <span className="text-xs text-white/40">—</span>}
                  {summary.loop.weaknesses.map(s => (
                    <Chip key={s} label={s} hex="#f43f5e" tone="ghost" />
                  ))}
                </div>
              </div>
            </div>
          </section>
        )}

        {/* cost */}
        <section className="mt-6 rounded-2xl border border-white/10 bg-white/[0.02] p-5">
          <div className="mb-4">
            <div className="text-sm font-semibold">Onboarding cost roll-up</div>
            <div className="text-[11px] text-white/50">
              Hours across 13 weeks — study + shipping (theirs) + mentor + buddy (yours).
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-xl border border-white/5 bg-white/[0.015] p-4">
              <div className="text-[10px] uppercase tracking-widest text-white/50">Study</div>
              <div className="text-xl font-semibold text-cyan-300">{summary.cost.candidateStudyHours}h</div>
            </div>
            <div className="rounded-xl border border-white/5 bg-white/[0.015] p-4">
              <div className="text-[10px] uppercase tracking-widest text-white/50">Shipping</div>
              <div className="text-xl font-semibold text-emerald-300">{summary.cost.candidateShippingHours}h</div>
            </div>
            <div className="rounded-xl border border-white/5 bg-white/[0.015] p-4">
              <div className="text-[10px] uppercase tracking-widest text-white/50">Mentor</div>
              <div className="text-xl font-semibold text-fuchsia-300">{summary.cost.mentorHours}h</div>
            </div>
            <div className="rounded-xl border border-white/5 bg-white/[0.015] p-4">
              <div className="text-[10px] uppercase tracking-widest text-white/50">Buddy + others</div>
              <div className="text-xl font-semibold text-violet-300">{summary.cost.buddyHours}h</div>
            </div>
            <div className="rounded-xl border p-4"
              style={{ borderColor: `${tierHex}55`, background: `${tierHex}12` }}
            >
              <div className="text-[10px] uppercase tracking-widest text-white/60">Total</div>
              <div className="text-xl font-semibold" style={{ color: tierHex }}>{summary.cost.totalOnboardingHours}h</div>
              <div className="mt-0.5 text-[11px] text-white/60">
                Study : Ship {Math.round(summary.cost_ratio * 100)}%
              </div>
            </div>
          </div>
        </section>

        {/* footer legend */}
        <section className="mt-8 rounded-2xl border border-white/5 bg-white/[0.02] p-5 text-[12px] text-white/60">
          <div className="mb-2 text-white/80 font-semibold">How Ramp composes</div>
          <ul className="grid gap-2 sm:grid-cols-2">
            <li>
              <span className="text-white/80">Readiness</span> = 0.35 · match + 0.30 · loop + 0.15 · seniority + 0.20 · gap-coverage.
              <span className="text-white/45"> A missing loop signal defaults to 0.5 so ramp doesn&apos;t punish a candidate you haven&apos;t interviewed yet.</span>
            </li>
            <li>
              <span className="text-white/80">Windows</span> anchor gaps in <span style={{ color: WINDOW_HEX.m30 }}>30d</span> (first 2 gaps), <span style={{ color: WINDOW_HEX.m60 }}>60d</span> (next 2), <span style={{ color: WINDOW_HEX.m90 }}>90d</span> (rest).
            </li>
            <li>
              <span className="text-white/80">Study hours</span> scale by seniority (junior ×1.35, senior ×0.75) and add +4h/wk on stretch roles.
            </li>
            <li>
              <span className="text-white/80">Watchpoints</span> fire on named weeks so a manager glances once and sees the next-move — never a wall of guidance.
            </li>
          </ul>
          <div className="mt-3 text-[11px] text-white/45">
            No LLM. All pure functions. Same input bytes → same output bytes on the backend (<code className="text-white/70">POST /ramp/compose</code>).
          </div>
        </section>
      </div>
    </div>
  );
}
