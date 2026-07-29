import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  ClipboardCheck,
  Copy,
  Download,
  FileText,
  Play,
  Sparkles,
  ShieldCheck,
  ShieldAlert,
  Fingerprint,
  Percent,
  Trophy,
  Trash2,
  Plus,
  Quote,
  Hash,
  Ban,
  BadgeCheck,
  AlertTriangle,
  RefreshCw,
  Compass,
  BookOpenText,
  Scale,
  ScrollText,
  Braces,
} from "lucide-react";
import ApiService from "../services/api";

// ═════════════════════════════════════════════════════════════════════════
// Palette — mirrors the backend verdict/contract catalogs
// ═════════════════════════════════════════════════════════════════════════
const VERDICT_HUE = {
  verified:     { hue: "#10b981", chip: "bg-emerald-500/15 text-emerald-200 border-emerald-500/40", bar: "bg-emerald-400", text: "text-emerald-200", label: "Verified",     icon: BadgeCheck },
  partial:      { hue: "#38bdf8", chip: "bg-sky-500/15 text-sky-200 border-sky-500/40",             bar: "bg-sky-400",     text: "text-sky-200",     label: "Partial",      icon: Compass },
  hedged:       { hue: "#f59e0b", chip: "bg-amber-500/15 text-amber-200 border-amber-500/40",       bar: "bg-amber-400",   text: "text-amber-200",   label: "Hedged",       icon: AlertTriangle },
  unsupported:  { hue: "#f97316", chip: "bg-orange-500/15 text-orange-200 border-orange-500/40",    bar: "bg-orange-400",  text: "text-orange-200",  label: "Unsupported",  icon: ShieldAlert },
  contradicted: { hue: "#ef4444", chip: "bg-rose-500/15 text-rose-200 border-rose-500/40",          bar: "bg-rose-400",    text: "text-rose-200",    label: "Contradicted", icon: Ban },
  question:     { hue: "#94a3b8", chip: "bg-slate-500/15 text-slate-200 border-slate-500/40",       bar: "bg-slate-400",   text: "text-slate-200",   label: "Question",     icon: Quote },
};

const BAND_HUE = {
  excellent: { hue: "#10b981", label: "Excellent", text: "text-emerald-200" },
  solid:     { hue: "#22c55e", label: "Solid",     text: "text-emerald-200" },
  risky:     { hue: "#f59e0b", label: "Risky",     text: "text-amber-200"   },
  weak:      { hue: "#f97316", label: "Weak",      text: "text-orange-200"  },
  critical:  { hue: "#ef4444", label: "Critical",  text: "text-rose-200"    },
};

const CONTRACT_HUE = {
  strict:     { hue: "#10b981", ring: "ring-emerald-500/40", border: "border-emerald-500/50", bg: "bg-emerald-500/10", chip: "bg-emerald-500/15 text-emerald-200 border-emerald-500/40", label: "Strict" },
  balanced:   { hue: "#38bdf8", ring: "ring-sky-500/40",     border: "border-sky-500/50",     bg: "bg-sky-500/10",     chip: "bg-sky-500/15 text-sky-200 border-sky-500/40",             label: "Balanced" },
  permissive: { hue: "#f59e0b", ring: "ring-amber-500/40",   border: "border-amber-500/50",   bg: "bg-amber-500/10",   chip: "bg-amber-500/15 text-amber-200 border-amber-500/40",       label: "Permissive" },
};

// ═════════════════════════════════════════════════════════════════════════
// Helpers
// ═════════════════════════════════════════════════════════════════════════
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const fmtPct = (n, d = 1) => `${(n ?? 0).toFixed(d)}%`;
const fmtNum = (n) => `${(n ?? 0).toLocaleString()}`;
const bandHue = (b) => BAND_HUE[b] || BAND_HUE.risky;
const verdictHue = (v) => VERDICT_HUE[v] || VERDICT_HUE.partial;
const contractHue = (c) => CONTRACT_HUE[c] || CONTRACT_HUE.balanced;

function toClipboard(s) {
  try {
    navigator.clipboard.writeText(s);
  } catch {}
}

// ═════════════════════════════════════════════════════════════════════════
// Reusable atoms
// ═════════════════════════════════════════════════════════════════════════
function ScoreRing({ pct = 0, size = 180, stroke = 14, hue = "#38bdf8", label, subLabel = "fidelity" }) {
  const dashLen = 2 * Math.PI * ((size - stroke) / 2);
  const clamped = clamp(pct, 0, 100);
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
        <div className="text-4xl font-bold text-white tabular-nums">{label ?? clamped.toFixed(1)}</div>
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
        <div className={`text-2xl font-bold tabular-nums mt-1 ${hue}`}>{value}</div>
        {hint && <div className="text-[11px] text-white/50 mt-0.5">{hint}</div>}
      </CardContent>
    </Card>
  );
}

