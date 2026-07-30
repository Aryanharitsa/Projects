# SynapseOS

> **Watch your brain organize itself.**
> Notes auto-link via embedding-based synapses. Clusters and their names
> emerge automatically. Isolated thoughts surface as rescuable orphans.
> **Spark** turns the gaps in your graph into a queue of concrete
> next-note drafts you click to commit. **Compass** pins a research
> question, re-ranks the vault against it, and grows a citation-stitched
> working answer as you mark notes read. **Recall** quizzes your own
> graph back at you — cloze, prompt and neighbor-choice cards, SM-2
> spaced repetition, per-cluster mastery. **Signal** turns any
> Compass question into a persistent watch, showing exactly what your
> vault has learned about that question since the last time you looked.
> **Vault** hands your whole second brain back to you as a portable JSON
> or Markdown ZIP — round-trippable, snapshot-able, Obsidian-readable,
> no lock-in. **Prism** picks a target — a note, a cluster
> centroid, or an ad-hoc question — and interrogates the entire vault
> through eight canonical perspectives at once, showing you where your
> thinking has depth and where it has a hole.
> **Kiln** takes a cluster or a research question and *compiles a
> publish-ready manuscript* out of your own atoms — expository /
> argumentative / narrative / analytical stance, brief / standard / deep
> length, neutral / first-person / academic voice — with a section
> skeleton, inline numeric citations back to source notes, pull quotes,
> a manuscript-health score, and a byte-stable `manuscript_id` so the
> same source + preset always produces the same draft.
> **Muse** (new) is the serendipity engine — five card kinds surface
> the connections your graph *doesn't* draw: **antipodes** (distant
> notes sharing a rare pivot term), **whispers** (a rare term
> spanning ≥ 2 clusters), **backchannels** (structural twins with
> different topics — analogy fuel), **constellations** (near-miss
> cliques below the synapse floor, ready to be named), and
> **signatures** (your own turns of phrase recurring across ≥ 30-day
> spans). A byte-stable `muse_id` and a composite serendipity score
> (0–100) roll up the whole vault at a glance.

SynapseOS is a personal knowledge system with one opinionated idea:
**the graph is the product**. You write atomic thoughts; embeddings form
semantic synapses between them; a force-directed graph lets you *see*
how your thinking connects — *and* hands you the topical structure of
your second brain on a plate.

No folders. No manual `[[backlinks]]`. No cloud lock-in. Runs on your
machine in a minute.

---

## What's new — Muse · serendipity engine (Day 99)

Every SynapseOS surface up to this point makes the graph *more legible*.
Compass grows a citation-stitched answer alongside your reading queue.
Prism turns one idea over through eight lenses. Kiln compiles a
publish-ready manuscript out of vault atoms. Chronicle traces a
cluster's biography over time. Pulse says what changed this week. Spark
proposes the next atom to write.

All of that is *deterministic legibility* over the graph you can already
see. What they don't do — what no PKM tool does well — is surface the
**non-obvious connections your graph is invisibly carrying**: two notes
sitting on opposite sides of embedding space that happen to share a
rare distinctive word; a phrase that quietly recurs across three
otherwise-unconnected clusters; a triangle of notes whose pairwise
cosines all sit just below the synapse floor and would form their own
cluster if you nudged τ down; the recurring turns-of-phrase across
months that reveal your own writer's fingerprint.

Click **✧ muse** in the header (a new pill next to Kiln) and five
card kinds cover five distinct serendipity pathologies:

| kind | glyph | trigger |
|---|:-:|---|
| **Antipode** | `⇌` | Two notes whose cosine sits below `FAR_SIM = 0.045` but that share a rare pivot term (`df ≤ 3`, `len ≥ 6`). A hidden bridge the graph would never draw at any reasonable τ. |
| **Whisper** | `≋` | A rare term (`df ∈ [2, 3]`, `len ≥ 6`) whose occurrences span **≥ 2 clusters**. An emerging cross-cluster theme quietly forming under the surface. |
| **Backchannel** | `⇋` | Two notes whose *structural fingerprint* (sentence-count band × hedge/assertive-ratio band × question-ratio band) matches exactly, but whose topics are distinct (`cosine < 0.14`). Cross-domain analogy fuel. |
| **Constellation** | `✷` | A triangle/quadrangle/pentagon of notes whose pairwise cosines all sit in the near-miss zone `[0.10, 0.14]` — below your current synapse floor. Nudge τ down to the reported value and the cluster draws itself. |
| **Signature** | `✎` | A rare 2/3-gram that appears in **≥ 3 notes** spread over **≥ 30 days**, capped at ≤ 30% of the vault (so your default vocabulary doesn't over-fire). Your own linguistic tic, surfaced back at you. |

Every card carries: a **glyph**, a **kind chip**, a **score bar** in
[0, 1] (composite of distance / rarity / cross-cluster / temporal span
depending on kind), a one-sentence **rationale**, the **pivot terms**
(when applicable), and the **participating notes** with a
term-weighted best-excerpt + a cluster chip + a click-through to open
the note in the Inspector. Kind-specific chips ride alongside the
score bar: the cosine for antipodes/backchannels, the note-count and
cluster-spread for whispers, the `size` and `suggested_tau` for
constellations, the note-count and day-span for signatures.

**Physics — pure stdlib, deterministic**

1. **Inverted index.** Tokenise every note's title+body (word regex +
   3-char minimum + a compact stoplist) into a `term → note_id[]`
   inverted index and a `note_id → term set` cache. Everything else
   reads from these two structures.
2. **Antipode sweep.** For every rare term (`df ∈ [2, 3]`, `len ≥ 6`),
   enumerate every pair carrying it. Keep pairs whose cosine sits
   below `FAR_SIM`. Score = `0.55 · distance_score + 0.25 ·
   cluster_gap + 0.20 · rarity_score`. Dedup pairs across pivot terms
   — keep the highest-scoring version and roll the shared rare terms
   into the card's term list.
3. **Whisper sweep.** For every term with `df ∈ [2, 3]`, `len ≥ 6`,
   collect the notes carrying it and check their cluster membership.
   Skip terms confined to one cluster. Score = `0.5 · cluster_spread +
   0.3 · rarity + 0.2 · length_bonus`.
4. **Backchannel sweep.** Compute a `(sentence_count_band,
   question_ratio_band, stance_marker_ratio_band)` fingerprint for
   every note, bucket, then enumerate cross-cluster pairs in each
   bucket whose cosine is below `NEAR_MISS_HI`. Score = `0.55 ·
   topic_gap + 0.45 · fingerprint_similarity`.
5. **Constellation sweep.** Build a near-miss adjacency graph
   (`cosine ∈ [0.10, 0.14]`) and grow maximal cliques of size 3..5
   greedily, seeded highest-degree-first, extending the clique by the
   neighbour with the strongest mean weight against the current
   members. Superset pruning drops a discovered triangle in favour of
   a pentagon that contains it. Score = `0.55 · (mean_weight /
   near_miss_hi) + 0.30 · cluster_diversity + 0.15 · size_bonus`.
