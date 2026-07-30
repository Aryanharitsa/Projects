"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type {
  MuseCard,
  MuseCardKind,
  MuseCardKindId,
  MuseReport,
} from "@/lib/types";

type Props = {
  open: boolean;
  onClose: () => void;
  /** Jump to a note in the main Inspector — used by the "open" chip on
   *  each note reference inside a card. */
  onSelectNote?: (noteId: number) => void;
};

const KIND_ORDER: MuseCardKindId[] = [
  "antipode",
  "whisper",
  "backchannel",
  "constellation",
  "signature",
];

// Tailwind class dictionaries — computed at build time so JIT keeps them.
const KIND_STYLE: Record<
  MuseCardKindId,
  { ring: string; badge: string; text: string; glow: string; from: string; to: string }
> = {
  antipode: {
    ring: "ring-violet-400/45",
    badge: "bg-violet-500/25 ring-violet-400/60 text-violet-100",
    text: "text-violet-200",
    glow: "shadow-[0_0_28px_-8px_rgba(168,85,247,0.55)]",
    from: "from-violet-500/20",
    to: "to-fuchsia-500/10",
  },
  whisper: {
    ring: "ring-cyan-400/45",
    badge: "bg-cyan-500/25 ring-cyan-400/60 text-cyan-100",
    text: "text-cyan-200",
    glow: "shadow-[0_0_28px_-8px_rgba(34,211,238,0.55)]",
    from: "from-cyan-500/20",
    to: "to-sky-500/10",
  },
  backchannel: {
    ring: "ring-pink-400/45",
    badge: "bg-pink-500/25 ring-pink-400/60 text-pink-100",
    text: "text-pink-200",
    glow: "shadow-[0_0_28px_-8px_rgba(244,114,182,0.55)]",
    from: "from-pink-500/20",
    to: "to-rose-500/10",
  },
  constellation: {
    ring: "ring-lime-400/45",
    badge: "bg-lime-500/25 ring-lime-400/60 text-lime-100",
    text: "text-lime-200",
    glow: "shadow-[0_0_28px_-8px_rgba(163,230,53,0.55)]",
    from: "from-lime-500/20",
    to: "to-emerald-500/10",
  },
  signature: {
    ring: "ring-amber-400/45",
    badge: "bg-amber-500/25 ring-amber-400/60 text-amber-100",
    text: "text-amber-200",
    glow: "shadow-[0_0_28px_-8px_rgba(251,191,36,0.55)]",
    from: "from-amber-500/20",
    to: "to-orange-500/10",
  },
};