function VerdictChip({ verdict, count }) {
  const h = verdictHue(verdict);
  const Icon = h.icon;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[10px] uppercase tracking-wider font-semibold ${h.chip}`}>
      {Icon && <Icon className="w-3 h-3" />}
      {h.label}
      {typeof count === "number" && <span className="text-white/70 tabular-nums">×{count}</span>}
    </span>
  );
}

function BandBadge({ band }) {
  const h = bandHue(band);
  return (
    <span
      className={`px-2 py-0.5 rounded border text-[10px] uppercase tracking-wider font-semibold ${h.text}`}
      style={{ background: `${h.hue}22`, borderColor: `${h.hue}55` }}
    >
      {h.label}
    </span>
  );
}

function DistBar({ counts }) {
  const total = Object.values(counts || {}).reduce((s, v) => s + v, 0) || 1;
  const order = ["verified", "partial", "hedged", "unsupported", "contradicted", "question"];
  return (
    <div className="w-full h-2 rounded-full overflow-hidden bg-white/[0.06] flex">
      {order.map(v => {
        const c = counts?.[v] || 0;
        if (!c) return null;
        const pct = (c / total) * 100;
        return (
          <div
            key={v}
            className={verdictHue(v).bar}
            style={{ width: `${pct}%` }}
            title={`${verdictHue(v).label}: ${c}`}
          />
        );
      })}
    </div>
  );
}

// ═════════════════════════════════════════════════════════════════════════
// Highlighted evidence span — shows source text with the matching range hit
// ═════════════════════════════════════════════════════════════════════════
function EvidenceView({ source, evidence }) {
  if (!source) {
    return (
      <div className="text-white/40 text-sm italic p-3">
        Select a claim to see its evidence span in the source text.
      </div>
    );
  }
  const text = source.text || "";
  if (!evidence || evidence.score === 0) {
    return (
      <div className="p-3 space-y-2">
        <div className="text-[10px] uppercase tracking-widest text-white/50">
          {source.name} · no evidence range
        </div>
        <ScrollArea className="h-64 rounded border border-white/10 p-3 bg-white/[0.02]">
          <div className="text-sm text-white/80 whitespace-pre-wrap leading-relaxed">
            {text}
          </div>
        </ScrollArea>
      </div>
    );
  }
  const { start, end } = evidence;
  const before = text.slice(0, start);
  const mid = text.slice(start, end);
  const after = text.slice(end);
  return (
    <div className="p-3 space-y-2">
      <div className="flex items-center gap-2 text-[10px] uppercase tracking-widest text-white/50">
        <span>{source.name}</span>
        <span className="text-emerald-300">
          jaccard {evidence.score.toFixed(2)}
        </span>
        <span className="text-white/40">chars {start}–{end}</span>
      </div>
      <ScrollArea className="h-64 rounded border border-white/10 p-3 bg-white/[0.02]">
        <div className="text-sm text-white/70 leading-relaxed whitespace-pre-wrap">
          {before}
          <mark className="bg-emerald-500/25 text-emerald-100 rounded px-0.5 border border-emerald-500/40">
            {mid}
          </mark>
          {after}
        </div>
      </ScrollArea>
    </div>
  );
}

// ═════════════════════════════════════════════════════════════════════════
// Sparkline for the fidelity histogram (0..100 → 5 bins)
// ═════════════════════════════════════════════════════════════════════════
function FidelityBars({ leaderboard }) {
  if (!leaderboard?.length) return null;
  const rows = leaderboard.map(r => ({
    label: r.label,
    fid: r.fidelity,
    hue: bandHue(r.band).hue,
  }));
  const maxFid = 100;
  return (
    <div className="space-y-2">
      {rows.map(r => {
        const pct = (r.fid / maxFid) * 100;
        return (
          <div key={r.label} className="grid grid-cols-[100px_1fr_56px] gap-2 items-center">
            <div className="text-xs text-white/70 truncate">{r.label}</div>
            <div className="h-2 rounded-full bg-white/[0.06] overflow-hidden">
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${pct}%`, background: r.hue }}
              />
            </div>
            <div className="text-xs font-mono tabular-nums text-white/70 text-right">
              {r.fid.toFixed(1)}
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ═════════════════════════════════════════════════════════════════════════
// Main component
// ═════════════════════════════════════════════════════════════════════════
export default function AttestStudio() {
  const [defaults, setDefaults] = useState(null);
  const [seed, setSeed] = useState(null);
  const [scenarios, setScenarios] = useState([]);
  const [activeScenarioId, setActiveScenarioId] = useState(null);
  const [sources, setSources] = useState([]);
  const [responses, setResponses] = useState([]);
  const [prompt, setPrompt] = useState("");
  const [comparison, setComparison] = useState(null);
  const [activeReportIdx, setActiveReportIdx] = useState(0);
  const [activeClaimId, setActiveClaimId] = useState(null);
  const [contractPreset, setContractPreset] = useState("balanced");
  const [contractCompiled, setContractCompiled] = useState(null);
  const [contractMarkdown, setContractMarkdown] = useState("");
  const [contractVerdicts, setContractVerdicts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("ledger"); // ledger | evidence | contract | markdown

  const loadSeed = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [d, s] = await Promise.all([
        ApiService.attestDefaults(),
        ApiService.attestSeed(),
      ]);
      setDefaults(d?.defaults || null);
      setScenarios(d?.defaults?.scenarios || []);
      const seedPayload = s?.seed;
      setSeed(seedPayload);
      if (seedPayload) {
        setActiveScenarioId(seedPayload.scenario.id);
        setSources(seedPayload.scenario.sources.map(x => ({ ...x })));
        setResponses(seedPayload.scenario.responses.map(x => ({ ...x })));
        setPrompt(seedPayload.scenario.prompt);
        setComparison(seedPayload.comparison);
        setContractCompiled(seedPayload.contract);
        setContractVerdicts(seedPayload.contract_verdicts || []);
        setActiveReportIdx(0);
        setActiveClaimId(seedPayload.comparison.reports?.[0]?.claims?.[0]?.id || null);
        // Prime markdown for the seed contract
        try {
          const md = await ApiService.attestContract({ preset: "balanced" });
          setContractMarkdown(md?.markdown || "");
        } catch {}
      }
    } catch (e) {
      setError(e?.message || "Failed to load Attest defaults");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadSeed(); }, [loadSeed]);

  // ── Scenario switch ────────────────────────────────────────────────────
  const loadScenario = useCallback(async (sid) => {
    if (!sid || sid === activeScenarioId) return;
    setLoading(true);
    setError("");
    try {
      const res = await ApiService.attestScenario(sid);
      const sc = res?.scenario;
      if (!sc) throw new Error(`Scenario ${sid} not found`);
      setActiveScenarioId(sid);
      setSources(sc.sources.map(x => ({ ...x })));
      setResponses(sc.responses.map(x => ({ ...x })));
      setPrompt(sc.prompt);
      // Immediately re-score against the new scenario
      const cmp = await ApiService.attestCompare({
        sources: sc.sources,
        responses: sc.responses,
      });
      setComparison(cmp?.comparison || null);
      setActiveReportIdx(0);
      setActiveClaimId(cmp?.comparison?.reports?.[0]?.claims?.[0]?.id || null);
      await recomputeContract(contractPreset, cmp?.comparison);
    } catch (e) {
      setError(e?.message || `Failed to load scenario ${sid}`);
    } finally {
      setLoading(false);
    }
  }, [activeScenarioId, contractPreset]);

  // ── Recompute the contract for a given preset against every report ────
  const recomputeContract = useCallback(async (preset, cmpOverride) => {
    const cmp = cmpOverride || comparison;
    try {
      const compiled = await ApiService.attestContract({ preset });
      setContractCompiled(compiled?.compiled || null);
      setContractMarkdown(compiled?.markdown || "");
      if (cmp?.reports) {
        const verdicts = await Promise.all(cmp.reports.map(async r => {
          const enforced = await ApiService.attestContract({ preset, report: r });
          return {
            label: r.label,
            contract_id: enforced?.compiled?.contract_id,
            verdict: enforced?.compiled?.verdict,
          };
        }));
        setContractVerdicts(verdicts);
      }
    } catch (e) {
      // Non-fatal
    }
  }, [comparison]);

  const runComparison = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const cmp = await ApiService.attestCompare({
        sources: sources.map(s => ({ id: s.id, name: s.name, text: s.text })),
        responses: responses.map(r => ({
          label: r.label, provider: r.provider, model: r.model,
          response: r.response,
        })),
      });
      setComparison(cmp?.comparison || null);
      setActiveReportIdx(0);
      setActiveClaimId(cmp?.comparison?.reports?.[0]?.claims?.[0]?.id || null);
      await recomputeContract(contractPreset, cmp?.comparison);
    } catch (e) {
      setError(e?.message || "Comparison failed");
    } finally {
      setLoading(false);
    }
  }, [sources, responses, contractPreset, recomputeContract]);

  const onPresetChange = useCallback(async (preset) => {
    setContractPreset(preset);
    await recomputeContract(preset);
  }, [recomputeContract]);

  // ── Source / response mutation helpers ─────────────────────────────────
  const updateSource = (idx, patch) => {
    setSources(prev => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };
  const addSource = () => {
    setSources(prev => [...prev, {
      id: `src_${prev.length + 1}`,
      name: `Source ${prev.length + 1}`,
      text: "",
    }]);
  };
  const removeSource = (idx) => {
    setSources(prev => prev.filter((_, i) => i !== idx));
  };

  const updateResponse = (idx, patch) => {
    setResponses(prev => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)));
  };
  const addResponse = () => {
    setResponses(prev => [...prev, {
      label: `resp_${prev.length + 1}`,
      provider: "OpenAI",
      model: "custom",
      response: "",
    }]);
  };
  const removeResponse = (idx) => {
    setResponses(prev => prev.filter((_, i) => i !== idx));
  };

  // ── Active report + claim ──────────────────────────────────────────────
  const activeReport = comparison?.reports?.[activeReportIdx] || null;
  const activeClaim = useMemo(() => {
    if (!activeReport || !activeClaimId) return null;
    return activeReport.claims.find(c => c.id === activeClaimId) || null;
  }, [activeReport, activeClaimId]);

  const activeSource = useMemo(() => {
    if (!activeClaim?.evidence) return null;
    return sources.find(s => s.id === activeClaim.evidence.source_id) || sources[0];
  }, [activeClaim, sources]);

  const activeVerdict = contractVerdicts.find(v => v.label === activeReport?.label) || null;

  // ── Contract diff for the response picker ──────────────────────────────
  const summaryStats = useMemo(() => {
    if (!activeReport) return null;
    const rgb = bandHue(activeReport.band).hue;
    return {
      hue: rgb,
      fidelity: activeReport.fidelity,
      band: activeReport.band,
      verified: activeReport.verified_pct,
      hallucinations: activeReport.hallucination_pct,
      contradictions: activeReport.counts.contradicted,
      hedged: activeReport.hedge_pct,
      citation: activeReport.citation_density,
      claim_count: activeReport.counts.factual,
    };
  }, [activeReport]);

  const downloadReport = () => {
    if (!comparison) return;
    const blob = new Blob(
      [JSON.stringify({
        scenario_id: activeScenarioId,
        prompt,
        sources,
        comparison,
        contract: contractCompiled,
        contract_verdicts: contractVerdicts,
        exported_at: new Date().toISOString(),
      }, null, 2)],
      { type: "application/json" },
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `attest_${activeScenarioId || "custom"}_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // ═════════════════════════════════════════════════════════════════════
  // Layout
  // ═════════════════════════════════════════════════════════════════════
  return (
    <div className="min-h-[80vh] rounded-2xl overflow-hidden border border-white/10
                     bg-gradient-to-br from-[#0b1220] via-[#101828] to-[#0b1220]
                     text-white">
      {/* Header */}
      <div className="px-6 pt-6 pb-4 border-b border-white/10 bg-gradient-to-r
                       from-emerald-500/10 via-sky-500/5 to-transparent">
        <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.25em] text-emerald-300/80">
              <Fingerprint className="w-3.5 h-3.5" />
              Attest · Grounding &amp; Claim-Verification Studio
            </div>
            <div className="text-2xl md:text-3xl font-bold mt-1">
              How much of this response did the sources actually support?
            </div>
            <div className="text-white/60 text-sm mt-1 max-w-2xl">
              Deterministic. Zero LLM calls. Extract atomic claims, ground each
              against the source spans, score fidelity, catch hallucinations
              and contradictions, then compile a shippable grounding
              contract your middleware can enforce byte-for-byte.
            </div>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              onClick={loadSeed}
              variant="outline"
              size="sm"
              className="gap-1 bg-white/[0.03] border-white/15 text-white/85 hover:bg-white/10"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Reset demo
            </Button>
            <Button
              onClick={runComparison}
              size="sm"
              className="gap-1 bg-emerald-500/90 hover:bg-emerald-500 text-white"
              disabled={loading || sources.length === 0 || responses.length === 0}
            >
              <Play className="w-3.5 h-3.5" /> Score all responses
            </Button>
            <Button
              onClick={downloadReport}
              variant="outline"
              size="sm"
              className="gap-1 bg-white/[0.03] border-white/15 text-white/85 hover:bg-white/10"
              disabled={!comparison}
            >
              <Download className="w-3.5 h-3.5" /> Export JSON
            </Button>
          </div>
        </div>

        {/* Scenario chips */}
        <div className="mt-4 flex items-center gap-2 flex-wrap">
          <span className="text-[10px] uppercase tracking-widest text-white/40">
            demo scenarios
          </span>
          {scenarios.map(s => (
            <button
              key={s.id}
              onClick={() => loadScenario(s.id)}
              className={`px-2.5 py-1 rounded-full text-xs border transition-all
                          ${s.id === activeScenarioId
                            ? "bg-emerald-500/20 text-emerald-100 border-emerald-500/50"
                            : "bg-white/[0.03] text-white/70 border-white/10 hover:bg-white/10"}`}
              title={s.blurb}
            >
              {s.name}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="m-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/40 text-rose-200 text-sm flex items-center gap-2">
          <AlertTriangle className="w-4 h-4" />
          {error}
        </div>
      )}

      {/* Body */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 p-4">
        {/* Left: sources + response editor */}
        <div className="xl:col-span-4 space-y-4">
          {/* Prompt (informational) */}
          <Card className="bg-white/[0.03] border-white/10">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                <BookOpenText className="w-4 h-4 text-emerald-300" /> Prompt
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Textarea
                value={prompt}
                onChange={e => setPrompt(e.target.value)}
                placeholder="What did you ask the model? (kept for reference; the score depends on the response vs sources)"
                className="bg-black/30 border-white/10 text-white/90 text-sm min-h-[64px]"
              />
            </CardContent>
          </Card>

          {/* Sources */}
          <Card className="bg-white/[0.03] border-white/10">
            <CardHeader className="pb-2 flex flex-row items-center justify-between">
              <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                <ScrollText className="w-4 h-4 text-sky-300" /> Sources · {sources.length}
              </CardTitle>
              <Button
                onClick={addSource}
                size="sm"
                variant="outline"
                className="h-7 gap-1 bg-white/[0.03] border-white/15 text-white/85 hover:bg-white/10"
              >
                <Plus className="w-3 h-3" /> Add
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
              {sources.length === 0 && (
                <div className="text-white/40 text-xs italic">
                  No sources yet — click Add to paste in a passage.
                </div>
              )}
              {sources.map((s, i) => (
                <div key={s.id || i} className="rounded-lg border border-white/10 bg-black/20 p-2 space-y-2">
                  <div className="flex items-center gap-2">
                    <Input
                      value={s.name || ""}
                      onChange={e => updateSource(i, { name: e.target.value })}
                      placeholder="Source name"
                      className="h-7 text-xs bg-black/40 border-white/10 text-white/90"
                    />
                    <Input
                      value={s.id || ""}
                      onChange={e => updateSource(i, { id: e.target.value })}
                      placeholder="id"
                      className="h-7 text-xs bg-black/40 border-white/10 text-white/70 w-28"
                    />
                    <Button
                      onClick={() => removeSource(i)}
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-white/60 hover:text-rose-300 hover:bg-white/[0.05]"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                  <Textarea
                    value={s.text || ""}
                    onChange={e => updateSource(i, { text: e.target.value })}
                    placeholder="Paste the passage the model should ground against…"
                    className="bg-black/40 border-white/10 text-white/85 text-xs min-h-[100px] font-mono leading-relaxed"
                  />
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Responses */}
          <Card className="bg-white/[0.03] border-white/10">
            <CardHeader className="pb-2 flex flex-row items-center justify-between">
              <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                <FileText className="w-4 h-4 text-fuchsia-300" /> Responses · {responses.length}
              </CardTitle>
              <Button
                onClick={addResponse}
                size="sm"
                variant="outline"
                className="h-7 gap-1 bg-white/[0.03] border-white/15 text-white/85 hover:bg-white/10"
              >
                <Plus className="w-3 h-3" /> Add
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
              {responses.map((r, i) => (
                <div key={i} className="rounded-lg border border-white/10 bg-black/20 p-2 space-y-2">
                  <div className="flex items-center gap-2">
                    <Input
                      value={r.label || ""}
                      onChange={e => updateResponse(i, { label: e.target.value })}
                      placeholder="label"
                      className="h-7 text-xs bg-black/40 border-white/10 text-white/90 w-28"
                    />
                    <Input
                      value={r.model || ""}
                      onChange={e => updateResponse(i, { model: e.target.value })}
                      placeholder="model"
                      className="h-7 text-xs bg-black/40 border-white/10 text-white/70"
                    />
                    <Button
                      onClick={() => removeResponse(i)}
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-white/60 hover:text-rose-300 hover:bg-white/[0.05]"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                  <Textarea
                    value={r.response || ""}
                    onChange={e => updateResponse(i, { response: e.target.value })}
                    placeholder="Paste this model's response…"
                    className="bg-black/40 border-white/10 text-white/85 text-xs min-h-[100px] font-mono leading-relaxed"
                  />
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* Right: report */}
        <div className="xl:col-span-8 space-y-4">
          {!comparison && (
            <Card className="bg-white/[0.03] border-white/10">
              <CardContent className="p-8 text-center text-white/50 text-sm italic">
                <Sparkles className="w-6 h-6 mx-auto mb-2 text-emerald-300/70" />
                Loading Attest demo…
              </CardContent>
            </Card>
          )}

          {comparison && (
            <>
              {/* Leaderboard + ring */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                <Card className="bg-white/[0.03] border-white/10 lg:col-span-1">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                      <Trophy className="w-4 h-4 text-amber-300" />
                      Fidelity ring · {activeReport?.label || "—"}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="flex flex-col items-center gap-3">
                    <ScoreRing
                      pct={summaryStats?.fidelity || 0}
                      hue={summaryStats?.hue || "#38bdf8"}
                      subLabel="fidelity"
                    />
                    <div className="flex items-center gap-2 flex-wrap justify-center">
                      {activeReport?.band && <BandBadge band={activeReport.band} />}
                      {activeVerdict?.verdict?.passes === true && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[10px] uppercase tracking-wider font-semibold bg-emerald-500/15 text-emerald-200 border-emerald-500/40">
                          <ShieldCheck className="w-3 h-3" /> Contract PASS
                        </span>
                      )}
                      {activeVerdict?.verdict?.passes === false && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[10px] uppercase tracking-wider font-semibold bg-rose-500/15 text-rose-200 border-rose-500/40">
                          <ShieldAlert className="w-3 h-3" /> Contract FAIL
                        </span>
                      )}
                    </div>
                    {activeVerdict?.contract_id && (
                      <div
                        className="text-[9px] uppercase tracking-widest text-white/40 flex items-center gap-1 cursor-pointer hover:text-white/80"
                        onClick={() => toClipboard(activeVerdict.contract_id)}
                        title="Click to copy contract id"
                      >
                        contract_id · {activeVerdict.contract_id}
                        <Copy className="w-3 h-3" />
                      </div>
                    )}
                  </CardContent>
                </Card>

                <Card className="bg-white/[0.03] border-white/10 lg:col-span-2">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                      <Scale className="w-4 h-4 text-sky-300" />
                      Leaderboard · sources: {sources.length} · claims scored:{" "}
                      {activeReport?.counts?.total || 0}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="space-y-2">
                      {comparison.leaderboard.map((r, idx) => {
                        const active = r.label === activeReport?.label;
                        return (
                          <button
                            key={r.label}
                            onClick={() => {
                              const i = comparison.reports.findIndex(x => x.label === r.label);
                              setActiveReportIdx(Math.max(0, i));
                              setActiveClaimId(comparison.reports[i]?.claims?.[0]?.id || null);
                            }}
                            className={`w-full text-left px-3 py-2 rounded-lg border flex items-center gap-3 transition-all
                                        ${active
                                          ? "bg-emerald-500/10 border-emerald-500/40"
                                          : "bg-white/[0.02] border-white/10 hover:bg-white/[0.06]"}`}
                          >
                            <div className={`w-6 h-6 rounded-full grid place-items-center text-[10px] font-bold
                                             ${r.rank === 1
                                                ? "bg-amber-500/20 text-amber-200 border border-amber-500/40"
                                                : "bg-white/[0.05] text-white/60 border border-white/10"}`}>
                              {r.rank}
                            </div>
                            <div className="flex-1 min-w-0">
                              <div className="text-sm text-white/90 flex items-center gap-2 truncate">
                                <span className="font-medium">{r.label}</span>
                                {r.model && (
                                  <span className="text-[10px] text-white/50 truncate">{r.model}</span>
                                )}
                                <BandBadge band={r.band} />
                              </div>
                              <div className="mt-1">
                                <DistBar counts={comparison.reports.find(x => x.label === r.label)?.distribution} />
                              </div>
                              <div className="mt-1 flex gap-3 text-[10px] text-white/50">
                                <span>verified {fmtPct(r.verified_pct)}</span>
                                <span className="text-orange-300">halluc {fmtPct(r.hallucination_pct)}</span>
                                <span className="text-amber-300">hedge {fmtPct(r.hedge_pct)}</span>
                                <span className="text-rose-300">contra {r.contradictions}</span>
                              </div>
                            </div>
                            <div className="text-xl font-bold tabular-nums" style={{ color: bandHue(r.band).hue }}>
                              {r.fidelity.toFixed(1)}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                    <Separator className="bg-white/10" />
                    <FidelityBars leaderboard={comparison.leaderboard} />
                  </CardContent>
                </Card>
              </div>

              {/* Stat tiles */}
              {summaryStats && (
                <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
                  <StatTile
                    icon={BadgeCheck}
                    label="Verified"
                    value={fmtPct(summaryStats.verified)}
                    hue="text-emerald-200"
                  />
                  <StatTile
                    icon={ShieldAlert}
                    label="Hallucinations"
                    value={fmtPct(summaryStats.hallucinations)}
                    hue="text-orange-200"
                  />
                  <StatTile
                    icon={Ban}
                    label="Contradicted"
                    value={fmtNum(summaryStats.contradictions)}
                    hue="text-rose-200"
                  />
                  <StatTile
                    icon={AlertTriangle}
                    label="Hedged"
                    value={fmtPct(summaryStats.hedged)}
                    hue="text-amber-200"
                  />
                  <StatTile
                    icon={Percent}
                    label="Citation density"
                    value={fmtPct(summaryStats.citation)}
                    hue="text-sky-200"
                  />
                  <StatTile
                    icon={Hash}
                    label="Claims scored"
                    value={fmtNum(summaryStats.claim_count)}
                    hue="text-white/85"
                  />
                </div>
              )}

              {/* Tabs */}
              <div className="flex items-center gap-2">
                {[
                  { id: "ledger",   label: "Claim ledger", icon: ScrollText },
                  { id: "evidence", label: "Evidence",     icon: BookOpenText },
                  { id: "contract", label: "Contract",     icon: ShieldCheck },
                  { id: "markdown", label: "Markdown",     icon: Braces },
                ].map(t => {
                  const Icon = t.icon;
                  const active = tab === t.id;
                  return (
                    <button
                      key={t.id}
                      onClick={() => setTab(t.id)}
                      className={`px-3 py-1.5 rounded-full text-xs border flex items-center gap-1.5 transition-all
                                  ${active
                                    ? "bg-emerald-500/20 text-emerald-100 border-emerald-500/50"
                                    : "bg-white/[0.03] text-white/70 border-white/10 hover:bg-white/10"}`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                      {t.label}
                    </button>
                  );
                })}
              </div>

              {/* Tab content */}
              {tab === "ledger" && activeReport && (
                <Card className="bg-white/[0.03] border-white/10">
                  <CardContent className="p-0">
                    <ScrollArea className="h-[420px]">
                      <table className="w-full text-sm">
                        <thead className="sticky top-0 bg-[#101828]/95 backdrop-blur border-b border-white/10">
                          <tr className="text-[10px] uppercase tracking-widest text-white/50 text-left">
                            <th className="p-3 w-16">id</th>
                            <th className="p-3 w-32">verdict</th>
                            <th className="p-3">claim</th>
                            <th className="p-3 w-20 text-right">jaccard</th>
                            <th className="p-3 w-24">source</th>
                          </tr>
                        </thead>
                        <tbody>
                          {activeReport.claims.map(c => {
                            const h = verdictHue(c.verdict);
                            const active = c.id === activeClaimId;
                            return (
                              <tr
                                key={c.id}
                                onClick={() => setActiveClaimId(c.id)}
                                className={`border-b border-white/[0.05] cursor-pointer transition-all
                                            ${active ? "bg-emerald-500/10" : "hover:bg-white/[0.04]"}`}
                              >
                                <td className="p-3 text-white/50 font-mono text-xs">{c.id}</td>
                                <td className="p-3">
                                  <VerdictChip verdict={c.verdict} />
                                </td>
                                <td className="p-3">
                                  <div className="text-white/85 leading-relaxed">{c.text}</div>
                                  {c.verdict_reason && (
                                    <div className={`mt-1 text-[10px] ${h.text}`}>
                                      {c.verdict_reason}
                                    </div>
                                  )}
                                  {(c.entities?.length > 0 || c.numbers?.length > 0) && (
                                    <div className="mt-1 flex flex-wrap gap-1">
                                      {c.entities.slice(0, 6).map(e => (
                                        <span key={e} className="px-1.5 py-0.5 rounded bg-white/[0.05] border border-white/10 text-[9px] text-white/60 uppercase tracking-wide">
                                          {e}
                                        </span>
                                      ))}
                                      {c.numbers.slice(0, 6).map(n => (
                                        <span key={n} className="px-1.5 py-0.5 rounded bg-sky-500/10 border border-sky-500/30 text-[9px] text-sky-200 font-mono">
                                          {n}
                                        </span>
                                      ))}
                                    </div>
                                  )}
                                </td>
                                <td className="p-3 text-right font-mono tabular-nums text-xs" style={{ color: h.hue }}>
                                  {c.evidence?.score?.toFixed(2) ?? "—"}
                                </td>
                                <td className="p-3 text-xs text-white/60">
                                  {c.evidence?.source_id || "—"}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </ScrollArea>
                  </CardContent>
                </Card>
              )}

              {tab === "evidence" && (
                <Card className="bg-white/[0.03] border-white/10">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                      <BookOpenText className="w-4 h-4 text-sky-300" />
                      Evidence · {activeClaim ? `claim ${activeClaim.id}` : "—"}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="p-0">
                    {activeClaim && (
                      <div className="px-4 pb-2 flex flex-wrap gap-2 items-center border-b border-white/10">
                        <VerdictChip verdict={activeClaim.verdict} />
                        <div className="text-sm text-white/85 flex-1 min-w-0">
                          <span className="italic">"{activeClaim.text}"</span>
                        </div>
                      </div>
                    )}
                    <EvidenceView source={activeSource} evidence={activeClaim?.evidence} />
                  </CardContent>
                </Card>
              )}

              {tab === "contract" && (
                <Card className="bg-white/[0.03] border-white/10">
                  <CardHeader className="pb-2 flex flex-row items-center justify-between">
                    <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-emerald-300" />
                      Grounding contract · preset:{" "}
                      <span className={contractHue(contractPreset).chip.split(" ")[1]}>
                        {contractPreset}
                      </span>
                    </CardTitle>
                    <div className="flex items-center gap-2">
                      {["strict", "balanced", "permissive"].map(p => {
                        const h = contractHue(p);
                        const active = p === contractPreset;
                        return (
                          <button
                            key={p}
                            onClick={() => onPresetChange(p)}
                            className={`px-2.5 py-1 rounded-full text-xs border transition-all
                                        ${active ? h.chip : "bg-white/[0.03] text-white/70 border-white/10 hover:bg-white/10"}`}
                          >
                            {h.label}
                          </button>
                        );
                      })}
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    {contractCompiled && (
                      <>
                        <div className="text-[10px] uppercase tracking-widest text-white/40 flex items-center gap-1">
                          contract_id · {contractCompiled.contract_id}
                          <Copy
                            className="w-3 h-3 cursor-pointer text-white/60 hover:text-white"
                            onClick={() => toClipboard(contractCompiled.contract_id)}
                          />
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                          {Object.entries(contractCompiled.policy || {}).map(([k, v]) => (
                            <div key={k} className="flex items-center justify-between px-3 py-2 rounded-lg bg-black/25 border border-white/10">
                              <span className="text-white/60 font-mono">{k}</span>
                              <span className="text-white/90 font-mono tabular-nums">
                                {typeof v === "boolean" ? (v ? "yes" : "no") : String(v)}
                              </span>
                            </div>
                          ))}
                        </div>

                        {/* Enforcement matrix */}
                        {contractVerdicts.length > 0 && (
                          <div className="rounded-lg border border-white/10 overflow-hidden">
                            <div className="px-3 py-2 text-[10px] uppercase tracking-widest text-white/40 bg-white/[0.03]">
                              enforcement · {contractPreset} preset vs every response
                            </div>
                            <table className="w-full text-sm">
                              <thead>
                                <tr className="text-[10px] uppercase tracking-widest text-white/50 text-left border-b border-white/10">
                                  <th className="p-3">response</th>
                                  <th className="p-3 w-28">verdict</th>
                                  <th className="p-3">detail</th>
                                </tr>
                              </thead>
                              <tbody>
                                {contractVerdicts.map((cv) => (
                                  <tr key={cv.label} className="border-b border-white/[0.05]">
                                    <td className="p-3 text-white/85">{cv.label}</td>
                                    <td className="p-3">
                                      {cv.verdict?.passes ? (
                                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[10px] uppercase tracking-wider font-semibold bg-emerald-500/15 text-emerald-200 border-emerald-500/40">
                                          <ShieldCheck className="w-3 h-3" /> PASS
                                        </span>
                                      ) : (
                                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[10px] uppercase tracking-wider font-semibold bg-rose-500/15 text-rose-200 border-rose-500/40">
                                          <ShieldAlert className="w-3 h-3" /> FAIL
                                        </span>
                                      )}
                                    </td>
                                    <td className="p-3 text-xs text-white/70">
                                      {cv.verdict?.violations?.length
                                        ? cv.verdict.violations.map((v, i) => (
                                            <div key={i} className="text-rose-200/90">• {v.detail}</div>
                                          ))
                                        : <span className="text-emerald-300">all checks pass</span>}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </>
                    )}
                  </CardContent>
                </Card>
              )}

              {tab === "markdown" && (
                <Card className="bg-white/[0.03] border-white/10">
                  <CardHeader className="pb-2 flex flex-row items-center justify-between">
                    <CardTitle className="text-sm text-white/70 flex items-center gap-2">
                      <Braces className="w-4 h-4 text-fuchsia-300" />
                      Markdown export — ship it in your PR
                    </CardTitle>
                    <Button
                      onClick={() => toClipboard(contractMarkdown)}
                      variant="outline"
                      size="sm"
                      className="h-7 gap-1 bg-white/[0.03] border-white/15 text-white/85 hover:bg-white/10"
                    >
                      <ClipboardCheck className="w-3 h-3" /> Copy
                    </Button>
                  </CardHeader>
                  <CardContent>
                    <ScrollArea className="h-[380px] rounded border border-white/10 p-3 bg-black/30">
                      <pre className="text-xs text-white/85 whitespace-pre-wrap font-mono leading-relaxed">
{contractMarkdown || "…"}
                      </pre>
                    </ScrollArea>
                  </CardContent>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
