"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type {
  KilnClusterSource,
  KilnCompileInput,
  KilnHealthBand,
  KilnLengthId,
  KilnManuscript,
  KilnPresets,
  KilnStanceId,
  KilnVoiceId,
} from "@/lib/types";

type Props = {
  open: boolean;
  onClose: () => void;
  /** Optional cluster the user was inspecting when they opened Kiln —
   *  becomes the default source pick. */
  seedClusterId?: number | null;
  /** Optional prefill for question source (e.g. a Compass question the
   *  user was working on). */
  seedQuestion?: string | null;
  /** Called when the user clicks a footnote — jumps to that note in
   *  the main inspector so they can see the source atom. */
  onSelectNote?: (noteId: number) => void;
};

const BAND_STYLE: Record<KilnHealthBand, { chip: string; ring: string; label: string; hex: string }> = {
  thin: {
    chip: "bg-rose-500/15 ring-rose-400/40 text-rose-200",
    ring: "ring-rose-400/60",
    label: "thin",
    hex: "#fb7185",
  },
  draft: {
    chip: "bg-amber-500/15 ring-amber-400/40 text-amber-200",
    ring: "ring-amber-400/60",
    label: "draft",
    hex: "#fbbf24",
  },
  ready: {
    chip: "bg-sky-500/15 ring-sky-400/40 text-sky-200",
    ring: "ring-sky-400/60",
    label: "ready",
    hex: "#38bdf8",
  },
  ship: {
    chip: "bg-emerald-500/15 ring-emerald-400/40 text-emerald-200",
    ring: "ring-emerald-400/60",
    label: "ship",
    hex: "#34d399",
  },
};

function healthGradient(band: KilnHealthBand): string {
  switch (band) {
    case "ship":
      return "from-emerald-500/40 via-cyan-500/25 to-sky-500/15";
    case "ready":
      return "from-sky-500/40 via-cyan-500/25 to-violet-500/15";
    case "draft":
      return "from-amber-500/40 via-rose-500/25 to-violet-500/15";
    case "thin":
    default:
      return "from-rose-500/40 via-fuchsia-500/25 to-violet-500/15";
  }
}