6. **Signature sweep.** Build `(2/3-gram → note_id[])`; keep grams
   that appear in `≥ 3 notes`, span `≥ 30 days` between first & last
   occurrence, and don't exceed 30% of vault density. Score = `0.55 ·
   span_score + 0.30 · repetition_score + 0.15 · cross_cluster_score`.
7. **Interleaved rank.** Sort each kind's cards by score. Then, up to
   the global `limit`, greedily pick the highest-scoring
   next-in-bucket across all kinds so the report reads diverse rather
   than "the top-10 antipodes and nothing else."
8. **Determinism.** Every card carries a `sha1(kind · sorted
   evidence_ids · pivot_terms)[:12]` id. The whole report ships a
   `muse_id = sha256(sorted card_ids · non-timestamp knobs)[:16]` so
   the same vault + same knobs return byte-identical payloads.
9. **Serendipity score.** `50 · (picked / limit) + 50 · (represented
   kinds / 5)` — rewards both volume *and* kind diversity so a report
   full of one kind isn't rated the same as a report spanning all
   five.

**API surface**

| endpoint | verb | returns |
|---|---|---|
| `/muse/kinds` | GET | Static catalog: `id · label · glyph · tagline · color` for all five kinds. |
| `/muse` | GET | Full report; query params `?limit=`, `?per_kind=`, `?kinds=` (comma-separated). |
| `/muse/export.md` | GET | Portable Markdown digest with counts strip + one section per card. |

Sample card payload (whisper kind):

```json
{
  "id": "9f2a7c1b3e08",
  "kind": "whisper",
  "glyph": "≋",
  "title": "whisper: \"thermocline\"",
  "rationale": "\"thermocline\" appears in 3 notes across 3 clusters (attention, ferment, ocean). That's a quiet cross-domain thread worth naming.",
  "score": 0.567,
  "notes": [
    {
      "note_id": 2,
      "title": "Attention as retrieval",
      "excerpt": "Thermocline patterns appear in deep networks.",
      "cluster_id": 0,
      "cluster_name": "attention",
      "cluster_color": "#22d3ee"
    },
    { "note_id": 6, "title": "Fermentation timelines", "excerpt": "…", "…": "…" },
    { "note_id": 7, "title": "Ocean stratification", "excerpt": "…", "…": "…" }
  ],
  "terms": ["thermocline"],
  "extra": { "note_count": 3, "cluster_count": 3, "clusters": ["attention","ferment","ocean"] }
}
```

**Frontend** — new `Muse.tsx` (~600 LOC) rendered as a centered modal
with a conic-gradient **serendipity ring** in the header, a
three-column layout (kind filter + knobs on the left rail, physics
plate underneath; cards in the center; header with recompute / copy
.md / download .md). Kind toggles recompute live; both `limit` and
`per_kind` are dial-in ranges that fire a fresh compute on release.
Each card lights up in its kind's palette (violet · cyan · pink ·
lime · amber). The Header carries a new **`✧ muse`** pill whose
score-bearing badge tints cyan below 40, violet between 40 and 70,
fuchsia at 70+ — so a suddenly-serendipitous vault reads at a glance
from the header alone without opening the modal.

**Verification** — `py_compile` clean; FastAPI `TestClient` end-to-end
smoke over `/muse/kinds` (5 kinds), `/muse` (13-note seed → 11 cards
across 4 kinds, serendipity 85/100), `/muse?kinds=whisper` (kind
filter honoured), `/muse?kinds=nonsense` (400), and `/muse/export.md`
(paste-ready Markdown); determinism verified — two identical calls
return the same `muse_id` and byte-equal payloads modulo
`generated_at`. Empty vault returns an empty report. `pnpm build`
clean, TypeScript green, all lint gates pass.

Net effect: SynapseOS has spent every prior surface making the graph
you can already see *more* legible. Muse is the first surface that
reads the graph you *can't* see — the invisible edges, the whispered
themes, the near-miss cliques, the fingerprints of your own thinking.
Same design contract as every other engine: deterministic, pure
stdlib, portable Markdown export, no LLM calls.

---

## What's new — Kiln · manuscript compiler (Day 94)

Every SynapseOS surface up to this point *reads* the vault. Compass
grows a working answer next to your reading queue. Prism turns one idea
over through eight lenses. Synthesis paraphrases a cluster into a
paragraph. Chronicle tells the biography of one cluster. Pulse says
what changed this week. Spark proposes the next atom to write.

None of them do the last mile every knowledge worker needs the moment
they've done the reading: **compile the atoms into a publish-ready
draft.** Pointing at a cluster and asking "give me the essay" was the
one surface still missing.

Click **🔥 kiln** in the header (a new pill next to Prism) and Kiln
opens as a full-screen studio. Pick a **source** — a cluster from the
palette or a research question typed in free-form. Pick a **length**
(brief / standard / deep — 800 / 1500 / 2800 target words), a
**stance** (expository / argumentative / narrative / analytical), and
a **voice** (neutral / first-person / academic). Hit *compile* and
Kiln fires a byte-stable manuscript directly out of your own atoms.

**Physics — pure stdlib, deterministic**

1. **Source pool.** *Cluster* sources rank cluster members by
   cosine-to-centroid, then borrow from graph neighbours so a small
   cluster still fuels a long draft. *Question* sources rank the whole
   vault by Compass-flavoured relevance
   (`0.65·cosine + 0.25·jaccard + 0.10·title_hit`).
2. **Sentence atlas.** Every candidate note is sentence-split; each
   sentence gets an `info_score` (novelty vs. the vault's DF table), a
   `claim_score` (hedge/assertive markers), and a
   `quote_score = length_fit · (0.4 + 0.6·info) · (1 + 0.05·caps)`.
3. **Skeleton.** One of four scaffolds per stance — argumentative uses
   `Introduction · Thesis · Evidence · Counter-Argument · Rebuttal ·
   Conclusion`, narrative uses `Origin · Development · Turning Point ·
   Present State · Trajectory`, and so on. Each section carries a
   fingerprint (6–10 seed keywords) and a fixed share of the total
   word budget (weights sum to 1.0).
4. **Round-robin auction.** Every round, each section grabs its next
   top-fit unused sentence. Guarantees no section starves — round-1's
   first pick lands in every section before any section gets round-2's.
5. **Coherence walk.** Within a section, sentences are stitched in a
   greedy nearest-neighbour walk over their term-overlap graph so
   consecutive sentences share vocabulary.
6. **Citations.** Every sentence tracks its source note; each note
   gets one numeric footnote (`[1]`, `[2]`, …) assigned by first
   appearance. Footnotes render at the bottom with title + note id +
   reuse count.
7. **Manuscript health.** Per-section `coverage = words_placed /
   word_budget`; the headline `health = 100 · mean(coverage)` bands
   into `thin` (<40) · `draft` (<65) · `ready` (<85) · `ship` (≥85).
   Also reported: `redundancy_ratio` (mean Jaccard between adjacent
   paragraphs), `citation_diversity` (1 − max_note_share of all cites),
   `pull_quote_yield` (top-3 quote_score sentences), and `readability`
   (simplified Flesch).
8. **Determinism.** `manuscript_id = SHA-256(config +
   sorted(note_ids))[:16]`. Same source + same preset ⇒
   byte-identical manuscript, same footnote order, same health metrics.

**API surface**

| endpoint | verb | returns |
|---|---|---|
| `/kiln/presets` | GET | length · stance · voice catalogs |
| `/kiln/sources` | GET | cluster picker rows (id · label · color · size · terms) |
| `/kiln/compile` | POST | full manuscript payload |
| `/kiln/export.md` | POST | portable Markdown draft |
| `/kiln/seed` | GET | one-call demo compile from largest cluster |

**Frontend** — new `Kiln.tsx` (~700 LOC) rendered as a full-screen
modal. Three-pane layout: left rail with source picker + length /
stance / voice pickers + physics panel; center article with the
compiled manuscript, connectors, pull-quote callouts, footnote
superscripts that jump to the inspector, and a footnote index; right
rail with the manuscript-health conic-gradient ring, per-section
coverage bars, top pull quotes, and the deterministic
`manuscript_id`. Copy-md and download-md buttons on the header.

**Verification** — `py_compile` clean; FastAPI `TestClient` end-to-end
smoke over all 5 endpoints (200 on happy paths, 400 on empty question
/ unknown cluster / unknown preset); determinism check — two identical
POSTs return byte-equal payloads and matching `manuscript_id`; pnpm
build clean, all lint gates green.

Net effect: SynapseOS now closes the *read → write → publish* loop.
Compass grows the working answer. Kiln compiles the finished draft.
Both surfaces are read-only against your notes (they never write),
both are deterministic (same input ⇒ same bytes), and both cite every
sentence back to the atom it came from.

---

## What's new — Prism · perspective explorer (Day 89)

Every SynapseOS surface so far reads one axis through the vault.
Compass pins a *question* and grows a citation-stitched answer.
Synthesis *paraphrases the consensus* inside a cluster. Tensions finds
*contradictory pairs* of notes. Chronicle tells the *biography* of a
single cluster. Pulse says *what changed this week*.

None of them asked the interrogative question a serious reader asks
about a specific idea: **"Turn this over — what does my whole vault
look like if I read it through the skeptic's eyes? The empiricist's?
The historian's? The systems-thinker's? Where is my thinking on this
deep, and where does it have a hole?"**

Click **🔷 prism** in the header (or the `🔷 prism` button in the
Inspector on any selected note) and eight lenses light up:

| lens | family | fingerprint |
|---|---|---|
| **Skeptic** | critical | *however · unless · overrated · caveat · risk · brittle · trap* |
| **Empiricist** | empirical | *measured · benchmark · dataset · unit-test · integration · number* |
| **Historian** | narrative | *previously · originally · Luhmann · decades · legacy · tradition* |
| **Futurist** | generative | *will · compounding · growth · tomorrow · trend · long-term* |
| **Practitioner** | empirical | *shipped · production · runbook · workflow · at-scale · day-to-day* |
| **Contrarian** | critical | *against · opposite · unpopular · myth · orthodoxy · not-the-way* |
| **Systems** | empirical | *feedback · loop · cascade · substrate · compound · flywheel* |
| **First-Principles** | generative | *fundamentally · from-scratch · axiom · atomic · underlying · foundational* |

For every lens Prism scores every note in the vault by a lens-weighted
relevance:

```
score(n | lens, target) =
    cosine(embed(n), embed(target))
    × (1 + λ · lexicon_density(n, lens))
    × recency_bonus(n)
    − novelty_penalty_across_lenses(n)
```

The lens-lexicon multiplier is the interesting part — each perspective
carries a small hand-curated bag of stance words (50-75 tokens per
lens). A note that talks *about* the target AND uses that lens's
vocabulary rises to the top of that lens; a semantically-close but
neutral note gets outranked. The cross-lens novelty penalty keeps the
same note from top-out'ing every lens so the eight cards actually give
you eight different views.

Every lens returns a **coverage** number in [0, 1]:

```
coverage(lens) = mean( score of top-K picks ) · gate
gate = 0 if top pick's cosine < FLOOR_SIM or lexicon density == 0
     = 1 otherwise
```

The strongest lens tells you where your thinking on this target lives.
The **weakest** lens is a hole — Prism emits a lens-shaped Spark
suggestion for it ("Write the strongest objection to X — the caveat
you keep sidestepping."), one click away from a pre-filled composer
draft that fills the gap. A four-band **composite stance strip**
(reinforce · challenge · neutral · thin) shows the aggregate at a
glance, and the **dominant family** roll-up says whether the vault
covers this target *empirically*, *critically*, *narratively*, or
*generatively*.

Three target kinds, one engine:

- **note** — the Inspector's `🔷 prism` button opens the modal with
  the current note pre-selected. Great for stress-testing a claim.
- **cluster** — pick any cluster chip from the target picker and
  Prism runs the centroid. Great for interrogating a topic.
- **query** — type any question into the "ad-hoc query" box.
  Great for hypothesis-testing your vault against a claim it never
  literally wrote.

Everything below is pure stdlib, zero LLM calls, byte-deterministic:
same vault + same knobs → byte-identical PrismReport (verified via a
stable `prism_id = sha256(target · lens_ids · top_k · floor)[:12]`).
Export the full brief to Markdown from the `copy .md` button.

### Prism API

| method | route | what |
|---|---|---|
| `GET`  | `/prism/lenses` | Static catalog: id · label · color · icon · tagline · family · vocab_size |
| `POST` | `/prism/compute` | Body: `{target_kind, target_id?, query?, top_k_per_lens?, floor_sim?, lens_ids?}` → PrismReport |
| `POST` | `/prism/export.md` | Same body → paste-anywhere Markdown reading brief |

---

## What's new — Vault (Day 84)

Every PKM tool spends its first three README screens telling you *"but
of course your notes belong to you."* SynapseOS earns that claim by
being able to hand your whole vault back to you in two open formats at
any moment, and read it back byte-for-byte.

Click **📦 vault** in the header and three tabs open:

- **Export** — download the full store as JSON (lossless, embeddings
  included) or as a Markdown ZIP (per-note `.md` files with YAML
  frontmatter + an auto-generated `## Related` section that Obsidian
  and Logseq will read without any translation). Toggle whether to
  include embeddings, trails, compass reads, and signal watches.
- **Import** — drop a `.json` or `.md.zip` back onto the panel and
  Vault shows a preview *before* the mutation runs: how many notes
  would be created, how many refreshed by title, per-category warnings
  (dangling references, unresolved wikilinks, tags that couldn't
  parse). Two modes: **merge** upserts by title-hash, **replace**
  wipes + rebuilds (guarded by a hard confirmation).
- **Snapshots** — the personal Ctrl-Z. Freeze a labelled JSON copy of
  your vault before a risky operation (bulk atomize, echo merge,
  cluster delete) and roll back with one click. Same label overwrites
  in-place so you never accumulate `before-1`, `before-2`, `before-3`.

The whole surface is stdlib-only on the backend (custom ZIP writer,
minimal YAML emitter/parser, base64-packed embeddings) and reads the
ZIP client-side via `DecompressionStream("deflate-raw")` — no JSZip
dep, no first-load bloat.

### Physics

**Notes** carry a stable `title_hash = sha256(lower(title.strip()))[:16]`
so merge-mode can upsert against existing notes without needing the
old id to survive across machines (SQLite `AUTOINCREMENT` doesn't
guarantee id stability). Every incoming note that hashes to a
pre-existing row updates title, body, tags, and — if the payload
includes `embedding_b64` — restores the packed 512-float vector so the
synapse graph rebuilds exactly. Notes with a new hash are inserted;
the summary carries an `id_remap: {old_id → new_id}` used to rewrite
trail step references, compass read markers, and signal watches so
non-note state survives the id shuffle.

