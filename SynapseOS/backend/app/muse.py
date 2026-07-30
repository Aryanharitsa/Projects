"""Muse — the Serendipity Engine.

Every SynapseOS surface so far surfaces what the graph already knows.
Compass answers a pinned question. Prism reads through eight lenses.
Chronicle walks a cluster over time. Kiln compiles a manuscript.
Spark proposes the next atom. Signal watches long-running threads.

All of them are *deterministic legibility* over the graph you can already
see. What they don't do — what no PKM tool does well — is surface the
**non-obvious connections your graph is invisibly carrying**: the pair
of notes that live in completely different corners of embedding space
but share a rare, distinctive term; the phrase that quietly recurs
across three unconnected clusters and hints at an emerging theme; the
triangle of notes that mutually straddle the synapse threshold and
would form their own cluster if you nudged τ down; the recurring
turns-of-phrase that reveal your own writer's fingerprint across years.

Muse is that surface. Five card kinds cover five distinct serendipity
pathologies:

    Antipode      — two notes far in embedding space (cosine < FAR_SIM)
                    that share a rare distinctive term (df ≤ 2, len ≥ 6).
                    A hidden bridge the graph never drew.
    Whisper       — a rare term (df 2..3, len ≥ 6) whose occurrences
                    span ≥ 2 different clusters. An emerging cross-
                    cluster theme.
    Backchannel   — two notes with a similar *structural fingerprint*
                    (sentence count band, hedge/assertive ratio band,
                    question ratio band) but different topics
                    (cosine < NEAR_MISS_HI). Cross-domain analogy fuel.
    Constellation — a triangle or quadrangle of notes where every pair
                    sits in the near-miss zone [NEAR_MISS_LO,
                    NEAR_MISS_HI]. An implicit sub-cluster waiting to
                    be named.
    Signature     — a rare bi/trigram that appears in ≥ 3 notes with
                    a temporal span ≥ SIGNATURE_MIN_DAYS. Your own
                    linguistic tic, surfaced back at you.

Every card carries:

    id        — sha1(kind · sorted(evidence_ids) · pivot_terms) [:12]
    kind      — one of the five above
    glyph     — single unicode mark
    title     — human-readable one-liner
    rationale — one sentence on why this is worth your attention
    score     — [0, 1], higher = more serendipitous
    notes     — the participating notes with excerpt + cluster context
    terms     — the pivot terms (empty for backchannel/constellation)
    extra     — kind-specific data (structural fingerprint · temporal
                span · centroid cosine · etc.)

The whole report is deterministic: the same vault produces the same
``muse_id = sha256(sorted(card_ids) + config)[:16]``. Two identical
calls return byte-identical payloads. Pure stdlib; no LLM calls; no
network.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import community as community_mod
from . import store, synapse
from .embed import cosine, embed

# ------------------------------------------------------------ knobs

# A pair is an *antipode* if its cosine sits below this floor. Chosen
# well below the synapse threshold so we only surface pairs the graph
# would never draw at any reasonable τ.
FAR_SIM = 0.045

# The near-miss zone: below the synapse threshold but not so far that
# a linkage would be spurious. Antipode+backchannel exclude this zone;
# constellation candidates *require* it.
NEAR_MISS_LO = 0.10
NEAR_MISS_HI = 0.14

# Minimum term length + max document frequency for a term to qualify as
# a *pivot* term (antipode/whisper). Long enough to be distinctive,
# rare enough to signal a genuine bridge.
PIVOT_TERM_MIN_LEN = 6
PIVOT_TERM_MAX_DF = 3
PIVOT_TERM_MIN_DF_WHISPER = 2
PIVOT_TERM_MIN_CLUSTERS_WHISPER = 2

# Backchannel: two notes match if their structural fingerprints fall in
# the same band across ALL three axes (sentence-count band, hedge/
# assertive-ratio band, question-ratio band) AND their cosine is below
# NEAR_MISS_HI (they aren't already about the same thing).
BACKCHANNEL_SENT_BANDS = ((1, 3), (4, 8), (9, 14), (15, 24), (25, 40), (41, 999))
BACKCHANNEL_QUESTION_BANDS = ((0.0, 0.05), (0.05, 0.15), (0.15, 0.4), (0.4, 1.01))
BACKCHANNEL_STANCE_BANDS = ((0.0, 0.05), (0.05, 0.15), (0.15, 0.35), (0.35, 1.01))

# Constellation: minimum & maximum members in a discovered near-miss
# clique. 3 is a triangle (minimum interesting shape); above 5 the UI
# starts to blur — hard cap keeps output crisp.
CONSTELLATION_MIN_SIZE = 3
CONSTELLATION_MAX_SIZE = 5

# Signature: minimum note count + minimum temporal span (days) between
# first and last occurrence. A phrase used twice in the same afternoon
# is a coincidence; used three times over months is a fingerprint.
SIGNATURE_MIN_NOTES = 3
SIGNATURE_MIN_DAYS = 30
SIGNATURE_NGRAM_SIZES = (2, 3)
SIGNATURE_TERM_MIN_LEN = 4

# Overall caps to keep output legible. per-kind soft caps ensure no
# single kind monopolizes the queue.
DEFAULT_LIMIT = 12
DEFAULT_PER_KIND = 4

MIN_QUOTE_CHARS = 24
MAX_QUOTE_CHARS = 240

# ------------------------------------------------------------ text

_WORD_RE = re.compile(r"[a-z][a-z0-9\-]+")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"\(\[])")

_STOP = frozenset(
    """a an the and or but of for to in on at by from with as is are was were be been being
    this that these those it its they them their there here we you i me my our your his her
    not no yes do does did so if then than else when while which who whom how what why where
    can could should would may might must will shall just only also more most less few many
    very too into onto out up down off over under between among per about across after before
    again any all some each every both either neither one two three first second new old same
    such other another own enough still even ever never always often sometimes maybe perhaps
    way ways thing things stuff way like really kinda sorta etc vs via per something anything
    everything nothing someone anyone everyone nobody make made makes made having had has have
    doing done gets got getting go goes going come came coming take took taken taking see saw
    seen seeing know known knowing think thought thinking say said saying tell told telling
    much lot lots quite pretty rather almost though although whether toward towards without
    within upon whose whence hence thus therefore rather especially particularly essentially
    actually basically mainly primarily simply merely largely mostly generally usually typically
    often actually literally frankly honestly obviously clearly probably possibly definitely
    quite really somewhat perhaps maybe""".split()
)

_HEDGE_MARKERS = frozenset(
    """maybe perhaps might could possibly suggest suggests suggested seems seemed appear
    appears appeared arguably somewhat approximately roughly sort kind likely uncertain
    unclear tentative preliminary""".split()
)

_ASSERTIVE_MARKERS = frozenset(
    """always never must certainly definitely absolutely obviously clearly indeed exactly
    proves demonstrates confirms establishes required requires necessary essential critical
    fundamental core""".split()
)


def _tokens(text: str) -> list[str]:
    return [w for w in _WORD_RE.findall(text.lower()) if w not in _STOP and len(w) >= 3]


def _sentences(text: str) -> list[str]:
    body = text.strip()
    if not body:
        return []
    raw = _SENT_SPLIT.split(body)
    return [s.strip() for s in raw if s.strip()]


def _best_excerpt(text: str, terms: set[str]) -> str:
    """Pick the sentence with the highest overlap with ``terms``, capped
    to a readable length. Falls back to the first sentence."""
    sents = _sentences(text)
    if not sents:
        return ""
    if terms:
        scored: list[tuple[float, str]] = []
        for s in sents:
            toks = set(_tokens(s))
            hits = len(toks & terms)
            if not hits:
                continue
            # length_fit: prefer sentences near 20 words, penalize tiny
            wc = len(s.split())
            length_fit = 1.0 - abs(wc - 20) / 40.0
            scored.append((hits + 0.25 * max(length_fit, 0.0), s))
        if scored:
            scored.sort(key=lambda kv: kv[0], reverse=True)
            best = scored[0][1]
        else:
            best = sents[0]
    else:
        best = sents[0]
    if len(best) < MIN_QUOTE_CHARS and len(sents) > 1:
        merged = " ".join(sents[:2])
        best = merged if len(merged) <= MAX_QUOTE_CHARS else merged[: MAX_QUOTE_CHARS - 1] + "…"
    if len(best) > MAX_QUOTE_CHARS:
        best = best[: MAX_QUOTE_CHARS - 1].rstrip() + "…"
    return best


def _fingerprint(text: str) -> tuple[int, float, float]:
    """Return the structural fingerprint used by *backchannel* — a
    triple of (sentence_count, question_ratio, stance_marker_ratio)."""
    sents = _sentences(text)
    n = len(sents)
    if n == 0:
        return (0, 0.0, 0.0)
    q = sum(1 for s in sents if s.endswith("?"))
    toks = _tokens(text)
    total = max(1, len(toks))
    stance = sum(1 for t in toks if t in _HEDGE_MARKERS or t in _ASSERTIVE_MARKERS)
    return (n, round(q / n, 3), round(stance / total, 3))


def _band(value: float, bands: tuple[tuple[float, float], ...]) -> int:
    for i, (lo, hi) in enumerate(bands):
        if lo <= value < hi:
            return i
    return len(bands) - 1


def _band_int(value: int, bands: tuple[tuple[int, int], ...]) -> int:
    for i, (lo, hi) in enumerate(bands):
        if lo <= value <= hi:
            return i
    return len(bands) - 1


# ------------------------------------------------------------ dataclasses


@dataclass(frozen=True)
class CardKindSpec:
    id: str
    label: str
    glyph: str
    tagline: str
    color: str


CARD_KINDS: tuple[CardKindSpec, ...] = (
    CardKindSpec(
        id="antipode",
        label="Antipode",
        glyph="⇌",
        tagline="Distant notes sharing a rare term.",
        color="#a855f7",
    ),
    CardKindSpec(
        id="whisper",
        label="Whisper",
        glyph="≋",
        tagline="A rare term whispering across clusters.",
        color="#22d3ee",
    ),
    CardKindSpec(
        id="backchannel",
        label="Backchannel",
        glyph="⇋",
        tagline="Different topics, matching structural shape.",
        color="#f472b6",
    ),
    CardKindSpec(
        id="constellation",
        label="Constellation",
        glyph="✷",
        tagline="A near-miss cluster hiding below the synapse floor.",
        color="#a3e635",
    ),
    CardKindSpec(
        id="signature",
        label="Signature",
        glyph="✎",
        tagline="A recurring turn of phrase in your own writing.",
        color="#fbbf24",
    ),
)


@dataclass
class MuseNoteRef:
    note_id: int
    title: str
    excerpt: str
    cluster_id: int | None
    cluster_name: str | None
    cluster_color: str | None


@dataclass
class MuseCard:
    id: str
    kind: str
    glyph: str
    title: str
    rationale: str
    score: float
    notes: list[MuseNoteRef]
    terms: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class MuseReport:
    muse_id: str
    cards: list[MuseCard]
    kind_counts: dict[str, int]
    vault_size: int
    serendipity_score: int
    generated_at: str
    config: dict


# ------------------------------------------------------------ public: kinds


def list_card_kinds() -> list[dict]:
    return [
        {
            "id": k.id,
            "label": k.label,
            "glyph": k.glyph,
            "tagline": k.tagline,
            "color": k.color,
        }
        for k in CARD_KINDS
    ]


# ------------------------------------------------------------ engine


def _clusters_index() -> tuple[dict[int, int], dict[int, community_mod.Community]]:
    """(node_id → community_id, community_id → Community). Uses the
    same synapse graph the rest of the system reads."""
    graph = synapse.compute_graph()
    cmap = {node["id"]: node.get("community", 0) for node in graph.nodes}
    notes_by_id = {n["id"]: n for n in store.all_notes()}
    communities = community_mod.build_communities(cmap, notes_by_id)
    return cmap, {c.id: c for c in communities}


def _note_ref(
    note: dict,
    terms: set[str],
    cmap: dict[int, int],
    cbyid: dict[int, community_mod.Community],
) -> MuseNoteRef:
    cid = cmap.get(note["id"])
    c = cbyid.get(cid) if cid is not None else None
    return MuseNoteRef(
        note_id=note["id"],
        title=note["title"],
        excerpt=_best_excerpt(note["body"], terms),
        cluster_id=c.id if c else None,
        cluster_name=c.name if c else None,
        cluster_color=c.color if c else None,
    )


def _card_id(kind: str, ids: list[int] | list[str], terms: list[str]) -> str:
    payload = f"{kind}|{','.join(str(x) for x in sorted(ids))}|{','.join(sorted(terms))}"
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------- pivot terms & inverted index


def _build_term_index(
    notes: list[dict],
) -> tuple[dict[str, list[int]], dict[int, set[str]]]:
    """Inverted index over `_tokens` on title+body. Returns
    (term → sorted note_id list, note_id → term set)."""
    term_to_notes: dict[str, set[int]] = defaultdict(set)
    note_to_terms: dict[int, set[str]] = {}
    for n in notes:
        tokens = set(_tokens(f"{n['title']} {n['body']}"))
        note_to_terms[n["id"]] = tokens
        for t in tokens:
            term_to_notes[t].add(n["id"])
    sorted_index: dict[str, list[int]] = {
        t: sorted(ids) for t, ids in term_to_notes.items()
    }
    return sorted_index, note_to_terms


# ---------------------------------------------- antipode


def _find_antipodes(
    notes: list[dict],
    embeddings: dict[int, tuple[float, ...]],
    term_index: dict[str, list[int]],
    cmap: dict[int, int],
    cbyid: dict[int, community_mod.Community],
    per_kind: int,
) -> list[MuseCard]:
    notes_by_id = {n["id"]: n for n in notes}
    cards: list[MuseCard] = []
    seen_pairs: set[tuple[int, int]] = set()

    # Only rare terms qualify as pivots.
    rare_terms = sorted(
        t
        for t, ids in term_index.items()
        if len(t) >= PIVOT_TERM_MIN_LEN and len(ids) <= PIVOT_TERM_MAX_DF and len(ids) >= 2
    )

    for term in rare_terms:
        ids = term_index[term]
        # Consider every pair carrying this rare term.
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                pair_key = (a, b)
                if pair_key in seen_pairs:
                    continue
                va = embeddings.get(a)
                vb = embeddings.get(b)
                if va is None or vb is None:
                    continue
                sim = cosine(va, vb)
                if sim >= FAR_SIM:
                    continue
                # Different clusters strongly preferred.
                ca = cmap.get(a)
                cb = cmap.get(b)
                cluster_gap = 1.0 if ca != cb else 0.0
                # Score: distance from FAR_SIM ceiling · cluster gap ·
                # rarity of pivot term. All in [0, 1].
                distance_score = min(1.0, (FAR_SIM - sim) / max(FAR_SIM, 0.01))
                rarity_score = 1.0 - (len(ids) - 2) / max(PIVOT_TERM_MAX_DF - 1, 1)
                score = round(
                    0.55 * distance_score + 0.25 * cluster_gap + 0.20 * rarity_score,
                    4,
                )
                seen_pairs.add(pair_key)
                na = notes_by_id[a]
                nb = notes_by_id[b]
                pivots = {term}
                # Grow the pivot set with any other rare terms shared
                # between these two notes.
                shared = set()
                for t2 in rare_terms:
                    if t2 == term:
                        continue
                    ids2 = term_index[t2]
                    if a in ids2 and b in ids2:
                        shared.add(t2)
                pivots |= shared
                cards.append(
                    MuseCard(
                        id=_card_id("antipode", [a, b], sorted(pivots)),
                        kind="antipode",
                        glyph="⇌",
                        title=f"{na['title']} ⇌ {nb['title']}",
                        rationale=(
                            f'"{term}" appears in both notes but the graph '
                            f"places them at cosine {sim:.3f}. "
                            + (
                                "They live in different clusters."
                                if ca != cb
                                else "They share a cluster but are far apart within it."
                            )
                        ),
                        score=score,
                        notes=[
                            _note_ref(na, pivots, cmap, cbyid),
                            _note_ref(nb, pivots, cmap, cbyid),
                        ],
                        terms=sorted(pivots),
                        extra={
                            "cosine": round(sim, 4),
                            "same_cluster": ca == cb,
                            "shared_rare_terms": len(pivots),
                        },
                    )
                )

    # Dedup by card id (a pair can appear via multiple pivot terms) —
    # keep the highest-scoring version.
    best_by_id: dict[str, MuseCard] = {}
    for c in cards:
        prev = best_by_id.get(c.id)
        if prev is None or c.score > prev.score:
            best_by_id[c.id] = c
    unique = list(best_by_id.values())
    unique.sort(key=lambda c: (-c.score, c.notes[0].note_id, c.notes[1].note_id))
    return unique[:per_kind]


# ---------------------------------------------- whisper


def _find_whispers(
    notes: list[dict],
    term_index: dict[str, list[int]],
    cmap: dict[int, int],
    cbyid: dict[int, community_mod.Community],
    per_kind: int,
) -> list[MuseCard]:
    notes_by_id = {n["id"]: n for n in notes}
    cards: list[MuseCard] = []
    for term, ids in term_index.items():
        if len(term) < PIVOT_TERM_MIN_LEN:
            continue
        n_notes = len(ids)
        if n_notes < PIVOT_TERM_MIN_DF_WHISPER or n_notes > PIVOT_TERM_MAX_DF:
            continue
        cluster_ids = {cmap.get(x) for x in ids}
        cluster_ids.discard(None)
        if len(cluster_ids) < PIVOT_TERM_MIN_CLUSTERS_WHISPER:
            continue
        # Score: more clusters = more serendipity, fewer notes = rarer.
        cluster_spread = min(1.0, (len(cluster_ids) - 1) / 3.0)
        rarity = 1.0 - (n_notes - PIVOT_TERM_MIN_DF_WHISPER) / max(
            PIVOT_TERM_MAX_DF - PIVOT_TERM_MIN_DF_WHISPER, 1
        )
        length_bonus = min(1.0, (len(term) - PIVOT_TERM_MIN_LEN) / 8.0)
        score = round(0.5 * cluster_spread + 0.3 * rarity + 0.2 * length_bonus, 4)
        refs = [
            _note_ref(notes_by_id[nid], {term}, cmap, cbyid)
            for nid in ids
            if nid in notes_by_id
        ]
        cluster_names = sorted(
            {r.cluster_name for r in refs if r.cluster_name},
            key=lambda s: s.lower(),
        )
        rationale = (
            f'"{term}" appears in {n_notes} notes across '
            f'{len(cluster_names)} clusters ({", ".join(cluster_names) or "unclustered"}). '
            "That's a quiet cross-domain thread worth naming."
        )
        cards.append(
            MuseCard(
                id=_card_id("whisper", ids, [term]),
                kind="whisper",
                glyph="≋",
                title=f'whisper: "{term}"',
                rationale=rationale,
                score=score,
                notes=refs,
                terms=[term],
                extra={
                    "note_count": n_notes,
                    "cluster_count": len(cluster_names),
                    "clusters": cluster_names,
                },
            )
        )
    cards.sort(key=lambda c: (-c.score, c.terms[0] if c.terms else ""))
    return cards[:per_kind]


# ---------------------------------------------- backchannel


def _find_backchannels(
    notes: list[dict],
    embeddings: dict[int, tuple[float, ...]],
    cmap: dict[int, int],
    cbyid: dict[int, community_mod.Community],
    per_kind: int,
) -> list[MuseCard]:
    notes_by_id = {n["id"]: n for n in notes}
    # Compute fingerprints + bucket by (sent_band, q_band, stance_band).
    buckets: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    fps: dict[int, tuple[int, float, float]] = {}
    for n in notes:
        fp = _fingerprint(n["body"])
        if fp[0] < 2:
            continue  # too short to have a "shape"
        fps[n["id"]] = fp
        sb = _band_int(fp[0], BACKCHANNEL_SENT_BANDS)
        qb = _band(fp[1], BACKCHANNEL_QUESTION_BANDS)
        stb = _band(fp[2], BACKCHANNEL_STANCE_BANDS)
        buckets[(sb, qb, stb)].append(n["id"])

    cards: list[MuseCard] = []
    for key, ids in buckets.items():
        if len(ids) < 2:
            continue
        ids_sorted = sorted(ids)
        for i in range(len(ids_sorted)):
            for j in range(i + 1, len(ids_sorted)):
                a, b = ids_sorted[i], ids_sorted[j]
                ca = cmap.get(a)
                cb = cmap.get(b)
                if ca == cb:
                    continue  # same cluster ⇒ not cross-domain
                va = embeddings.get(a)
                vb = embeddings.get(b)
                if va is None or vb is None:
                    continue
                sim = cosine(va, vb)
                if sim >= NEAR_MISS_HI:
                    continue  # already related topically
                # Score: how different are their topics (further = better),
                # capped so we don't reward pure noise.
                topic_gap = min(1.0, (NEAR_MISS_HI - sim) / max(NEAR_MISS_HI, 0.01))
                # Fingerprint similarity — same bucket already, so this
                # is a small bonus for exact-value match.
                fp_a = fps[a]
                fp_b = fps[b]
                sent_close = 1.0 - abs(fp_a[0] - fp_b[0]) / max(fp_a[0] + fp_b[0], 1)
                q_close = 1.0 - min(1.0, abs(fp_a[1] - fp_b[1]) * 2.0)
                st_close = 1.0 - min(1.0, abs(fp_a[2] - fp_b[2]) * 2.0)
                fp_score = (sent_close + q_close + st_close) / 3.0
                score = round(0.55 * topic_gap + 0.45 * fp_score, 4)
                na = notes_by_id[a]
                nb = notes_by_id[b]
                cards.append(
                    MuseCard(
                        id=_card_id("backchannel", [a, b], []),
                        kind="backchannel",
                        glyph="⇋",
                        title=f"{na['title']} ⇋ {nb['title']}",
                        rationale=(
                            "Same structural shape "
                            f"(~{fp_a[0]}/{fp_b[0]} sentences, "
                            f"stance {fp_a[2]:.2f}/{fp_b[2]:.2f}) but "
                            f"topically distinct (cosine {sim:.3f}). "
                            "Read as an analogy."
                        ),
                        score=score,
                        notes=[
                            _note_ref(na, set(), cmap, cbyid),
                            _note_ref(nb, set(), cmap, cbyid),
                        ],
                        terms=[],
                        extra={
                            "cosine": round(sim, 4),
                            "fingerprint_a": list(fp_a),
                            "fingerprint_b": list(fp_b),
                        },
                    )
                )
    # Dedup by card id, then rank.
    best_by_id: dict[str, MuseCard] = {}
    for c in cards:
        prev = best_by_id.get(c.id)
        if prev is None or c.score > prev.score:
            best_by_id[c.id] = c
    unique = list(best_by_id.values())
    unique.sort(key=lambda c: (-c.score, c.notes[0].note_id, c.notes[1].note_id))
    return unique[:per_kind]


# ---------------------------------------------- constellation


def _find_constellations(
    notes: list[dict],
    embeddings: dict[int, tuple[float, ...]],
    cmap: dict[int, int],
    cbyid: dict[int, community_mod.Community],
    per_kind: int,
) -> list[MuseCard]:
    """Greedy discovery of near-miss cliques of size 3..5 whose members
    pairwise sit in [NEAR_MISS_LO, NEAR_MISS_HI]."""
    notes_by_id = {n["id"]: n for n in notes}
    ids = sorted(embeddings.keys())
    n = len(ids)
    if n < CONSTELLATION_MIN_SIZE:
        return []
    # Build adjacency of near-miss edges.
    adj: dict[int, set[int]] = defaultdict(set)
    weight: dict[tuple[int, int], float] = {}
    for i in range(n):
        for j in range(i + 1, n):
            a, b = ids[i], ids[j]
            s = cosine(embeddings[a], embeddings[b])
            if NEAR_MISS_LO <= s <= NEAR_MISS_HI:
                adj[a].add(b)
                adj[b].add(a)
                weight[(a, b) if a < b else (b, a)] = s

    def w(a: int, b: int) -> float:
        return weight[(a, b) if a < b else (b, a)]

    # Enumerate maximal near-miss cliques greedily starting from the
    # highest-degree seed (bounded by NN size in this graph).
    cards: list[MuseCard] = []
    seen_cliques: set[frozenset[int]] = set()
    ranked_seeds = sorted(adj.keys(), key=lambda x: (-len(adj[x]), x))
    for seed in ranked_seeds:
        # Try to grow a clique of size 3..CONSTELLATION_MAX_SIZE.
        # Sort neighbours by their mean weight against the current
        # clique so the strongest triangle emerges first.
        neighbours = sorted(adj[seed])
        for i in range(len(neighbours)):
            n1 = neighbours[i]
            if n1 not in adj[seed]:
                continue
            for j in range(i + 1, len(neighbours)):
                n2 = neighbours[j]
                if n2 not in adj[n1] or n2 not in adj[seed]:
                    continue
                clique = {seed, n1, n2}
                # Try to grow to size 4 and 5.
                current = clique
                while len(current) < CONSTELLATION_MAX_SIZE:
                    common = set.intersection(*(adj[x] for x in current)) - current
                    if not common:
                        break
                    # Pick the neighbour with the strongest mean weight
                    # against the current clique.
                    best = max(
                        common,
                        key=lambda x: (
                            sum(w(x, y) for y in current) / len(current),
                            -x,
                        ),
                    )
                    current = current | {best}
                key = frozenset(current)
                if key in seen_cliques:
                    continue
                seen_cliques.add(key)
                members = sorted(current)
                pair_weights = [
                    w(members[a], members[b])
                    for a in range(len(members))
                    for b in range(a + 1, len(members))
                ]
                mean_w = sum(pair_weights) / len(pair_weights)
                # Cluster diversity bonus — cross-cluster cliques win.
                clusters_here = {cmap.get(x) for x in members}
                clusters_here.discard(None)
                cluster_diversity = min(1.0, (len(clusters_here) - 1) / 3.0)
                size_bonus = (len(members) - CONSTELLATION_MIN_SIZE) / max(
                    CONSTELLATION_MAX_SIZE - CONSTELLATION_MIN_SIZE, 1
                )
                score = round(
                    0.55 * (mean_w / NEAR_MISS_HI)
                    + 0.30 * cluster_diversity
                    + 0.15 * size_bonus,
                    4,
                )
                # Compute the centroid + top distinctive terms across the
                # clique's bodies, for a synthetic title.
                blob = " ".join(
                    f"{notes_by_id[m]['title']} {notes_by_id[m]['body']}"
                    for m in members
                    if m in notes_by_id
                )
                term_counts = Counter(_tokens(blob))
                distinctive = [
                    t
                    for t, _ in term_counts.most_common(6)
                    if len(t) >= PIVOT_TERM_MIN_LEN
                ][:3]
                title = (
                    "constellation · " + " · ".join(distinctive)
                    if distinctive
                    else f"constellation of {len(members)}"
                )
                cards.append(
                    MuseCard(
                        id=_card_id("constellation", members, distinctive),
                        kind="constellation",
                        glyph="✷",
                        title=title,
                        rationale=(
                            f"{len(members)} notes pairwise sit at cosine "
                            f"{min(pair_weights):.3f}..{max(pair_weights):.3f} — "
                            f"below the τ={synapse.DEFAULT_THRESHOLD:.2f} synapse floor. "
                            f"Nudge τ down to {max(NEAR_MISS_LO, min(pair_weights) - 0.005):.3f} "
                            "to draw the cluster."
                        ),
                        score=score,
                        notes=[
                            _note_ref(
                                notes_by_id[m],
                                set(distinctive),
                                cmap,
                                cbyid,
                            )
                            for m in members
                            if m in notes_by_id
                        ],
                        terms=distinctive,
                        extra={
                            "size": len(members),
                            "mean_pair_cosine": round(mean_w, 4),
                            "min_pair_cosine": round(min(pair_weights), 4),
                            "max_pair_cosine": round(max(pair_weights), 4),
                            "cluster_count": len(clusters_here),
                            "suggested_tau": round(
                                max(NEAR_MISS_LO, min(pair_weights) - 0.005), 4
                            ),
                        },
                    )
                )

    # Dedup + rank.
    best_by_id: dict[str, MuseCard] = {}
    for c in cards:
        prev = best_by_id.get(c.id)
        if prev is None or c.score > prev.score:
            best_by_id[c.id] = c
    unique = list(best_by_id.values())
    unique.sort(key=lambda c: (-c.score, c.notes[0].note_id))
    # Strip supersets: if a triangle is a subset of a discovered pentagon
    # we keep the pentagon and drop the triangle.
    kept: list[MuseCard] = []
    picked_sets: list[frozenset[int]] = []
    for c in unique:
        s = frozenset(n.note_id for n in c.notes)
        if any(s <= existing for existing in picked_sets):
            continue
        # Also drop subsets already picked (i.e. a larger set beats
        # its smaller subsets when subset appears later — sort by size).
        picked_sets = [existing for existing in picked_sets if not (existing < s)]
        picked_sets.append(s)
        kept.append(c)
    return kept[:per_kind]


# ---------------------------------------------- signature


def _ngrams(tokens: list[str], size: int) -> list[str]:
    return [" ".join(tokens[i : i + size]) for i in range(len(tokens) - size + 1)]


def _parse_created(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        # SQLite stores as "YYYY-MM-DDTHH:MM:SS+00:00" — datetime.fromisoformat
        # handles it on 3.11+.
        return datetime.fromisoformat(iso)
    except (ValueError, TypeError):
        return None


def _find_signatures(
    notes: list[dict],
    cmap: dict[int, int],
    cbyid: dict[int, community_mod.Community],
    per_kind: int,
) -> list[MuseCard]:
    notes_by_id = {n["id"]: n for n in notes}
    # Build (ngram → sorted list of note_ids). Sort ids for determinism.
    ngram_notes: dict[str, list[int]] = defaultdict(list)
    for n in notes:
        toks = _tokens(f"{n['title']} {n['body']}")
        seen_in_note: set[str] = set()
        for size in SIGNATURE_NGRAM_SIZES:
            for g in _ngrams(toks, size):
                # Skip trivial n-grams where every token is short or a
                # stop-band verb-ish token.
                parts = g.split()
                if any(len(p) < SIGNATURE_TERM_MIN_LEN for p in parts):
                    continue
                if g in seen_in_note:
                    continue
                seen_in_note.add(g)
                ngram_notes[g].append(n["id"])

    cards: list[MuseCard] = []
    for gram, ids in ngram_notes.items():
        if len(ids) < SIGNATURE_MIN_NOTES:
            continue
        # Compute temporal span.
        stamps = [
            _parse_created(notes_by_id[i]["created_at"])
            for i in ids
            if i in notes_by_id and notes_by_id[i].get("created_at")
        ]
        stamps = [s for s in stamps if s is not None]
        if len(stamps) < SIGNATURE_MIN_NOTES:
            continue
        span_days = (max(stamps) - min(stamps)).total_seconds() / 86400.0
        if span_days < SIGNATURE_MIN_DAYS:
            continue
        # Extra rarity — a phrase that appears in >30% of the vault is
        # your default vocabulary, not a signature.
        if len(ids) > max(SIGNATURE_MIN_NOTES, int(0.3 * len(notes))):
            continue
        cluster_ids = {cmap.get(i) for i in ids}
        cluster_ids.discard(None)
        # Score: temporal span (longer = stronger), moderate repetition,
        # cross-cluster bonus.
        span_score = min(1.0, span_days / 365.0)
        rep_score = min(1.0, (len(ids) - SIGNATURE_MIN_NOTES + 1) / 5.0)
        cross_score = min(1.0, (len(cluster_ids) - 1) / 3.0)
        score = round(0.55 * span_score + 0.30 * rep_score + 0.15 * cross_score, 4)
        refs = [
            _note_ref(notes_by_id[i], set(gram.split()), cmap, cbyid)
            for i in sorted(ids)
            if i in notes_by_id
        ]
        cards.append(
            MuseCard(
                id=_card_id("signature", ids, [gram]),
                kind="signature",
                glyph="✎",
                title=f'signature: "{gram}"',
                rationale=(
                    f'"{gram}" recurs in {len(ids)} notes across '
                    f"{int(span_days)} days. That's a fingerprint of "
                    "how you frame ideas."
                ),
                score=score,
                notes=refs,
                terms=[gram],
                extra={
                    "note_count": len(ids),
                    "span_days": round(span_days, 1),
                    "cluster_count": len(cluster_ids),
                    "ngram_size": len(gram.split()),
                },
            )
        )
    cards.sort(key=lambda c: (-c.score, c.terms[0] if c.terms else ""))
    return cards[:per_kind]


# ------------------------------------------------------------ public


def compute_muse(
    limit: int = DEFAULT_LIMIT,
    per_kind: int = DEFAULT_PER_KIND,
    kinds: list[str] | None = None,
) -> MuseReport:
    """Run the full serendipity sweep and return a ranked report.

    ``limit``   — hard cap on total cards returned across all kinds.
    ``per_kind``— soft cap per kind so no single pathology monopolizes.
    ``kinds``   — filter to a subset (default: all five kinds).
    """
    if limit < 1:
        raise ValueError("limit must be ≥ 1")
    if per_kind < 1:
        raise ValueError("per_kind must be ≥ 1")
    all_ids = {k.id for k in CARD_KINDS}
    if kinds:
        unknown = [k for k in kinds if k not in all_ids]
        if unknown:
            raise ValueError(f"unknown kind(s): {unknown}")
        selected = set(kinds)
    else:
        selected = all_ids

    notes = store.all_notes()
    if len(notes) < 2:
        return MuseReport(
            muse_id=_muse_id([], {"limit": limit, "per_kind": per_kind}),
            cards=[],
            kind_counts={k: 0 for k in all_ids},
            vault_size=len(notes),
            serendipity_score=0,
            generated_at=_iso_now(),
            config={
                "limit": limit,
                "per_kind": per_kind,
                "kinds": sorted(selected),
                "thresholds": _threshold_summary(),
            },
        )

    embeddings = dict(store.all_embeddings())
    cmap, cbyid = _clusters_index()
    term_index, _ = _build_term_index(notes)

    buckets: dict[str, list[MuseCard]] = {}
    if "antipode" in selected:
        buckets["antipode"] = _find_antipodes(
            notes, embeddings, term_index, cmap, cbyid, per_kind
        )
    if "whisper" in selected:
        buckets["whisper"] = _find_whispers(notes, term_index, cmap, cbyid, per_kind)
    if "backchannel" in selected:
        buckets["backchannel"] = _find_backchannels(
            notes, embeddings, cmap, cbyid, per_kind
        )
    if "constellation" in selected:
        buckets["constellation"] = _find_constellations(
            notes, embeddings, cmap, cbyid, per_kind
        )
    if "signature" in selected:
        buckets["signature"] = _find_signatures(notes, cmap, cbyid, per_kind)

    # Interleave: pick the highest-scoring remaining card from any kind
    # until the global limit is spent, capped at per_kind per bucket.
    remaining = {k: list(v) for k, v in buckets.items()}
    picked: list[MuseCard] = []
    while len(picked) < limit and any(remaining.values()):
        # Highest-scoring next-in-bucket across all kinds.
        candidates = [
            (bucket[0].score, kind, bucket[0])
            for kind, bucket in remaining.items()
            if bucket
        ]
        candidates.sort(key=lambda t: (-t[0], t[1], t[2].id))
        _, kind, card = candidates[0]
        picked.append(card)
        remaining[kind] = remaining[kind][1:]

    kind_counts = {k: 0 for k in all_ids}
    for c in picked:
        kind_counts[c.kind] += 1

    # Serendipity score in [0, 100]: rewards both volume and kind
    # diversity so a report with 5 antipodes + nothing else isn't
    # rated the same as 3-of-a-kind across all five.
    represented = sum(1 for k, v in kind_counts.items() if v > 0)
    density_component = min(50, int(50 * len(picked) / max(limit, 1)))
    diversity_component = int(50 * represented / len(all_ids))
    serendipity_score = density_component + diversity_component

    cfg = {
        "limit": limit,
        "per_kind": per_kind,
        "kinds": sorted(selected),
        "thresholds": _threshold_summary(),
    }
    return MuseReport(
        muse_id=_muse_id([c.id for c in picked], cfg),
        cards=picked,
        kind_counts=kind_counts,
        vault_size=len(notes),
        serendipity_score=serendipity_score,
        generated_at=_iso_now(),
        config=cfg,
    )


def _threshold_summary() -> dict:
    return {
        "far_sim": FAR_SIM,
        "near_miss_lo": NEAR_MISS_LO,
        "near_miss_hi": NEAR_MISS_HI,
        "pivot_term_min_len": PIVOT_TERM_MIN_LEN,
        "pivot_term_max_df": PIVOT_TERM_MAX_DF,
        "constellation_min": CONSTELLATION_MIN_SIZE,
        "constellation_max": CONSTELLATION_MAX_SIZE,
        "signature_min_notes": SIGNATURE_MIN_NOTES,
        "signature_min_days": SIGNATURE_MIN_DAYS,
    }


def _iso_now() -> str:
    """Timestamp *not* included in muse_id — deterministic id is
    over card contents only. This field is metadata for the UI."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _muse_id(card_ids: list[str], config: dict) -> str:
    payload = ",".join(sorted(card_ids))
    knobs = "|".join(f"{k}={config[k]}" for k in sorted(config.keys()) if k != "thresholds")
    return hashlib.sha256(f"{payload}||{knobs}".encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------ serialise


def _serialise_note(ref: MuseNoteRef) -> dict:
    return {
        "note_id": ref.note_id,
        "title": ref.title,
        "excerpt": ref.excerpt,
        "cluster_id": ref.cluster_id,
        "cluster_name": ref.cluster_name,
        "cluster_color": ref.cluster_color,
    }


def _serialise_card(c: MuseCard) -> dict:
    return {
        "id": c.id,
        "kind": c.kind,
        "glyph": c.glyph,
        "title": c.title,
        "rationale": c.rationale,
        "score": c.score,
        "notes": [_serialise_note(n) for n in c.notes],
        "terms": c.terms,
        "extra": c.extra,
    }


def serialise(report: MuseReport) -> dict:
    return {
        "muse_id": report.muse_id,
        "cards": [_serialise_card(c) for c in report.cards],
        "kind_counts": report.kind_counts,
        "vault_size": report.vault_size,
        "serendipity_score": report.serendipity_score,
        "generated_at": report.generated_at,
        "config": report.config,
    }


# ------------------------------------------------------------ markdown


def to_markdown(report: MuseReport) -> str:
    lines: list[str] = []
    lines.append("# Muse · serendipity report")
    lines.append("")
    lines.append(
        f"_serendipity {report.serendipity_score}/100 · "
        f"{len(report.cards)} cards over {report.vault_size} notes · "
        f"muse_id `{report.muse_id}`_"
    )
    lines.append("")
    if not report.cards:
        lines.append("_no serendipitous connections surfaced — "
                     "add more notes or widen the vault._")
        return "\n".join(lines) + "\n"

    # Per-kind mini index.
    kind_labels = {k.id: f"{k.glyph} {k.label}" for k in CARD_KINDS}
    counts_line = " · ".join(
        f"{kind_labels[k]}: {v}"
        for k, v in report.kind_counts.items()
        if v > 0
    )
    if counts_line:
        lines.append(f"**Counts** — {counts_line}")
        lines.append("")

    for i, c in enumerate(report.cards, start=1):
        lines.append(f"## {i}. {c.glyph} {c.title}")
        lines.append(f"_kind: {c.kind} · score {c.score:.3f}_")
        lines.append("")
        lines.append(c.rationale)
        lines.append("")
        for n in c.notes:
            tag = f" · _{n.cluster_name}_" if n.cluster_name else ""
            lines.append(f"- **{n.title}** (#{n.note_id}){tag}")
            if n.excerpt:
                lines.append(f"  > {n.excerpt}")
        lines.append("")
    return "\n".join(lines) + "\n"