export function Kiln({
  open,
  onClose,
  seedClusterId,
  seedQuestion,
  onSelectNote,
}: Props) {
  const [presets, setPresets] = useState<KilnPresets | null>(null);
  const [sources, setSources] = useState<KilnClusterSource[]>([]);
  const [sourceKind, setSourceKind] = useState<"cluster" | "question">("cluster");
  const [clusterId, setClusterId] = useState<number | null>(seedClusterId ?? null);
  const [questionText, setQuestionText] = useState(seedQuestion ?? "");
  const [length, setLength] = useState<KilnLengthId>("standard");
  const [stance, setStance] = useState<KilnStanceId>("expository");
  const [voice, setVoice] = useState<KilnVoiceId>("neutral");
  const [manuscript, setManuscript] = useState<KilnManuscript | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [markdown, setMarkdown] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      try {
        const [p, s] = await Promise.all([api.kilnPresets(), api.kilnSources()]);
        if (cancelled) return;
        setPresets(p);
        setSources(s);
        if (clusterId === null && s.length > 0) {
          setClusterId(s[0].id);
        }
      } catch (e) {
        if (!cancelled) setError(String((e as Error).message ?? e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, clusterId]);

  const currentInput: KilnCompileInput | null = useMemo(() => {
    if (sourceKind === "cluster") {
      if (clusterId === null) return null;
      return {
        source_kind: "cluster",
        source_id: clusterId,
        stance,
        length,
        voice,
      };
    }
    const q = questionText.trim();
    if (!q) return null;
    return {
      source_kind: "question",
      question: q,
      stance,
      length,
      voice,
    };
  }, [sourceKind, clusterId, questionText, stance, length, voice]);

  const compile = useCallback(async () => {
    if (!currentInput) return;
    setLoading(true);
    setError(null);
    setMarkdown(null);
    try {
      const m = await api.kilnCompile(currentInput);
      setManuscript(m);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    } finally {
      setLoading(false);
    }
  }, [currentInput]);

  // Auto-compile on first paint if we have a valid source.
  useEffect(() => {
    if (!open || manuscript || !currentInput) return;
    void compile();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, currentInput]);

  const exportMd = useCallback(async () => {
    if (!currentInput) return;
    try {
      const md = await api.kilnExportMd(currentInput);
      setMarkdown(md);
    } catch (e) {
      setError(String((e as Error).message ?? e));
    }
  }, [currentInput]);

  const copyMarkdown = useCallback(async () => {
    if (!markdown) {
      await exportMd();
      return;
    }
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    } catch {
      // no-op
    }
  }, [markdown, exportMd]);

  const downloadMarkdown = useCallback(async () => {
    let text = markdown;
    if (!text && currentInput) {
      text = await api.kilnExportMd(currentInput);
      setMarkdown(text);
    }
    if (!text) return;
    const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = manuscript?.manuscript_id
      ? `kiln-${manuscript.manuscript_id}.md`
      : "kiln.md";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }, [markdown, currentInput, manuscript]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-40 flex items-stretch bg-ink-950/85 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-label="Kiln — manuscript compiler"
    >
      <div className="relative mx-auto w-full max-w-[1600px] flex flex-col p-4 md:p-6 gap-4 overflow-hidden">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span aria-hidden className="text-2xl">🔥</span>
            <div>
              <div className="font-mono text-xs uppercase tracking-widest text-ink-300">
                kiln · manuscript compiler
              </div>
              <div className="text-sm text-ink-100">
                Compile a publish-ready draft from vault atoms — deterministic, citation-woven.
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={compile}
              disabled={!currentInput || loading}
              className="rounded-md bg-gradient-to-r from-amber-500/30 via-rose-500/30 to-fuchsia-500/30 ring-1 ring-amber-400/40 hover:ring-amber-400/70 px-3 py-1.5 font-mono text-[11px] text-ink-100 disabled:opacity-40 disabled:cursor-not-allowed transition"
            >
              {loading ? "compiling…" : manuscript ? "re-compile" : "compile"}
            </button>
            <button
              onClick={copyMarkdown}
              disabled={!manuscript}
              className="rounded-md bg-white/[0.04] ring-1 ring-white/10 hover:ring-white/30 px-3 py-1.5 font-mono text-[11px] text-ink-100 disabled:opacity-40 disabled:cursor-not-allowed transition"
            >
              {copied ? "copied ✓" : "copy md"}
            </button>
            <button
              onClick={downloadMarkdown}
              disabled={!manuscript}
              className="rounded-md bg-white/[0.04] ring-1 ring-white/10 hover:ring-white/30 px-3 py-1.5 font-mono text-[11px] text-ink-100 disabled:opacity-40 disabled:cursor-not-allowed transition"
            >
              ↓ .md
            </button>
            <button
              onClick={onClose}
              className="rounded-md bg-white/[0.04] ring-1 ring-white/10 hover:ring-white/20 px-3 py-1.5 font-mono text-[11px] text-ink-300 hover:text-ink-100 transition"
              aria-label="close kiln"
            >
              ✕ close
            </button>
          </div>
        </div>

        <div className="flex-1 grid grid-cols-1 md:grid-cols-[280px_minmax(0,1fr)_300px] gap-4 min-h-0">
          {/* Left rail — source + presets */}
          <div className="flex flex-col gap-3 overflow-y-auto pr-1">
            <SourcePicker
              sources={sources}
              sourceKind={sourceKind}
              onSourceKindChange={setSourceKind}
              clusterId={clusterId}
              onClusterChange={setClusterId}
              questionText={questionText}
              onQuestionChange={setQuestionText}
            />
            <PresetGroup
              title="Length"
              options={
                presets?.length.map((p) => ({
                  id: p.id,
                  label: p.label,
                  sub: `${p.words}w`,
                })) ?? []
              }
              value={length}
              onChange={(v) => setLength(v as KilnLengthId)}
            />
            <PresetGroup
              title="Stance"
              options={
                presets?.stance.map((p) => ({
                  id: p.id,
                  label: p.label,
                  sub: p.tagline,
                })) ?? []
              }
              value={stance}
              onChange={(v) => setStance(v as KilnStanceId)}
            />
            <PresetGroup
              title="Voice"
              options={
                presets?.voice.map((p) => ({
                  id: p.id,
                  label: p.label,
                  sub: p.opener.slice(0, 50) + (p.opener.length > 50 ? "…" : ""),
                })) ?? []
              }
              value={voice}
              onChange={(v) => setVoice(v as KilnVoiceId)}
            />

            <FormulaPanel />
          </div>

          {/* Center — manuscript */}
          <div className="flex flex-col gap-4 overflow-y-auto pr-2">
            {error && (
              <div className="rounded-lg bg-rose-500/10 ring-1 ring-rose-400/40 p-3 font-mono text-[11px] text-rose-200">
                {error}
              </div>
            )}
            {!manuscript && !loading && !error && (
              <div className="flex-1 flex items-center justify-center rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-8 text-ink-300 text-sm">
                Pick a source and hit <span className="mx-1 font-mono">compile</span> to build a manuscript.
              </div>
            )}
            {manuscript && (
              <ManuscriptView
                manuscript={manuscript}
                onSelectNote={onSelectNote}
              />
            )}
          </div>

          {/* Right rail — health */}
          <div className="flex flex-col gap-3 overflow-y-auto pr-1">
            {manuscript ? (
              <HealthRail manuscript={manuscript} onSelectNote={onSelectNote} />
            ) : (
              <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-4 text-ink-300 text-xs font-mono">
                Health metrics will appear here after compilation.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------- source picker

function SourcePicker({
  sources,
  sourceKind,
  onSourceKindChange,
  clusterId,
  onClusterChange,
  questionText,
  onQuestionChange,
}: {
  sources: KilnClusterSource[];
  sourceKind: "cluster" | "question";
  onSourceKindChange: (v: "cluster" | "question") => void;
  clusterId: number | null;
  onClusterChange: (id: number | null) => void;
  questionText: string;
  onQuestionChange: (v: string) => void;
}) {
  return (
    <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3 flex flex-col gap-3">
      <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400">
        Source
      </div>
      <div className="flex gap-2">
        {(["cluster", "question"] as const).map((k) => {
          const active = k === sourceKind;
          return (
            <button
              key={k}
              onClick={() => onSourceKindChange(k)}
              className={`flex-1 rounded-md px-2 py-1.5 font-mono text-[11px] transition ring-1 ${
                active
                  ? "bg-amber-500/20 ring-amber-400/60 text-amber-100"
                  : "bg-white/[0.02] ring-white/10 text-ink-300 hover:text-ink-100"
              }`}
            >
              {k}
            </button>
          );
        })}
      </div>
      {sourceKind === "cluster" ? (
        <div className="flex flex-col gap-1.5 max-h-[220px] overflow-y-auto">
          {sources.length === 0 && (
            <div className="text-[11px] text-ink-300 font-mono">
              No cluster large enough to compile yet. Add more notes.
            </div>
          )}
          {sources.map((s) => {
            const active = s.id === clusterId;
            return (
              <button
                key={s.id}
                onClick={() => onClusterChange(s.id)}
                className={`text-left rounded-md px-2.5 py-1.5 ring-1 transition ${
                  active
                    ? "bg-white/[0.06] ring-white/30"
                    : "bg-white/[0.02] ring-white/8 hover:ring-white/20"
                }`}
              >
                <div className="flex items-center gap-2">
                  <span
                    className="inline-block h-2 w-2 rounded-full"
                    style={{ backgroundColor: s.color }}
                  />
                  <span className="text-sm text-ink-100 truncate flex-1">
                    {s.label}
                  </span>
                  <span className="font-mono text-[10px] text-ink-400">
                    {s.size}n
                  </span>
                </div>
                {s.terms.length > 0 && (
                  <div className="mt-0.5 flex flex-wrap gap-1">
                    {s.terms.slice(0, 3).map((t) => (
                      <span
                        key={t}
                        className="text-[9px] font-mono uppercase tracking-widest text-ink-400"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </button>
            );
          })}
        </div>
      ) : (
        <textarea
          value={questionText}
          onChange={(e) => onQuestionChange(e.target.value)}
          placeholder="A research question — e.g. 'When is a vector index actually worth the operational cost?'"
          className="min-h-[110px] rounded-md bg-white/[0.02] ring-1 ring-white/10 focus:ring-amber-400/60 outline-none px-2.5 py-2 text-sm text-ink-100 placeholder:text-ink-500"
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------- preset group

function PresetGroup({
  title,
  options,
  value,
  onChange,
}: {
  title: string;
  options: { id: string; label: string; sub?: string }[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3 flex flex-col gap-2">
      <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400">
        {title}
      </div>
      <div className="flex flex-col gap-1">
        {options.map((o) => {
          const active = o.id === value;
          return (
            <button
              key={o.id}
              onClick={() => onChange(o.id)}
              className={`text-left rounded-md px-2.5 py-1.5 ring-1 transition ${
                active
                  ? "bg-amber-500/12 ring-amber-400/50"
                  : "bg-white/[0.02] ring-white/8 hover:ring-white/20"
              }`}
            >
              <div
                className={`text-sm ${
                  active ? "text-amber-100" : "text-ink-100"
                }`}
              >
                {o.label}
              </div>
              {o.sub && (
                <div className="text-[10px] font-mono text-ink-400 truncate">
                  {o.sub}
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ---------------------------------------------------------- formula panel

function FormulaPanel() {
  return (
    <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3 text-[10px] font-mono text-ink-400 leading-relaxed">
      <div className="uppercase tracking-widest text-ink-300 mb-1">Physics</div>
      <div>
        health = 100 · mean(coverage<sub>section</sub>)
      </div>
      <div>coverage = words_placed / word_budget</div>
      <div>
        quote_score = length_fit · info · (1 + 0.05·caps)
      </div>
      <div>
        manuscript_id = SHA-256(config + sorted note_ids)[:16]
      </div>
      <div className="mt-1 text-ink-500">
        Every sentence is verbatim from a vault note. No LLM in the loop.
      </div>
    </div>
  );
}

// ---------------------------------------------------------- manuscript

function ManuscriptView({
  manuscript,
  onSelectNote,
}: {
  manuscript: KilnManuscript;
  onSelectNote?: (noteId: number) => void;
}) {
  return (
    <article className="rounded-2xl bg-gradient-to-b from-white/[0.04] to-white/[0.01] ring-1 ring-white/10 p-6 md:p-8 shadow-inner">
      <header className="border-b border-white/10 pb-4 mb-6">
        <div className="font-mono text-[10px] uppercase tracking-widest text-amber-300/80 mb-2">
          {manuscript.source_kind === "cluster" ? "compiled from cluster" : "compiled from question"}
          {" · "}
          {manuscript.source_label}
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold text-ink-100 leading-tight">
          {manuscript.title}
        </h1>
        <div className="mt-1 text-sm text-ink-300">{manuscript.subtitle}</div>
        <div className="mt-3 text-sm text-ink-300 italic border-l-2 border-amber-400/40 pl-3">
          {manuscript.opener}
        </div>
      </header>

      {manuscript.sections.map((sec) => (
        <SectionBlock
          key={sec.id}
          section={sec}
          onSelectNote={onSelectNote}
        />
      ))}

      <div className="border-t border-white/10 mt-8 pt-4">
        <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400 mb-2">
          Footnotes
        </div>
        <ol className="text-xs text-ink-300 space-y-1">
          {manuscript.footnotes.map((fn) => (
            <li key={fn.number} className="flex items-start gap-2">
              <button
                onClick={() => onSelectNote?.(fn.note_id)}
                className="font-mono text-amber-300 hover:text-amber-200 transition"
                title="Jump to source note"
              >
                [{fn.number}]
              </button>
              <span className="flex-1">
                <span className="text-ink-100">{fn.title}</span>{" "}
                <span className="text-ink-500">
                  · note #{fn.note_id}
                  {fn.reuse_count > 1 ? ` · reused ×${fn.reuse_count}` : ""}
                </span>
              </span>
              {fn.cluster_color && (
                <span
                  className="inline-block h-2 w-2 rounded-full mt-1.5"
                  style={{ backgroundColor: fn.cluster_color }}
                  title={`cluster ${fn.cluster_id}`}
                />
              )}
            </li>
          ))}
        </ol>
      </div>
    </article>
  );
}

const CONNECTORS: Record<string, string[]> = {
  overview: ["First,", "To orient,", "Broadly,"],
  what: ["More precisely,", "Concretely,", "In terms of shape,"],
  why: ["Crucially,", "The reason this matters:", "The stakes:"],
  how: ["Mechanically,", "Under the hood,", "The moving parts:"],
  implications: ["Downstream,", "The knock-on:", "Second-order,"],
  conclusion: ["Net-net,", "In short,", "The compressed take:"],
  introduction: ["To open,", "The setup:", "Framing first,"],
  thesis: ["The claim:", "The position:", "Sharply put,"],
  evidence: ["Observation:", "In practice,", "The vault has seen:"],
  counter: ["The strongest objection:", "Against this,", "Not everyone agrees:"],
  rebuttal: ["Even so,", "The objection doesn't hold:", "Answering that,"],
  origin: ["It began this way:", "Roots first:", "The story opens:"],
  development: ["Then,", "As it matured,", "The next turn:"],
  turning: ["The break:", "That was the pivot:", "The trajectory reset:"],
  present: ["Today,", "Where it stands now:", "The current state:"],
  trajectory: ["Looking forward,", "The next chapter:", "The compounding move:"],
  framing: ["To set the frame,", "The scaffolding:", "The axes:"],
  dim1: ["Mechanism first:", "The engine:", "How it runs:"],
  dim2: ["The impact side:", "What it moves:", "The delta:"],
  dim3: ["The cost side:", "The friction:", "What it takes:"],
  synthesis: ["Weaving them together:", "The composite picture:", "Read as a whole:"],
};

function SectionBlock({
  section,
  onSelectNote,
}: {
  section: KilnManuscript["sections"][number];
  onSelectNote?: (noteId: number) => void;
}) {
  const connectors = CONNECTORS[section.id] ?? ["·"];
  return (
    <section className="mb-6">
      <div className="flex items-baseline gap-3 mb-2">
        <h2 className="text-lg md:text-xl font-medium text-ink-100">
          {section.label}
        </h2>
        <span className="font-mono text-[10px] text-ink-500 tracking-wide">
          {section.word_count}w / {section.word_budget}w
        </span>
        <CoverageChip coverage={section.coverage} />
      </div>
      {section.lead_in && (
        <div className="text-xs text-ink-400 italic mb-3">{section.lead_in}</div>
      )}
      {section.body_paragraphs.length === 0 ? (
        <div className="text-sm text-ink-500 italic">
          (No sentence fit this section — the vault is thin here.)
        </div>
      ) : (
        <div className="space-y-3">
          {section.body_paragraphs.map((para, pi) => {
            const connector = connectors[pi % connectors.length];
            return (
              <p key={pi} className="text-[15px] leading-relaxed text-ink-100">
                <span className="text-amber-300/70 font-mono text-[11px] mr-1.5">
                  {connector}
                </span>
                {para.map((s, si) => (
                  <span key={si}>
                    {s.text}
                    <sup>
                      <button
                        onClick={() => onSelectNote?.(s.note_id)}
                        className="text-amber-300 hover:text-amber-200 transition font-mono ml-0.5"
                        title={`Source note #${s.note_id}`}
                      >
                        [{s.footnote}]
                      </button>
                    </sup>{" "}
                  </span>
                ))}
              </p>
            );
          })}
        </div>
      )}
      {section.pull_quote && (
        <blockquote className="mt-4 border-l-4 border-amber-400/60 pl-4 py-2 bg-amber-500/[0.04] rounded-r-lg">
          <div className="text-[10px] font-mono uppercase tracking-widest text-amber-300/80 mb-1">
            Pull quote
          </div>
          <div className="text-base italic text-ink-100">
            “{section.pull_quote.text}”
          </div>
          <button
            onClick={() => onSelectNote?.(section.pull_quote!.note_id)}
            className="mt-1 text-[10px] font-mono text-amber-300 hover:text-amber-200"
          >
            — source [{section.pull_quote.footnote}]
          </button>
        </blockquote>
      )}
    </section>
  );
}

function CoverageChip({ coverage }: { coverage: number }) {
  const pct = Math.round(coverage * 100);
  let cls = "bg-rose-500/15 ring-rose-400/40 text-rose-200";
  if (coverage >= 0.85) cls = "bg-emerald-500/15 ring-emerald-400/40 text-emerald-200";
  else if (coverage >= 0.55) cls = "bg-sky-500/15 ring-sky-400/40 text-sky-200";
  else if (coverage >= 0.3) cls = "bg-amber-500/15 ring-amber-400/40 text-amber-200";
  return (
    <span
      className={`font-mono text-[10px] uppercase tracking-widest ring-1 rounded-full px-2 py-0.5 ${cls}`}
    >
      cov {pct}%
    </span>
  );
}

// ---------------------------------------------------------- health rail

function HealthRail({
  manuscript,
  onSelectNote,
}: {
  manuscript: KilnManuscript;
  onSelectNote?: (noteId: number) => void;
}) {
  const style = BAND_STYLE[manuscript.health.band];
  return (
    <div className="flex flex-col gap-3">
      <div
        className={`rounded-2xl bg-gradient-to-br ${healthGradient(
          manuscript.health.band,
        )} ring-1 ring-white/10 p-4 flex flex-col items-center gap-2`}
      >
        <HealthRing score={manuscript.health.score} hex={style.hex} />
        <div className="text-center">
          <div className="font-mono text-[10px] uppercase tracking-widest text-ink-300">
            manuscript health
          </div>
          <div className="text-lg font-semibold text-ink-100">
            {manuscript.health.score} · {style.label}
          </div>
        </div>
      </div>

      <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3 grid grid-cols-2 gap-2">
        <Metric label="words" value={`${manuscript.actual_word_count}/${manuscript.target_word_count}`} />
        <Metric label="sections" value={String(manuscript.sections.length)} />
        <Metric label="footnotes" value={String(manuscript.footnotes.length)} />
        <Metric
          label="flesch"
          value={String(manuscript.health.readability_flesch)}
        />
        <Metric
          label="redundancy"
          value={`${Math.round(manuscript.health.redundancy_ratio * 100)}%`}
        />
        <Metric
          label="cite diversity"
          value={`${Math.round(manuscript.health.citation_diversity * 100)}%`}
        />
      </div>

      <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3">
        <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400 mb-2">
          Section coverage
        </div>
        <div className="flex flex-col gap-1.5">
          {manuscript.sections.map((sec) => (
            <div key={sec.id} className="flex items-center gap-2">
              <div className="w-20 truncate text-[11px] text-ink-200">
                {sec.label}
              </div>
              <div className="flex-1 h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-amber-400 via-rose-400 to-fuchsia-400"
                  style={{ width: `${Math.min(100, sec.coverage * 100)}%` }}
                />
              </div>
              <div className="w-8 text-right font-mono text-[10px] text-ink-400">
                {Math.round(sec.coverage * 100)}%
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3">
        <div className="font-mono text-[10px] uppercase tracking-widest text-ink-400 mb-2">
          Top pull quotes
        </div>
        {manuscript.pull_quotes.length === 0 ? (
          <div className="text-[11px] text-ink-500">No quote candidates yet.</div>
        ) : (
          <div className="flex flex-col gap-2">
            {manuscript.pull_quotes.map((q, i) => (
              <button
                key={i}
                onClick={() => onSelectNote?.(q.note_id)}
                className="text-left rounded-md bg-white/[0.02] ring-1 ring-white/10 hover:ring-amber-400/50 p-2 transition"
                title="Jump to source note"
              >
                <div className="text-[11px] italic text-ink-200 line-clamp-3">
                  “{q.text}”
                </div>
                <div className="mt-1 flex items-center gap-2 text-[10px] font-mono text-ink-400">
                  <span>score {q.quote_score.toFixed(2)}</span>
                  <span className="text-amber-300">[{q.footnote}]</span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-2xl bg-white/[0.02] ring-1 ring-white/10 p-3 text-[10px] font-mono text-ink-400">
        <div className="uppercase tracking-widest text-ink-300 mb-1">
          Manuscript id
        </div>
        <div className="break-all text-ink-100">{manuscript.manuscript_id}</div>
        <div className="mt-1 text-ink-500">
          Deterministic — same source + same preset → same id.
        </div>
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md bg-white/[0.02] ring-1 ring-white/8 px-2 py-1.5">
      <div className="font-mono text-[9px] uppercase tracking-widest text-ink-400">
        {label}
      </div>
      <div className="text-sm text-ink-100 truncate">{value}</div>
    </div>
  );
}

function HealthRing({ score, hex }: { score: number; hex: string }) {
  // Conic-gradient ring; deterministic, no chart lib.
  const clamped = Math.max(0, Math.min(100, score));
  const bg = `conic-gradient(${hex} ${clamped * 3.6}deg, rgba(255,255,255,0.05) ${
    clamped * 3.6
  }deg)`;
  return (
    <div
      className="relative w-32 h-32 rounded-full grid place-items-center"
      style={{ background: bg }}
      aria-label={`manuscript health ${score}/100`}
    >
      <div className="absolute inset-2 rounded-full bg-ink-950/90 grid place-items-center ring-1 ring-white/5">
        <div className="text-center">
          <div className="text-2xl font-semibold text-ink-100">{clamped}</div>
          <div className="text-[9px] font-mono uppercase tracking-widest text-ink-400">
            /100
          </div>
        </div>
      </div>
    </div>
  );
}