**Snapshots** are one row per label in `vault_snapshots` (SQLite,
lives inside `synapse.db`). Body is the full `export_dict()` payload
as JSON text. `create_snapshot('same-label')` twice overwrites the
first — snapshots are named states, not append-only history.
`restore_snapshot(id)` routes through `import_payload(..., mode=
'replace')` so the code path is one shared surface, not two.

### Vault API

```
GET    /vault/stats                          -> {notes, trails, questions, watches, snapshots, engine, schema_version}
GET    /vault/export.json                    -> full JSON export (streams)
GET    /vault/export.md.zip                  -> Markdown ZIP of per-note .md files + _manifest.json
POST   /vault/preview     {mode, payload}    -> ImportSummary (dry_run=true)
POST   /vault/import      {mode, payload}    -> ImportSummary  (mode ∈ 'merge' | 'replace')
GET    /vault/snapshots                      -> [VaultSnapshot]
POST   /vault/snapshots   {label}            -> VaultSnapshot (idempotent per label)
POST   /vault/snapshots/{id}/restore         -> ImportSummary
DELETE /vault/snapshots/{id}                 -> 204
```

`ImportSummary` payload:

```json
{
  "mode": "merge",
  "dry_run": false,
  "notes_created": 3,
  "notes_updated": 42,
  "notes_skipped": 0,
  "embeddings_restored": 45,
  "trails_imported": 4,
  "compass_imported": 2,
  "signal_imported": 1,
  "warnings": [
    "trail 'ai reads': dropped 1 step(s) with no matching note"
  ],
  "total_incoming_notes": 45
}
```

### UX

The header carries a **`📦 vault`** pill with a live snapshot count
badge. Inside the modal every state-changing action is preceded by a
preview or a confirmation — a JSON import shows exactly how many notes
will be created / updated / warned about, and a "replace" mode
requires a second click after the preview panel with a warning of how
much state will be wiped. Restore + delete on snapshots prompt through
`window.confirm` so a misclick can't erase a whole workflow.

Round-trip is validated: `export → import(replace)` on the same file
produces an identical vault (bodies, tags, embeddings, timestamps,
trails, compass reads, signal snapshots) — nothing gets lost.

---

## Why this exists

Every PKM tool falls into one of two camps:

- **Obsidian / Logseq / Roam** — you do the linking yourself. Powerful,
  but friction-heavy; most notes end up orphaned.
- **Mem / Notion AI** — black-box "magic". Good demos, but you can't
  see or tune what the system is doing.

SynapseOS splits the difference. Links are automatic *and* inspectable.
You can see every synapse, why it exists (cosine similarity), tune the
threshold live, and watch your topical clusters discover themselves.

---

## What's new — Signal (Day 79)

Compass answers *"what does my vault say about this question right
now?"* — pin a question, mark notes read, watch a citation-stitched
working answer grow. That's the *in-flight* research surface. Real
research isn't in-flight for a single sitting; it's a thread you drop
and pick up over days or weeks. The moment you close Compass the
question falls off your radar, and re-opening it days later gives you
*no* signal about what the vault has learned in between — you have to
remember your prior state and diff by eye.

**Signal fixes that.** Click **◎ watch** on any Compass question and the
current lens is snapshotted verbatim — coverage, in-lens set, read set,
citation set, per-subquestion progress, working-answer text. Every time
you open Signal, each pinned question's lens is recomputed *now* and
diffed against its snapshot. You see, per watch:

- **Coverage delta**, mass-weighted. Coverage moving 38% → 74% since
  pin is a much more honest signal than "you read 3 more notes."
- **Notes that joined the lens** since pin — new writes shifted the
  relevance floor above `RELEVANCE_FLOOR` for these notes. That is,
  *your own notes are now speaking to this question* in a way they
  weren't before.
- **Notes that left the lens** — deleted, or dropped below floor after
  a subsequent edit.
- **Citations added / removed** — the working answer's evidence set
  churned. This is the highest-signal delta because the answer itself
  changed.
- **Per-subquestion coverage_pct delta** — which sub-aspect is now
  better-answered than at pin time.
- **`working_answer_changed`** — hash comparison of the extractive
  stitch.

**Status** rolls each watch up into a single word so the rail can
rank at a glance:

- **`new`** — pinned less than an hour ago; nothing meaningful to diff yet.
- **`grown`** — coverage moved up ≥ 3 pts **or** at least one new
  citation entered the working answer **or** at least one new note
  joined the lens.
- **`shrunk`** — coverage moved down ≥ 3 pts, or the lens lost more
  notes than it gained.
- **`fresh`** — you just re-baselined; shows current state as your
  new baseline with zero deltas.
- **`stable`** — nothing above thresholds; a quiet thread.

**Rebaseline** ("↻ mark reviewed") re-snapshots the current lens as
the new baseline — the *"mark as read"* of the signal rail. The next
visit shows only what's changed *since your last review of the delta*.

### Physics

The delta is a set-diff on note ids plus a hash on the extractive
stitch. Every number falls out of the same `build_lens` used by
Compass, so a watched question and its live Compass view are always in
sync — no dual state to maintain.

```python
joined_ids   = now_lens_ids - pinned_lens_ids       # newly relevant notes
left_ids     = pinned_lens_ids - now_lens_ids       # dropped out
new_reads    = now_read_ids - pinned_read_ids       # you engaged since pin
cite_added   = now_citation_ids - pinned_citation_ids
cite_removed = pinned_citation_ids - now_citation_ids
subq_delta   = (per_term_coverage_now - per_term_coverage_pinned)
answer_changed = sha256(now.working_answer)[:16] != snapshot.hash
```

Ranking (movers first, quiet last):

```
priority(grown) > priority(shrunk) > priority(stable) > priority(new)
tiebreaker: |coverage_delta|, then citation churn, then joined_count.
```

### Signal API

```
POST   /signal/watch                   {question_id}      -> SignalDelta (fresh)
POST   /signal/watch/{qid}/refresh                        -> SignalDelta (fresh)
DELETE /signal/watch/{qid}                                -> 204
GET    /signal/watch/{qid}                                -> SignalDelta
GET    /signal                                            -> ranked list
GET    /signal/export.md                                  -> portable brief
GET    /signal/pinned_ids                                 -> {question_ids: [...]}
```

`SignalDelta` payload (abridged):

```json
{
  "question_id": 1,
  "question_text": "how does memory compound in a second brain?",
  "pinned_at": "2026-07-10T14:00:00+00:00",
  "last_refreshed_at": null,
  "coverage_now": 74.0, "coverage_pinned": 38.0, "coverage_delta": 36.0,
  "in_lens_now": 9, "in_lens_pinned": 7,
  "joined_since_count": 2, "joined_since": [ /* LensNoteSummary */ ],
  "left_since_count": 0,
  "reads_new_count": 3, "reads_new": [ /* LensNoteSummary */ ],
  "citations_added": [ /* CitationDelta */ ],
  "citations_removed": [],
  "subquestion_progress": [
    { "term": "system", "coverage_pct_pinned": 25, "coverage_pct_now": 60, "coverage_pct_delta": 35 }
  ],
  "working_answer_changed": true,
  "status": "grown",
  "headline": "coverage +36.0 pts · +2 citations · 2 notes joined lens · you read 3"
}
```

### UX

The header carries a **`◉ signal`** pill with a badge that flips amber
when at least one watch is in `grown` or `shrunk` — that's your nudge
that a thread is worth reviewing. Inside the modal every watch renders
as its own card: coverage ring (current in gradient, baseline dashed
underneath), status pill, one-sentence headline, and a chip row for
the counts. Click **▼ show detail** for the enumerated deltas — added
citations render with a lime rail; dropped citations render with a
pink rail and a strikethrough on the title; each subquestion gets a
mini progress bar with a tick-mark showing the pinned baseline
underneath the current bar so the delta reads instantly.

Signal composes with existing surfaces:

- The Compass lens header now carries a **`◎ watch`** / **`◉ watching`**
  toggle. Pin from Compass, review from Signal.
- Signal's "🧭 open in compass" jumps back with the question focused —
  the two surfaces are the same lens with a different question:
  *right now* (Compass) vs *since I last looked* (Signal).
- The rail export (`GET /signal/export.md`) is a paste-anywhere
  snapshot of every pinned thread's current delta — good for a
  standup update on a long-running research effort.

---

## What's new — Recall (Day 74)

Every other surface in SynapseOS is either **observational** (Atlas,
Pulse, Chronicle, Tensions, Echoes, Synthesis, Compass) or
**generative-writing** (Spark, Distill). None of them ever *test* the
user. That leaves a quiet failure mode: a mature second brain becomes
read-only. Recall closes that loop.

**Three card types cover distinct retrieval modes:**

