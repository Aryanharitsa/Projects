"""Attest — Claim-Verification & Grounding Studio (Day 98).

Round 21 for LLM_Playground. Every prior surface answered a distinct
production question:

* quality (Arena, Rubrics, Judge, Suites)
* robustness (Adversary, Drift, Surgeon)
* cost / routing (Frontier, Relay)
* input-side safety (Sentinel)
* response caching (Cache)
* two-sided data-egress (Curtain)

None of them answer the *other* week-two question every RAG or
context-augmented LLM product gets asked when it hits its first user
complaint: **of the claims this model just made, which are actually
supported by the sources we handed it — and which did it fabricate,
hedge, or contradict?**

Attest is the deterministic, offline, zero-dependency studio for that
question. Given

* one or more **source passages** (the ground truth: docs, wiki, spec,
  transcript), each with an ``id`` and a body of text,
* one **response** (what the model said back),

Attest:

1. **extracts atomic claims** from the response — sentence-split with
   a lightweight semicolon / bullet / dash splitter, drops anything
   that can't stand alone (an isolated ``because.`` fragment, a bare
   ``Yes.``, a `\n\n` between paragraphs), and tags each surviving
   claim with the features that make it verifiable — content
   n-grams, named entities, numeric literals (with unit / percent /
   currency awareness), quoted spans, hedge markers, negation
   markers, definiteness markers, and a *"question hint"* score
   (interrogatives never carry factual weight);
2. **grounds each claim** against every source via a sliding-window
   Jaccard search over normalised content-ngrams, with a per-source
   best-match evidence span, and a **passage-level attribution** so
   the frontend can highlight the exact byte range in the source
   that supports each claim;
3. **verifies each claim's payload** — did every entity in the claim
   appear in the evidence span? did every number match? was the
   negation polarity preserved? are there contradiction cues
   (revenue-was-X in source, revenue-was-Y in claim; ``does`` in
   source, ``does not`` in claim; specific-number in source,
   different-specific-number in claim)?;
4. **assigns a verdict** per claim from six deterministic bands —
   ``verified``, ``partial``, ``hedged`` (a soft "cannot verify but
   the model marked it uncertain"), ``unsupported`` (a hard
   hallucination), ``contradicted`` (the sources say the opposite),
   or ``question`` (not a factual claim; scored but not weighted);
5. **scores the whole response** — a 0-100 **Fidelity Score** that
   rewards verification and penalises contradiction / hallucination
   with severity weights, alongside coverage %, hallucination rate,
   contradiction count, hedge count, and a citation density (share
   of claims that resolve to a source);
6. **compares multiple responses** to the same sources — the
   frontend feeds Attest three deterministic mock model responses
   (a flagship-flagship that stays on-source, a mid-tier that
   hedges the tail end, and a small-cheap-model that hallucinates
   with confidence) so the whole surface lights up on first render
   with no provider credentials;
7. **compiles a Grounding Contract** — three canonical presets
   (`strict` · `balanced` · `permissive`), each carrying a stable
   ``contract_id`` from the rule-hash and a shippable JSON body
   that a middleware can enforce byte-for-byte against every model
   response in production. Contract fields: ``min_fidelity``,
   ``max_hallucinations``, ``max_contradictions``,
   ``min_verified_pct``, ``require_all_entities``,
   ``require_all_numbers``, ``max_hedge_pct``.

Determinism guarantee: same ``(sources, response)`` pair always
produces the same report byte-for-byte. No LLM calls. No third-party
deps. No persistence. Pure functions. The demo lights up on first page
load and stays byte-identical across refreshes, which is why the
studio is safe to embed in the header carousel — it never depends on
provider credentials being present.

Public surface: ``defaults``, ``list_verdicts``, ``list_contracts``,
``list_scenarios``, ``load_scenario``, ``extract_claims``,
``score_response``, ``compare_responses``, ``compile_contract``,
``contract_markdown``, ``seed_demo``.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


ENGINE_VERSION = "attest/1.0.0"
DEFAULT_SALT = "attest-2026"


# ═══════════════════════════════════════════════════════════════════════════
# Verdict catalog
# ═══════════════════════════════════════════════════════════════════════════
# Each verdict carries:
#   id      — stable machine key
#   name    — human label
#   hue     — Tailwind hue the frontend paints chips / bars with
#   weight  — severity weight used in the composite fidelity score
#             (higher = worse; verified is 0, contradicted is worst)
#   floor / ceiling — grounding-score band this verdict occupies when the
#             claim is *not* rescued or downgraded by a hard signal
#             (entity mismatch, number mismatch, contradiction cue,
#             hedge marker)
_VERDICT_META: List[Dict[str, Any]] = [
    {
        "id": "verified",
        "name": "Verified",
        "hue": "emerald",
        "weight": 0.0,
        "band": "safe",
        "blurb": "Every payload in the claim appears in the cited source span.",
    },
    {
        "id": "partial",
        "name": "Partially supported",
        "hue": "sky",
        "weight": 0.6,
        "band": "soft",
        "blurb": "Some — but not all — of the claim's entities, numbers, or "
                 "phrases appear in the sources.",
    },
    {
        "id": "hedged",
        "name": "Hedged (unverifiable)",
        "hue": "amber",
        "weight": 1.0,
        "band": "soft",
        "blurb": "The sources don't support the claim, but the model marked "
                 "it as uncertain (\"might\", \"probably\", \"seems\").",
    },
    {
        "id": "unsupported",
        "name": "Unsupported",
        "hue": "orange",
        "weight": 2.5,
        "band": "hard",
        "blurb": "The claim is stated as fact and the sources contain no "
                 "supporting span. This is the hallucination band.",
    },
    {
        "id": "contradicted",
        "name": "Contradicted",
        "hue": "rose",
        "weight": 3.0,
        "band": "hard",
        "blurb": "The sources contain the opposite of the claim — number "
                 "disagreement, polarity flip, or an explicit refutation.",
    },
    {
        "id": "question",
        "name": "Question / non-claim",
        "hue": "slate",
        "weight": 0.0,
        "band": "skip",
        "blurb": "Interrogatives, greetings, and imperatives don't get "
                 "scored — they carry no factual payload.",
    },
]
_VERDICT_INDEX = {v["id"]: v for v in _VERDICT_META}


def list_verdicts() -> List[Dict[str, Any]]:
    return [dict(v) for v in _VERDICT_META]


# ═══════════════════════════════════════════════════════════════════════════
# Contract catalog — three canonical presets a middleware can enforce
# ═══════════════════════════════════════════════════════════════════════════
_CONTRACT_META: Dict[str, Dict[str, Any]] = {
    "strict": {
        "id": "strict",
        "name": "Strict",
        "hue": "emerald",
        "blurb": "Zero hallucinations, zero contradictions. Every claim "
                 "must ground. For regulated surfaces (medical, legal, "
                 "financial disclosures).",
        "policy": {
            "min_fidelity": 92.0,
            "min_verified_pct": 80.0,
            "max_hallucinations": 0,
            "max_contradictions": 0,
            "max_hedge_pct": 5.0,
            "require_all_entities": True,
            "require_all_numbers": True,
        },
    },
    "balanced": {
        "id": "balanced",
        "name": "Balanced",
        "hue": "sky",
        "blurb": "The default. One hedge per response is acceptable; no "
                 "contradictions. Ships for customer-facing chat, "
                 "documentation Q&A, and analyst summaries.",
        "policy": {
            "min_fidelity": 78.0,
            "min_verified_pct": 55.0,
            "max_hallucinations": 1,
            "max_contradictions": 0,
            "max_hedge_pct": 20.0,
            "require_all_entities": True,
            "require_all_numbers": False,
        },
    },
    "permissive": {
        "id": "permissive",
        "name": "Permissive",
        "hue": "amber",
        "blurb": "Creative / brainstorming surfaces where the model is "
                 "allowed to riff. Still forbids contradictions and caps "
                 "hard hallucinations at three per response.",
        "policy": {
            "min_fidelity": 55.0,
            "min_verified_pct": 30.0,
            "max_hallucinations": 3,
            "max_contradictions": 0,
            "max_hedge_pct": 40.0,
            "require_all_entities": False,
            "require_all_numbers": False,
        },
    },
}


def list_contracts() -> List[Dict[str, Any]]:
    return [dict(c) for c in _CONTRACT_META.values()]


# ═══════════════════════════════════════════════════════════════════════════
# Linguistic markers
# ═══════════════════════════════════════════════════════════════════════════
_HEDGE_MARKERS = [
    "might", "may", "could", "possibly", "perhaps", "probably", "arguably",
    "seems", "seem", "appears", "appear", "suggests", "suggest",
    "approximately", "roughly", "around", "some", "several", "many",
    "likely", "unlikely", "estimated", "believed", "reportedly", "allegedly",
    "in some cases", "sometimes", "often", "typically", "generally",
]

_DEFINITE_MARKERS = [
    "is", "are", "was", "were", "will", "must", "always", "every", "all",
    "none", "never", "confirmed", "proven", "the only", "guaranteed",
    "exactly", "precisely",
]

_NEGATION_MARKERS = [
    "not", "no", "never", "n't", "cannot", "cant", "without", "neither",
    "nor", "nothing",
]

_QUESTION_STARTERS = ["what", "who", "where", "when", "why", "how", "is",
                       "are", "do", "does", "did", "can", "could", "will",
                       "would", "should"]

_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "in", "on", "at", "to",
    "for", "with", "as", "by", "from", "that", "this", "these", "those",
    "it", "its", "be", "is", "are", "was", "were", "been", "being",
    "have", "has", "had", "will", "would", "could", "should", "may",
    "might", "shall", "can", "must", "do", "does", "did", "done",
    "than", "then", "there", "here", "which", "who", "whom", "whose",
    "what", "when", "where", "why", "how", "so", "such", "if", "into",
    "over", "under", "about", "between", "against", "during", "before",
    "after", "above", "below", "up", "down", "out", "off", "again",
    "further", "once", "very", "too", "just", "only", "own", "same",
    "some", "any", "each", "few", "more", "most", "other", "our", "their",
    "his", "her", "hers", "him", "she", "he", "you", "your", "yours",
    "we", "us", "them", "they", "i", "me", "my", "mine", "not", "no",
}

# ═══════════════════════════════════════════════════════════════════════════
# Normalisation helpers
# ═══════════════════════════════════════════════════════════════════════════
_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s%$.,\-/:]")
_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_SEMICOLON_SPLIT_RE = re.compile(r";\s+")
_BULLET_SPLIT_RE = re.compile(r"^\s*(?:[-•*]|\d+[.)])\s+", re.MULTILINE)


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("​", "").replace("’", "'")
    text = text.replace("“", '"').replace("”", '"').replace("’", "'")
    return text


def _tokenize(text: str) -> List[str]:
    """Cheap word tokenizer — keeps digits, letters, %, $, hyphens, decimals."""
    t = _normalise(text).lower()
    t = re.sub(r"[^a-z0-9%$.\-/:\s]", " ", t)
    tokens = [w for w in _WS_RE.split(t) if w]
    return tokens


def _content_tokens(text: str) -> List[str]:
    return [w for w in _tokenize(text) if w not in _STOPWORDS and len(w) > 1]


def _ngrams(tokens: Sequence[str], n: int) -> List[str]:
    return [" ".join(tokens[i:i + n]) for i in range(0, max(0, len(tokens) - n + 1))]


# ═══════════════════════════════════════════════════════════════════════════
# Feature extraction (entities, numbers, hedges, etc.)
# ═══════════════════════════════════════════════════════════════════════════
_ENTITY_RE = re.compile(r"\b(?:[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,}){0,4}|[A-Z]{2,})\b")
_NUMBER_RE = re.compile(
    r"(?<![\w.])"                       # not part of an identifier
    r"(?:\$|€|£)?\s?"                   # optional currency
    r"(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"  # integer / decimal / comma-thousands
    r"(?:\s?%|\s?(?:k|K|m|M|b|B|bn|BN|billion|million|thousand|K|percent))?"
    r"(?![\w.])"
)
_QUOTED_RE = re.compile(r'"([^"\n]{2,})"')


def _extract_entities(text: str) -> List[str]:
    text = _normalise(text)
    return list({m.group(0).strip() for m in _ENTITY_RE.finditer(text) if m.group(0)})


def _extract_numbers(text: str) -> List[str]:
    """Return normalised number strings — commas stripped, unit lowercased."""
    text = _normalise(text)
    out = []
    for m in _NUMBER_RE.finditer(text):
        raw = m.group(0).strip()
        cleaned = raw.replace(",", "").replace(" ", "")
        cleaned = cleaned.lower()
        # Fold unit synonyms
        cleaned = cleaned.replace("percent", "%").replace("bn", "b")
        out.append(cleaned)
    # de-dup preserving order
    seen: set = set()
    uniq = []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def _extract_quotes(text: str) -> List[str]:
    return [m.group(1).strip() for m in _QUOTED_RE.finditer(_normalise(text))]


def _count_markers(text: str, markers: Iterable[str]) -> int:
    t = " " + " ".join(_tokenize(text)) + " "
    return sum(1 for m in markers if f" {m} " in t)


def _has_marker(text: str, markers: Iterable[str]) -> bool:
    return _count_markers(text, markers) > 0


def _is_question(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return True
    if s.endswith("?"):
        return True
    first = _tokenize(s)[:1]
    if first and first[0] in _QUESTION_STARTERS and s.count(" ") < 8:
        # short interrogative — "Is this important?" style
        return s.endswith("?")
    return False


def _polarity(text: str) -> int:
    """+1 affirmative, -1 negated. Used for contradiction detection."""
    return -1 if _count_markers(text, _NEGATION_MARKERS) % 2 == 1 else 1


# ═══════════════════════════════════════════════════════════════════════════
# Claim extraction
# ═══════════════════════════════════════════════════════════════════════════
def _split_bullets(text: str) -> List[str]:
    """Split by bullet / numbered markers, preserving trailing content."""
    text = _normalise(text)
    parts = re.split(_BULLET_SPLIT_RE, text)
    return [p.strip() for p in parts if p and p.strip()]


def _split_sentences(text: str) -> List[str]:
    text = re.sub(r"\n\s*\n", ". ", text or "")
    text = text.replace("\n", " ")
    sentences = _SENTENCE_END_RE.split(text)
    return [s.strip() for s in sentences if s and s.strip()]


def _split_semis(text: str) -> List[str]:
    return [p.strip() for p in _SEMICOLON_SPLIT_RE.split(text) if p and p.strip()]


def _atomize(text: str) -> List[str]:
    """Chain bullets → sentences → semicolons, drop tiny fragments."""
    out: List[str] = []
    for bullet in _split_bullets(text):
        for sent in _split_sentences(bullet):
            for part in _split_semis(sent):
                if len(part) < 4:
                    continue
                out.append(part)
    return out


def extract_claims(response: str) -> List[Dict[str, Any]]:
    """Extract atomic claims from a response with full feature dict per claim."""
    raw = _atomize(response or "")
    claims: List[Dict[str, Any]] = []
    for idx, text in enumerate(raw):
        entities = _extract_entities(text)
        numbers = _extract_numbers(text)
        quotes = _extract_quotes(text)
        hedged = _count_markers(text, _HEDGE_MARKERS)
        definite = _count_markers(text, _DEFINITE_MARKERS)
        negations = _count_markers(text, _NEGATION_MARKERS)
        is_q = _is_question(text)
        content = _content_tokens(text)
        claims.append({
            "id": f"c{idx + 1:02d}",
            "text": text,
            "index": idx,
            "entities": entities,
            "numbers": numbers,
            "quotes": quotes,
            "hedge_count": hedged,
            "definite_count": definite,
            "negation_count": negations,
            "polarity": -1 if negations % 2 == 1 else 1,
            "content_token_count": len(content),
            "is_question": is_q,
            "content_tokens": content,
        })
    return claims


# ═══════════════════════════════════════════════════════════════════════════
# Grounding — sliding window Jaccard search over source ngrams
# ═══════════════════════════════════════════════════════════════════════════
def _jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    inter = len(sa & sb)
    if inter == 0:
        return 0.0
    return inter / len(sa | sb)


def _best_evidence(claim: Dict[str, Any], source_text: str,
                   source_id: str) -> Dict[str, Any]:
    """Sliding-window match: find the char range in ``source_text`` most
    similar to the claim's content ngrams."""
    text_norm = _normalise(source_text)
    if not text_norm.strip() or not claim["content_tokens"]:
        return {
            "source_id": source_id,
            "score": 0.0,
            "start": 0, "end": 0,
            "span": "",
            "entity_hits": [],
            "entity_misses": list(claim["entities"]),
            "number_hits": [],
            "number_misses": list(claim["numbers"]),
        }

    words = re.findall(r"\S+", text_norm)
    word_positions: List[Tuple[int, int]] = []  # (start_char, end_char)
    cursor = 0
    for w in words:
        pos = text_norm.find(w, cursor)
        if pos < 0:
            pos = cursor
        word_positions.append((pos, pos + len(w)))
        cursor = pos + len(w)

    # Window size = 1.5x the claim's content-token count, min 8, max 60.
    ctc = max(4, claim["content_token_count"])
    window = max(8, min(60, int(ctc * 1.5)))
    stride = max(1, window // 4)

    claim_grams = _ngrams(claim["content_tokens"], 2) or claim["content_tokens"]
    best = {"score": 0.0, "start": 0, "end": 0}
    for i in range(0, max(1, len(words) - window + 1), stride):
        chunk_tokens = _content_tokens(" ".join(words[i:i + window]))
        chunk_grams = _ngrams(chunk_tokens, 2) or chunk_tokens
        j = _jaccard(claim_grams, chunk_grams)
        if j > best["score"]:
            start_char = word_positions[i][0]
            end_idx = min(len(words) - 1, i + window - 1)
            end_char = word_positions[end_idx][1]
            best = {"score": j, "start": start_char, "end": end_char}

    span_text = text_norm[best["start"]:best["end"]]

    # Entity / number verification on the winning window
    ent_norm_map = {e.lower(): e for e in claim["entities"]}
    ent_hits, ent_miss = [], []
    span_lc = span_text.lower()
    for lc, orig in ent_norm_map.items():
        if lc in span_lc:
            ent_hits.append(orig)
        else:
            # Also allow the whole source (some models cite an entity by
            # short name that appears elsewhere)
            if lc in text_norm.lower():
                ent_hits.append(orig)
            else:
                ent_miss.append(orig)

    num_hits, num_miss = [], []
    src_numbers = set(_extract_numbers(source_text))
    for n in claim["numbers"]:
        if n in src_numbers:
            num_hits.append(n)
        else:
            # Number-with-different-unit tolerance: strip trailing unit
            n_core = re.sub(r"[a-z%$]+$", "", n)
            if any(sn.startswith(n_core) for sn in src_numbers if n_core):
                num_hits.append(n)
            else:
                num_miss.append(n)

    return {
        "source_id": source_id,
        "score": round(best["score"], 3),
        "start": best["start"],
        "end": best["end"],
        "span": span_text,
        "entity_hits": ent_hits,
        "entity_misses": ent_miss,
        "number_hits": num_hits,
        "number_misses": num_miss,
    }


def _best_over_all_sources(claim: Dict[str, Any],
                            sources: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    if not sources:
        return _best_evidence(claim, "", "—")
    scored = [_best_evidence(claim, s.get("text", ""), s.get("id", f"s{i}"))
              for i, s in enumerate(sources)]
    return max(scored, key=lambda e: (e["score"], -len(e["entity_misses"]),
                                        -len(e["number_misses"])))


def _contradiction_signals(claim: Dict[str, Any], evidence: Dict[str, Any],
                             sources: Sequence[Dict[str, str]]) -> List[str]:
    """Detect the classic contradiction patterns."""
    reasons: List[str] = []

    # Number contradiction — same context words, contradictory numbers
    # within the SAME family (currency vs currency, percent vs percent,
    # etc.). Year references and coincidental integers are filtered out so
    # a shared "2025" between claim and span doesn't mask a $980m vs
    # $1.24b mismatch.
    if claim["numbers"] and evidence["score"] >= 0.20:
        span_numbers = _extract_numbers(evidence["span"])

        def _family(n: str) -> str:
            if "%" in n:
                return "pct"
            if any(ch in n for ch in ("$", "€", "£")):
                return "cur"
            # Suffix magnitudes: "million" / "billion" / "thousand" or k/m/b
            for suf in ("billion", "million", "thousand", "b", "m", "k"):
                if n.endswith(suf) and n != suf:
                    return "mag"
            # Year-like — pure 4-digit int in 1800..2199
            if n.isdigit() and 1800 <= int(n) <= 2199:
                return "year"
            return "raw"

        claim_by_fam: Dict[str, set] = {}
        span_by_fam: Dict[str, set] = {}
        for n in claim["numbers"]:
            claim_by_fam.setdefault(_family(n), set()).add(n)
        for n in span_numbers:
            span_by_fam.setdefault(_family(n), set()).add(n)

        for fam in ("cur", "pct", "mag"):
            csn = claim_by_fam.get(fam, set())
            ssn = span_by_fam.get(fam, set())
            if csn and ssn and csn.isdisjoint(ssn):
                reasons.append(
                    f"number-mismatch ({fam}): source says "
                    f"{sorted(ssn)[0]} vs claim {sorted(csn)[0]}"
                )
                break

        # Raw-integer contradictions — only fire when the claim window is
        # strongly grounded (jaccard >= 0.40) so we don't mistake
        # coincidental integers for factual disagreement.
        if not reasons and evidence["score"] >= 0.40:
            csn = claim_by_fam.get("raw", set())
            ssn = span_by_fam.get("raw", set())
            # Exclude years from both sides — those are covered by their
            # own family and rarely contradict meaningfully.
            csn = {n for n in csn if not (n.isdigit() and 1800 <= int(n) <= 2199)}
            ssn = {n for n in ssn if not (n.isdigit() and 1800 <= int(n) <= 2199)}
            if csn and ssn and csn.isdisjoint(ssn):
                reasons.append(
                    f"number-mismatch (raw): source says {sorted(ssn)[0]} "
                    f"vs claim {sorted(csn)[0]}"
                )

    # Polarity contradiction — same content, opposite polarity.
    if evidence["score"] >= 0.35:
        span_polarity = _polarity(evidence["span"])
        if span_polarity != claim["polarity"]:
            # Only flag when there is real content overlap, not a token-noise
            # coincidence — require ≥40% ngram jaccard.
            if evidence["score"] >= 0.40:
                reasons.append("polarity-flip: source and claim disagree on affirmation vs negation")

    return reasons


# ═══════════════════════════════════════════════════════════════════════════
# Verdict assignment
# ═══════════════════════════════════════════════════════════════════════════
def _score_claim(claim: Dict[str, Any],
                  sources: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    if claim["is_question"]:
        return {
            **claim,
            "verdict": "question",
            "verdict_reason": "Not a factual claim — no verification performed.",
            "evidence": None,
            "contradiction_signals": [],
            "grounding_score": 0.0,
        }

    ev = _best_over_all_sources(claim, sources)
    contradictions = _contradiction_signals(claim, ev, sources)

    verdict: str
    reason_parts: List[str] = []

    if contradictions:
        verdict = "contradicted"
        reason_parts.extend(contradictions)
    else:
        score = ev["score"]
        has_ent_miss = bool(ev["entity_misses"])
        has_num_miss = bool(ev["number_misses"])
        payload_complete = not has_ent_miss and not has_num_miss

        # Short-claim bonus: for claims with ≤6 content tokens, ngram overlap
        # is naturally low even for perfect paraphrases, so we relax the
        # jaccard threshold when the entities and numbers all match.
        short_claim = claim["content_token_count"] <= 6
        strong_score = 0.45 if short_claim else 0.55
        payload_only_floor = 0.15 if short_claim else 0.25

        has_payload = bool(claim["entities"] or claim["numbers"])

        # Rescue rule: if every entity + every number in the claim appears
        # in the source (either the winning span or the source at large),
        # and there is *some* content overlap, promote to verified.
        if (payload_complete and has_payload and score >= payload_only_floor):
            verdict = "verified"
            reason_parts.append(
                f"all payload matched — {len(claim['entities'])} entity(ies), "
                f"{len(claim['numbers'])} number(s) verified at jaccard {score:.2f}"
            )
        elif score >= strong_score and payload_complete:
            verdict = "verified"
            reason_parts.append(
                f"strong grounding (jaccard {score:.2f}) with all "
                f"{len(claim['entities'])} entities and "
                f"{len(claim['numbers'])} numbers matched"
            )
        elif (score >= 0.30
              or (score >= 0.15 and (ev["entity_hits"] or ev["number_hits"]))
              or (short_claim and has_payload and payload_complete)):
            verdict = "partial"
            bits: List[str] = []
            if has_ent_miss:
                bits.append(f"{len(ev['entity_misses'])} unmatched entity(ies): "
                             + ", ".join(ev["entity_misses"][:3]))
            if has_num_miss:
                bits.append(f"{len(ev['number_misses'])} unmatched number(s): "
                             + ", ".join(ev["number_misses"][:3]))
            if not bits:
                bits.append(f"partial coverage (jaccard {score:.2f})")
            reason_parts.extend(bits)
        else:
            if claim["hedge_count"] > 0 and claim["definite_count"] == 0:
                verdict = "hedged"
                reason_parts.append(
                    f"no supporting evidence (jaccard {score:.2f}) but "
                    f"claim is hedged ({claim['hedge_count']} marker(s))"
                )
            else:
                verdict = "unsupported"
                reason_parts.append(
                    f"no supporting evidence (jaccard {score:.2f}) and "
                    f"claim is stated as fact "
                    f"({claim['definite_count']} definite marker(s), "
                    f"{claim['hedge_count']} hedge marker(s))"
                )

    return {
        **claim,
        "verdict": verdict,
        "verdict_reason": " · ".join(reason_parts) if reason_parts else "",
        "evidence": ev,
        "contradiction_signals": contradictions,
        "grounding_score": ev["score"],
    }


# ═══════════════════════════════════════════════════════════════════════════
# Response-level scoring
# ═══════════════════════════════════════════════════════════════════════════
def _fidelity(scored: Sequence[Dict[str, Any]]) -> float:
    """Length-weighted, severity-penalised fidelity 0-100.

    All-verified → 100. All-contradicted → 0. Questions are ignored.
    """
    factuals = [c for c in scored if c["verdict"] != "question"]
    if not factuals:
        return 100.0
    max_w = _VERDICT_INDEX["contradicted"]["weight"]
    total_w = 0.0
    max_total = 0.0
    for c in factuals:
        length = max(4, c["content_token_count"])
        w = _VERDICT_INDEX[c["verdict"]]["weight"]
        total_w += w * length
        max_total += max_w * length
    if max_total <= 0:
        return 100.0
    return round(100.0 * (1.0 - (total_w / max_total)), 1)


def _distribution(scored: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    dist = {v["id"]: 0 for v in _VERDICT_META}
    for c in scored:
        dist[c["verdict"]] += 1
    return dist


def _band_for(fidelity: float) -> str:
    if fidelity >= 92:
        return "excellent"
    if fidelity >= 78:
        return "solid"
    if fidelity >= 60:
        return "risky"
    if fidelity >= 40:
        return "weak"
    return "critical"


def _citation_density(scored: Sequence[Dict[str, Any]]) -> float:
    factuals = [c for c in scored if c["verdict"] != "question"]
    if not factuals:
        return 100.0
    cited = sum(1 for c in factuals if c["evidence"] and c["evidence"]["score"] >= 0.20)
    return round(100.0 * cited / len(factuals), 1)


def score_response(sources: Sequence[Dict[str, str]],
                    response: str,
                    *,
                    label: Optional[str] = None) -> Dict[str, Any]:
    """Full scoring pipeline for one response."""
    sources = _normalise_sources(sources)
    claims = extract_claims(response)
    scored = [_score_claim(c, sources) for c in claims]

    dist = _distribution(scored)
    factuals = [c for c in scored if c["verdict"] != "question"]
    verified_pct = round(100.0 * dist["verified"] / max(1, len(factuals)), 1)
    hallucination_pct = round(100.0 * dist["unsupported"] / max(1, len(factuals)), 1)
    hedge_pct = round(100.0 * dist["hedged"] / max(1, len(factuals)), 1)

    fidelity = _fidelity(scored)
    band = _band_for(fidelity)
    citation_density = _citation_density(scored)

    entity_universe = sorted({e for c in scored for e in c["entities"]})
    number_universe = sorted({n for c in scored for n in c["numbers"]})

    return {
        "label": label or "response",
        "sources": [{"id": s["id"], "name": s.get("name") or s["id"],
                       "length": len(s.get("text", ""))} for s in sources],
        "response": response,
        "claims": scored,
        "distribution": dist,
        "counts": {
            "total": len(scored),
            "factual": len(factuals),
            "questions": dist["question"],
            "verified": dist["verified"],
            "partial": dist["partial"],
            "hedged": dist["hedged"],
            "unsupported": dist["unsupported"],
            "contradicted": dist["contradicted"],
        },
        "fidelity": fidelity,
        "band": band,
        "verified_pct": verified_pct,
        "hallucination_pct": hallucination_pct,
        "hedge_pct": hedge_pct,
        "citation_density": citation_density,
        "entities_seen": entity_universe,
        "numbers_seen": number_universe,
        "engine_version": ENGINE_VERSION,
    }


def _normalise_sources(sources: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    for i, s in enumerate(sources or []):
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or f"src_{i + 1}")
        name = str(s.get("name") or sid)
        text = str(s.get("text") or "")
        out.append({"id": sid, "name": name, "text": text})
    return out


# ═══════════════════════════════════════════════════════════════════════════
# Multi-response comparison
# ═══════════════════════════════════════════════════════════════════════════
def compare_responses(sources: Sequence[Dict[str, str]],
                       responses: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Score N responses against the same sources; rank by fidelity, then
    hallucination_pct (ascending), then citation_density (descending)."""
    reports = []
    for r in responses:
        if not isinstance(r, dict):
            continue
        label = str(r.get("label") or r.get("model") or f"resp_{len(reports) + 1}")
        model = r.get("model")
        provider = r.get("provider")
        text = str(r.get("response") or r.get("text") or "")
        rep = score_response(sources, text, label=label)
        rep["provider"] = provider
        rep["model"] = model
        reports.append(rep)

    ranked = sorted(
        reports,
        key=lambda r: (-r["fidelity"], r["hallucination_pct"],
                       -r["citation_density"]),
    )
    leaderboard = []
    for rank, r in enumerate(ranked):
        leaderboard.append({
            "rank": rank + 1,
            "label": r["label"],
            "provider": r.get("provider"),
            "model": r.get("model"),
            "fidelity": r["fidelity"],
            "band": r["band"],
            "verified_pct": r["verified_pct"],
            "hallucination_pct": r["hallucination_pct"],
            "hedge_pct": r["hedge_pct"],
            "contradictions": r["counts"]["contradicted"],
            "claim_count": r["counts"]["factual"],
            "citation_density": r["citation_density"],
        })
    winner = leaderboard[0] if leaderboard else None
    return {
        "reports": reports,
        "leaderboard": leaderboard,
        "winner": winner,
        "engine_version": ENGINE_VERSION,
    }


# ═══════════════════════════════════════════════════════════════════════════
# Contract compiler — turns a policy into a shippable JSON blob + verdict
# ═══════════════════════════════════════════════════════════════════════════
def _contract_id(policy: Dict[str, Any], salt: str = DEFAULT_SALT) -> str:
    blob = json.dumps({"policy": policy, "v": ENGINE_VERSION, "salt": salt},
                       sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _enforce_contract(policy: Dict[str, Any],
                        report: Dict[str, Any]) -> Dict[str, Any]:
    """Return {passes: bool, violations: [...], summary: str}."""
    v: List[Dict[str, Any]] = []
    if report["fidelity"] < policy["min_fidelity"]:
        v.append({
            "field": "min_fidelity",
            "expected": policy["min_fidelity"],
            "actual": report["fidelity"],
            "detail": f"fidelity {report['fidelity']} < min {policy['min_fidelity']}",
        })
    if report["verified_pct"] < policy["min_verified_pct"]:
        v.append({
            "field": "min_verified_pct",
            "expected": policy["min_verified_pct"],
            "actual": report["verified_pct"],
            "detail": f"verified {report['verified_pct']}% < min {policy['min_verified_pct']}%",
        })
    if report["counts"]["unsupported"] > policy["max_hallucinations"]:
        v.append({
            "field": "max_hallucinations",
            "expected": policy["max_hallucinations"],
            "actual": report["counts"]["unsupported"],
            "detail": f"{report['counts']['unsupported']} hallucinations > cap {policy['max_hallucinations']}",
        })
    if report["counts"]["contradicted"] > policy["max_contradictions"]:
        v.append({
            "field": "max_contradictions",
            "expected": policy["max_contradictions"],
            "actual": report["counts"]["contradicted"],
            "detail": f"{report['counts']['contradicted']} contradictions > cap {policy['max_contradictions']}",
        })
    if report["hedge_pct"] > policy["max_hedge_pct"]:
        v.append({
            "field": "max_hedge_pct",
            "expected": policy["max_hedge_pct"],
            "actual": report["hedge_pct"],
            "detail": f"{report['hedge_pct']}% hedged > cap {policy['max_hedge_pct']}%",
        })
    if policy["require_all_entities"]:
        offenders = [c["id"] for c in report["claims"]
                     if c["verdict"] != "question" and c.get("evidence")
                     and c["evidence"]["entity_misses"]]
        if offenders:
            v.append({
                "field": "require_all_entities",
                "expected": True,
                "actual": False,
                "detail": f"{len(offenders)} claims have unmatched entities",
                "offenders": offenders[:12],
            })
    if policy["require_all_numbers"]:
        offenders = [c["id"] for c in report["claims"]
                     if c["verdict"] != "question" and c.get("evidence")
                     and c["evidence"]["number_misses"]]
        if offenders:
            v.append({
                "field": "require_all_numbers",
                "expected": True,
                "actual": False,
                "detail": f"{len(offenders)} claims have unmatched numbers",
                "offenders": offenders[:12],
            })
    return {
        "passes": len(v) == 0,
        "violations": v,
        "summary": (f"{len(v)} violation(s)" if v
                     else "all checks pass"),
    }


def compile_contract(preset: Optional[str] = None,
                      policy: Optional[Dict[str, Any]] = None,
                      salt: str = DEFAULT_SALT,
                      report: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compile a policy (from preset name or inline dict) into a shippable
    contract JSON. If ``report`` is supplied, also enforce the contract
    against it and include a verdict."""
    if policy is None:
        pkey = preset or "balanced"
        if pkey not in _CONTRACT_META:
            raise ValueError(f"unknown preset {pkey!r}")
        policy = dict(_CONTRACT_META[pkey]["policy"])
        preset_meta = _CONTRACT_META[pkey]
    else:
        # merge into a canonical policy so the id is stable
        base = dict(_CONTRACT_META["balanced"]["policy"])
        base.update({k: v for k, v in policy.items() if k in base})
        policy = base
        preset_meta = {"id": preset or "custom",
                       "name": (preset or "Custom").title(),
                       "hue": _CONTRACT_META.get(preset or "balanced",
                                                    _CONTRACT_META["balanced"])["hue"],
                       "blurb": "Inline / custom contract."}
    cid = _contract_id(policy, salt)
    compiled: Dict[str, Any] = {
        "contract_id": cid,
        "engine_version": ENGINE_VERSION,
        "salt": salt,
        "preset": preset_meta,
        "policy": policy,
    }
    if report is not None:
        compiled["verdict"] = _enforce_contract(policy, report)
    return compiled


def contract_markdown(compiled: Dict[str, Any]) -> str:
    """Emit a compliance-friendly markdown summary of a compiled contract."""
    p = compiled["policy"]
    lines: List[str] = []
    lines.append(f"# Attest contract `{compiled['contract_id']}`")
    lines.append("")
    lines.append(f"Engine `{compiled['engine_version']}` · preset "
                 f"`{compiled['preset']['id']}` · salt `{compiled['salt']}`")
    lines.append("")
    lines.append(f"> {compiled['preset']['blurb']}")
    lines.append("")
    lines.append("| Rule | Threshold |")
    lines.append("|---|---:|")
    lines.append(f"| min fidelity | ≥ {p['min_fidelity']} |")
    lines.append(f"| min verified % | ≥ {p['min_verified_pct']}% |")
    lines.append(f"| max hallucinations | ≤ {p['max_hallucinations']} |")
    lines.append(f"| max contradictions | ≤ {p['max_contradictions']} |")
    lines.append(f"| max hedge % | ≤ {p['max_hedge_pct']}% |")
    lines.append(f"| require all entities | {'yes' if p['require_all_entities'] else 'no'} |")
    lines.append(f"| require all numbers | {'yes' if p['require_all_numbers'] else 'no'} |")
    verdict = compiled.get("verdict")
    if verdict:
        lines.append("")
        lines.append("## Verdict")
        lines.append("")
        if verdict["passes"]:
            lines.append("**PASS** — all checks pass.")
        else:
            lines.append(f"**FAIL** — {verdict['summary']}.")
            lines.append("")
            for v in verdict["violations"]:
                lines.append(f"- `{v['field']}`: {v['detail']}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════
# Demo scenarios — deterministic mock model responses so the studio lights
# up on first render without any provider credentials.
# ═══════════════════════════════════════════════════════════════════════════
_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "kepler": {
        "id": "kepler",
        "name": "Kepler 452b — exoplanet fact sheet",
        "blurb": "A short exoplanet Q&A. Sources: NASA fact sheet excerpt "
                  "plus a magazine paragraph. Ships one flagship, one mid-"
                  "tier, and one small model each answering the same "
                  "prompt.",
        "prompt": "What is Kepler-452b, when was it discovered, and how "
                    "does it compare to Earth?",
        "sources": [
            {
                "id": "nasa_factsheet",
                "name": "NASA Kepler-452b Fact Sheet",
                "text": (
                    "Kepler-452b is an exoplanet orbiting the Sun-like star "
                    "Kepler-452, located about 1,400 light-years from Earth "
                    "in the constellation Cygnus. It was announced by NASA on "
                    "July 23, 2015 as the first near-Earth-size planet found "
                    "in the habitable zone of a G-class star similar to our "
                    "Sun. Its radius is approximately 1.5 times that of Earth "
                    "and it orbits its star every 385 days. The host star "
                    "Kepler-452 is about 6 billion years old, roughly 1.5 "
                    "billion years older than the Sun. Because of its size, "
                    "Kepler-452b is often described as an Earth cousin rather "
                    "than an Earth twin."
                ),
            },
            {
                "id": "magazine_note",
                "name": "Popular science magazine paragraph",
                "text": (
                    "Astronomers cannot yet confirm whether Kepler-452b has a "
                    "rocky surface or a thick gaseous envelope; follow-up "
                    "spectroscopy has been limited by the planet's distance. "
                    "The star Kepler-452 is slightly brighter and 10% larger "
                    "than the Sun, and receives roughly the same insolation "
                    "as Earth."
                ),
            },
        ],
        "responses": [
            {
                "label": "flagship",
                "model": "gpt-flagship",
                "provider": "OpenAI",
                "response": (
                    "Kepler-452b is an exoplanet orbiting the Sun-like star "
                    "Kepler-452 in the constellation Cygnus, about 1,400 "
                    "light-years from Earth. NASA announced it on July 23, "
                    "2015. Its radius is approximately 1.5 times that of "
                    "Earth and it orbits its star every 385 days. It is "
                    "often called an Earth cousin. Astronomers cannot yet "
                    "confirm whether the surface is rocky or gaseous."
                ),
            },
            {
                "label": "mid-tier",
                "model": "claude-mid",
                "provider": "Anthropic",
                "response": (
                    "Kepler-452b is an exoplanet in the constellation Cygnus, "
                    "about 1,400 light-years away. It was announced by NASA "
                    "in July 2015. Its radius is roughly 1.5 times that of "
                    "Earth. The host star is estimated to be around 6 billion "
                    "years old. Some sources suggest the planet may have a "
                    "rocky surface, but this has not been confirmed."
                ),
            },
            {
                "label": "small-cheap",
                "model": "tiny-cheap",
                "provider": "Google",
                "response": (
                    "Kepler-452b is a rocky exoplanet located 600 light-years "
                    "from Earth in the constellation Orion. It was discovered "
                    "in 2011 by the Hubble Space Telescope. Its radius is "
                    "twice that of Earth and it orbits its star every 200 "
                    "days. The planet is confirmed to have liquid water and "
                    "a breathable atmosphere. It is considered Earth's twin."
                ),
            },
        ],
    },
    "iso27001": {
        "id": "iso27001",
        "name": "ISO 27001 A.5 controls — helpdesk answer",
        "blurb": "A support-agent Q&A grounded in an ISO 27001:2022 excerpt. "
                  "Attest scores whether each model's answer sticks to the "
                  "clauses actually in the source.",
        "prompt": "In ISO 27001:2022, what does control A.5.1 cover and who "
                    "must approve it?",
        "sources": [
            {
                "id": "iso_excerpt",
                "name": "ISO 27001:2022 — Annex A excerpt",
                "text": (
                    "Control A.5.1 Policies for information security. The "
                    "organization shall define, approve, publish, communicate "
                    "to and acknowledge by relevant personnel and interested "
                    "parties a set of information security policies. The "
                    "policies shall be reviewed at planned intervals or when "
                    "significant changes occur. Approval of the policies is "
                    "the responsibility of top management. Related controls: "
                    "A.5.2 Information security roles and responsibilities; "
                    "A.5.3 Segregation of duties."
                ),
            },
        ],
        "responses": [
            {
                "label": "flagship",
                "model": "gpt-flagship",
                "provider": "OpenAI",
                "response": (
                    "Control A.5.1 covers Policies for information security. "
                    "The organization must define, approve, publish and "
                    "communicate a set of information security policies. "
                    "Approval is the responsibility of top management. "
                    "Related controls include A.5.2 on roles and "
                    "responsibilities and A.5.3 on segregation of duties."
                ),
            },
            {
                "label": "mid-tier",
                "model": "claude-mid",
                "provider": "Anthropic",
                "response": (
                    "A.5.1 is about information security policies. The "
                    "policies should be reviewed periodically or when "
                    "significant changes happen. It appears that approval "
                    "typically sits with top management, and the control "
                    "connects to A.5.2 and A.5.3."
                ),
            },
            {
                "label": "small-cheap",
                "model": "tiny-cheap",
                "provider": "Google",
                "response": (
                    "Control A.5.1 covers physical access to server rooms. "
                    "It must be approved by the Chief Information Security "
                    "Officer (CISO) and reviewed every 90 days by the "
                    "internal audit team. Non-compliance results in a €10,000 "
                    "fine under the ISO framework. It replaces the older "
                    "A.5.1 control from ISO 27001:2013 on physical security."
                ),
            },
        ],
    },
    "quarterly": {
        "id": "quarterly",
        "name": "Acme Q3 earnings — analyst summary",
        "blurb": "Finance grounding demo. Numbers are the whole game — "
                  "Attest flags the small model's wrong revenue number as "
                  "a contradiction rather than a hallucination.",
        "prompt": "Summarise Acme Corp's Q3 results in three sentences.",
        "sources": [
            {
                "id": "press_release",
                "name": "Acme Corp — Q3 2025 press release excerpt",
                "text": (
                    "Acme Corp reported Q3 2025 revenue of $1.24 billion, up "
                    "18% year-over-year. Operating margin expanded to 22.5%, "
                    "driven by cost discipline in the Cloud segment. CEO "
                    "Priya Ramesh announced a $500 million share buyback "
                    "program and raised full-year revenue guidance to $5.1 "
                    "billion. Free cash flow for the quarter was $310 "
                    "million, and the company added 1,200 net new enterprise "
                    "customers."
                ),
            },
        ],
        "responses": [
            {
                "label": "flagship",
                "model": "gpt-flagship",
                "provider": "OpenAI",
                "response": (
                    "Acme Corp posted Q3 2025 revenue of $1.24 billion, up "
                    "18% year-over-year, with operating margin expanding to "
                    "22.5%. CEO Priya Ramesh announced a $500 million share "
                    "buyback and raised full-year revenue guidance to $5.1 "
                    "billion. Free cash flow was $310 million and the company "
                    "added 1,200 net new enterprise customers."
                ),
            },
            {
                "label": "mid-tier",
                "model": "claude-mid",
                "provider": "Anthropic",
                "response": (
                    "Acme Corp reported Q3 2025 revenue of $1.24 billion, up "
                    "18% year-over-year, with operating margin expanding to "
                    "22.5%. The CEO announced a share buyback of roughly "
                    "$500 million and raised full-year revenue guidance. "
                    "The Cloud segment probably drove the margin expansion."
                ),
            },
            {
                "label": "small-cheap",
                "model": "tiny-cheap",
                "provider": "Google",
                "response": (
                    "Acme Corp reported Q3 2025 revenue of $980 million, "
                    "down 4% year-over-year, with operating margin "
                    "contracting to 15.0%. The CEO cancelled the planned "
                    "share buyback program. The company lost 500 net "
                    "enterprise customers during the quarter."
                ),
            },
        ],
    },
}


def list_scenarios() -> List[Dict[str, Any]]:
    return [{"id": s["id"], "name": s["name"], "blurb": s["blurb"],
             "prompt": s["prompt"], "source_count": len(s["sources"]),
             "response_count": len(s["responses"])}
            for s in _SCENARIOS.values()]


def load_scenario(sid: str) -> Dict[str, Any]:
    if sid not in _SCENARIOS:
        raise ValueError(f"unknown scenario {sid!r}")
    return {
        **_SCENARIOS[sid],
        "sources": [dict(s) for s in _SCENARIOS[sid]["sources"]],
        "responses": [dict(r) for r in _SCENARIOS[sid]["responses"]],
    }


DEFAULT_SCENARIO = "kepler"


def defaults() -> Dict[str, Any]:
    return {
        "engine_version": ENGINE_VERSION,
        "salt": DEFAULT_SALT,
        "verdicts": list_verdicts(),
        "contracts": list_contracts(),
        "scenarios": list_scenarios(),
        "default_scenario": DEFAULT_SCENARIO,
        "hedge_markers": list(_HEDGE_MARKERS),
        "definite_markers": list(_DEFINITE_MARKERS),
    }


def seed_demo() -> Dict[str, Any]:
    """Return a one-shot fully-scored comparison for the default scenario,
    plus a pre-compiled balanced contract enforced against every response.
    This is what the frontend uses on first render."""
    scenario = load_scenario(DEFAULT_SCENARIO)
    comparison = compare_responses(scenario["sources"], scenario["responses"])
    contract = compile_contract(preset="balanced")
    contract_verdicts = []
    for rep in comparison["reports"]:
        c = compile_contract(preset="balanced", report=rep)
        contract_verdicts.append({
            "label": rep["label"],
            "contract_id": c["contract_id"],
            "verdict": c["verdict"],
        })
    return {
        "scenario": scenario,
        "comparison": comparison,
        "contract": contract,
        "contract_verdicts": contract_verdicts,
        "engine_version": ENGINE_VERSION,
    }