export function Muse({ open, onClose, onSelectNote }: Props) {
  const [kinds, setKinds] = useState<MuseCardKind[]>([]);
  const [report, setReport] = useState<MuseReport | null>(null);
  const [selectedKinds, setSelectedKinds] = useState<Set<MuseCardKindId>>(
    new Set(KIND_ORDER),
  );
  const [limit, setLimit] = useState(12);
  const [perKind, setPerKind] = useState(4);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const compute = useCallback(
    async (opts?: { kinds?: Set<MuseCardKindId>; limit?: number; perKind?: number }) => {
      setLoading(true);
      setError(null);
      const useKinds = opts?.kinds ?? selectedKinds;
      const useLimit = opts?.limit ?? limit;
      const usePerKind = opts?.perKind ?? perKind;
      try {
        const r = await api.muse({
          limit: useLimit,
          per_kind: usePerKind,
          kinds:
            useKinds.size === KIND_ORDER.length
              ? undefined
              : KIND_ORDER.filter((k) => useKinds.has(k)),
        });
        setReport(r);
      } catch (e) {
        setError(String((e as Error).message ?? e));
      } finally {
        setLoading(false);
      }
    },
    [selectedKinds, limit, perKind],
  );

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      try {
        const k = await api.museKinds();
        if (!cancelled) setKinds(k);
      } catch (e) {
        if (!cancelled) setError(String((e as Error).message ?? e));
      }
    })();
    compute().catch(() => {});
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const toggleKind = useCallback(
    (id: MuseCardKindId) => {
      setSelectedKinds((prev) => {
        const next = new Set(prev);
        if (next.has(id)) {
          if (next.size === 1) return prev; // never allow zero-kind
          next.delete(id);
        } else {
          next.add(id);
        }
        // Recompute immediately so the surface reads as live.
        void compute({ kinds: next });
        return next;
      });
    },
    [compute],
  );

  const onCopyMd = useCallback(async () => {
    try {
      const md = await api.museExportMd({
        limit,
        per_kind: perKind,
        kinds:
          selectedKinds.size === KIND_ORDER.length
            ? undefined
            : KIND_ORDER.filter((k) => selectedKinds.has(k)),
      });
      await navigator.clipboard.writeText(md);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  }, [limit, perKind, selectedKinds]);

  const onDownloadMd = useCallback(async () => {
    try {
      const md = await api.museExportMd({
        limit,
        per_kind: perKind,
        kinds:
          selectedKinds.size === KIND_ORDER.length
            ? undefined
            : KIND_ORDER.filter((k) => selectedKinds.has(k)),
      });
      const blob = new Blob([md], {
        type: "text/markdown;charset=utf-8",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `muse-${report?.muse_id ?? "report"}.md`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  }, [limit, perKind, selectedKinds, report]);

  const kindByCard = useMemo(() => {
    const m = new Map<MuseCardKindId, MuseCardKind>();
    for (const k of kinds) m.set(k.id, k);
    return m;
  }, [kinds]);

  if (!open) return null;

  const cards = report?.cards ?? [];
  const counts = report?.kind_counts ?? ({} as Record<MuseCardKindId, number>);
  const score = report?.serendipity_score ?? 0;

  return (
    <div
      className="fixed inset-0 z-40 flex items-start justify-center bg-black/70 backdrop-blur-sm px-4 py-6 overflow-y-auto"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="relative w-full max-w-[1200px] rounded-2xl bg-ink-900/95 ring-1 ring-white/10 shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="relative px-6 py-4 border-b border-white/5 bg-gradient-to-r from-fuchsia-500/15 via-cyan-500/10 to-lime-500/10">
          <div className="flex items-center gap-3">
            <SerendipityRing score={score} />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="text-fuchsia-300 text-lg leading-none"
                >
                  ✧
                </span>
                <h2 className="text-xl font-semibold tracking-tight text-ink-100">
                  Muse
                </h2>
                <span className="ml-1 px-2 py-0.5 rounded-full bg-white/5 ring-1 ring-white/10 text-[10px] font-mono uppercase tracking-widest text-ink-300">
                  serendipity engine · day 99
                </span>
              </div>
              <p className="mt-0.5 text-[12px] text-ink-300">
                Non-obvious connections your graph doesn&apos;t already
                show — hidden bridges, whispered themes, structural
                twins, near-miss constellations, and your own recurring
                turns of phrase.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => compute()}
                disabled={loading}
                className="rounded-full ring-1 ring-white/10 bg-white/[0.04] hover:bg-white/[0.08] px-3 py-1.5 font-mono text-[11px] text-ink-200 disabled:opacity-40"
                title="Recompute the report against the current vault"
              >
                {loading ? "…" : "↻ recompute"}
              </button>
              <button
                onClick={onCopyMd}
                className="rounded-full ring-1 ring-white/10 bg-white/[0.04] hover:bg-white/[0.08] px-3 py-1.5 font-mono text-[11px] text-ink-200"
                title="Copy the report as portable Markdown"
              >
                {copied ? "✓ copied" : "⧉ copy .md"}
              </button>
              <button
                onClick={onDownloadMd}
                className="rounded-full ring-1 ring-white/10 bg-white/[0.04] hover:bg-white/[0.08] px-3 py-1.5 font-mono text-[11px] text-ink-200"
                title="Download the report as portable Markdown"
              >
                ⤓ .md
              </button>
              <button
                onClick={onClose}
                className="rounded-full ring-1 ring-white/10 bg-white/[0.04] hover:bg-rose-500/10 hover:ring-rose-400/40 px-3 py-1.5 font-mono text-[11px] text-ink-200"
                aria-label="close muse"
              >
                ✕
              </button>
            </div>
          </div>
        </div>

        {/* Body */}
        <div className="grid grid-cols-12 gap-0 min-h-[560px]">
          {/* Left rail — kind filter + knobs */}
          <aside className="col-span-12 md:col-span-3 border-r border-white/5 bg-white/[0.015] px-4 py-4 space-y-4">
            <div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-ink-400 mb-2">
                kinds
              </div>
              <div className="space-y-1.5">
                {KIND_ORDER.map((id) => {
                  const spec = kindByCard.get(id);
                  const style = KIND_STYLE[id];
                  const active = selectedKinds.has(id);
                  const count = counts[id] ?? 0;
                  return (
                    <button
                      key={id}
                      onClick={() => toggleKind(id)}
                      className={`w-full flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-left ring-1 transition ${
                        active
                          ? `${style.ring} bg-white/[0.04] hover:bg-white/[0.07]`
                          : "ring-white/5 bg-transparent hover:bg-white/[0.03] opacity-55 hover:opacity-90"
                      }`}
                      title={spec?.tagline}
                    >
                      <span
                        className={`text-lg leading-none ${style.text}`}
                        aria-hidden
                      >
                        {spec?.glyph ?? "•"}
                      </span>
                      <span className="flex-1 min-w-0">
                        <span className="block text-[12px] text-ink-100 font-medium">
                          {spec?.label ?? id}
                        </span>
                        <span className="block text-[10px] text-ink-400 truncate">
                          {spec?.tagline}
                        </span>
                      </span>
                      <span
                        className={`inline-flex items-center justify-center min-w-[1.4rem] h-[1.1rem] rounded-full text-[10px] font-mono px-1 ring-1 ${style.badge}`}
                      >
                        {count}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-ink-400 mb-2">
                knobs
              </div>
              <div className="space-y-3">
                <label className="block">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-[11px] text-ink-300 font-mono">
                      limit
                    </span>
                    <span className="text-[11px] text-ink-100 font-mono">
                      {limit}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={3}
                    max={30}
                    value={limit}
                    onChange={(e) => setLimit(parseInt(e.target.value, 10))}
                    onMouseUp={() => compute({ limit })}
                    onTouchEnd={() => compute({ limit })}
                    className="w-full accent-fuchsia-400"
                  />
                </label>
                <label className="block">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-[11px] text-ink-300 font-mono">
                      per kind
                    </span>
                    <span className="text-[11px] text-ink-100 font-mono">
                      {perKind}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={1}
                    max={8}
                    value={perKind}
                    onChange={(e) => setPerKind(parseInt(e.target.value, 10))}
                    onMouseUp={() => compute({ perKind })}
                    onTouchEnd={() => compute({ perKind })}
                    className="w-full accent-cyan-400"
                  />
                </label>
              </div>
            </div>

            <div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-ink-400 mb-2">
                physics
              </div>
              <p className="text-[11px] text-ink-400 leading-snug">
                Every card is deterministic. Same vault + same knobs
                produce the same{" "}
                <span className="text-ink-200 font-mono">muse_id</span>.
                All five kinds run pure-stdlib against your embeddings
                and note bodies — no LLM, no network.
              </p>
              {report?.muse_id && (
                <div className="mt-2 text-[10px] font-mono text-ink-500 break-all">
                  muse_id{" "}
                  <span className="text-ink-300">{report.muse_id}</span>
                </div>
              )}
              {report && (
                <div className="mt-2 text-[10px] font-mono text-ink-500">
                  vault {report.vault_size} notes ·{" "}
                  <span className="text-ink-300">{cards.length}</span>{" "}
                  cards
                </div>
              )}
            </div>
          </aside>

          {/* Center — card list */}
          <main className="col-span-12 md:col-span-9 px-6 py-5">
            {error && (
              <div className="mb-4 rounded-lg ring-1 ring-rose-400/40 bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">
                {error}
              </div>
            )}
            {loading && !cards.length && (
              <div className="flex items-center justify-center h-[420px] text-ink-400 text-sm">
                <span className="inline-flex items-center gap-2">
                  <Spinner /> computing serendipity …
                </span>
              </div>
            )}
            {!loading && cards.length === 0 && !error && (
              <EmptyState />
            )}
            {cards.length > 0 && (
              <ul className="space-y-3">
                {cards.map((c, idx) => (
                  <CardRow
                    key={c.id}
                    card={c}
                    kindSpec={kindByCard.get(c.kind)}
                    index={idx + 1}
                    onSelectNote={onSelectNote}
                  />
                ))}
              </ul>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}

function CardRow({
  card,
  kindSpec,
  index,
  onSelectNote,
}: {
  card: MuseCard;
  kindSpec: MuseCardKind | undefined;
  index: number;
  onSelectNote?: (noteId: number) => void;
}) {
  const style = KIND_STYLE[card.kind];
  return (
    <li
      className={`relative rounded-xl bg-gradient-to-br ${style.from} ${style.to} ring-1 ${style.ring} ${style.glow} px-4 py-3.5`}
    >
      <div className="flex items-start gap-3">
        <div className="flex flex-col items-center gap-1 pt-0.5">
          <span
            className={`text-2xl leading-none ${style.text}`}
            aria-hidden
          >
            {card.glyph}
          </span>
          <span className="text-[10px] font-mono text-ink-500">
            #{index}
          </span>
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-mono uppercase tracking-wider ring-1 ${style.badge}`}
              title={kindSpec?.tagline}
            >
              {kindSpec?.label ?? card.kind}
            </span>
            <ScoreBar value={card.score} />
            <ExtraChips extra={card.extra} kind={card.kind} />
          </div>
          <h3 className="mt-1.5 text-[15px] font-semibold text-ink-100 leading-tight break-words">
            {card.title}
          </h3>
          <p className="mt-1 text-[12.5px] text-ink-300 leading-snug">
            {card.rationale}
          </p>
          {card.terms.length > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1">
              {card.terms.map((t) => (
                <span
                  key={t}
                  className="rounded bg-white/[0.06] ring-1 ring-white/10 px-1.5 py-0.5 text-[10px] font-mono text-ink-200"
                >
                  {t}
                </span>
              ))}
            </div>
          )}
          <ul className="mt-2.5 space-y-1.5">
            {card.notes.map((n) => (
              <li
                key={`${card.id}-${n.note_id}`}
                className="group rounded-lg bg-black/25 ring-1 ring-white/5 px-2.5 py-1.5 hover:ring-white/15 transition"
              >
                <div className="flex items-baseline gap-2">
                  <button
                    onClick={() => onSelectNote?.(n.note_id)}
                    className="text-[12.5px] text-ink-100 font-medium truncate max-w-[420px] hover:underline decoration-dotted underline-offset-2 text-left"
                    title={`open note #${n.note_id}`}
                  >
                    {n.title}
                  </button>
                  <span className="text-[10px] font-mono text-ink-500">
                    #{n.note_id}
                  </span>
                  {n.cluster_name && (
                    <span
                      className="inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[9.5px] font-mono ring-1 ring-white/10"
                      style={{
                        color: n.cluster_color ?? "#94a3b8",
                        backgroundColor: `${n.cluster_color ?? "#94a3b8"}18`,
                      }}
                      title={`cluster: ${n.cluster_name}`}
                    >
                      <span
                        aria-hidden
                        className="w-1.5 h-1.5 rounded-full"
                        style={{
                          backgroundColor: n.cluster_color ?? "#94a3b8",
                        }}
                      />
                      {n.cluster_name}
                    </span>
                  )}
                </div>
                {n.excerpt && (
                  <p className="mt-0.5 text-[11.5px] text-ink-400 leading-snug">
                    {n.excerpt}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </li>
  );
}

function ScoreBar({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <span
      className="inline-flex items-center gap-1"
      title={`serendipity score ${(value * 100).toFixed(1)} / 100`}
    >
      <span className="relative inline-block w-20 h-1.5 rounded-full bg-white/5 overflow-hidden">
        <span
          className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-fuchsia-400 via-cyan-400 to-lime-400"
          style={{ width: `${pct}%` }}
        />
      </span>
      <span className="text-[10px] font-mono text-ink-300">
        {value.toFixed(3)}
      </span>
    </span>
  );
}

function ExtraChips({
  extra,
  kind,
}: {
  extra: Record<string, unknown>;
  kind: MuseCardKindId;
}) {
  const chips: string[] = [];
  const num = (v: unknown) => (typeof v === "number" ? v : undefined);
  const str = (v: unknown) => (typeof v === "string" ? v : undefined);
  if (kind === "antipode" || kind === "backchannel") {
    const c = num(extra.cosine);
    if (c !== undefined) chips.push(`cos ${c.toFixed(3)}`);
    if (kind === "antipode") {
      const same = extra.same_cluster;
      if (typeof same === "boolean") {
        chips.push(same ? "same cluster" : "cross cluster");
      }
      const shared = num(extra.shared_rare_terms);
      if (shared !== undefined && shared > 1) {
        chips.push(`${shared} rare terms`);
      }
    }
  }
  if (kind === "whisper") {
    const nn = num(extra.note_count);
    const cc = num(extra.cluster_count);
    if (nn !== undefined) chips.push(`${nn} notes`);
    if (cc !== undefined) chips.push(`${cc} clusters`);
  }
  if (kind === "constellation") {
    const sz = num(extra.size);
    const cc = num(extra.cluster_count);
    const tau = num(extra.suggested_tau);
    if (sz !== undefined) chips.push(`size ${sz}`);
    if (cc !== undefined) chips.push(`${cc} clusters`);
    if (tau !== undefined) chips.push(`τ→ ${tau.toFixed(3)}`);
  }
  if (kind === "signature") {
    const nn = num(extra.note_count);
    const days = num(extra.span_days);
    const cc = num(extra.cluster_count);
    if (nn !== undefined) chips.push(`${nn}×`);
    if (days !== undefined) chips.push(`${Math.round(days)}d span`);
    if (cc !== undefined && cc > 1) chips.push(`${cc} clusters`);
  }
  if (!chips.length) return null;
  return (
    <>
      {chips.map((c) => (
        <span
          key={c}
          className="rounded-full bg-white/[0.04] ring-1 ring-white/10 px-1.5 py-0.5 text-[10px] font-mono text-ink-300"
        >
          {c}
        </span>
      ))}
    </>
  );
}

function SerendipityRing({ score }: { score: number }) {
  // Semi-circular conic gradient ring — score 0..100 -> hue sweep from
  // cool cyan → fuchsia → lime as it climbs, matching the pill.
  const clamped = Math.max(0, Math.min(100, score));
  const stopA = "#22d3ee";
  const stopB = "#e879f9";
  const stopC = "#a3e635";
  const gradient = `conic-gradient(from -90deg, ${stopA}, ${stopB} 50%, ${stopC} ${clamped}%, rgba(255,255,255,0.06) ${clamped}% 100%)`;
  return (
    <div className="relative w-14 h-14 shrink-0" title="serendipity score">
      <div
        className="w-14 h-14 rounded-full"
        style={{ background: gradient }}
      />
      <div className="absolute inset-1.5 rounded-full bg-ink-900/95 ring-1 ring-white/10 flex flex-col items-center justify-center">
        <span className="text-[13px] font-semibold text-ink-100 leading-none">
          {clamped}
        </span>
        <span className="text-[8px] font-mono uppercase tracking-widest text-ink-400 leading-none mt-0.5">
          /100
        </span>
      </div>
    </div>
  );
}

function Spinner() {
  return (
    <span
      className="inline-block w-3 h-3 rounded-full border-2 border-fuchsia-400/60 border-t-transparent animate-spin"
      aria-hidden
    />
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center h-[440px] text-center px-8">
      <div className="text-4xl mb-3 opacity-60" aria-hidden>
        ✧
      </div>
      <h3 className="text-ink-100 text-base font-medium">
        No serendipity to report — yet.
      </h3>
      <p className="mt-2 text-[12.5px] text-ink-400 max-w-md leading-snug">
        Muse needs a few more notes to notice non-obvious connections.
        Add a handful in different topics — antipodes and whispers
        emerge from cross-cluster overlap, and signatures need
        month-scale writing history to lock in.
      </p>
    </div>
  );
}