- **Cloze** — the most distinctive noun-phrase in the body is masked;
  you type the missing phrase. The scorer is a TF·IDF flavour with a
  **1.6× capitalization bonus** (proper nouns and "Louvain method"-style
  concept phrases beat straddling verb-noun bigrams like *"graphs
  assigns"*), a common-verb blacklist, and `max(df_a, df_b)` on bigram
  IDF so a rare word yoked to a common one can't drag the score up on
  the common word's back. Auto-graded server-side with a **Sørensen–Dice
  bigram similarity** — ≥ 0.72 counts (typos and pluralisation still
  pass, "manager" for "management" does not).
- **Prompt** — the title becomes the question, the body reveals the
  answer. Tests conceptual recall, not phrase memorisation. Always
  self-graded — the answer is a body excerpt, not a canonical string.
- **Neighbor** — given a source note, pick which of four candidates the
  graph considers its strongest synapse. Tests structural recall — do
  you remember how ideas are *wired*? Distractors are preferentially
  drawn from *other* clusters so a same-cluster distractor doesn't get
  the "correct-adjacent" free pass.

**Card selection** weights hard-to-recall notes highest (lowest ease),
then overdue notes, then stale × central as a Revisit-style fallback.
A per-cluster cap of 2 keeps a hot topic from monopolizing the session.

**The scheduler is SM-2 lite:**

```
grade=0 (again)  →  ease -= 0.20  (floor 1.30)  ·  interval *= 0.30  ·  streak = 0
grade=1 (hard)   →  ease -= 0.05                ·  interval *= 1.20
grade=2 (good)   →  ease unchanged              ·  interval *= ease
grade=3 (easy)   →  ease += 0.15  (cap 3.00)    ·  interval *= ease · 1.30  ·  streak += 1
```

Interval is capped at 90 days so even easy notes cycle back at least
quarterly. Every state mutation flows through `POST /recall/grade` and
persists in the `recall_state` table so a session survives a browser
reload and the scheduler is honest across restarts. Grading a card
*also* touches `last_seen_at` so Revisit and Pulse see the review as
engagement — one action, coherent state across every surface.

**Per-cluster mastery** = `known / size` where a note is "known" once
its streak clears 2. The mastery strip renders across the top of every
session so you can see, in the same glance, which parts of the graph
live in your head and which are still just files on disk. The
post-session report cards each answered card with its next-review
phrase (*"in 2d 12h"*, *"in 18h"*), a per-cluster mastery bar, and a
click-to-open-in-graph hook back to the note.

**Keyboard everything.** Space / Enter reveals. **1 / 2 / 3 / 4** grades
Again / Hard / Good / Easy. Type into the cloze field and hit Enter to
check — the auto-verdict fires first, then you self-grade with speed as
the signal (SM-2 grades *how quickly* the answer came, not *whether* it
came at all — the auto-check has already told you that).

---

## What's new — Compass (Day 69)

Every other surface is **observational** (Atlas, Pulse, Chronicle,
Tensions, Echoes, Synthesis) or **generative-writing** (Spark, Distill).
**Compass is generative-reading.** Pin one research question; the entire
vault re-ranks against it; a citation-stitched working answer assembles
beneath you as you mark notes read for *this* question (a per-question
read marker, not the global `last_seen_at`).

The chat surface answers one shot and forgets. A trail captures a path
you've already walked. **Compass is the in-flight research session** —
the surface that's open while you're actually trying to figure
something out.

**Per-note relevance** = `0.65·cosine + 0.25·lexical + 0.10·title_hit`,
floored at `0.06` to keep noise off the queue. Each in-lens note ships
with its **best excerpt** (the body sentence with the highest content-
word overlap with the question), a **relevance dial**, and an
**info_gain** score (`relevance · (read ? 0.30 : 1.00)`) that drives
the queue order — re-skims still surface, just at lower priority.

**Coverage** is **mass-weighted**, not count-weighted: marking the
top-1 most-relevant note read can jump coverage from 0 → 35% if that
note dominates the relevance distribution. That's the right framing —
you've answered the question, not "read 1/N notes."

**Working answer** is the headline surface. It's **extractive on
purpose**: every line is verbatim from one of your notes, every claim
carries an inline `[n]` citation that resolves back to a clickable note
jump, and the same `(question, reads)` always produces the same answer.
No LLM call; nothing to hallucinate.

**Sub-themes** mine the top distinctive content-words across the
most-relevant slice (excluding the question's own words and a small
stoplist) and surface them as chips with **per-term coverage** —
*which* sub-aspect you've answered vs. which is still cold.

**Frontiers** is the "read next" panel: the top 3 un-read notes by
info_gain, separate from the full queue so the next decision is one
click.

### Compass API

```
GET    /compass/questions                      # list with coverage %
POST   /compass/questions      {text}          # create → returns full lens
GET    /compass/questions/{id}                 # full lens
POST   /compass/questions/{id}/read {note_id}  # mark read → returns lens
DELETE /compass/questions/{id}/read/{note_id}  # unread → returns lens
DELETE /compass/questions/{id}                 # hard-delete + cascade reads
GET    /compass/questions/{id}/export.md       # portable working-answer brief
```

Sample lens payload:

```json
{
  "question_id": 1,
  "question_text": "how does memory compound in a second brain?",
  "in_lens": 7,
  "relevance_mass_total": 1.28,
  "relevance_mass_read": 0.50,
  "coverage_pct": 38.8,
  "notes": [
    {
      "note_id": 11,
      "title": "Spaced repetition for ideas",
      "snippet": "Anki works for facts; ideas need a different cadence.",
      "relevance": 0.24, "info_gain": 0.24,
      "cosine": 0.18, "lexical": 0.10, "title_hit": true,
      "read": true, "read_at": "2026-06-30T03:42:11+00:00",
      "cluster_name": "Memory", "cluster_color": "#22d3ee"
    }
  ],
  "frontiers": [ { "note_id": 7, "title": "Second brain, not second inbox", "..." } ],
  "subquestions": [
    { "term": "system", "note_count": 4, "covered": 1, "coverage_pct": 25.0 }
  ],
  "working_answer": "Anki works for facts; ideas need a different cadence. [1] A knowledge system that only intakes but never resurfaces is a landfill. [2]",
  "citations": [
    { "ref": 1, "note_id": 11, "title": "Spaced repetition for ideas", "excerpt": "...", "relevance": 0.24 }
  ]
}
```

---

## What's new — Spark (Day 64)

Every other surface in SynapseOS describes *what's there*. Atlas reads
the quadrant chart. Pulse reads the diff. Chronicle reads the temporal
arc. Tensions reads the contradictions. Echoes reads the duplicates.
They are all observational. **Spark inverts that.** It reads the *holes*
in your graph and proposes the next note that would fill each one —
title + opener + tags + cited evidence + predicted cluster + predicted
synapse count — so the canvas stops being a snapshot of where your
thinking has been and starts becoming a *queue* of where it could go
next. Click **✦ use this draft** on a spark and the NoteComposer
pre-fills; you skim, edit, and save in one keystroke.

Five spark kinds, each tuned to a specific graph pathology:

| Kind | Glyph | Trigger |
|---|:-:|---|
| **Bridge** | `⇄` | Two clusters whose centroids sit close (cosine ≥ 0.18) but have no synapse — or whose strongest cross-link is below 0.22. Drafts a "**X ↔ Y**" connector note that quotes one anchor sentence from each side. |
| **Distill** | `❍` | A cluster with enough mass to be a real topic but no member dominant enough to act as its anchor (`max_weight < 0.55`) **or** a large+loose cluster (`size ≥ 6`, mean centrality `< 0.45`). Drafts "**What X really is**" stitching the leading sentences of the three highest-centrality members. |
| **Counter** | `⊘` | A hub note (weight ≥ 0.45) whose cluster carries no opposing-stance signal — no antonyms over a small known map, no strong-stance markers ("against", "rebuttal", "overrated", "fallacy", …). Drafts an "**Against …**" framing that opens with the hub's leading claim. |
| **Frontier** | `✺` | A term that appears in only the *newest* member of a cluster (≤ 30d old) and nowhere else in your graph — and clears a 6-char length + adverb filter. Drafts an "**On 'term'**" definition-note before the concept slips away. |
| **Revive** | `☼` | A vault cluster: cohesion ≥ 0.45, activity ≤ 0.20, dormant ≥ 30d. Drafts "**Returning to X**" — a re-entry note framed around the cluster's distinctive vocabulary. |

Every spark also carries:

- **Predicted cluster** — the spark's draft is embedded and matched
  against every community centroid. The card shows *which* cluster the
  note will land in *before* you save it.
- **Predicted synapses** — same cosine + top-K cap the live `/graph`
  uses, run against the hypothetical draft vector. The card lists the
  top-4 notes the draft would synapse to with a hue-ramped strength
  bar per row — concrete plumbing rather than vague promise.
- **Rationale** — one sentence on why this gap is worth filling now.
- **Stable id** — `sha1` over the trigger inputs, so reloading the
  modal returns the same queue and you can refer to a spark by its
  6-char hex tag.

Deterministic, pure-stdlib, reuses the existing graph + community +
embed stack. Header pill shows the live spark count; portable Markdown
export at `GET /spark/export.md` ships the whole queue as a
paste-anywhere planning doc.

### Spark API

```
GET /spark
  ?threshold=0.14    # synapse τ (default matches /graph)
  &top_k=5
  &limit=12          # max sparks across all kinds
  &per_kind=4        # soft cap per kind so one pathology doesn't dominate
  &kinds=bridge,distill,counter,frontier,revive   # comma-separated filter

GET /spark/export.md  # portable Markdown of the same queue
```

Sample card payload (`bridge` kind):

```json
{
  "id": "8c1d3a",
  "kind": "bridge",
  "priority": 0.85,
  "title": "Embeddings ↔ Atomic",
  "body": "Bridge — connecting **Embeddings** and **Atomic** …",
  "tags": ["embeddings", "cosine", "retrieval", "atomic"],
  "rationale": "Embeddings and Atomic sit close in embedding space …",
  "cited_evidence": [
    { "note_id": 19, "title": "Cosine similarity is the substrate",
      "snippet": "Vector embeddings turn prose into coordinates …",
      "cluster_name": "Embeddings", "cluster_color": "#a855f7" },
    { "note_id": 21, "title": "Atomic notes, one idea each",
      "snippet": "One thought per note keeps your synapses honest …",
      "cluster_name": "Atomic", "cluster_color": "#f472b6" }
  ],
  "predicted_cluster_id": 0,
  "predicted_cluster_name": "Embeddings",
  "predicted_cluster_strength": 0.45,
  "predicted_synapses": [
    { "note_id": 21, "title": "Atomic notes, one idea each", "strength": 0.31 },
    { "note_id":  4, "title": "Chunking strategies",         "strength": 0.27 }
  ],
  "expected_synapse_count": 5,
  "bridge_centroid_cosine": 0.28
}
```

---

## What's in the box

- **Recall — active-recall quiz over the graph.** The only surface
  that *tests* you. **Cloze** (mask the most-distinctive noun-phrase
  and grade a fuzzy Sørensen–Dice match), **Prompt** (title as
  question, body as reveal), and **Neighbor** (pick the strongest
  synapse of a source note out of four candidates — three drawn
  preferentially from *other* clusters so the "correct-adjacent" free
  pass doesn't fire). Card selection prioritises **low ease** and
  **overdue** notes, tempered by staleness + centrality and a
  per-cluster cap of 2. A **SM-2 lite** scheduler persists per-note
  ease + interval so a session survives a reload and every grade shifts
  the note's next-due phrase. Header pill shows cards **due now** and
  the current **streak**; a mastery strip renders `known / size` per
  cluster so you can see the graph become known one topic at a time.
  Keyboard everything: space reveals, **1–4** grade Again/Hard/Good/Easy.
- **Spark — generative next-note queue.** Reads the *holes* in your
  graph and proposes concrete draft notes (bridge / distill / counter /
  frontier / revive). Each card carries a drafted title + opener +
  tags, the cited evidence it draws from, the cluster it would land
  in, and the synapses it would form on commit — click and the
  NoteComposer pre-fills. See the **Spark** section above for details.
- **Auto-synapse formation** via cosine similarity on embeddings
  (`τ` threshold + top-*K* neighbor cap to keep the graph from turning
  into a hairball).
- **Topic palette — auto-derived clusters with auto-derived names.**
  Greedy modularity (Newman-style) partitions the synapse graph; a
  TF-IDF-style "distinctiveness" score names each cluster from its own
  members' words. Click a topic to *isolate* it in the canvas.
- **Synthesis — read your clusters, don't just see them.** The topic
  palette tells you *that* a cluster exists and what it's called.
  Synthesis tells you what it *says*. Click ❍ on any cluster and get a
  briefing built straight from its member notes: a **cited synthesis
  paragraph** (the most representative sentences, stitched into prose,
  ordered by how central each source is to the topic), the **key
  claims**, the **open threads** you haven't resolved (member notes
  phrased as questions + under-developed stubs), and the **bridges** —
  notes elsewhere in your graph that are semantically close to this
  topic but that the synapse graph hasn't linked yet. A **cohesion**
  score says how tightly the topic actually holds together. Every
  sentence and claim links back to its source note; **⤓ md** exports the
  whole brief as portable Markdown. Extractive + deterministic by
  default; optional LLM polish (`SYNAPSE_LLM_KEY`) rewrites the synthesis
  under a strict citation contract, falling back silently on any error.
- **Tensions — where your second brain disagrees with itself.**
  Synthesis surfaces what a cluster *says*; Tensions surfaces where
  your graph *contradicts itself*. For every pair of semantically-close
  notes whose stances diverge — opposing valence ("good · works · ship"
  vs "bad · breaks · overrated"), an antonym pair (simple/complex,
  fast/slow, overrated/underrated), both-sided contrast cues, or a
  title clash ("Against folders" vs "Why folders work") — the panel
  shows the conflict with one quote per side as proof, a magnitude
  meter, and a **⤴ Reconcile** button that pre-fills the composer with
  an auto-generated bridge note draft. Tabs split internal (same
  cluster, where you expected agreement) from cross (philosophical
  disagreement between topics). The header badge tells you how many
  unresolved contradictions your second brain is currently carrying.
  Pure stdlib · deterministic · portable Markdown export.
- **Atlas — a cartographer's view of your second brain.**
  Every other surface looks at one cluster, one pair, one note. Atlas
  zooms out and reads the whole map. It plots every cluster on a
  **cohesion × activity** quadrant chart and classifies each into one of
  four shapes: **Strongholds** (high cohesion + high activity — your
  bread-and-butter), **Frontiers** (still forming, actively growing — the
  topics where you're currently thinking hardest), **Vaults** (tight but
  cooling — solid clusters that haven't been touched in a while), and
  **Drift** (stale and unfocused — refactor candidates). Each cluster
  ships with its size, internal density, growth velocity over a
  configurable window (7/30/90/180d), days-since-touched, and a count of
  **bridge candidates** — notes elsewhere with cosine ≥ 0.16 to this
  cluster's centroid that the synapse graph hasn't drawn yet. A
  prioritized **recommendations** panel translates those signals into
  one-click moves: "*Synthesize X while it's hot*", "*Y may be two
  topics*", "*Z hasn't been touched in 31d*", "*3 potential bridges into
  W*". Click a bubble to inspect a cluster; click ✦ to jump straight into
  Synthesis; click ⊙ to isolate it on the canvas. Pure stdlib,
  deterministic, exportable to portable Markdown.
- **Pulse — what changed in your second brain this week.**
  Atlas is the snapshot of *where* every cluster sits right now.
  Chronicle is the biography of *one* cluster, chapter by chapter.
  Daily Brief is *today's* revisit picks. **Pulse fills the gap between
  them — the cross-cluster, time-windowed diff.** Pick a window
  (1d / 7d / 30d / 90d) and Pulse reads the whole graph as a story:
  **new notes** written, ≈ **words shipped**, **revisits**, a
  consecutive-day **writing streak**, the current
  **synapse / hub / bridge** counts, and a daily activity
  **sparkline** that splits creation vs revisits. Per cluster: a
  **status badge** (``born`` if every member is in-window · ``hot``
  if ≥ 3 new · ``emerging`` if the new majority crossed 50% · ``warm``
  for minor moves · ``dormant`` for silence), a **momentum bar**,
  **share-new %**, **centroid drift** between the pre-window and
  in-window halves (when both are populated — same `1 − cosine` move
  Chronicle uses), the **new vocabulary** the latest notes pulled in
  scored against the rest of the cluster, and the in-window note
  titles. **Bridges born** lists every fresh cross-cluster synapse
  whose two ends sit in *different* communities and where at least
  one end is a new note — the cross-pollination you just drew. **Hubs
  born** lists new notes that already pull ≥ 3 synapses (instant
  centrality is rare and worth surfacing). A library-wide **vocabulary
  delta** prints emerged vs faded terms across the whole graph using
  the same forgiveness factor as Chronicle so a slowly-mutating
  lexicon still registers. A prioritized **recommendations** panel
  distils the signals into one-click moves: *synthesize a hot cluster
  before it scatters*, *name an emerging one*, *re-read a brand-new
  hub*, *write a connector note for a fresh bridge*, *revisit a
  long-dormant cluster*. Pure stdlib, deterministic, portable
  Markdown export. Header badge counts new notes + bridges in the
  last 7d so the surface signals when there's a story to read.
- **Chronicle — watch your topics evolve.**
  Every other surface in SynapseOS is a snapshot of *right now*. Chronicle
  is the only one that asks *how has your thinking on this topic changed
  over time?* For every eligible cluster (≥ 4 notes, non-zero time span),
  it sorts members chronologically and carves them into **equal-time
  chapters** (3–6 by default, configurable; thin chapters are merged
  hierarchically into their smaller neighbor so the chapter count is
  adaptive to your actual writing cadence). Per chapter you get the
  **date range**, an **anchor note** (highest cosine to chapter centroid)
  + its first sentence, and a chapter-aware **TF-IDF** ranking that names
  each chapter by its own distinctive voice without being drowned by the
  cluster-wide vocabulary. Inter-chapter **drift velocity** = `1 −
  cosine(centroid_i, centroid_{i+1})` — angular distance in embedding
  space; the **pivot** is the inter-chapter gap with the largest velocity
  (the inflection moment). Cluster-level **total drift** = start-to-end
  cosine distance; categorizes as **calm** (< 0.10), **shifting**
  (0.10–0.25), or **pivoting** (≥ 0.25). The vocabulary delta panel
  surfaces **emerged** terms (top in the last chapter that were rare or
  absent at the start) and **faded** terms (the inverse) so the prose
  movement is explicit, not vibes. A horizontal **drift bar** per cluster
  reads the shape at a glance — chapter widths proportional to note count,
  pivot chapter highlighted. One-click jumps into **Synthesis** (read the
  whole cluster) or canvas isolation (see just this cluster's nodes), and
  any anchor opens its source note. Pure stdlib, deterministic, exportable
  to portable Markdown. Header badge counts pivoting clusters.
- **Echoes — collapse the duplicates your second brain quietly accrued.**
  Every other SynapseOS surface treats similarity as a virtue. Echoes
  flips the sign. Pairs above a tunable cosine `τ` (default 0.72) form
  single-linkage **dedup clusters**; each cluster reports its
  **redundancy %**, the **chars you'd recover by merging**, the
  auto-picked **canonical "merge-into" target** (highest centrality +
  longest body), and a **sentence-level overlap ledger**. The modal
  paints duplicate phrases in cyan inside each member's body
  (substring-matched against fuzzy-bucketed sentence groups, so
  re-phrasings collapse — Jaccard ≥ 0.55 over content words). A live
  **merge preview** rebuilds server-side whenever you flip canonical,
  drop a member, or edit the title/body — the resulting merge replaces
  the canonical note **in-place** (id preserved so external links
  resolve) and deletes the duplicates. A **Mark distinct** button
  persists `(a, b)` pairs to a `dedupe_skips` table so a "no, those two
  are different" decision sticks forever. Header badge counts active
  clusters; deterministic; portable Markdown export.
- **Orphan rescue.** Notes with no synapses surface in their own panel
  alongside their strongest near-miss neighbor and the exact `τ` value
  that would attach them. Lower the threshold, or refine the note —
  no thought stays isolated by accident.
- **Chat with your graph.** Ask anything in plain English. Retrieval
  *uses the synapse graph*: top-*k* semantic seeds → 1-hop fan-out
  along the same edges the canvas renders → optional community anchor
  per seed. Every answer cites notes inline (`[#1]`, `[#2]`, …) and the
  exact synapses that contributed light up cyan on the canvas.
  **Default mode is extractive (zero-dep). Optional LLM mode** when
  `SYNAPSE_LLM_KEY` is set — same citation contract.
- **Distill — paste anything, ship atoms.** PKM has one cold-start
  problem: an empty graph. Distill kills it. Paste an article, a meeting
  transcript, a Slack thread, or your own braindump — the segmenter
  splits it on headings, blank lines, and sentence boundaries, then
  proposes one *atomic note* per fragment with a tight title, distinctive
  tags, the **cluster it would join**, and the **3 strongest synapses it
  would form** against your existing graph. **You see all of this before
  any save.** Edit titles inline, prune tags, drop atoms you don't want,
  then commit in one click. The page flashes
  `N atoms added · M synapses formed` and the graph refreshes. Optional
  LLM mode (`SYNAPSE_LLM_KEY`) polishes titles and tags; falls back
  silently to the heuristic on any error.
- **Trails — show your thinking, replayable.** Save an investigation as
  an ordered walk through your notes ("here's how I got from
  *embeddings as memory* to *vector DBs are just indexes*"), with an
  optional caption per stop. The canvas dims everything outside the
  trail and overlays an amber polyline through the stops — solid where
  the walk rides a real synapse at the current τ, dashed where it
  *leaps* across a gap. Press **▶ play** for an auto-advancing
  film-strip view of your own reasoning; hit **⤓ markdown** to export
  a self-contained portable artifact. Build a trail by hand, or seed
  one from a `PathFinder` result with one click. Every step shows
  cluster, tags, caption, snippet, and the cosine strength to the
  next stop.
- **Daily Brief — your second brain, on a rotation.** Spaced-revisit
  engine surfaces ~5 notes per day you should re-engage with: stale
  hub notes, orphans the graph forgot, and a forced cross-cluster
  pick so the brief never gets stuck in one topic. Each card carries
  a one-line auto-generated **journal prompt** ("How does *X* connect
  to *Y* in the *embeddings* cluster?") and **bridge suggestions** —
  notes from other clusters with strong cosine to the pick that the
  synapse graph hasn't linked yet. Idempotent per day, varies per
  day via deterministic jitter, marks notes as seen so they decay
  out of the rotation.
- **Interactive force-directed graph** with zoom, drag, selection,
  community-coloured nodes, weight-haloed edges, and labels that fade
  in at zoom.
- **Semantic search** — query your brain in plain English; results
  ranked by cosine, not keyword match.
- **Path tracing** — "how is *X* related to *Y*?" Dijkstra over
  `weight = 1 − strength` finds the strongest chain of synapses,
  highlighted in the graph with animated particles.
- **Inspector panel** — full note text, tags, degree, weight, and
  strongest neighbors at a click.
- **Zero-dep embedder** — works offline; swap in OpenAI /
  sentence-transformers by replacing one function.
- **SQLite persistence** — one file, trivial backup, survives restarts.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Next.js 14 · App Router · Tailwind · react-force-graph-2d               │
│  ┌──────────────┬─────────────────────┬─────────────────────────────┐    │
│  │ NoteComposer │       Graph         │       ChatPanel             │    │
│  │ SearchBar    │ canvas, 60fps       │  ask/transcript/citations   │    │
│  │ TopicPalette │ community colors    │  · cyan retrieval overlay   │    │
│  │ OrphanRescue │ + isolation overlay │       Inspector             │    │
│  │ PathFinder   │ + chat traversal    │  neighbors + body           │    │
│  └──────────────┴─────────────────────┴─────────────────────────────┘    │
│  · DailyBrief · Distill · TrailPlayer · Synthesis · Tensions · Echo · Atlas · Chronicle · Pulse modals │
└─────────────────────────────────┬────────────────────────────────────────┘
                                  │ REST / JSON
                                  ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  FastAPI · pydantic · uvicorn                                            │
│  ┌──────────┬─────────────┬─────────────┬──────────────┬──────────────┐  │
│  │ main.py  │ synapse.py  │ community.py│   chat.py    │   store.py   │  │
│  │ (routes) │ (graph,     │(greedy mod. │ (graph-aware │  (SQLite +   │  │
│  │          │  search,    │ + names +   │  RAG +       │   packed     │  │
│  │          │  path)      │  orphans)   │  extractive) │   vectors)   │  │
│  └──────────┴─────────────┴─────────────┴──────────────┴──────────────┘  │
│       │           │              │              │            │           │
│       ▼           ▼              ▼              ▼            ▼           │
│  atomize.py    embed.py — 512-d   revisit.py — trails.py    llm.py       │
│  (distill:     hashing-trick      daily brief  (resolve +   stdlib HTTP  │
│   segment +    embedder           (staleness · suggest_next· to provider │
│   title +      (L2-normalized)     centrality·  markdown   APIs)         │
│   tags +                           orphan ·     export)                  │
│   cluster +                        diversity)   synthesis.py             │
│   neighbor                                      (centroid · cohesion ·   │
│   preview)                                       cited overview · claims ·│
│                                                  open threads · bridges) │
│                                                 tensions.py              │
│                                                 (polarity · antonyms ·   │
│                                                  contrast · title-clash ·│
│                                                  bridge-prompt + md export) │
│                                                 echo.py                  │
│                                                 (single-linkage dedup ·  │
│                                                  fuzzy sentence buckets ·│
│                                                  in-place merge + skips) │
└──────────────────────────────────────────────────────────────────────────┘
```

### The synapse formula

For any two notes *a* and *b*, an edge `(a, b)` is drawn when:

```
cosine( embed(a), embed(b) ) ≥ τ      AND
b ∈ topK( nearest-by-cosine, of a )
```

- `τ` defaults to **0.14** — tuned on the seed graph; override per
  request via `?threshold=…`
- `topK` defaults to **5** — caps hub nodes; override via `?top_k=…`

**Node weight** (the glow / inner ring) is the degree-normalized sum of
incoming edge strengths, scaled to `[0, 1]`. It's a "centrality hint,"
not true PageRank — cheap to compute and visually truthful.

**Path cost** between two notes is `Σ (1 − strength)` along the best
chain. Lower cost = stronger conceptual connection.

### Community detection

Communities are computed by **greedy modularity** (Newman 2004). Start
with each node in its own community; repeatedly merge the pair whose
merge yields the largest positive `ΔQ`:

```
ΔQ(a, b) = (e_ab / m) − (k_a · k_b) / (2m)²
```

where `e_ab` is the total edge weight between communities `a` and `b`,
`k_x` is the total weight incident to community `x`, and `m` is the
total edge weight. We chose modularity-greedy over plain LPA because
synapse graphs have *hub* notes that bridge multiple topics — LPA on
such graphs collapses everything into one giant label.

### Cluster naming

For each cluster `c` and term `t` (lowercased word, ≥ 3 chars, not in a
small stop-list):

```
score(t, c) = tf(t, c) · ( tf(t, c) / total_tf(t) ) · log(1 + |c|)
```

The middle factor is a "distinctiveness" multiplier in `[0, 1]`: terms
that live almost entirely inside cluster `c` score near 1; universal
terms score `1 / n_clusters`. Title tokens get 3× weight, tags 2×, body
1×. Top-1 becomes the cluster's display name; top-3 are the "key terms"
rendered as chips in the topic palette.

### Orphan rescue

A note is an *orphan* if it has zero edges in the current graph at
`(τ, top_k)`. For each orphan we scan all other notes by cosine and
report the strongest peer along with `nudged_τ = max(0, sim − 0.005)` —
exactly the threshold that would attach them.

### Chat with your graph

Most "RAG over notes" stops at vector search → stuff into prompt.
SynapseOS *already* builds a graph from those embeddings, so the
retriever does something better:

```
1. SEED      top-k cosine hits against the query           ─→ "match"
2. EXPAND    1-hop along each seed's synapses (the same    ─→ "synapse"
             edges the canvas renders), capped by top_k
3. ANCHOR    optionally include the highest-weight note    ─→ "anchor"
             in each seed's community (cluster anchor)
4. ANSWER    extractive (default) or LLM, with strict
             inline [#N] citations for every claim
```

Each retrieved note carries provenance: a `role` of `seed` / `synapse`
/ `community`, the seed it was reached from, and the synapse strength
along the way. The `traversal` returned alongside the answer maps
1-to-1 to edges in the live graph, so the **canvas paints exactly the
synapses that contributed** in cyan, with animated particles and a
halo around participating nodes.

**Composite score for synapse hits** (so adjacent thoughts beat random
neighbours):

```
score = (s · s_seed · 0.85^hop) + 0.4 · cosine(query, neighbour)
```

where `s` is the synapse strength along the expansion edge and
`s_seed` is `1.0` for direct seeds. We cap fan-out per node to `top_k`
and reject any edge below a `0.10` floor so retrieval stays focused.

**Default extractive answer.** No API keys, no network. We score every
sentence in the citations by `(query-term hits · 1.4) / length_norm
+ 0.6 / (citation_rank + 1)` and pick up to 5, one per citation when
possible. If nothing overlaps lexically, we fall back to a "your
strongest matches were…" summary so the answer stays honest about its
floor.

**Optional LLM mode.** Set `SYNAPSE_LLM_KEY` and the same context goes
to a small LLM under a strict citation contract ("answer ONLY from
these notes, cite inline as `[#N]`, say so plainly if missing"). On
network/LLM failure we silently fall back to extractive with a notice.

### Distill

The atomic-notes problem: people *know* their PKM should be a swarm of
small, citable claims, but writing them by hand is friction-heavy, so the
graph stays empty and gets abandoned. Distill closes the gap.

**Pipeline (all pure, zero-deps, deterministic):**

```
1. SEGMENT   blank lines + markdown headings + bullet runs split first;
             oversized paragraphs sentence-split on `[.!?]` followed
             by capital / quote / paren; tiny final fragments fold
             backward unless they're heading-led.
2. TITLE     heading-lift > first-sentence > word-bounded trim @ 80
             chars, with clause-boundary preference at `: ` / ` — ` /
             `; ` / `, ` for long openers.
3. TAGS      TF-IDF-flavored distinctiveness: tf · log(1 + n_atoms/df)
             across 1- and 2-grams of the input. Top bigram + top-2
             unigrams, slugified, deduped, stopworded, max 3.
4. CLUSTER   embed atom · cosine against each community's centroid ·
             best match ≥ 0.18 wins. Reported as `cluster_id + name +
             color + % match` so the card pre-shows the landing.
5. NEIGHBORS embed atom · cosine against every existing note · top 3
             at ≥ τ become the predicted incoming synapses; total
             count above τ becomes the "expected_synapses" badge.
6. (OPT) LLM heuristic title/tags get a JSON-output refine pass to
             tighter copy. Any error → fallback to heuristic, silently.
```

**Per atom, the preview card shows:**

- Editable title (heading-lifted or sentence-derived)
- Editable body (paragraph or sentence-packed)
- Editable tag chips (click to remove, type to add, cap 5)
- Cluster pill — color + name + cosine % match, or "no cluster yet"
- Up to 3 **predicted synapse chips** — click to peek at the existing
  note in the inspector (so you can decide *before* committing whether
  to split / merge / drop)
- A red **"will be an orphan"** warning when no neighbors ≥ τ
- **`✨ llm-refined`** badge when an atom's title/tags went through the
  LLM (the rest of the metadata is always heuristic)
- Drop / restore — toggleable so you can prune without retyping

**Commit** persists the surviving atoms in order, recomputes the graph
once, and reports per-atom plus aggregate `synapses_formed` so the page
flash is honest. Atoms that landed orphaned are immediately picked up by
the Orphan Rescue panel.

### Trails

A trail is an ordered list of `(note_id, caption)` steps. It's the
user explicitly *showing their thinking*: a syllabus, an investigation,
a derivation. Trails persist in their own SQLite table — the notes
themselves stay untouched — and resolve at read time against the live
synapse graph, so a trail's "health" reflects the current τ.

```
health(trail) = (# consecutive steps that ride a synapse) / hops
```

A 100% trail is a synapse-walk — every step rides an edge the canvas
would have drawn anyway. A 0% trail is a leap-walk — the user is
asserting a connection the embedding model doesn't see. Both are
useful annotations; neither is "wrong".

Each step exposes:

- **`strength_to_next`** — raw cosine to the following step, even if
  it's a leap. The player renders a colored bar so the reader can
  feel which transitions are tight vs. loose.
- **`is_synapse_to_next`** — `strength_to_next >= τ`. Used to pick
  the overlay style (solid amber vs. dashed pink).
- **Cluster + color** — picked up from the live graph so the player
  card matches the canvas palette without an extra join.

The **builder** suggests the tail's strongest synapse neighbors as
one-click next steps. Empty-trail draft? It surfaces the highest-
weight (most central) notes as starting points so you never face a
blank canvas. The **player** auto-advances every 4.2 s in play mode
and supports `← / → / space` for keyboard nav.

**Markdown export** (`GET /trails/{id}/export.md`) renders each stop
as a `## N. Title` block with cluster, tags, caption, snippet, and a
`→ cosine 0.42 · synapse` (or `⤳ … · leap`) annotation between stops.
The export is portable — readers don't need to know SynapseOS exists.

### Daily Brief

Every PKM tool fails the same way: notes get written once, never re-read.
The brief fights that with a small composite scorer:

```
score(note) =   0.55 · staleness(days_since_touched)
              + 0.25 · centrality(degree, weight)
              + 0.30 · is_orphan
              − 0.20 · same_cluster_picks_already_chosen
              + jitter( note_id × YYYY-MM-DD )    ∈ [-0.05, +0.05]
```

- **Staleness** is a piecewise curve: 0 below a day, linear ramp 0→1
  across days 1–14, holds at 1.0 through day 60, decays gently to 0.65
  by day 180. Very old notes still surface — just less urgently than
  freshly-stale ones, so the brief never gets stuck on a single
  forgotten note.
- **Centrality** is `0.55·degree_norm + 0.45·weight` — both already
  computed by the synapse graph, so the brief reuses the
  user-visible "this is a hub" signal.
- **Orphan bonus** is flat: isolated notes need attention before the
  threshold drifts and they become invisible.
- **Diversity penalty** kicks in greedily as we build the top-K so a
  hot topic can't monopolize the day's picks.
- **Jitter** is keyed by `(note_id, YYYY-MM-DD)` so the brief is
  idempotent within a day and reshuffles tie-breaks across days
  without dragging the scoring physics into randomness.

Each pick carries:

- A short **journal prompt** templated from the note's title and its
  cluster's name + top distinctive term ("How does *X* connect to *Y*
  in the *embeddings* cluster?"). Orphans get a different template
  ("Where does *X* belong?").
- Up to **2 cross-cluster bridge suggestions** — notes from *other*
  clusters with cosine ≥ 0.20 to the pick. Same-cluster neighbors
  already light up in the synapse view; the interesting suggestion is
  the one that *could* bridge clusters but doesn't yet.
- A **"mark seen"** affordance that updates `last_seen_at` so the
  staleness term decays for the next brief.

Pure stdlib — no new Python deps.

```
SYNAPSE_LLM_PROVIDER  anthropic | openai      (default: anthropic)
SYNAPSE_LLM_KEY       your provider key       (omit to keep extractive only)
SYNAPSE_LLM_MODEL     model id                (default: claude-haiku-4-5-20251001
                                                or gpt-4o-mini)
```

Zero new Python deps — `urllib.request` does the HTTP.

### Synthesis

Clustering (Day 9) made your topics *visible* and *named*. But a violet
blob labelled "embeddings" still isn't knowledge — you have to open each
member note to learn what it says. Synthesis turns a cluster into a
readable brief, all extractively and deterministically:

```
1. CENTROID    mean of member embeddings, L2-normalized → the topic's
               "center of mass" in vector space.
2. COHESION    mean cosine(member, centroid) ∈ [0,1] — how tightly the
               topic actually holds together. Low cohesion ⇒ the cluster
               is two half-topics waiting to split.
3. HARVEST     split every member body into sentences; score each by
               cosine(sentence, centroid) + 0.04·key_term_hits
               + 0.02·source_centrality.
4. SELECT      pick the top sentences with MMR-style dedup (drop any whose
               cosine to an already-picked sentence > 0.86), preferring
               one sentence per distinct note so the brief spreads across
               the cluster. Top 3 → overview, next 5 → key claims.
5. COMPOSE     order the overview sentences by their source note's
               centrality and stitch into prose; every sentence keeps an
               inline [#N] citation to the Sources list.
6. THREADS     member notes phrased as questions (title or body ends in
               "?") + under-developed members (thin body, or zero
               intra-cluster synapses) → "open threads."
7. BRIDGES     notes in *other* clusters with cosine(note, centroid) ≥
               0.16 that the synapse graph hasn't linked to any member —
               cross-pollination the graph is one τ-nudge from drawing.
```

Sources are numbered by centrality so `[#N]` is a stable, clickable
reference. **Cohesion** reuses the same embeddings the canvas already
holds; nothing is recomputed twice. The **markdown export**
(`GET /digest/export.md`) renders the whole brief — synthesis, claims,
threads, bridges, sources — as a portable artifact that reads stand-alone
outside SynapseOS.

**Optional LLM mode.** When `SYNAPSE_LLM_KEY` is set the overview is
rewritten by a small LLM under a strict contract ("use ONLY the numbered
sources, every sentence ends with `[#N]`, 2–3 sentences, ≤80 words"). We
*reject* any LLM answer that drops its citations and fall back to the
extractive overview — synthesis never silently loses its receipts.

Pure stdlib for the default path — no new Python deps.

### Tensions

Every other surface in SynapseOS reveals what *agrees*: clusters bind
related notes together, synapses draw the strongest links, Synthesis
paraphrases the consensus inside a cluster. None of them surface where
your graph **disagrees with itself**. A note that says
*"boring tech wins"* sitting next to one that says *"that framework was
a mistake"* is a **tension** — a place where your beliefs haven't been
reconciled — and that's the highest-value PKM signal nobody else exposes.

Click **⟷ tensions** in the header. Each row pairs two
semantically-close notes whose stances disagree, named with a magnitude
meter and a one-quote-per-side proof of the conflict. The **Reconcile**
button pre-fills the composer with a bridge note draft so the
disagreement turns into the next atomic note in one click.

For any pair `(a, b)` we declare a tension when ``cosine(a, b) ≥ floor``
(default `0.18`) **and** at least one detector fires:

```
polarity   one note leans positive (good · best · ship · wins · works ·
           scale · …), the other negative (bad · worst · breaks · fails ·
           overrated · slow · …). Negation flips local valence so
           "not bad" reads positive, "not great" negative. Fires when
           sign(pol_a) ≠ sign(pol_b) and both magnitudes ≥ 1.

antonym    a polar antonym pair appears one per side
           (simple/complex, fast/slow, overrated/underrated,
           robust/brittle, …). Two pairs saturates the signal —
           contradictions aren't additive past a point.

contrast   explicit contrast cues ("but", "however", "although",
           "actually", …) appear on BOTH sides. One side's hedge is
           just writing; both sides' is each qualifying the other.

title      title-form contention: "Against X" vs a title sharing X's
           topic words, or opposite-polarity titles with a shared
           non-stopword topic token. Light stemming (folder ≈ folders)
           so the most common plural doesn't hide the obvious pair.
```

```
magnitude = clip(cosine(a, b) · (1 + Σ signal weights),  0, 1)
```

A **title-clash bypass** lets unambiguous "Against X" pairs surface even
below the cosine floor — the hashing-trick embedder isn't a transformer
and shouldn't override a deterministic linguistic signal.

Each tension carries:

- **kind** — `internal` (same cluster — where you expected agreement
  and got conflict) or `cross` (philosophical disagreement between
  topics). The brief tabs split on this.
- **evidence** — one quote per side, the most-polarized sentence in
  each note in the direction of that note's own stance. The UI shows it
  with a `↑`/`↓` arrow tinted lime/rose.
- **bridge** — an auto-generated `(title, prompt, tags)` triple. Hit
  **⤴ Reconcile** and the NoteComposer fills with it; commit and the
  graph rewires.
- **markdown export** (`GET /tensions/export.md`) — the whole brief
  as a portable artifact, sectioned by `internal`/`cross`, every quote
  and signal preserved.

Pure stdlib, deterministic, pure function of `(notes, embeddings, floor,
limit)`. The O(N²) pair scan precomputes per-note polarity, word set,
and best evidence sentence once before the loop so each pair is
constant-time.

---

## Echoes — collapse the duplicates your second brain quietly accrued

Every other surface in SynapseOS treats *similarity* as a virtue:
synapses draw it, communities cluster it, Synthesis paraphrases the
consensus inside one. **Echo flips the sign.** The same property that
powers all the good stuff is also a tax — as your store grows you
naturally restate the same insight in different words, weeks apart.
Those near-duplicates pollute the graph (hub nodes that shouldn't be
hubs), inflate cluster sizes, and make search noisier.

Click **⌬ echoes** in the header. The modal lists every near-duplicate
cluster with a redundancy bar, recoverable-chars badge, and pairwise
cosine ladder. For each cluster:

```
threshold   pairs with cosine ≥ τ (default 0.72) form edges; union-find
            yields connected components of size ≥ 2. Single-linkage is
            intentional — if A≈B and B≈C, you want A and C in the same
            merge UI even if A and C only just miss the bar themselves.

canonical   the member with highest centrality (sum of cosine to the
            rest of the cluster), tie-broken by longest body then
            oldest id. That's "the one that already says most of what
            the others say" — the natural merge target.

sentences   every sentence across every member is fuzzy-bucketed by
            content-word Jaccard (≥ 0.55, stop-words stripped) so
            rephrasings collapse. Each bucket's representative becomes
            one sentence in the merged body; ``note_ids`` records every
            member that contributed so the UI can paint
            "appears in 3 notes" badges.

merged_body canonical's sentences first (in original order), then any
            *new* sentences contributed by each other member appended
            afterwards. The output reads like the canonical augmented
            with what the duplicates added — not a Frankenstein
            paragraph.
```

The **live merge preview** rebuilds server-side every time you flip the
canonical, drop a member out of the merge, or edit the title/body, so
the recoverable-char count and merged-tag union always reflect what
*Merge* would actually persist. **Merge** replaces the canonical note
**in-place** — its id is preserved so any external bookmarks keep
resolving — and deletes the other duplicates.

**Mark distinct** persists every pair in the cluster to a
`dedupe_skips` table; subsequent `/echo` calls filter them out forever,
so a "no, those two are different" decision sticks. `DELETE /echo/skip`
forgets a single skip if you change your mind.

Pure stdlib, deterministic, pure function of `(notes, embeddings,
threshold, skips)`. Cheap enough that the header probe runs on every
graph refresh — so the badge always reflects "your second brain has N
duplicate clusters waiting to be merged" without forcing a modal load.

---

## API surface

| Method | Path                         | Purpose                                              |
|-------:|------------------------------|------------------------------------------------------|
| `GET`  | `/health`                    | `{ ok, notes: N }`                                   |
| `POST` | `/notes`                     | Create a note. `{ title, body, tags[] }`             |
| `GET`  | `/notes`                     | List all notes                                       |
| `GET`  | `/notes/{id}`                | Single note                                          |
| `DEL`  | `/notes/{id}`                | Delete                                               |
| `GET`  | `/graph?threshold&top_k`     | `{ nodes (with community + color), edges, stats }`   |
| `GET`  | `/neighbors/{id}`            | Adjacent notes + per-edge similarity                 |
| `GET`  | `/search?q=…&limit=…`        | Cosine-ranked hits against all notes                 |
| `GET`  | `/path?src=&dst=`            | Strongest-chain path between two notes               |
| `GET`  | `/communities?threshold…`    | Auto-named clusters: `[ { id, name, color, size, terms[], member_ids[] } ]` |
| `GET`  | `/orphans?threshold…`        | Isolated notes + best below-threshold candidate      |
| `GET`  | `/chat/status`               | `{ llm_available, llm_provider, extractive_available }` |
| `POST` | `/chat`                      | Graph-aware RAG. Body: `{ query, mode?, k_seed?, hops?, include_community_anchors? }`. Response: `{ answer, citations[], traversal: { seeds, expansions }, model, mode_used, latency_ms, llm_available, notice? }` |
| `GET`  | `/brief?k=&date=`            | Today's revisit picks: `{ date, k, total_notes, picks: [ { note_id, title, snippet, score, reasons[], prompt, connections[], cluster_*, days_since_seen, is_orphan } ], stats }`. `date` defaults to today UTC. |
| `POST` | `/notes/{id}/touch`          | Mark a note as just re-engaged with; refreshes `last_seen_at`. `{ ok, note_id, last_seen_at }` |
| `GET`  | `/trails`                    | List trails (title, step count, health badge, no bodies)                          |
| `POST` | `/trails`                    | Create. Body: `{ title, description?, steps: [{ note_id, caption? }], origin? }` |
| `GET`  | `/trails/{id}?threshold&top_k` | Resolve: steps with title, snippet, tags, caption, cluster, strength_to_next   |
| `PATCH`| `/trails/{id}`               | Partial update: any of `{ title?, description?, steps? }`. Full step replace.   |
| `POST` | `/trails/{id}/append`        | Append one step. `{ note_id, caption? }`                                         |
| `DEL`  | `/trails/{id}`               | Delete the trail. Notes are untouched.                                            |
| `GET`  | `/trails/{id}/suggest_next?k=`| Top synapse neighbors of the tail that aren't already on the trail              |
| `GET`  | `/trails/{id}/export.md`     | Self-contained Markdown export with cosine-annotated transitions                  |
| `POST` | `/atomize?threshold&top_k`   | Distill long-form text into atomic-note previews (no save). Body: `{ text, mode? }`. Returns `{ atoms: [{ temp_id, title, body, tags, char_count, cluster_id/name/color, cluster_strength, neighbors[], expected_synapses, llm_refined }], total_chars, mode_used, llm_available, llm_provider, notice? }` |
| `POST` | `/atomize/commit?threshold&top_k` | Bulk insert edited atoms. Body: `{ atoms: [{ title, body, tags[] }] }` (1–64). Returns `{ created: [{ note_id, title, synapses }], synapses_formed }` |
| `GET`  | `/digest?cluster_id=&threshold&top_k&mode` | Topic synthesis for one cluster: `{ name, color, size, terms[], cohesion, overview, claims[], open_threads[], bridges[], sources[], mode_used, llm_available, notice? }`. `mode` ∈ `auto/extractive/llm`. |
| `GET`  | `/digest/export.md?cluster_id=…` | Self-contained Markdown brief for one cluster (synthesis · claims · open threads · bridges · sources). |
| `GET`  | `/tensions?floor=&limit=&threshold=&top_k=` | Detected contradictions: `{ threshold, floor, total_pairs_scanned, candidate_count, tension_count, tensions: [ { a_id, a_title, b_id, b_title, cosine, magnitude, signals: [{ kind, weight, detail }], evidence: [{ note_id, title, sentence, polarity }], bridge_title, bridge_prompt, bridge_tags[], kind: "internal"\|"cross", cluster_a/b/_name/_color } ], stats }`. |
| `GET`  | `/tensions/export.md?floor=&limit=` | Tensions brief as portable Markdown, sectioned by `internal` / `cross` with both quotes and the bridge prompt per tension. |
| `GET`  | `/echo?threshold=&limit=`    | Near-duplicate clusters: `{ threshold, total_notes, candidate_pairs, cluster_count, skipped_pair_count, clusters: [ { cluster_id, size, redundancy, peak_cosine, wasted_chars, chars_total/unique, canonical_id, members[], pairs[], merged_title, merged_body, merged_tags[], sentences: [{ text, note_ids[], is_duplicate, is_canonical_source }], overlap_ratio } ], stats }`. |
| `POST` | `/echo/preview`              | Live merge preview for `{ note_ids[], canonical_id? }` — recomputed when the user flips the canonical or drops a member. No DB writes. |
| `POST` | `/echo/merge`                | Collapse the cluster: replace canonical in-place (id preserved), delete the duplicates. Body: `{ note_ids[], canonical_id?, title?, body?, tags? }`. Returns `{ merged_note_id, merged_title, deleted_ids[], wasted_chars_recovered, final_synapses }`. |
| `POST` | `/echo/skip`                 | Mark `(a, b)` pair(s) as intentionally distinct. Body: `{ pairs: [[a,b], …], reason? }`. Persisted to `dedupe_skips`; subsequent `/echo` calls filter them out forever. |
| `GET`  | `/echo/skips`                | List all currently-skipped pairs.                                                 |
| `DEL`  | `/echo/skip?a=&b=`           | Forget a single skip so the pair can resurface in the dedup brief.                |
| `GET`  | `/echo/export.md?threshold=&limit=` | The dedup brief as portable Markdown — one section per cluster with all bodies + the suggested merged body. |
| `GET`  | `/recall/session?k=&threshold=&top_k=&session=` | Deterministic active-recall session. Returns `{ generated_at, session_id, total_notes, eligible_notes, k, cards: [{ id, kind: "cloze"\|"prompt"\|"neighbor", note_id, title, cluster_*, prompt_text, answer_text, cloze_answer, body_before/after/snippet, choices: [{ note_id, title, is_correct, cluster_* }], correct_choice_id, ease, interval_hours, next_due, streak, reviews, lapses, days_overdue, days_since_seen, reasons[] }], streak_days, due_now, stats }`. Same `session` id + same store → same cards. |
| `POST` | `/recall/grade`              | SM-2 lite update. Body: `{ note_id, grade: 0..3 }`. Returns `{ note_id, grade, ease, interval_hours, next_due, streak, reviews, lapses, next_due_phrase }`. Also touches `last_seen_at`. |
| `GET`  | `/recall/summary?threshold=&top_k=` | Per-cluster mastery. Returns `{ generated_at, total_notes, reviewed_notes, due_now, streak_days, mean_ease, total_reviews, mastery_overall, clusters: [{ cluster_id/_name/_color, size, reviewed, known, mastery, mean_ease, due_now }] }`. |
| `POST` | `/recall/check-cloze`        | Fuzzy-match a typed cloze answer against the canonical phrase. Body: `{ canonical, user_answer }`. Returns `{ is_correct, similarity }` — bigram Sørensen–Dice ≥ 0.72 counts. |

Interactive docs at `http://localhost:8000/docs`.

---

## Quick start

```bash
# 1. backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python seed.py                              # populate the demo graph
uvicorn app.main:app --reload --port 8000

# 2. frontend (in a second terminal)
cd frontend
cp .env.local.example .env.local            # defaults to http://localhost:8000
npm install
npm run dev                                 # http://localhost:3000
```

Visit `http://localhost:3000`. The demo graph has 16 seed notes that
cluster into a handful of topical regions (embeddings, design,
retrieval) with a deliberately bridging "Why this app exists" note.
Click a cluster in the **Topic Palette** to isolate it. **Ask the
graph** — type a question in the chat panel and watch the cited
synapses light up cyan on the canvas. Add your own thoughts — watch
the synapses form and the topic palette refresh in real time.

### Optional: enable LLM mode

```bash
export SYNAPSE_LLM_KEY=sk-ant-…              # or sk-… for openai
export SYNAPSE_LLM_PROVIDER=anthropic        # or openai
# export SYNAPSE_LLM_MODEL=claude-haiku-4-5-20251001
uvicorn app.main:app --reload --port 8000
```

The `/chat/status` endpoint reports availability; the chat panel UI
flips its "extractive" pill to "LLM ready" automatically.

---

## Roadmap

Incremental moves for future rotation days:

- [ ] Swap hashing-trick embedder for a real model (sentence-transformers
      via a `SYNAPSE_EMBEDDER=st` env var) while keeping the zero-dep one
      as the default
- [ ] Incremental graph updates over WebSocket — new notes appear live
- [x] **Cluster view** — color nodes by community, surface auto-derived
      cluster names, allow click-to-isolate *(shipped)*
- [x] **Orphan rescue** — surface isolated notes + the threshold that
      would attach them *(shipped)*
- [x] **Chat-with-your-graph** — graph-aware RAG over synapse + community
      neighborhood, with cited citations and a live traversal overlay
      *(shipped)*
- [x] **Daily Brief** — spaced-revisit picks with journal prompts and
      cross-cluster bridge suggestions, idempotent per day *(shipped)*
- [x] **Trails** — curated, replayable walks through the graph with
      auto-suggested next steps, dashed-leap overlay, and portable
      Markdown export *(shipped)*
- [x] **Distill** — atomize pasted long-form text into preview cards
      with title/tag/cluster/neighbor predictions and bulk commit
      *(shipped)*
- [x] **Synthesis** — auto-written, cited topic briefings per cluster
      (synthesis prose · key claims · open threads · cross-cluster
      bridges · cohesion score · portable Markdown export) *(shipped)*
- [x] **Atlas** — executive cartography over every cluster: cohesion ×
      activity quadrant chart (Strongholds · Frontiers · Vaults · Drift),
      per-cluster metrics, prioritized recommendations, portable Markdown
      export *(shipped)*
- [x] **Chronicle** — temporal narrative of how each cluster evolved:
      equal-time chapters with within-cluster TF-IDF chapter names,
      per-chapter anchor + sentence, inter-chapter drift velocity, pivot
      detection, emerged/faded vocabulary deltas, calm/shifting/pivoting
      categorization, portable Markdown export *(shipped)*
- [x] **Pulse** — cross-cluster, time-windowed diff of the whole graph:
      headline + metrics (new notes · words · revisits · streak),
      daily activity sparkline (created vs revisited), per-cluster
      status (born / hot / emerging / warm / dormant) with momentum bar,
      share-new, centroid drift, new-vocabulary chips and hot titles,
      cross-cluster bridges born, hubs born (new notes with degree ≥ 3),
      library-wide vocabulary delta, prioritized recommendations,
      portable Markdown export *(shipped)*
- [x] **Recall** — active-recall quiz over the graph. Cloze / prompt /
      neighbor-choice card types, SM-2 lite scheduler with persisted
      per-note ease + interval, deterministic session salt, auto-graded
      cloze via bigram Sørensen–Dice, per-cluster mastery strip and
      post-session report *(shipped)*
- [x] **Vault** — portable JSON + Markdown ZIP export/import, per-note
      `.md` files with YAML frontmatter + auto-generated Related section
      that Obsidian reads natively, snapshot-and-restore for one-click
      rollback, stdlib-only ZIP writer + client-side `DecompressionStream`
      unzip (no JSZip dep) *(shipped)*
- [ ] Desktop build via Tauri so the whole thing ships as a single app

---

## License

MIT — see the repo root.

Built by [@Aryanharitsa](https://github.com/Aryanharitsa).
Part of the [projects rotation](../PROJECT_ROTATION.md).
