"""Kiln — the manuscript compiler.

Every SynapseOS surface so far *reads* the vault. Compass grows an answer
alongside your reading queue. Prism turns one idea over through eight
lenses. Synthesis paraphrases a cluster into a paragraph. Chronicle
tells the biography of one cluster. Pulse says what changed. Spark
proposes the next atom to write.

None of them do the last mile every knowledge worker needs the moment
they've done the reading: **compile it into a publish-ready draft.**

Kiln is that final surface. Point it at a cluster or a Compass question,
pick a stance (expository, argumentative, narrative, analytical), a
length preset (brief, standard, deep), and a voice preset (neutral,
first_person, academic) — and Kiln fires a structured, section-scaffolded,
citation-woven manuscript directly out of your own atoms. Every sentence
in the draft is verbatim from one of your notes; every citation resolves
to a source note; a per-section evidence-density metric flags which
sections still need more research; a manuscript-health score tells you
whether the draft is ready to ship.

Physics — pure stdlib, deterministic
------------------------------------

1. **Source selection**. Two source kinds:

   - ``cluster``: take the community members via the standard
     modularity-greedy pass, ranked by degree-normalised PageRank pull.
   - ``question``: take the top notes by Compass-style relevance
     (``0.65·cosine + 0.25·jaccard + 0.10·title_hit``).

   Cap the candidate pool at ``2 × target_word_count / avg_note_words``
   so the compiler always has 2× headroom over the target length.

2. **Sentence atlas**. Split every candidate note into sentences using
   the same regex Compass and Echo use. Score every sentence by:

     info_score  = 1 − log(1 + df(sentence_terms)) / log(1 + N_notes)
     claim_score = 0.15 · #assertive_markers + 0.10 · #hedge_markers
     length_fit  = 1 − |wc − 18| / 30   (peaks at 18 words, softly)
     capital_hit = 0.05 · #capitalised_content_words
     quote_score = length_fit · info_score · (1 + capital_hit)

   Each sentence carries: ``{note_id, text, terms, wc, info_score,
   claim_score, quote_score, capitalised_terms}``.

3. **Section skeleton**. One of four skeletons based on the ``stance``
   preset — each section has a fingerprint (seed words that steer
   which sentences fit best):

     expository   — Overview · What It Is · Why It Matters · How It
                    Works · Implications · Conclusion
     argumentative — Introduction · Thesis · Evidence · Counter-Argument
                    · Rebuttal · Conclusion
     narrative     — Origin · Development · Turning Point · Present
                    State · Trajectory
     analytical    — Framing · Dimension 1 · Dimension 2 · Dimension 3
                    · Synthesis

4. **Budget allocator**. Split the target word count across sections
   using a fixed per-skeleton weight vector (weights sum to 1.0). The
   introduction and conclusion sections get ~15% each; body sections
   split the rest.

5. **Sentence-to-section assignment**. For each sentence, score its
   fit to each section as:

     fit(s, sec) = quote_score(s)
                 + 0.35 · lex_overlap(terms(s), fingerprint(sec))
                 + 0.10 · position_bonus(s, sec)

   ``position_bonus`` gently prefers early-note sentences for openers
   and late-note sentences for conclusions. Assign each sentence to
   its highest-scoring section, then within a section rank sentences
   by fit and pull until the section's word budget is spent.

6. **Section prose stitcher**. For every section:

     - stitch selected sentences in a *coherence-optimal* order — a
       greedy nearest-neighbour walk over their term-overlap graph
       starting from the highest-fit sentence, so consecutive
       sentences share vocabulary.
     - drop transition connectives from a curated per-section list
       between every pair.
     - wrap the section body in the section header, optional
       lead-in one-liner, and an optional pull-quote callout when the
       section produced at least one high-quality quote.

7. **Citation weaver**. Every sentence tracks its source note; when
   rendered, each note gets one numeric footnote (``[1]``, ``[2]``, …)
   assigned in order of first appearance. The footnote list emits at
   the bottom of the manuscript with title + note_id + reuse_count.

8. **Manuscript health**. Aggregate metrics:

     - ``evidence_density`` per section = ``words_from_vault /
       total_section_words`` (=1.0 in Kiln today since every sentence
       is vault-sourced; kept explicit so future generative modes can
       shrink it).
     - ``coverage`` per section = ``sentences_placed / capacity`` (in
       words). A section that could only pull half its budget is
       under-cited.
     - ``manuscript_health = 100 · mean(coverage)`` — the headline
       score. < 40 is *thin*, < 65 is *draft*, < 85 is *ready*, else
       *ship*.
     - ``redundancy_ratio`` = mean Jaccard(terms) between adjacent
       paragraphs (lower is better).
     - ``citation_diversity`` = 1 − (max_note_share of all cites).
     - ``pull_quote_yield`` = top-3 quote_score sentences overall.
     - ``readability`` = simplified Flesch reading ease approximation
       ``206.835 − 1.015·(words/sentences) − 84.6·(syllables/words)``
       (syllables approximated by vowel-run count).

9. **Determinism**. Every knob feeds into a canonical JSON blob; the
   ``manuscript_id = SHA-256(blob)[:16]`` is the byte-stable identity.
   Same source + same preset ⇒ same manuscript, same footnote order,
   same health metrics.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field

from . import community as community_mod
from . import store, synapse
from .embed import cosine, embed

# -------------------------------------------------------------- presets

LENGTH_PRESETS: dict[str, dict] = {
    "brief": {"words": 800, "label": "Brief"},
    "standard": {"words": 1500, "label": "Standard"},
    "deep": {"words": 2800, "label": "Deep"},
}

STANCE_PRESETS: dict[str, dict] = {
    "expository": {
        "label": "Expository",
        "tagline": "present and explain, from top to bottom.",
        "skeleton": [
            {
                "id": "overview",
                "label": "Overview",
                "weight": 0.10,
                "fingerprint": [
                    "overview", "essentially", "core", "landscape", "map",
                    "primer", "introduction", "surface",
                ],
                "position_bias": "early",
                "lead_in": "The vault has enough atoms on this to draw a picture.",
                "allow_quote": False,
            },
            {
                "id": "what",
                "label": "What It Is",
                "weight": 0.20,
                "fingerprint": [
                    "defined", "definition", "is", "means", "consists",
                    "refers", "comprises", "shape",
                ],
                "position_bias": "any",
                "lead_in": "Set the definition before the argument.",
                "allow_quote": True,
            },
            {
                "id": "why",
                "label": "Why It Matters",
                "weight": 0.20,
                "fingerprint": [
                    "matters", "important", "impact", "stakes", "value",
                    "consequence", "risk", "leverage",
                ],
                "position_bias": "any",
                "lead_in": "The reason to keep reading.",
                "allow_quote": True,
            },
            {
                "id": "how",
                "label": "How It Works",
                "weight": 0.20,
                "fingerprint": [
                    "mechanism", "works", "pipeline", "process", "algorithm",
                    "step", "flow", "loop",
                ],
                "position_bias": "any",
                "lead_in": "The moving parts underneath.",
                "allow_quote": True,
            },
            {
                "id": "implications",
                "label": "Implications",
                "weight": 0.20,
                "fingerprint": [
                    "implies", "follows", "downstream", "consequence",
                    "trade-off", "second-order", "cascade", "compound",
                ],
                "position_bias": "late",
                "lead_in": "What falls out if the above holds.",
                "allow_quote": True,
            },
            {
                "id": "conclusion",
                "label": "Conclusion",
                "weight": 0.10,
                "fingerprint": [
                    "conclusion", "summary", "net", "ultimately", "therefore",
                    "in short", "overall",
                ],
                "position_bias": "late",
                "lead_in": "The one line to carry away.",
                "allow_quote": False,
            },
        ],
    },
    "argumentative": {
        "label": "Argumentative",
        "tagline": "thesis, evidence, counter, rebuttal.",
        "skeleton": [
            {
                "id": "introduction",
                "label": "Introduction",
                "weight": 0.10,
                "fingerprint": [
                    "question", "context", "frames", "backdrop", "landscape",
                    "problem", "issue",
                ],
                "position_bias": "early",
                "lead_in": "The room the argument enters.",
                "allow_quote": False,
            },
            {
                "id": "thesis",
                "label": "Thesis",
                "weight": 0.15,
                "fingerprint": [
                    "argue", "claim", "position", "must", "should", "insists",
                    "central", "key",
                ],
                "position_bias": "any",
                "lead_in": "The claim, stated plainly.",
                "allow_quote": True,
            },
            {
                "id": "evidence",
                "label": "Evidence",
                "weight": 0.25,
                "fingerprint": [
                    "evidence", "shows", "measured", "benchmark", "data",
                    "observation", "study", "trial", "shipped", "production",
                ],
                "position_bias": "any",
                "lead_in": "What the vault actually saw.",
                "allow_quote": True,
            },
            {
                "id": "counter",
                "label": "Counter-Argument",
                "weight": 0.20,
                "fingerprint": [
                    "however", "unless", "critique", "counter", "objection",
                    "against", "risk", "brittle", "wrong", "opposite",
                ],
                "position_bias": "any",
                "lead_in": "The strongest disagreement to answer.",
                "allow_quote": True,
            },
            {
                "id": "rebuttal",
                "label": "Rebuttal",
                "weight": 0.20,
                "fingerprint": [
                    "still", "nonetheless", "even so", "yet", "even-so",
                    "answer", "resolve", "response",
                ],
                "position_bias": "late",
                "lead_in": "Why the objection doesn't move the thesis.",
                "allow_quote": True,
            },
            {
                "id": "conclusion",
                "label": "Conclusion",
                "weight": 0.10,
                "fingerprint": [
                    "conclusion", "therefore", "in-short", "net", "call",
                    "position", "ultimately",
                ],
                "position_bias": "late",
                "lead_in": "The claim, sharpened.",
                "allow_quote": False,
            },
        ],
    },
    "narrative": {
        "label": "Narrative",
        "tagline": "origin to trajectory, in order.",
        "skeleton": [
            {
                "id": "origin",
                "label": "Origin",
                "weight": 0.15,
                "fingerprint": [
                    "originally", "first", "began", "started", "1960s",
                    "1970s", "history", "precursor", "roots",
                ],
                "position_bias": "early",
                "lead_in": "Where the story starts.",
                "allow_quote": True,
            },
            {
                "id": "development",
                "label": "Development",
                "weight": 0.25,
                "fingerprint": [
                    "grew", "developed", "evolved", "added", "iteration",
                    "expanded", "learned",
                ],
                "position_bias": "any",
                "lead_in": "How the shape changed as it matured.",
                "allow_quote": True,
            },
            {
                "id": "turning",
                "label": "Turning Point",
                "weight": 0.20,
                "fingerprint": [
                    "shifted", "changed", "broke", "collapsed", "pivot",
                    "recognised", "realised", "moment",
                ],
                "position_bias": "any",
                "lead_in": "The break that reset the trajectory.",
                "allow_quote": True,
            },
            {
                "id": "present",
                "label": "Present State",
                "weight": 0.25,
                "fingerprint": [
                    "today", "now", "current", "modern", "recent",
                    "shipping", "in-flight", "live",
                ],
                "position_bias": "any",
                "lead_in": "Where the story stands right now.",
                "allow_quote": True,
            },
            {
                "id": "trajectory",
                "label": "Trajectory",
                "weight": 0.15,
                "fingerprint": [
                    "will", "next", "tomorrow", "trend", "compounding",
                    "growth", "future", "long-term",
                ],
                "position_bias": "late",
                "lead_in": "Where it likely goes next.",
                "allow_quote": False,
            },
        ],
    },
    "analytical": {
        "label": "Analytical",
        "tagline": "framing, three dimensions, synthesis.",
        "skeleton": [
            {
                "id": "framing",
                "label": "Framing",
                "weight": 0.15,
                "fingerprint": [
                    "frame", "framework", "lens", "axis", "dimension",
                    "spectrum", "decompose",
                ],
                "position_bias": "early",
                "lead_in": "The frame that makes the analysis legible.",
                "allow_quote": False,
            },
            {
                "id": "dim1",
                "label": "Dimension I — Mechanism",
                "weight": 0.22,
                "fingerprint": [
                    "how", "mechanism", "process", "pipeline", "engine",
                    "workflow", "under-the-hood",
                ],
                "position_bias": "any",
                "lead_in": "The mechanical read.",
                "allow_quote": True,
            },
            {
                "id": "dim2",
                "label": "Dimension II — Impact",
                "weight": 0.22,
                "fingerprint": [
                    "impact", "effect", "consequence", "outcome", "value",
                    "cost", "benefit", "return",
                ],
                "position_bias": "any",
                "lead_in": "What the mechanism actually moves.",
                "allow_quote": True,
            },
            {
                "id": "dim3",
                "label": "Dimension III — Trade-Off",
                "weight": 0.21,
                "fingerprint": [
                    "trade-off", "cost", "risk", "brittle", "constraint",
                    "limit", "friction",
                ],
                "position_bias": "any",
                "lead_in": "What the mechanism costs.",
                "allow_quote": True,
            },
            {
                "id": "synthesis",
                "label": "Synthesis",
                "weight": 0.20,
                "fingerprint": [
                    "together", "synthesis", "integrated", "overall", "in-sum",
                    "composite", "picture",
                ],
                "position_bias": "late",
                "lead_in": "The three dimensions, seen together.",
                "allow_quote": True,
            },
        ],
    },
}

VOICE_PRESETS: dict[str, dict] = {
    "neutral": {
        "label": "Neutral",
        "we_prefix": "The observation is that ",
        "opener": "This draft is composed from atoms already in the vault.",
    },
    "first_person": {
        "label": "First person",
        "we_prefix": "In my reading, ",
        "opener": "I've been circling this topic long enough to compile it — the draft below is stitched from my own atoms.",
    },
    "academic": {
        "label": "Academic",
        "we_prefix": "The literature in this vault suggests that ",
        "opener": "The following manuscript is compiled deterministically from the corpus of atomic notes indexed for this topic.",
    },
}

_TRANSITIONS: dict[str, list[str]] = {
    "overview": ["First,", "To orient,", "Broadly,"],
    "what": ["More precisely,", "Concretely,", "In terms of shape,"],
    "why": ["Crucially,", "The reason this matters:", "The stakes:"],
    "how": ["Mechanically,", "Under the hood,", "The moving parts:"],
    "implications": ["Downstream,", "The knock-on:", "Second-order,"],
    "conclusion": ["Net-net,", "In short,", "The compressed take:"],
    "introduction": ["To open,", "The setup:", "Framing first,"],
    "thesis": ["The claim:", "The position I hold:", "Sharply put,"],
    "evidence": ["Observation:", "In practice,", "The vault has seen:"],
    "counter": ["The strongest objection:", "Against this,", "Not everyone agrees:"],
    "rebuttal": ["Even so,", "The objection doesn't hold because:", "Answering that,"],
    "origin": ["It began this way:", "Roots first:", "The story opens with:"],
    "development": ["Then,", "As it matured,", "The next turn:"],
    "turning": ["The break:", "That was the pivot:", "The trajectory reset here:"],
    "present": ["Today,", "Where it stands now:", "The current state:"],
    "trajectory": ["Looking forward,", "The next chapter:", "The compounding move:"],
    "framing": ["To set the frame,", "The scaffolding:", "The axes:"],
    "dim1": ["Mechanism first:", "The engine:", "How it runs:"],
    "dim2": ["The impact side:", "What it moves:", "The delta:"],
    "dim3": ["The cost side:", "The friction:", "What it takes:"],
    "synthesis": ["Weaving them together:", "The composite picture:", "Read as a whole:"],
}

_TOKEN_RE = re.compile(r"[a-z][a-z0-9\-]{2,}")
_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“])")
_CAPS_RE = re.compile(r"\b[A-Z][a-zA-Z0-9\-]{2,}\b")
_HEDGE_MARKERS = frozenset(
    "however unless may might perhaps often sometimes generally usually tends".split()
)
_ASSERTIVE_MARKERS = frozenset(
    "must always never is are will shows demonstrates proves establishes indicates".split()
)
_STOP = frozenset(
    """a an the and or but of for to in on at by from with as is are was were be been being
    this that these those it its they them their there here we you i me my our your his her
    not no yes do does did so if then than else when while which who whom how what why where
    can could should would may might must will shall just only also more most less few many
    very too into onto out up down off over under between among per about across after before
    again any all some each every both either neither one two three first second new old same
    such other another own enough still even ever never always often sometimes maybe perhaps
    """.split()
)


# --------------------------------------------------------- data classes


@dataclass
class Sentence:
    note_id: int
    text: str
    terms: frozenset[str]
    wc: int
    order: int  # position within its source note (0-indexed)
    total_in_note: int  # how many sentences that note has
    info_score: float
    claim_score: float
    quote_score: float
    capitalised: tuple[str, ...]


@dataclass
class PlacedSentence:
    text: str
    note_id: int
    footnote: int
    quote_score: float
    is_pull_quote: bool = False


@dataclass
class SectionOut:
    id: str
    label: str
    lead_in: str
    body_paragraphs: list[list[PlacedSentence]]
    pull_quote: PlacedSentence | None
    word_count: int
    word_budget: int
    coverage: float
    fingerprint_hits: int
    sentence_count: int


@dataclass
class FootnoteOut:
    number: int
    note_id: int
    title: str
    reuse_count: int
    cluster_id: int | None
    cluster_color: str | None


@dataclass
class ManuscriptOut:
    manuscript_id: str
    title: str
    subtitle: str
    opener: str
    stance: str
    length: str
    voice: str
    source_kind: str
    source_id: int | str | None
    source_label: str
    target_word_count: int
    actual_word_count: int
    sections: list[SectionOut]
    footnotes: list[FootnoteOut]
    health: dict
    pull_quotes: list[PlacedSentence]
    stats: dict
    config: dict


# -------------------------------------------------------- helpers

def _terms_of(text: str) -> frozenset[str]:
    return frozenset(t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOP)


def _split_sentences(body: str) -> list[str]:
    body = body.strip()
    if not body:
        return []
    # Normalise curly quotes so the sentence splitter sees the same
    # boundary characters regardless of source encoding.
    body = body.replace("“", '"').replace("”", '"').replace("’", "'")
    parts = _SENT_RE.split(body)
    return [p.strip() for p in parts if p.strip()]


def _syllable_estimate(word: str) -> int:
    # Vowel-run count — a bad-but-cheap Flesch approximation. Silent-e
    # rule shaves one syllable when a word ends in "e" and has ≥2 runs.
    word = word.lower()
    runs = 0
    prev_vowel = False
    for ch in word:
        is_v = ch in "aeiouy"
        if is_v and not prev_vowel:
            runs += 1
        prev_vowel = is_v
    if word.endswith("e") and runs > 1:
        runs -= 1
    return max(1, runs)


def _flesch(text: str) -> float:
    words = re.findall(r"[a-zA-Z]+", text)
    sentences = max(1, len(_SENT_RE.split(text)))
    if not words:
        return 0.0
    syl = sum(_syllable_estimate(w) for w in words)
    val = 206.835 - 1.015 * (len(words) / sentences) - 84.6 * (syl / len(words))
    return round(val, 1)


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _stable_id(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


# --------------------------------------------------- sentence atlas


def _build_sentence_atlas(
    candidate_notes: list[dict],
    df_totals: Counter[str],
    n_notes: int,
) -> list[Sentence]:
    """Split every candidate note into scored sentences.

    Deterministic per (candidate_notes, df_totals, n_notes)."""
    out: list[Sentence] = []
    for note in candidate_notes:
        sents = _split_sentences(note["body"])
        if not sents:
            # A body with no proper sentence terminator still gets to
            # contribute — treat the whole body as one sentence.
            sents = [note["body"].strip()]
        for order, s in enumerate(sents):
            if len(s) < 12:
                continue
            wc = len(s.split())
            if wc < 6:
                continue
            terms = _terms_of(s)
            # info_score — how novel is the sentence vocabulary against
            # the whole vault? Higher when terms are rare across notes.
            if terms and n_notes > 0:
                df_sum = sum(df_totals.get(t, 0) for t in terms) / max(1, len(terms))
                info = 1.0 - math.log(1.0 + df_sum) / math.log(1.0 + max(2, n_notes))
                info = max(0.0, min(1.0, info))
            else:
                info = 0.0
            words_lower = [w.lower() for w in re.findall(r"[a-zA-Z']+", s)]
            hedge = sum(1 for w in words_lower if w in _HEDGE_MARKERS)
            assertive = sum(1 for w in words_lower if w in _ASSERTIVE_MARKERS)
            claim = 0.15 * assertive + 0.10 * hedge
            caps = tuple(_CAPS_RE.findall(s))
            length_fit = max(0.0, 1.0 - abs(wc - 18) / 30.0)
            capital_hit = 0.05 * len(caps)
            quote = length_fit * (0.4 + 0.6 * info) * (1.0 + capital_hit)
            out.append(
                Sentence(
                    note_id=int(note["id"]),
                    text=s,
                    terms=terms,
                    wc=wc,
                    order=order,
                    total_in_note=len(sents),
                    info_score=round(info, 4),
                    claim_score=round(claim, 4),
                    quote_score=round(quote, 4),
                    capitalised=caps,
                )
            )
    return out


# ------------------------------------------------ candidate selection


def _rank_notes_by_cluster(
    notes_by_id: dict[int, dict],
    embeddings: dict[int, tuple[float, ...]],
    member_ids: list[int],
) -> list[dict]:
    """Rank cluster members by centrality within the cluster centroid."""
    if not member_ids:
        return []
    dim = len(next(iter(embeddings.values())))
    centroid = [0.0] * dim
    for nid in member_ids:
        v = embeddings.get(nid)
        if not v:
            continue
        for i, x in enumerate(v):
            centroid[i] += x
    norm = math.sqrt(sum(x * x for x in centroid)) or 1.0
    centroid = tuple(x / norm for x in centroid)

    scored: list[tuple[float, int]] = []
    for nid in member_ids:
        v = embeddings.get(nid)
        if not v:
            continue
        scored.append((cosine(centroid, v), nid))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [notes_by_id[nid] for _, nid in scored if nid in notes_by_id]


def _rank_notes_by_question(
    question: str,
    notes_by_id: dict[int, dict],
    embeddings: dict[int, tuple[float, ...]],
) -> list[dict]:
    """Compass-flavoured relevance ranking against a free-form question."""
    if not question.strip():
        return []
    qv = embed(question)
    q_words = _terms_of(question)
    scored: list[tuple[float, int]] = []
    for nid, note in notes_by_id.items():
        v = embeddings.get(nid)
        if not v:
            continue
        cos_v = cosine(qv, v)
        n_words = _terms_of(f"{note['title']} {note['body']}")
        jac = _jaccard(q_words, n_words) if q_words else 0.0
        title_hit = 0.10 if any(w in _terms_of(note["title"]) for w in q_words) else 0.0
        score = 0.65 * max(cos_v, 0.0) + 0.25 * jac + title_hit
        if score < 0.08:
            continue
        scored.append((score, nid))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [notes_by_id[nid] for _, nid in scored]


# ------------------------------------------------ section assembly


def _score_fit(sent: Sentence, section: dict) -> float:
    fp = frozenset(section["fingerprint"])
    lex = len(sent.terms & fp) / max(1, len(fp))
    pos_bias = section.get("position_bias", "any")
    if pos_bias == "early" and sent.total_in_note:
        pos = 1.0 - (sent.order / max(1, sent.total_in_note))
    elif pos_bias == "late" and sent.total_in_note:
        pos = sent.order / max(1, sent.total_in_note)
    else:
        pos = 0.5
    return sent.quote_score + 0.35 * lex + 0.10 * pos + 0.05 * sent.claim_score


def _greedy_coherent_order(sents: list[Sentence]) -> list[Sentence]:
    """Nearest-neighbour walk over term-overlap. Deterministic on ties
    via a lower note_id → order sort key so byte-stability holds."""
    if len(sents) <= 1:
        return list(sents)
    remaining = list(sents)
    remaining.sort(key=lambda s: (-s.quote_score, s.note_id, s.order))
    walk: list[Sentence] = [remaining.pop(0)]
    while remaining:
        head = walk[-1]
        best_i, best_score = 0, -1.0
        for i, s in enumerate(remaining):
            overlap = len(head.terms & s.terms) / max(1, len(head.terms | s.terms))
            score = overlap + 0.01 * s.quote_score
            key_tuple = (score, -s.note_id, -s.order)
            if key_tuple > (best_score, -remaining[best_i].note_id if best_i < len(remaining) else 0, 0):
                best_score = score
                best_i = i
        walk.append(remaining.pop(best_i))
    return walk


def _assign_sections(
    sentences: list[Sentence],
    skeleton: list[dict],
    total_budget: int,
) -> dict[str, list[Sentence]]:
    """Round-robin dictator auction. Every round, each section picks its
    top unused fit; the round repeats until all sections have hit their
    word budget or the pool is exhausted. Guarantees no section is
    strangled by a greedy early section — every section gets round-1's
    first pick before any section gets round-2's.

    Deterministic — sections iterate in skeleton order and ties break
    on (-fit, note_id, order).
    """
    section_budgets = {sec["id"]: max(20, int(total_budget * sec["weight"])) for sec in skeleton}
    picked: dict[str, list[Sentence]] = {sec["id"]: [] for sec in skeleton}
    used: dict[str, int] = {sec["id"]: 0 for sec in skeleton}
    consumed: set[tuple[int, int]] = set()

    # Pre-rank sentences per section by fit — deterministic on ties.
    section_ranked: dict[str, list[tuple[float, Sentence]]] = {}
    for sec in skeleton:
        ranked = [(_score_fit(s, sec), s) for s in sentences]
        ranked.sort(key=lambda x: (-x[0], x[1].note_id, x[1].order))
        section_ranked[sec["id"]] = ranked

    # Round-robin picking. In each round, every section grabs its next
    # top unused sentence provided it still has budget.
    cursors = {sec["id"]: 0 for sec in skeleton}
    active_sections = [sec["id"] for sec in skeleton]

    while active_sections:
        next_active: list[str] = []
        for sec_id in active_sections:
            budget = section_budgets[sec_id]
            if used[sec_id] >= budget:
                continue
            ranked = section_ranked[sec_id]
            placed_this_round = False
            while cursors[sec_id] < len(ranked):
                fit, s = ranked[cursors[sec_id]]
                cursors[sec_id] += 1
                key = (s.note_id, s.order)
                if key in consumed:
                    continue
                if used[sec_id] + s.wc > budget * 1.20:
                    continue
                picked[sec_id].append(s)
                used[sec_id] += s.wc
                consumed.add(key)
                placed_this_round = True
                break
            if placed_this_round and used[sec_id] < budget:
                next_active.append(sec_id)
            elif placed_this_round:
                pass  # budget reached, drop from active
            elif cursors[sec_id] < len(ranked):
                # Couldn't place this round because everything remaining
                # is consumed or over-budget, but there may still be a
                # tiny sentence later that fits — keep this section
                # active for one more sweep.
                next_active.append(sec_id)
        active_sections = next_active

    return picked


def _partition_into_paragraphs(
    sents: list[Sentence], target_paragraphs: int = 3
) -> list[list[Sentence]]:
    if not sents:
        return []
    n = len(sents)
    if n <= target_paragraphs:
        return [[s] for s in sents]
    per = math.ceil(n / target_paragraphs)
    return [sents[i : i + per] for i in range(0, n, per)]


# -------------------------------------------------- assembly


def compile_manuscript(
    *,
    source_kind: str,
    source_id: int | None = None,
    question: str | None = None,
    stance: str = "expository",
    length: str = "standard",
    voice: str = "neutral",
    include_pull_quotes: bool = True,
) -> ManuscriptOut:
    """The public entry point. Fully deterministic given all inputs."""
    if source_kind not in {"cluster", "question"}:
        raise ValueError(f"unknown source_kind: {source_kind!r}")
    if stance not in STANCE_PRESETS:
        raise ValueError(f"unknown stance: {stance!r}")
    if length not in LENGTH_PRESETS:
        raise ValueError(f"unknown length: {length!r}")
    if voice not in VOICE_PRESETS:
        raise ValueError(f"unknown voice: {voice!r}")

    all_notes = store.all_notes()
    if not all_notes:
        raise ValueError("vault is empty — add some notes first")
    embeddings = dict(store.all_embeddings())
    notes_by_id = {n["id"]: n for n in all_notes}
    n_notes = len(all_notes)

    # df totals across the vault power the info_score novelty term.
    df_totals: Counter[str] = Counter()
    for n in all_notes:
        for t in _terms_of(f"{n['title']} {n['body']}"):
            df_totals[t] += 1

    graph = synapse.compute_graph()
    cmap: dict[int, int] = {node["id"]: node.get("community", 0) for node in graph.nodes}
    communities = community_mod.build_communities(cmap, notes_by_id)
    # Build a lightweight adjacency map so cluster sources can borrow
    # from their graph neighbours when the cluster alone is too small
    # for the target word count.
    adjacency: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for e in graph.edges:
        adjacency[e["source"]].append((e["target"], e["strength"]))
        adjacency[e["target"]].append((e["source"], e["strength"]))

    # Source selection
    if source_kind == "cluster":
        if source_id is None:
            raise ValueError("cluster source requires source_id")
        target = next((c for c in communities if c.id == source_id), None)
        if not target:
            raise ValueError(f"unknown cluster id: {source_id}")
        source_label = target.name
        core = _rank_notes_by_cluster(
            notes_by_id, embeddings, target.member_ids
        )
        # Borrow from graph neighbours (once, ranked by max edge
        # strength across all edges into a cluster member).
        borrowed_strength: dict[int, float] = {}
        cluster_ids = set(target.member_ids)
        for mid in target.member_ids:
            for peer, strength in adjacency.get(mid, []):
                if peer in cluster_ids:
                    continue
                borrowed_strength[peer] = max(borrowed_strength.get(peer, 0.0), strength)
        borrowed_sorted = sorted(
            borrowed_strength.items(), key=lambda kv: (-kv[1], kv[0])
        )
        borrowed_notes = [notes_by_id[pid] for pid, _ in borrowed_sorted if pid in notes_by_id]
        # Interleave core (2× weight) then borrowed so the compiler
        # still leans on the cluster's own voice.
        candidate_pool = core + borrowed_notes
        cluster_id_ctx: int | None = target.id
        seed_terms = target.terms
        question_text = ""
    else:
        if not question or not question.strip():
            raise ValueError("question source requires a non-empty question")
        source_label = question.strip()
        candidate_pool = _rank_notes_by_question(source_label, notes_by_id, embeddings)
        cluster_id_ctx = None
        seed_terms = list(_terms_of(source_label))[:5]
        question_text = source_label

    if not candidate_pool:
        raise ValueError("no candidate notes match this source")

    target_words = LENGTH_PRESETS[length]["words"]
    avg_note_words = max(20, sum(len(n["body"].split()) for n in candidate_pool[:20]) / max(1, min(20, len(candidate_pool))))
    pool_cap = max(6, int(2.2 * target_words / avg_note_words))
    candidate_pool = candidate_pool[:pool_cap]

    sentences = _build_sentence_atlas(candidate_pool, df_totals, n_notes)
    if not sentences:
        raise ValueError("candidate pool has no compilable sentences")

    stance_spec = STANCE_PRESETS[stance]
    voice_spec = VOICE_PRESETS[voice]
    skeleton = stance_spec["skeleton"]

    per_section_sents = _assign_sections(sentences, skeleton, target_words)

    footnote_map: dict[int, int] = {}
    footnote_reuse: Counter[int] = Counter()

    def _footnote_for(nid: int) -> int:
        if nid not in footnote_map:
            footnote_map[nid] = len(footnote_map) + 1
        footnote_reuse[nid] += 1
        return footnote_map[nid]

    section_outs: list[SectionOut] = []
    all_placed: list[PlacedSentence] = []
    section_paragraph_terms: list[list[frozenset[str]]] = []

    for sec in skeleton:
        chosen = per_section_sents.get(sec["id"], [])
        ordered = _greedy_coherent_order(chosen)
        paras = _partition_into_paragraphs(ordered)
        para_out: list[list[PlacedSentence]] = []
        this_section_para_terms: list[frozenset[str]] = []
        pull_quote_out: PlacedSentence | None = None
        pull_quote_score = -1.0
        section_wc = 0
        for para in paras:
            placed_para: list[PlacedSentence] = []
            para_term_bag: set[str] = set()
            for s in para:
                fn = _footnote_for(s.note_id)
                ps = PlacedSentence(
                    text=s.text,
                    note_id=s.note_id,
                    footnote=fn,
                    quote_score=s.quote_score,
                )
                placed_para.append(ps)
                section_wc += s.wc
                para_term_bag.update(s.terms)
                if sec.get("allow_quote") and s.quote_score > pull_quote_score:
                    pull_quote_score = s.quote_score
                    pull_quote_out = PlacedSentence(
                        text=s.text,
                        note_id=s.note_id,
                        footnote=fn,
                        quote_score=s.quote_score,
                        is_pull_quote=True,
                    )
            if placed_para:
                para_out.append(placed_para)
                this_section_para_terms.append(frozenset(para_term_bag))
        section_paragraph_terms.append(this_section_para_terms)
        budget = int(target_words * sec["weight"])
        coverage = round(min(1.0, section_wc / max(1, budget)), 3)
        fp = frozenset(sec["fingerprint"])
        fingerprint_hits = sum(
            len(s.terms & fp) for para in paras for s in para
        )
        section_outs.append(
            SectionOut(
                id=sec["id"],
                label=sec["label"],
                lead_in=sec["lead_in"],
                body_paragraphs=para_out,
                pull_quote=pull_quote_out if include_pull_quotes else None,
                word_count=section_wc,
                word_budget=budget,
                coverage=coverage,
                fingerprint_hits=fingerprint_hits,
                sentence_count=sum(len(p) for p in para_out),
            )
        )
        all_placed.extend([s for para in para_out for s in para])

    # Manuscript-wide metrics
    total_wc = sum(s.word_count for s in section_outs)
    coverages = [s.coverage for s in section_outs]
    health_score = round(100 * sum(coverages) / max(1, len(coverages)))
    if health_score >= 85:
        band = "ship"
    elif health_score >= 65:
        band = "ready"
    elif health_score >= 40:
        band = "draft"
    else:
        band = "thin"

    # Redundancy — average Jaccard between adjacent paragraphs across
    # the whole manuscript. Lower = more diverse prose.
    flat_terms: list[frozenset[str]] = [
        pt for section_terms in section_paragraph_terms for pt in section_terms
    ]
    if len(flat_terms) >= 2:
        pairs = [
            _jaccard(flat_terms[i], flat_terms[i + 1])
            for i in range(len(flat_terms) - 1)
        ]
        redundancy = round(sum(pairs) / len(pairs), 3)
    else:
        redundancy = 0.0

    # Citation diversity — how spread across notes are the cites?
    total_cites = sum(footnote_reuse.values())
    max_share = (
        max(footnote_reuse.values()) / total_cites if total_cites else 0.0
    )
    citation_diversity = round(1.0 - max_share, 3)

    # Pull-quote yield across the whole manuscript
    top_quotes = sorted(all_placed, key=lambda p: -p.quote_score)[:3]
    for q in top_quotes:
        q.is_pull_quote = True

    # Readability — Flesch on the concatenated body.
    all_text = " ".join(
        s.text for section in section_outs for para in section.body_paragraphs for s in para
    )
    readability = _flesch(all_text)

    # Footnotes
    cluster_of_note = {n["id"]: cmap.get(n["id"], 0) for n in all_notes}
    footnotes_out: list[FootnoteOut] = []
    for nid, num in sorted(footnote_map.items(), key=lambda kv: kv[1]):
        note = notes_by_id.get(nid)
        cid = cluster_of_note.get(nid)
        footnotes_out.append(
            FootnoteOut(
                number=num,
                note_id=nid,
                title=note["title"] if note else f"note {nid}",
                reuse_count=footnote_reuse.get(nid, 0),
                cluster_id=cid,
                cluster_color=community_mod.color_for(cid) if cid is not None else None,
            )
        )

    # Title/subtitle
    if source_kind == "cluster":
        title = source_label
    else:
        title = _titleise_question(source_label)
    subtitle = _subtitle_of(stance, length, voice)

    health = {
        "score": health_score,
        "band": band,
        "coverage_mean": round(sum(coverages) / max(1, len(coverages)), 3),
        "coverage_min": round(min(coverages) if coverages else 0.0, 3),
        "coverage_max": round(max(coverages) if coverages else 0.0, 3),
        "redundancy_ratio": redundancy,
        "citation_diversity": citation_diversity,
        "readability_flesch": readability,
        "evidence_density": 1.0,  # all-vault, no LLM synthesis
    }
    stats = {
        "candidate_notes": len(candidate_pool),
        "sentences_scanned": len(sentences),
        "sentences_placed": len(all_placed),
        "paragraphs": len(flat_terms),
        "footnotes": len(footnotes_out),
        "total_cites": total_cites,
        "seed_terms": seed_terms,
        "communities": len(communities),
        "vault_notes": n_notes,
    }
    config = {
        "source_kind": source_kind,
        "source_id": source_id if source_kind == "cluster" else None,
        "question": question_text,
        "stance": stance,
        "length": length,
        "voice": voice,
        "target_words": target_words,
        "include_pull_quotes": include_pull_quotes,
        "cluster_id": cluster_id_ctx,
    }
    manuscript_id_payload = {
        "config": config,
        "note_ids": sorted({n["id"] for n in candidate_pool}),
    }
    manuscript_id = _stable_id(manuscript_id_payload)

    return ManuscriptOut(
        manuscript_id=manuscript_id,
        title=title,
        subtitle=subtitle,
        opener=voice_spec["opener"],
        stance=stance,
        length=length,
        voice=voice,
        source_kind=source_kind,
        source_id=source_id if source_kind == "cluster" else question_text,
        source_label=source_label,
        target_word_count=target_words,
        actual_word_count=total_wc,
        sections=section_outs,
        footnotes=footnotes_out,
        health=health,
        pull_quotes=top_quotes,
        stats=stats,
        config=config,
    )


def _titleise_question(question: str) -> str:
    q = question.strip().rstrip("?.!")
    # Turn a question into a declarative-ish title.
    lowered = q.lower()
    for lead in ("how do i ", "how can i ", "how do we ", "how does ", "what is ", "why is ", "why does ", "what are "):
        if lowered.startswith(lead):
            return q[len(lead):].strip().capitalize()
    return q.capitalize()


def _subtitle_of(stance: str, length: str, voice: str) -> str:
    return (
        f"A {LENGTH_PRESETS[length]['label'].lower()} "
        f"{STANCE_PRESETS[stance]['label'].lower()} draft, "
        f"{VOICE_PRESETS[voice]['label'].lower()} voice — compiled from vault atoms."
    )


# -------------------------------------------------- serialisation


def serialise_placed(ps: PlacedSentence) -> dict:
    return {
        "text": ps.text,
        "note_id": ps.note_id,
        "footnote": ps.footnote,
        "quote_score": round(ps.quote_score, 4),
        "is_pull_quote": ps.is_pull_quote,
    }


def serialise_section(sec: SectionOut) -> dict:
    return {
        "id": sec.id,
        "label": sec.label,
        "lead_in": sec.lead_in,
        "body_paragraphs": [
            [serialise_placed(s) for s in para] for para in sec.body_paragraphs
        ],
        "pull_quote": serialise_placed(sec.pull_quote) if sec.pull_quote else None,
        "word_count": sec.word_count,
        "word_budget": sec.word_budget,
        "coverage": sec.coverage,
        "fingerprint_hits": sec.fingerprint_hits,
        "sentence_count": sec.sentence_count,
    }


def serialise_footnote(fn: FootnoteOut) -> dict:
    return asdict(fn)


def serialise(manuscript: ManuscriptOut) -> dict:
    return {
        "manuscript_id": manuscript.manuscript_id,
        "title": manuscript.title,
        "subtitle": manuscript.subtitle,
        "opener": manuscript.opener,
        "stance": manuscript.stance,
        "length": manuscript.length,
        "voice": manuscript.voice,
        "source_kind": manuscript.source_kind,
        "source_id": manuscript.source_id,
        "source_label": manuscript.source_label,
        "target_word_count": manuscript.target_word_count,
        "actual_word_count": manuscript.actual_word_count,
        "sections": [serialise_section(s) for s in manuscript.sections],
        "footnotes": [serialise_footnote(f) for f in manuscript.footnotes],
        "health": manuscript.health,
        "pull_quotes": [serialise_placed(p) for p in manuscript.pull_quotes],
        "stats": manuscript.stats,
        "config": manuscript.config,
    }


def list_presets() -> dict:
    return {
        "length": [
            {"id": k, "label": v["label"], "words": v["words"]}
            for k, v in LENGTH_PRESETS.items()
        ],
        "stance": [
            {
                "id": k,
                "label": v["label"],
                "tagline": v["tagline"],
                "section_ids": [sec["id"] for sec in v["skeleton"]],
                "sections": [
                    {"id": sec["id"], "label": sec["label"], "weight": sec["weight"]}
                    for sec in v["skeleton"]
                ],
            }
            for k, v in STANCE_PRESETS.items()
        ],
        "voice": [
            {"id": k, "label": v["label"], "opener": v["opener"]}
            for k, v in VOICE_PRESETS.items()
        ],
    }


# -------------------------------------------------- markdown export


def to_markdown(m: ManuscriptOut) -> str:
    lines: list[str] = []
    lines.append(f"# {m.title}")
    lines.append("")
    lines.append(f"_{m.subtitle}_")
    lines.append("")
    lines.append(
        f"**manuscript_id:** `{m.manuscript_id}` · "
        f"**words:** {m.actual_word_count} / target {m.target_word_count} · "
        f"**health:** {m.health['score']} ({m.health['band']}) · "
        f"**readability (Flesch):** {m.health['readability_flesch']}"
    )
    lines.append("")
    lines.append(f"> {m.opener}")
    lines.append("")
    for sec in m.sections:
        lines.append(f"## {sec.label}")
        if sec.lead_in:
            lines.append(f"_{sec.lead_in}_")
        lines.append("")
        for i, para in enumerate(sec.body_paragraphs):
            if not para:
                continue
            connector = _TRANSITIONS.get(sec.id, ["·"])[i % len(_TRANSITIONS.get(sec.id, ["·"]))]
            first = para[0]
            text = f"{connector} {first.text} [^{first.footnote}]"
            for p in para[1:]:
                text += f" {p.text} [^{p.footnote}]"
            lines.append(text)
            lines.append("")
        if sec.pull_quote:
            lines.append(f"> **Pull quote —** {sec.pull_quote.text} [^{sec.pull_quote.footnote}]")
            lines.append("")
        if sec.coverage < 0.5:
            lines.append(
                f"_Section coverage {int(sec.coverage * 100)}% — vault is thin here._"
            )
            lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("### Footnotes")
    for fn in m.footnotes:
        reuse = f" · reused ×{fn.reuse_count}" if fn.reuse_count > 1 else ""
        lines.append(f"[^{fn.number}]: **{fn.title}** — note #{fn.note_id}{reuse}")
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "LENGTH_PRESETS",
    "STANCE_PRESETS",
    "VOICE_PRESETS",
    "ManuscriptOut",
    "SectionOut",
    "PlacedSentence",
    "FootnoteOut",
    "compile_manuscript",
    "serialise",
    "list_presets",
    "to_markdown",
]
