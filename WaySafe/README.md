# 🚦 WaySafe — Smart Tourism Safety Intelligence

WaySafe is a **safety-first navigation & incident-response system** for tourists.
It scores any location 0–100, plans risk-aware routes (with a temporal-forecast
mode), composes multi-day trips through the **Odyssey** composer, reflows the
remaining days of a live trip through the **Nomad** engine the moment signals
shift, socialises every reflow across a **`Convoy`** of members with their own
risk-tolerance / curfew / mobility / medical stacks, closes the equity loop
across the arc of the trip through the **`Ledger`** engine, answers the
*weeks-before-departure* question every other surface had left implicit through
the **`Almanac`** engine: **which week** to actually go, scored against the
corridor's own historical density and the seasonal calendar that shapes it,
with a ±30-day shift recommendation whenever one materially improves on the
plan, and — new in Round-22 — closes the loop on the *other* weeks-before
question through the **`Vantage`** engine: **which corridor** for the chosen
week, scored head-to-head across N candidate destinations on five composable
dimensions (seasonal fit · baseline safety · cluster calm · refuge density ·
predictability), collapsed to a verdict with honest per-runner-up trade-off
narratives so nobody has to defend the pick by hand.  Convoy protects against a single crushing move; Ledger tracks the
cumulative compromise-debt so the same member doesn't quietly absorb every
negative-uplift day of a 7-day trip.  A vulnerability-amplified,
recency-decayed running tally per member, a Gini coefficient of the
distribution, and a two-signal rebalance rule (top-holder relief OR
concentration reduction, within a bounded consensus-uplift trade window)
pick the admissible strategy that best *levels* the pile — even when it
means overriding the current Convoy consensus.  Same physics, zero new
measurements, deterministic to the byte.

Built on Streamlit + pure-Python physics (no external maps API, no XGBoost,
no LLM dependency). Runs on a laptop, ships in a single `streamlit run`.

---

## ✨ Headline features

- **🆕 Vantage — Multi-Destination Head-to-Head Advisor** *(Day 101)* — the
  sibling to Almanac.  Almanac picks the **week**; every other engine
  scores **one corridor at a time**.  Vantage picks the **corridor for
  the chosen week** across a field of 2–6 candidates, on five
  composable dimensions each rescaled to 0..100:

    * `seasonal_fit`  — Almanac SII flipped so quieter wins.
    * `baseline_safety` — a fresh `safety.compute_safety` call at a
      *normalised* UTC daytime midpoint so nobody wins or loses on
      time-of-day quirks.
    * `cluster_calm` — inverse of Sentinel cluster pressure inside the
      corridor (Critical=1.0, Emerging=0.7, Steady=0.4, Cooling=0.15,
      each cluster subtracts a fixed unit from the calm score).
    * `refuge_density` — weighted count of help-POIs inside the
      corridor (hospital=1.0 > police=0.85 > fire=0.60 > clinic=0.55
      > tourist-help=0.30), saturated at 5 tier-1 equivalents so 8
      help desks doesn't eclipse 4 hospitals.
    * `predictability` — dominance share of the top incident category
      inside the corridor (+ a light Shannon tail so a 60/40 corridor
      beats a 60/20/20 corridor with the same top share).

  Weights renormalise to sum 1.0 and are user-overrideable at every
  call — the surface exposes five sliders so a tour lead who cares
  more about refuge access can dial that up and re-rank the field
  instantly.  Verdict ladder: `STRONG_WINNER` (margin ≥ 10),
  `SLIGHT_LEAD` (3–10), `TOO_CLOSE_TO_CALL` (< 3).  Per-runner-up
  trade-off narratives name the top-2 dimensions where the runner-up
  beats the winner so the trade is never buried (*"Aguada Cliff loses
  overall by 6, but wins on refuge density (85 vs 55) and
  predictability (78 vs 62)"*).  Global confidence = min over
  per-candidate confidences.  Lives at `tabs[24]`, immediately after
  Almanac.  Deterministic to the byte (`vantage_id = "van-" + hex(sha256(
  candidates + window + weights + generated_date))`), full JSON /
  Markdown export under `waysafe.vantage.v1`.  See the
  [Vantage section below](#-vantage--multi-destination-head-to-head-advisor-day-101)
  for the physics walk-through.

- **Almanac — Seasonal Departure Advisor** *(Day 96)* — the first
  WaySafe surface that answers the question a trip-planner asks *weeks*
  before departure: **which week** to go, not which route or which
  departure minute.  Almanac takes the destination, the planned start
  date, the trip length, and the same `incidents.csv` the rest of the
  app uses, and emits a `Seasonal Intensity Index (SII)` in 0..100
  calibrated so `50` is the annual average, `~65` is a doubled week
  (elevated band), `~80` is 4× (peak band).  Same physics used
  everywhere else — severity-weighted, distance-kernelled incidents —
  smoothed into a periodic day-of-year density curve with a σ=4-day
  Gaussian kernel, amplified by 6 hand-curated seasonal events
  (pre-monsoon landslide window, peak monsoon, monsoon tail, tourist
  high season, spring school-holiday surge, post-monsoon quiet window),
  and then swept ±30 days at 1-day steps to rank alternative windows
  by SII improvement.  Verdict reducer collapses everything into a
  three-way tour-lead headline: `KEEP` (< 8 SII gain), `SLIGHT_SHIFT`
  (8..18), `STRONG_SHIFT` (≥ 18 SII, crosses two bands).  Shift
  recommendations carry an honest `trade-off` clause so the reader
  sees what they lose ("pulls departure −8 days; lands in spring
  school-holiday surge") alongside what they gain.  Confidence
  (`LOW / MEDIUM / HIGH`) is grounded in the effective sample size
  inside the window kernel — a window with 0 supporting incidents
  ships `LOW` even when the events overlay flags it.  Lives at
  `tabs[23]`, immediately after Ledger.  Deterministic to the byte
  (`almanac_id = "alm-" + hex(hash(dest + window + generated_date))`),
  full JSON / Markdown export under `waysafe.almanac.v1`.  See the
  [Almanac section below](#-almanac--seasonal-departure-advisor-day-96)
  for the full physics walk-through.

- **Ledger — Cumulative Equity Rebalance** *(Day 91)* — Convoy
  (Day 86) picks the fairest strategy for **one** decision; the
  admissible strategy that maximises `0.60·mean_uplift +
  0.40·worst_uplift` with no vulnerable-member veto.  That is right
  for one reflow and quietly wrong across a seven-day trip that
  reflows five times.  The pattern we watched on every real convoy:
  Day 2 → `TIME_SHIFT` picked; adults +2.4 pt, Aunt Mira −2.1 pt.
  Day 3 → `MODE_UPGRADE` picked; adults +1.8 pt, Rohan −1.1 pt,
  Mira −1.9 pt.  Day 4 → `STOP_DROP` picked; adults +2.2 pt,
  Mira −1.2 pt.  Every ballot admissible in isolation.  By Day 4
  Mira has been the *only* member absorbing cost on every reflow,
  the convoy mean has gained +12 pt of trip score, and she has
  personally lost −7.  Nothing on the Convoy surface *notices* —
  each ballot is scored in isolation.  New `ledger.py` (~1,050 LOC,
  pure stdlib, **zero new deps**, deterministic — same
  ConvoyReport+history bytes always yield the same equity verdict)
  is the accounting engine.  (1) **Per-member cumulative debt** — a
  weighted running sum of *negative personal uplifts absorbed*
  across every historical Convoy pick, with two multipliers:
  vulnerability amplification (`1 + W_VULN_DEBT_MULT × V(m)`, so a
  −2 pt day on Aunt Mira counts as −2.66 debt units and a −2 pt day
  on Aarav counts as exactly −2) and recency decay
  (`W_ABSORPTION_DECAY = 0.85 ^ age_days`, floored at 0.05 past a
  21-day horizon, so recent absorptions dominate but ancient ones
  don't disappear).  Positive uplift days are recorded as *credit*
  and reduce prior absorbed debt (net_debt = max(0, absorbed − credited))
  — a member who eats cost early and gets compensated later trends
  back to zero.  (2) **Distribution Gini + top-holder share** — the
  equity metrics.  Gini = 0 is perfect equity; Gini → 1 is one
  member holding everything.  Displayed against a
  `GINI_LEVEL_TARGET = 0.20` threshold on a hero gauge with a target
  tick mark.  A single member holding ≥ `DEBT_SHARE_HOT_FLOOR = 0.40`
  of net debt trips a `hot_flag` on their row — the "who's been
  quietly carrying it" signal a tour lead should never have to
  hand-compute.  (3) **Two-signal rebalance rule** — every admissible
  ballot in the current Convoy report is projected forward: what
  does the debt vector look like *after* this pick?  The rule fires
  when EITHER signal-A (top-holder net debt drops by ≥
  `REBALANCE_MIN_TOP_DELTA = 0.50` units — the human-intuitive
  "did Mira's carrying-cost actually go down?" signal, robust to
  the case where she's at ~100% share and a rebalance won't move the
  Gini needle) OR signal-B (Gini improves by ≥
  `REBALANCE_MIN_GINI_DELTA = 0.05` — the concentration-reduction
  signal for the case where debt is spread across multiple members)
  clears its floor, AND consensus_uplift is sacrificed by no more
  than `EQUITY_TRADE_FLOOR_PTS = 2.0` pt vs. Convoy's original pick.
  Winner is the admissible candidate that maximises a bounded
  composite equity score (`0.5 · norm(Δtop) + 0.5 · Δgini`).  (4)
  **Three verdict paths** — `pass_through` (history < 2 entries;
  Ledger endorses Convoy verbatim), `endorse` (no admissible
  alternative clears the equity floors; Convoy stands and the reason
  explains why), `rebalance` (Ledger overrides; the verdict names
  the swap, the pt trade, and the debt-distribution improvement).
  Because the equity rule can unlock strategies that Convoy passed
  on for being below CONSENSUS_FLOOR_PTS (a +1.0 pt REST_DAY is
  Convoy-inadmissible in isolation but Ledger-admissible when
  it relieves the top holder by +1.0 debt units), Ledger sometimes
  picks a move that Convoy explicitly rejected — and the reason
  string surfaces exactly why.  (5) **Personalised equity advisories**
  — one card per member, prioritized by cumulative position: a
  hot-flagged member gets a `🎯` opener with their share%, days
  absorbed, and worst single hit, followed by whether today's move
  is picked to lean toward them or whether they're still holding
  the bag; a net beneficiary gets a `🌤` "eyes on the hot-flagged
  members" line; a vulnerable member with any absorption gets a
  `🩺` "single heavy absorption crosses veto threshold" tail.  (6)
  **Ledger append preview** — the exact row that would be committed
  to the trip's equity ledger if the tour lead adopts the picked
  strategy (day_index, age_days=0, kind, label, per-member uplift
  chips).  Renders as a dashed-border card below the strategy panel
  so the analyst sees the write before pressing Adopt.  (7) **Full
  JSON / Markdown round-trip** under `waysafe.ledger.v1` — same
  input bytes → same output bytes; includes the constants block for
  audit.  Lives at `tabs[22]`, immediately after Convoy, because
  Ledger is what a tour lead opens the moment Convoy hands back a
  consensus and they realise three reflows in that the same member
  has been eating cost every time.  Ships with a **3-entry seed
  history** that exercises the rebalance rule end-to-end (Aunt Mira
  holds 97% of debt after 3 historical picks; Ledger flips the
  Convoy STAY_COURSE consensus to REST_DAY that lifts Mira +1.00
  debt units for a +1.0 pt consensus trade).  Frontend: 4-column
  hero band (equity grade tint + Gini gauge with target tick + net
  debt + hot-flag count), verdict banner (rebalance-green /
  endorse-blue / pass-through-grey), 4-column member debt cards
  (share%, net debt, absorbed / credited split, vulnerability bar,
  trend reason italics), strategy projection cards (5-metric row
  per candidate — consensus / Top→ / ΔTop / ΔGini / ΔConsensus,
  green ring around the picked candidate), personalised equity
  advisory strip, dashed-border append-preview, JSON + Markdown
  export + reset-to-demo-seed button.
- **Convoy — Group Consensus Reflow** *(Day 86)* — Odyssey (Day 76)
  composes a trip.  Nomad (Day 81) reflows what remains of that trip
  live.  Both assume the trip is being lived by **one** person with
  **one** risk profile.  Every real trip has a **convoy**: 2+ people
  each with their own risk tolerance, curfew, mobility, medical stack.
  A +4.2 pt convoy-mean uplift can be a −6 pt personal shortfall for
  its most vulnerable member — and Nomad, being single-actor by
  construction, cannot see it.  New `convoy.py` (~800 LOC, pure stdlib,
  **zero new deps**) is the deterministic consensus engine.  It takes
  the Odyssey `TripReport`, the Nomad `NomadReflow`, and a `Convoy`
  (ordered list of `Member`s carrying `MemberProfile(age_band, mobility,
  risk_tolerance ∈ [0,1], curfew_hour, medical_flags,
  locked_day_indices)`).  Physics:  (1) every day's Odyssey/Nomad
  score is deflected downward by a **four-channel personal penalty**
  — risk-pressure (weighted `W_RISK = 0.35` × `(1 − risk_tolerance)`
  × `100 − day_score`), curfew (`W_CURFEW = 0.20` × hours past
  member's curfew × 4 pt/h), mobility (`W_MOBILITY = 0.20` × factor
  × excess stops × 3.5 pt), medical (`W_MEDICAL = 0.25` × 5 pt/flag,
  with a 1.4× amplifier on `cardiac`/`respiratory` and 1.3× on
  `pregnancy`) — capped at `MAX_PERSONAL_PENALTY_PTS = 40` so a Bumpy
  day never collapses below the Critical floor purely from
  personalization.  Each member gets an Odyssey-shape trip composite
  (`0.60·mean + 0.40·min`) computed against their *own* day vector —
  the tour lead reads *"Aunt Mira sits at personal Bumpy 61 even
  though the convoy mean is Solid 74"* in a single line.  (2) A
  **vulnerability scalar** `V(m) ∈ [0, 0.85]` is derived from the
  profile (`+0.20` per medical flag, `+0.15` senior / `+0.10` child,
  `+0.10` low mobility, `+0.10` low risk tolerance) and drives the
  veto rule.  (3) Every Nomad `ReflowStrategy` — including
  `STAY_COURSE` — is **re-scored end-to-end as a ballot** across the
  convoy: each member's personal trip score under the strategy's
  `modified_days` overlay is computed and voted on.  Ballot metrics:
  `mean_uplift`, `worst_uplift`, `n_dissent` (members whose personal
  score drops ≥ `DISSENT_DROP_PTS = 1`), `n_veto` (vulnerable
  members with `V ≥ VETO_VULN_FLOOR = 0.35` whose personal score
  drops by `≥ VETO_DROP_PTS = 5`, or any member whose locked day was
  touched), `dissent_tolerance = ⌈N / DISSENT_DIV = 3⌉`,
  `is_admissible = (n_veto == 0) ∧ (n_dissent ≤ dissent_tolerance)`.
  (4) **Consensus winner**: among admissible non-`STAY_COURSE`
  ballots whose `consensus_uplift = 0.60·mean_uplift + 0.40·worst_uplift`
  clears `CONSENSUS_FLOOR_PTS = 1.5`, the one with the highest
  consensus uplift.  When nothing clears the floor or every non-baseline
  candidate has ≥1 veto, `STAY_COURSE` wins by definition and the
  report says exactly why.  (5) A **dissent matrix** (member × strategy)
  of personal uplifts is emitted so the tour lead can *see* who each
  move helps and who it hurts.  (6) **Per-member advisories** — one
  card per member, tailored to the dominant penalty channel on that
  member's worst upcoming day: a curfew-dominated day for the senior
  gets a `🕘` line naming the arrival estimate; a medical-dominated day
  gets a `🩺` line naming the flag stack; a mobility day gets `🦽`;
  a risk-tolerance day gets `🎯` recommending a MODE_UPGRADE.  Vetoed
  or dissenting members get a top-priority explanation of what
  personally landed worse and how to resolve.  (7) Full **JSON /
  Markdown round-trip** under `waysafe.convoy.v1` — same input bytes
  → same output bytes.  Lives at `tabs[21]`, the tab immediately after
  Nomad, because Convoy is what a tour lead or family trip planner
  opens the moment Nomad's single-actor recommendation lands and they
  realise they have to socialise it across a group before they can act
  on it.  Ships with a **4-member family seed** (2 adults + 9-year-old
  + 68-year-old aunt with cardiac / medication flags) so the tab
  works before the roster is edited.  Frontend: convoy verdict
  transition band (mean → mean · worst → worst under consensus,
  colour-coded by band), member cards with vulnerability bar and
  personal trip score ring, ballot rows with per-member vote chips
  (green support, blue hold, amber dissent, red veto), personalised
  advisory strip, JSON+Markdown export.
- **Nomad — Adaptive Live Trip Reflow** *(Day 81)* — Odyssey (Day 76)
  commits the trip *at plan time*.  What Odyssey does not answer is what
  every real traveller runs into by Day 2 of a multi-day itinerary:
  *"the trip I committed at planning time isn't the trip I'm on any
  more — a Sentinel cluster escalated on tomorrow's corridor, three
  fresh incidents landed near the Day-3 stay, the forecaster shifted
  the depart-hour curve on Day-4.  What do I actually **do** with the
  remaining days?"*  Up to Day 80, the answer was *"open Pulse,
  cross-check Sentinel, hand-re-compose Odyssey with the new inputs,
  eyeball the delta."*  Nomad closes that loop.  New `nomad.py`
  (~900 LOC, pure stdlib, **zero new deps**) is the deterministic
  reflow engine.  It takes an existing `odyssey.TripReport` (the
  reference plan), a `NomadState`  (`current_day_idx` +
  `mode ∈ {at_start · at_stay · at_stop · in_transit}` + current lat/lon),
  and the **current** incidents / geofences / POIs pool.  Physics:
  (1) every upcoming day (from `current_day_idx` onward) is
  re-composed under live signals via the identical `_compose_day`
  path Odyssey uses — same 12-waypoint corridor sampling, same stay-at-
  hour-20 evening scoring, same fatigue penalty.  Every past day stays
  frozen at its Odyssey baseline.  (2) A per-day **live-vs-baseline
  delta** is computed; any day that lost `≥ DAY_DEGRADE_PTS = 4` pts is
  flagged as **degraded**.  (3) The trip aggregate is re-composed
  through the same `0.60·mean + 0.40·min` composite Odyssey uses,
  yielding a **live trip score** and **projected shortfall** vs the
  Odyssey baseline.  (4) When the shortfall clears
  `SHORTFALL_TRIGGER_PTS = 5`, the reflow engine fires and enumerates
  up to **seven concrete strategies**, each simulated end-to-end and
  scored against `STAY_COURSE`:

    * **`STAY_COURSE`** — the reference; keeps the original remaining plan.
    * **`TIME_SHIFT`** — probes `depart_hour ± 3 h` on the worst
      upcoming day, keeps the best variant (arrival hours move out of
      the late-night penalty band).
    * **`STOP_DROP`** — drops the weakest stop on the worst upcoming
      day; corridor loses its riskiest leg *and* the fatigue penalty
      falls.
    * **`STOP_SUB`** — substitutes the weakest stop with the safest
      candidate POI within `STOP_SUB_MAX_KM = 3.5` km; trip geographic
      shape stays intact, only one stop shifted.
    * **`REST_DAY`** — turns the worst upcoming day into a stay-in-place
      day (no stops); corridor risk → 0, day scores at the stay's
      evening window.  Only surfaced when the stay itself scores ≥ 55
      so you don't anchor to a soft point.
    * **`SHORTEN`** — computes the smallest **`k`** such that keeping
      the first `k` days maximises the trip composite.  Only fires
      when the tail is *actively dragging* the mean down.
    * **`STAY_MOVE`** — swaps the stay on the worst day to the safest
      nearby candidate stay within `STAY_MOVE_MAX_KM = 4` km.

  (5) Strategies are ranked by projected trip uplift descending; the
  winner is the highest-uplift strategy that beats `STAY_COURSE` by
  `≥ STRATEGY_MIN_UPLIFT_PTS = 2` pts.  When nothing clears the bar,
  `STAY_COURSE` wins by definition.  (6) A **signals digest** rolls up
  the live pool: `total_live_incidents`, `corridor_incidents_new` (# of
  live incidents within `CORRIDOR_INCIDENT_KM = 0.75` km of any leg
  waypoint on an upcoming day), `days_with_new_incidents`,
  `degraded_days`, `worst_day_index / worst_day_delta` — and a
  one-line trigger summary the advisory strip quotes.  (7) The
  advisory strip is mode-aware — the first line depends on where the
  traveller physically is (`in_transit` → *"can reflow the rest of
  today and every day after, but not the leg you're on — open
  Companion"*; `at_stay` → *"good pre-departure checkpoint"*).
  **Streamlit tab** at `tabs[20]` between Odyssey and the Report
  Hazard tools: a *baseline → live → reflowed* verdict ribbon showing
  the trip-band journey in one line (Odyssey score → live re-score →
  best-strategy projection with signed deltas + emerald/rose arrows),
  a 4-tile trigger row (shortfall pts, ACTIVE/quiet, degraded days,
  incidents on corridors), a **prominent recommendation callout**
  (glowing best-strategy card with kind pill + one-liner + uplift +
  projected verdict + full detail), **live day cards** (one per
  upcoming day: baseline → live delta arrow with per-day DEGRADED /
  IMPROVED badge, new-incidents count, reason line), a **ranked
  strategies stack** (each with kind pill, projected score, uplift
  bar rendered proportional to `+8·(uplift + 5)` capped 0–100%, stops
  kept / risk-km / distance chip), and a mode-aware **advisory strip**
  with `SHORTFALL_TRIGGER_PTS`-tinted rails.  Ships with a
  **live-signal simulator** — pick an upcoming day + a count 0–40 +
  severity 1–5 and Nomad injects synthetic incidents around the day's
  first stop so you can see the reflow physics fire without waiting
  for real signals.  Exports as JSON (`waysafe.nomad.v1`) and Markdown
  reflow brief for the family-share / duty-of-care / travel-insurance
  loop.  End-to-end verified: baseline 79 (Solid) → live 68 (Solid)
  under 12 injected incidents on Day-3's corridor → `REST_DAY` on
  Day 2 reflow → 73 (Solid), +5 pt uplift; determinism confirmed
  (same input bytes → identical `to_json` output across runs).
- **Odyssey — Multi-Day Trip Composer** *(Day 76)* — the first
  WaySafe surface that scores an entire *multi-day* trip as one
  deterministic report.  Every prior surface — Pulse, Tempo, Plan
  Route, Companion, Echo, Prism — is *single-day*.  A tourist rarely
  plans a single day; they plan a **four-night trip across three
  towns** and the actual planning question they open the app with is
  *"is this whole trip safe, which day is the weakest link, and what's
  the one tweak that would upgrade the trip verdict from Bumpy to
  Solid?"*.  Odyssey answers that.  `compose_odyssey(...)` takes an
  ordered `OdysseyDay` list — each with a stay, 1..N stops, a depart
  hour and a transit mode — and composes a full `TripReport`:
  per-day breakdown (`0.30·stay + 0.40·mean(stops) + 0.30·corridor`,
  where `corridor = 100·exp(-0.25·risk_km)` sampled over 12 waypoints
  per leg via `safety.point_risk` — same physics as `routing`,
  deterministic in < 100 ms for a 7-day trip), a **worst-day-weighted
  trip score** (`0.6·mean + 0.4·min`), a five-rung verdict ladder
  (**Serene / Solid / Bumpy / Fragile / Critical**), a signed **drift
  index** so a trip that degrades toward the end is called out, a
  **persistence streak** so two consecutive Bumpy days can't hide
  behind Serene neighbours, a **fatigue penalty** on 4+-stop days, and
  a full-auditor **rules** block that names every constant.  The
  weakest-link block finds the single lowest-scoring (day, element)
  tuple and ranks up to three concrete swaps — **TIME_SHIFT** (probe
  depart_hour ± 3 h through the forecaster when loaded),
  **REORDER** (try the reverse stop-permutation and keep it if
  `total_risk_km` drops ≥ 1), **MODE_UPGRADE** (walk → cab on days
  that dwell past 21:00), **STAY_SWAP** (points at the StaySafe tab
  when the stay itself is the drag) — each stamped with an expected
  uplift and a target band.  Ships an ordered advisory strip
  (weakest-link · persistence · drift · late-night arrivals ·
  fatigue) and exports as JSON (`waysafe.odyssey.v1`) + Markdown for
  the insurance / duty-of-care / HR-approval use case.  Lives at
  `tabs[19]` between Prism and Report Hazard — Prism confirms the
  corridor for a persona, Odyssey commits the trip.
- **Prism — Persona-Aware Risk Lens** *(Day 71)* — every prior
  WaySafe surface (Safety, Forecast, Sentinel, Refuge, Compass, Advisory,
  StaySafe, Pulse, Beacon, Tempo, Echo, …) scores the corridor for the
  *average* traveller — the same 78/100 for everyone. That is the
  single biggest blind spot in the product: a corridor that reads
  *Caution* for two business travellers on a Wednesday afternoon reads
  *High Risk* for a solo woman at 22:00 and *Danger* for a family with
  two under-fives. Same physics, same incidents, same geofence —
  different context, different verdict. Prism re-prices every watched
  point through one of six preset traveller personas: **♀ Solo woman**,
  **👨‍👩‍👧 Family with kids**, **🧓 Senior / mobility-conscious**,
  **💼 Business / punctual**, **🎒 Adventure / solo**, and
  **🧑‍🤝‍🧑 Backpacker / student group**. Each persona carries a
  `PersonaProfile` — penalty multipliers (`geofence_mult`,
  `incident_mult`, `late_night_mult`, `help_poi_mult`, per-category
  `severity_bumps`), persona-only extras (`remote_penalty` when nearest
  help POI is beyond `remote_help_km`, `off_hour_penalty` when the
  depart-hour sits outside the persona's `preferred_hours`), a shifted
  **band ladder** (Safe / Caution / High Risk / Danger thresholds
  tightened for solo-woman + family + senior; loosened for adventure +
  group), a **route α** the Plan Route tab can adopt (family: 7.5,
  adventure: 3.0 vs base 4.5), a **broadcast cadence** (family 15 min,
  business 45 min), and an **advisory-bump rung** that force-upgrades
  the Advisory brief when the base level would understate the risk for
  this persona. `compute_persona_lens(...)` rebuilds `safety.py`'s
  factor ledger with those multipliers so the base-vs-persona delta is
  fully auditable per factor; `compute_prism_report(...)` aggregates
  the lens across N watched points, composes a deterministic
  first-match-wins lesson stack (each lesson names the WaySafe tab to
  open next — Tempo, Advisory, Plan Route, Beacon, Live Trip), and
  ships the persona's packing / prep checklist. A `compute_persona_matrix(...)`
  variant scores every point under **every** persona side by side so
  the analyst can see *who this corridor works for* at a glance.
  Pure-Python, zero new physics — every number traces back to
  `safety.compute_safety` — Prism just re-weights the same ledger.
  Exports as JSON (`waysafe.prism.v1`) and Markdown for the
  family-share / duty-of-care use case. Lives at `tabs[18]` next to
  Echo — Echo debriefs *what happened*, Prism reframes *how the day
  would feel for someone else*.
- **📼 Echo — Post-Trip Debrief & Counterfactual** *(Day 66)* — the
  *retrospective* lens that closes the temporal loop. Up to Day 65
  every WaySafe surface is forward-looking: **Pulse** opens the day,
  **Tempo** picks the depart-minute, **Plan Route** prices the
  corridor, **Live Trip** streams alerts during the journey. Once the
  trip ends, the state was dropped into Trip Log as a flat row and the
  page turned — no surface asked *"how did it actually go?"*. Echo
  composes a single deterministic verdict from a `companion.TripSession`
  (active or completed): a **0–100 composite trip score** with the
  same band ladder Tempo uses (Realised safety 35% · Exposure 25% ·
  Events 25% · Geofence dwell 15%), a **mood ring** (Smooth / Watch /
  Rough / Critical, first-match on the ladder), a **realised-corridor
  heat strip** painting per-km risk along the actual heartbeat trace
  (diagonal hatch flags km inside a geofenced risk polygon), a
  **counterfactual card pack** that re-plans the same (origin → dest)
  at the same depart with **fastest**, **safest** and (when a
  forecaster is loaded) **forecast-safest** flavors and quotes the
  Δ trip-score / Δ risk-km / Δ ETA / Δ min-safety vs the actual run,
  an **alert-calibration dial** that grades every `risk_ahead` alert
  against what actually happened on the trace within 90 s
  (true-positive / false-alarm / miss + a Brier-like sharpness score,
  banded Sharp / OK / Noisy / Off), a chronological **event timeline**
  merging alerts and milestones with severity-coloured rails, and a
  prioritised **lessons checklist** that names the WaySafe tab to open
  next (Tempo, Refuge, Compass, Sentinel) for each finding. Pure-Python,
  zero new physics — every number traces back to `safety.point_risk`,
  the `routing` A*, or the recorded `companion.heartbeats`. Exports as
  JSON (`waysafe.echo.v1`) and Markdown for the family-share / safety-
  journal use case. Lives at `tabs[17]` next to Trip Log — Trip Log
  lists *what happened*, Echo explains *why it scored what it scored*.
- **Live safety score (0–100)** — composite penalty across geofences,
  recency- & severity-weighted nearby incidents, late-night windows and
  help-POI density. Bands: Safe / Caution / High Risk / Danger.
- **Risk-aware route planner** — pure-Python A\* over a snapped lat/lon
  grid, edge cost `haversine_km · (1 + α · risk(midpoint))`. Runs *fastest*
  (α=0) and *safest* (α=4.5) in parallel; results compare in dual cards
  with mini score rings, GPX downloads and Google-Maps deeplinks.
- **Hazard forecast (empirical-Bayes)** — historical incidents binned by
  `½-km cell × DOW × hour`, kernel-smoothed across the 3×3 time
  neighbourhood, shrunk toward a per-bucket city prior, Poisson-saturated
  to a 0–100 risk. Ships a 24-h curve, expected-category mix, hotspot
  ranking and a *find best departure* sweep (±2 h at 30-min steps).
- **Forecast-aware safest route** — each edge is priced by the *predicted*
  risk at the time the traveller will reach its midpoint
  (`t = depart + cum_km / 32 km/h`), blended 65/35 with current-time risk.
- **🆕 Travel Advisory brief** — the *one page* a tourist actually wants
  before walking out the door. For any destination (your current
  location, a POI, or a custom lat/lon) WaySafe fuses every engine in the
  repo — Safety Intelligence, Sentinel clusters, the forecast, geofences,
  POIs — into a single shareable brief with an **All clear / Caution /
  Elevated / Critical** advisory level, a per-incident timeline, a 7-day
  trend sparkline, the *safer depart windows* for the next 12 h, the five
  nearest help POIs and a ranked checklist of what to do. Exports as
  **PDF**, **JSON** (`waysafe.advisory.v1` schema) and **markdown** so it
  drops into a WhatsApp message, an email, or a printed handout for the
  family fridge. Live clusters that are escalating *force-bump* the
  advisory level — a static safety score won't reflect activity that's
  still in motion, so the advisory does.
- **🆕 Compass — Destination Showdown** — the *comparative* answer to
  "where should I go tonight?". Pick 2–5 candidates (curated Goa presets,
  your current location, or custom points) and Compass ranks them **at
  your depart time**, fusing the safety score, the depart-hour forecast,
  and live Sentinel cluster pressure into one forward-looking **Compass
  score** (0–100). It declares a winner with a margin ("Anjuna is the
  clear safe pick — 18 pts clear of Baga"), names the *deciding factor*,
  and lays every candidate out in a heat-mapped **comparison matrix** so
  the trade-offs are obvious at a glance. Exports as JSON
  (`waysafe.compass.v1`) and markdown.
- **🆕 StaySafe — Accommodation Safety Picker** — the *bookable*
  counterpart to Compass. Compass answers "where should I *go*?";
  StaySafe answers "where should I *sleep*?" — a fundamentally different
  question because you spend 16+ hours a day at your stay across the
  **sleep**, **evening-return** and **morning-depart** windows. Each
  candidate is scored on six time-aware dimensions (sleep / evening /
  morning forecast risk + walkability to nearest hospital, police and
  clinic + quiet score around the property + reach to the area's centre
  of gravity), the weights re-balance by **traveller profile** (Solo /
  Couple / Family-with-kids / Business-or-solo-F), and the verdict comes
  with a podium, a 24-hour risk **sparkline per stay**, a three-column
  *walk to help* breakdown for the winner, and a heat-mapped factor
  matrix that surfaces every dimension's weighted **points contribution**.
  Ships with a curated **15-stay Goa preset list** (hotels, resorts,
  hostels, homestays), takes custom lat/lon rows, and exports as JSON
  (`waysafe.staysafe.v1`) and markdown for WhatsApp/email.
- **🆕 Pulse — Today's Outlook** — the *morning-brief* surface that
  answers the question no other tab does: *"what's actually different in
  my day vs yesterday, and what should I do about it before lunch?"*
  Pulse treats your day as a portfolio of **watched points** — typically
  your stay plus 1–3 planned destinations — and re-runs every WaySafe
  engine for each point at **`now`** *and* at **`now − 24 h`**:
  `safety.compute_safety` (signed Δscore + band shift), `forecast.risk_curve`
  for today + the prior-day DOW (so a calm yesterday → restless today
  swing pops out), `sentinel.cluster_incidents` (which clusters intersect
  the day's plan within 1.5 km, escalating-first), and `refuge.find_refuge`
  (is the closest help POI still in a Strong / Viable band?). It then
  composes a single one-page brief: a **mood ring** (Calm / Watch /
  Active / Critical, picked from worst-band + cluster pressure + ≥2
  watched points slipping ≥10 pts), a **biggest-mover card** (signed
  Δscore on the point that swung most), a **24-hour joint risk ribbon**
  (`joint(h) = max_p curve_p(h)`) with the best 3-h **outdoor window**
  outlined in green and the worst outlined in red, **per-watched-point
  cards** (ring + delta chip + cluster pings + mini-curve + best-window /
  nearest-refuge side panel), a **Sentinel intersections** list, a
  ranked **"what changed since yesterday"** change log, and a prioritised
  **plan-of-day** checklist that references Tempo and the Map tab by name
  when those are the right follow-ups. Pulse is *pure composition* — it
  adds zero new physics; every number comes from an engine that already
  shipped. The *new* thing it brings to WaySafe is the **temporal-delta
  lens**: every other surface up to Day 55 was forward-looking; Pulse is
  the first surface that asks "what's different now than 24 hours ago",
  which is the signal that makes a daily brief actually worth opening.
  Exports as JSON (`waysafe.pulse.v1`) and markdown for the WhatsApp /
  email family-update loop. Lives at `tabs[0]` because this is what the
  traveller opens first thing in the morning. Pure-Python, zero new deps.
- **🆕 Beacon — Group Safety Coordinator** — every other WaySafe surface
  treats the traveller as a single point. Beacon is the first surface that
  thinks in terms of a **group** — 2–6 members (family, student trip,
  business team) who have temporarily split up and need to regroup
  *safely*, not just *somewhere*. Three engines stacked on top of the
  existing physics: (1) a **group composite** = `0.50·min_score +
  0.30·kind-weighted_mean + 0.20·spread_score` where `spread_score` falls
  linearly from 100 at ≤800 m max-pairwise-distance to 0 at ≥3.8 km — so
  a splintered group reads as *less coordinated* even if every member's
  individual score is fine; (2) a **meet-point ranker** that scores
  candidates by `0.40·safety_at_point + 0.25·(1 − worst_corridor_risk) +
  0.20·(1 − max_walk/4 km) + 0.15·(1 − sum_walk/(4·n))` — the chain is
  only as strong as its riskiest member-walk, and the slowest member
  dominates a real-world rendezvous, so both make the blend; candidates
  come from four sources (geometric centroid, top-5 help POIs within 4 km
  of centroid ranked by raw safety score, top-3 cells from a 5×5
  safe-grid sample, plus a *"stay with X"* fallback when one member is
  already in a Safe band); (3) **rendezvous corridors** sample 8
  waypoints from each member to the chosen meet-point and price each by
  `safety.point_risk` so the map paints them blue / amber / rose by peak
  risk and the alerts surface re-routes when peak ≥ 0.55. Mood ladder
  (first-match-wins): `Critical` if any member Danger or chosen worst
  corridor ≥ 0.65 · `Active` if any High Risk or spread > 2.5 km ·
  `Watch` if any Caution or spread > 1.2 km · else `Calm`. Per-member
  cards show ring + isolation chip + nearest-help chip + corridor
  distance/ETA/risk; meet-point table highlights the chosen pick green
  and the secondary amber so the analyst can see *why* one beat the
  other across all four factors; a prioritised plan-of-action references
  **Refuge**, **Live Trip**, and **Alerts** by name when those are the
  right follow-ups. Pure-stdlib + reuse of `compute_safety` and
  `point_risk` — zero new physics. Exports as JSON
  (`waysafe.beacon.v1`) and markdown for the squad chat. Lives at
  `tabs[1]` next to Pulse because both are *composer* surfaces — Pulse
  asks *"what changed?"*, Beacon asks *"where do we meet?"*.
- **🆕 Tempo — Departure-Window Optimizer** — the *temporal* layer that
  closes the loop on planning: **when** should you leave? Every other
  surface answers *where* (Compass), *where to sleep* (StaySafe), *how to
  get there* (Plan Route), or *where to flee* (Refuge). None answer the
  most common real-world question: *"I want to be at the destination
  between 17:00 and 19:00 — what's the optimal minute to leave?"*. Tempo
  sweeps the joint **(arrival_minute × route_flavor)** grid (safest ·
  balanced · fastest), runs the forecast-aware A\* once per cell, and
  scores each candidate by **integrated risk along the actual corridor**:
  `risk_km = mean(forecast_blended_risk along corridor) × distance_km`,
  composite `= 100·exp(−κ·risk_km)` with κ=0.35 (risk_km 0.64→80 ·
  1.23→65 · 1.98→50 · 3.0→35). The winner is the highest-composite
  feasible cell (depart ≥ now); ties broken by lower risk-km, then higher
  min-safety, then shorter ETA. **Comparisons** name three baselines —
  *depart-now*, *earliest arrival*, *latest arrival* — and quote the
  concrete Δrisk-km saved vs each. **UI**: a hero card with the chosen
  depart-time as a big ring (composite-filled, hue by band, with the
  *in 41 min* relative time below), a colour-coded **flavor × arrival
  heatmap** marking the winner with a glow ring and dimming cells whose
  depart-time is already in the past, a **comparison strip** of side-by-side
  cards (winner card glows, baselines show *−2 pts*, *+0.07 risk-km* deltas),
  a **rationale** block of plain-English bullets ("vs Latest arrival
  (18:41→19:00): winner saves 0.07 risk-km along the 9.9 km corridor,
  +2 pts on the composite"), a **runners-up** strip for the next-best two
  cells within 6 pts, and a **pydeck map** overlay of the winning corridor
  in green with runners-up faint. Exports as JSON (`waysafe.tempo.v1`)
  and markdown. Pure-Python, reuses `forecast.HazardForecaster`,
  `routing.plan_forecast_route`, and `safety.point_risk` — Tempo's
  verdict always agrees with the safest-A\* path at the chosen depart.
- **🆕 Refuge — "Get Me to Safety" engine** — the missing *egress* layer
  that answers the only question that matters when something feels wrong
  *right now*: **where do I go in the next five minutes?** The previous
  SOS tab was a placeholder — flip a flag, show the three closest help
  POIs sorted by raw great-circle distance. That ranking is wrong in the
  moments it matters. Refuge ranks every help POI inside the scan radius
  by a deterministic composite **Refuge Score** — *proximity 35% · path
  safety 25% · trust tier 20% · open-now 15% · corridor crowd 5%* — and
  surfaces a bearing-compass hero ("Head **SSW** · police in **178 m**"),
  per-tier arrival scripts (*"walk to triage and tell them you don't feel
  safe"* for hospitals; *"ring the night-bell at the gate"* for fire
  stations), a 5-step **corridor heat-strip** showing path safety along
  the great-circle line to each option (dashed outline = waypoint inside
  a geofenced risk zone), and a country-specific **emergency-card**
  quick-dial (India 100/101/102/1091/1363 · EU 112 · US/CA 911). A
  one-tap **Quiet Beacon** writes a broadcast row keyed to the top refuge
  and produces a ready-to-send SMS payload with a walking Google-Maps
  deeplink — designed for the threat model where a visible panic button
  makes things worse. Pure-stdlib + reuses `safety.point_risk`, so Refuge
  agrees with the safest-A\* router on which corridors are good.
- **Sentinel — Live Cluster Intel** — DBSCAN over haversine groups raw
  incidents into discrete hotspots; each cluster is graded
  Critical / Emerging / Steady / Cooling by **velocity** (recent rate ÷
  historical baseline rate). A global **Risk Pulse** rolls every cluster up
  into one Calm/Watch/Active/Critical state with an always-on **Watch
  banner** on the Map tab. Per-cluster cards show velocity vs the 1.0×
  baseline, a 4-cell stat grid (recent · prior · severity · verified %),
  a category mix bar, a 30-day activity sparkline, and a recommended
  action tailored to the user's distance from the hotspot edge.
- **Multi-Stop Itinerary Planner** — chain N stops into one
  safety-aware day. Order is solved with a 2-opt over the haversine
  distance matrix, every leg is priced by the same risk-aware A*, the
  schedule rolls up into a **Gantt timeline** and the whole plan exports
  to **iCal** (.ics) so it drops straight into Apple/Google/Outlook
  calendars with `geo:` deeplinks at every waypoint. A `±2 h` start-window
  sweep re-plans the entire itinerary at 9 candidate departures and
  surfaces the safest one.
- **Live Trip Companion** — turns a planned route into a live journey
  with proactive alerts and trusted-contact broadcasts. Details below.
- **Authority dashboard** — operational map, category & time-series
  breakdowns, pending-incident queue with verify + broadcast workflow,
  next-24h forecast curve and likely-hotspots panel.
- **Tamper-evident audit** — Merkle-rollup auditor over incident hashes
  (no blockchain required, anchor on-chain later if needed).

---

## 🧭 Travel Advisory — pre-trip brief (Day 31)

The Advisory tab takes one (lat, lon) — your current location, a POI from
the dataset, or a custom point you type in — and produces a single-page,
shareable safety brief. It's the *answer-in-30-seconds* surface for the
four questions every tourist actually asks before a trip:

1. **Is it safe to go right now?** — `All clear / Caution / Elevated / Critical`
2. **Why?** — recent incidents within scan radius, ranked by recency × severity
3. **When would be safer?** — top-3 lowest-risk depart windows in the next 12 h
4. **Where is the nearest help if it goes wrong?** — top-5 ranked help POIs

### Advisory level

```
safety score 80..100  →  All clear   (#10B981)
safety score 60..79   →  Caution     (#FBBF24)
safety score 35..59   →  Elevated    (#F59E0B)
safety score  0..34   →  Critical    (#EF4444)
```

The level is then *force-bumped* if Sentinel sees escalating clusters
overlapping the scan disc:

```
≥ 2 severe clusters (Critical/Emerging + severity_mean ≥ 3.5)  →  Critical
≥ 1 severe cluster but base level == All clear                 →  Elevated
```

Static scoring alone can't see "things are moving"; the bump folds the
*velocity* signal in so the advisory matches what's happening on the
ground rather than what's already happened.

### What the brief contains

- A **hero card** with a conic-gradient score ring, the advisory level
  stripe and a one-line headline tailored to the level.
- Four **KPI tiles**: incidents nearby, live clusters near here, the
  safer depart window, and the nearest help POI.
- A **recent-incidents** list with severity dots, distance, age, status
  (verified / pending) and a short note.
- A **7-day incident trend** sparkline aligned to weekdays.
- **Live clusters near here** — Sentinel pills with edge distance,
  radius and days-since-last.
- **Safer depart windows** — top-3 lowest-risk hours in the next 12 h,
  pulled from the same `forecaster.hotspots(...)` engine the Forecast
  tab uses.
- **Nearest help** — top-5 hospitals / police / clinics / fire / tourist
  help-desks with distance.
- A numbered, prioritised **recommendations** checklist tailored to the
  advisory level, the geofence membership, the cluster mix, and the
  time-of-day.

### Exports

| Format | Use |
|---|---|
| **PDF** (`reportlab`) | colour-stripe header, two-column factor + help layout, incident list with notes, cluster row, recommendations checklist — print or attach |
| **JSON** | stable `waysafe.advisory.v1` schema — diff two briefs, store in a CRM, embed in a chatbot |
| **Markdown** | drop into a WhatsApp / email / Notion page in one paste |

Engine in `advisory.py` (≈540 LOC, pure-stdlib + reuse of every other
project module + `reportlab` for the PDF only). UI render lives in
`theme.render_advisory_brief`.

---

## 🧭 Compass — Destination Showdown (Day 36)

The Advisory answers *"is **this** place safe?"*. But tourists rarely have
one fixed destination — they choose between options. Compass answers the
**comparative** question: *Baga or Anjuna for dinner? Stay in Calangute or
move to Panaji?* It runs every engine over 2–5 candidates **at your depart
time** and returns one ranked verdict.

### Compass score

```
compass = clip( safety_score
                − 16 · forecast_risk_at_depart      (0..1 → up to −16)
                − cluster_penalty ,                  (capped at −20)
                0, 100 )

cluster_penalty = Σ over overlapping clusters  status_weight · (severity_mean / 5)
   status_weight:  Critical 12 · Emerging 6 · Steady 2 · Cooling 0
```

The safety score is a static snapshot. The **forecast term** prices *when*
you're going (a calm beach at 3 PM is not the same beach at 2 AM). The
**cluster term** folds in Sentinel's *velocity* — an escalating hotspot
drags a destination down even when its historical score looks fine. The
advisory level shown per card uses the same thresholds (and the same
"escalating clusters force-bump" rule) as the Advisory tab, so the two
surfaces never disagree.

### What the showdown contains

- A **verdict hero** — the winner's Compass ring, the headline
  (`clear safe pick` / `edges it` / `just shades it` / `neck-and-neck`
  scaled by margin), the *deciding factor* ("wins mainly on nearest
  help"), and a margin badge.
- A **podium** of ranked cards — gold/silver/bronze rank badge, advisory
  pill, a Compass-score bar coloured red→amber→green, and three mini-stats
  (incidents nearby · nearest help km · depart-hour forecast %).
- A heat-mapped **comparison matrix** — destinations as columns, factors
  as rows (Compass score, Safety score, Forecast risk, Incidents nearby,
  Nearest help, Live clusters). Every cell is coloured by *goodness*
  (greener = safer) so the trade-offs read at a glance, with the winner's
  column highlighted.
- A **"why each destination scored that way"** drill-down with the raw
  safety factor breakdown and the safer hour to visit *that* spot.

### Exports

| Format | Use |
|---|---|
| **JSON** | stable `waysafe.compass.v1` schema — full per-destination breakdown + verdict |
| **Markdown** | a verdict + leaderboard table + per-destination notes, one paste into WhatsApp / email / Notion |

Engine in `compass.py` (≈460 LOC, pure-stdlib + reuse of `safety`,
`forecast`, and `sentinel`). UI render lives in `theme.render_compass`.

---

## 🛏️ StaySafe — Accommodation Safety Picker (Day 41)

Compass and StaySafe are the same shape — pick candidates, get a podium
+ a heat-mapped matrix — but the *physics* is different. A destination
visit is a single point in time; a stay is **16+ hours every day** at
the same address, so the score has to be time-of-stay weighted.

The StaySafe tab takes a multiselect over a curated 15-stay Goa preset
(hotels, resorts, hostels, homestays — `data/stays.csv`), takes any
number of custom (name, lat, lon, kind) rows you add, asks for your
**check-in date/time**, **nights**, and **traveller profile**, and
returns a ranked verdict.

### Six dimensions, weight-aware

Each candidate is scored along six 0..1 sub-dimensions; the
composite is the weighted sum × 100. The window terms are computed by
blending the **temporal forecast** (`forecaster.risk_at`) with the
**static physics** (`safety.point_risk`) at 45 / 55 so a stay that's
surrounded by recent verified incidents is *always* downgraded even
if the forecaster has no late-night history for that cell.

| Dim | What it measures | Default w | Why |
|---|---|---:|---|
| `sleep` | mean risk 22:00 → 06:00 on check-in date | **0.30** | Largest exposure window |
| `evening` | mean risk 19:00 → 22:00 | 0.20 | Walking back from dinner |
| `morning` | mean risk 06:00 → 09:00 | 0.10 | Stepping out fresh |
| `walkability` | mean of (hospital / police / clinic) walk-distance goodness, ceiling 4 / 2 / 1.5 km, gracefully degrades to 2-of-3 when the dataset has no clinic | 0.18 | "How far is help if it goes wrong?" |
| `quiet` | inverse Sentinel cluster pressure within **0.8 km**, with night-active clusters (peak hour ∈ [20..3]) carrying a 1.6× multiplier | 0.12 | Loud-at-night hotspots can't hide |
| `reach` | U-shaped score around the trip's centre of gravity (mean of the candidates) — sweet spot 1.5 km, full penalty under 0.2 km or beyond 6 km | 0.10 | Not too isolated, not crowded |

If the stay sits inside a geofenced **risk zone**, the composite is
floored to Elevated (score ≤ 59) regardless of the per-window math —
the static safety reflects this but the composite is forecast-heavy,
so we force the floor.

### Traveller profiles re-balance the weights

| Profile | sleep | evening | morning | walk | quiet | reach |
|---|---:|---:|---:|---:|---:|---:|
| Solo traveller | 0.32 | 0.24 | 0.08 | 0.18 | 0.10 | 0.08 |
| Couple | 0.30 | 0.20 | 0.10 | 0.18 | 0.12 | 0.10 |
| Family with kids | 0.28 | 0.18 | 0.10 | **0.22** | **0.16** | 0.06 |
| Business / solo F | **0.34** | 0.22 | 0.10 | 0.18 | 0.10 | 0.06 |

### Verdict surface

```
Recommend Vivanta Goa Panaji — 14 pts clear of Lemon Tree Amarante Candolim.
Vivanta Goa Panaji wins mainly on walk to help.
```

The render stack includes:

- **Hero card** with the winner's 0–100 ring, level chip, profile chip,
  check-in / nights / "N stays compared" meta, and a `+pts ahead` margin.
- **Podium row** of stay cards — rank chip, kind chip, level chip, score
  bar, sleep / evening / morning tri-cell mini-stats, a **24-hour risk
  sparkline** (one bar per hour, hue and height encode risk), the
  headline blurb and a one-line *why pick* rationale tailored to the
  actual numbers (e.g. *"Hospital 1.2 km away; calm sleep window."*).
- **Walk-to-help** breakdown for the winner: three cards (hospital /
  police / clinic) with name, distance + walk-time at 4.8 km/h, and a
  goodness bar.
- **Heat-mapped factor matrix** — destinations as columns, factors as
  rows, every cell hue-coded green↔red by that factor's goodness, with
  a sub-text inside each cell showing the **weighted points
  contribution** to the composite so users can see *which* dimension is
  driving the score, not just that it does.
- A **per-stay text breakdown** in an expander.
- **JSON** (`waysafe.staysafe.v1`) and **markdown** exports.

Engine in `stays.py` (≈580 LOC, pure-stdlib + reuse of `safety` and
`forecast`). UI render in `theme.render_staysafe`. Preset data in
`data/stays.csv` (15 Goa stays).

---

## 🆘 Refuge — "Get Me to Safety" engine (Day 46)

Every other WaySafe surface is a *planning* surface. Refuge is the
*egress* surface — the one that fires when a tourist's plan has already
broken. The pre-existing **SOS** tab in the app was a placeholder: it
flipped a `sos_active` flag and listed the three closest help POIs by raw
great-circle distance. That ranking is *wrong* in the only moments it
matters:

- A hospital 400 m away through an unlit, geofenced corridor is **worse**
  than a 24/7 store 600 m away on a busy main road.
- A fire station that's gated at midnight is **worse** than a police
  chowki 200 m further that's actually staffed.
- A hotel front desk is a refuge **only** if it's 24/7-attended.
- Trust tiers exist: police > hospital > embassy > fire > tourist help
  desk > 24/7 retail > hotel front desk > 24/7 petrol pump.

Refuge replaces the broken ranking with a deterministic composite **0–100
Refuge Score**:

```
refuge = 100 · ( 0.35 · proximity
               + 0.25 · path_safety
               + 0.20 · trust_tier
               + 0.15 · open_confidence
               + 0.05 · crowd_proxy )
```

| Factor | What it measures | Why it matters |
|---|---|---|
| `proximity` | linear: 1.0 at 0 km → 0.0 at `max_radius_km` | The cheapest fix first — closer is always better, all else equal |
| `path_safety` | mean of `1 − safety.point_risk` across **5 evenly-spaced waypoints** on the great-circle line from you to the candidate | Reuses the exact physics the safest-A\* router uses, so Refuge agrees with the route planner on which corridors are good |
| `trust_tier` | institutional weight, police 1.00 → 24/7 petrol 0.50 | A police station is intrinsically a stronger refuge than a 24/7 store even at the same distance |
| `open_confidence` | 1.0 for 24/7 tiers (police, hospital ER, fire, 24/7 store, 24/7 petrol). Tourist help-desks & clinics degrade to 0.25 outside `open_window`; hotel front desks hold 0.85 at night | Refuges you can't enter aren't refuges |
| `crowd_proxy` | 1.0 if any non-help POI sits within 0.5 km of the corridor midpoint, else 0.0 | A rough proxy for *populated, well-lit main road* vs *dark lane* |

### Tiers

| Key | Weight | 24/7? | Arrival script |
|---|---:|---:|---|
| `police` | **1.00** | ✓ | "Walk in. Ask for the duty officer. Show this screen for your location & beacon ID." |
| `embassy` | 0.95 | ✗ (09–18) | "Show passport at the security booth. After-hours: ring the consular night line." |
| `hospital` | 0.92 | ✓ | "Walk to Emergency / Casualty. Tell triage you don't feel safe — they will hold you in waiting." |
| `fire` | 0.85 | ✓ | "Ring the night-bell at the gate. Crews are bunked on-site — someone always answers." |
| `tourist_help_desk` | 0.78 | ✗ (08–21) | "Hand over your passport copy. They have direct tourist-police hotlines." |
| `clinic` | 0.62 | ✗ (08–22) | "Reception desk. Most clinics will let you wait inside until conditions change." |
| `allnight_store` | 0.62 | ✓ | "Walk in, buy something cheap, sit by the counter. Ask the cashier to call a cab." |
| `hotel` | 0.55 | ✓ (front desk) | "Tell the night manager you need sanctuary. Show a booking on your phone if you have one." |
| `petrol_24h` | 0.50 | ✓ | "Walk to the attendant booth. Ask to wait while you call someone." |

### Refuge bands

```
refuge 72..100  →  Strong refuge   (#10B981)
refuge 55..72   →  Viable refuge   (#FBBF24)
refuge 35..55   →  Last resort     (#F59E0B)
refuge  0..35   →  Not a refuge    (#EF4444)
```

### What the Refuge tab surfaces

- **Bearing-compass hero** — a 168 px conic ring whose stroke colour
  encodes the top refuge's band and a centred arrow rotated to the
  initial great-circle bearing from you to the top refuge ("↑ SSW · 178°
  · 98/100"). Headline reads as a one-liner you can act on without
  reading the rest of the page: *"Head SSW · police station in 178 m
  (2 min on foot)."*
- **Local-spot pill** in the hero — your *current location's* safety
  score on the right edge of the card. If your spot is **Danger** or
  **High Risk**, the advisory line escalates to *"You're standing in a
  high-risk zone (score 46/100) — move now."*
- **Podium of up to 8 options**, each card stamped with:
  - Tier icon + label, name, refuge score, band chip, score bar.
  - Three mini-stats: distance (m), walk-time (min @ 5 km/h), heading
    (cardinal label like "ENE").
  - **5-step corridor heat-strip** — one bar per waypoint, hue-coded
    from `1 − point_risk`, with a *dashed red outline* on any waypoint
    that falls inside a geofenced risk zone. This is the rare UI element
    that lets a user *see* whether the path from here to there cuts
    through a bad area.
  - Per-tier **arrival script** (one line, italic) so the user knows
    what to do the moment they walk in.
  - Up to 3 notes: *"corridor clips 1 risk-zone waypoint"*, *"quiet
    corridor — no other POIs near midpoint; walk briskly"*, *"clinic
    normally closes by 22:00 — expect a locked main door, ring the
    night-bell or call before walking up"*, etc.
- **Heat-mapped factor matrix** — options as columns, factors as rows,
  every cell hue-coded by goodness so the trade-off is visible at a
  glance (the closest option that has the worst path? the bright cell
  tells you). Per-row weight chip surfaces the composite weights.
- **Country emergency card** — pre-localised quick-dial. Selection is
  by lat/lon: India (6–37° N, 68–98° E) → 100 / 101 / 102 / 1091 / 1363
  / 108 with a note that 112 works as the unified emergency number EU
  → 112. US/Canada → 911 + poison control + 988. Fallback → 112/911.
  Renders even in the fallback case (no POI in radius) — phone numbers
  always work.
- **Quiet Beacon** — a ready-to-copy SMS payload string and a **walking
  Google Maps deeplink** to the top refuge. A second button writes a
  broadcast row keyed to the top refuge into `data/broadcasts.csv` (or
  the offline outbox), reusing the existing Companion broadcast
  contract so trusted contacts get a ping with the refuge target.
  Designed for the threat model where a *visible* panic button makes
  things worse — no audio, no flashing.

### Fallback (no POI in radius)

If `find_refuge` returns zero candidates, the engine still:

1. Renders the user's own safety score and a single-line advisory
   ("No registered help POI within scan radius. Use the emergency card
   below. Move toward main-road traffic until you find lit, populated
   space.")
2. Renders the country emergency card — phone numbers don't depend on
   POI density.

### Data additions

`data/poi.csv` now ships 32 POIs spanning every Refuge tier — hospitals,
clinics, police stations & chowkis, fire stations & outposts, tourist
help desks, 24/7 supermarkets and 24/7 petrol pumps — across Panaji,
Calangute, Candolim, Anjuna, Vagator, Mapusa and Margao. This is what
makes the tier-diversity in the ranking visible: the top-5 at Calangute
on a Saturday night reads *police → fire → 24/7 store → 24/7 petrol →
(closed) tourist office*, not five hospitals in different directions.

Engine in `refuge.py` (≈540 LOC, pure-stdlib + reuse of `safety.point_risk`
and `utils.haversine_km`). UI render in `theme.render_refuge`. Test the
hour-aware open-confidence by un-checking *"Use current hour"* and
sliding to 23:00 — the tourist help-desk and clinic drop out of the
podium.

---

## 📼 Echo — Post-Trip Debrief & Counterfactual (Day 66)

WaySafe up to Day 65 is *forward-looking*. **Pulse** opens the day,
**Tempo** picks the depart-minute, **Plan Route** prices the corridor,
and **Live Trip** streams alerts during the journey. Once the trip
ends, the state was dropped into Trip Log as a flat row and the page
turned — no surface asked **"how did it actually go?"**

Echo is the *retrospective* lens that closes the temporal loop:

| Surface       | Lens               | Question it answers                       |
|---------------|--------------------|-------------------------------------------|
| Pulse         | morning            | What changed since yesterday?             |
| Tempo         | pre-trip           | When should I leave?                      |
| Plan Route    | pre-trip           | How do I get there?                       |
| Live Trip     | during             | What's happening right now?               |
| **Echo**      | **post-trip**      | **How did the journey actually go?**      |

### Composite trip score

A single 0–100 composite with the same band ladder Tempo uses
(All-clear / Caution / Elevated / High Risk / Danger), composed from
four weighted factors so the surface and the engine never disagree on
a band name:

```
trip_score = 0.35 · realized_avg_safety       # mean(100·(1−heartbeat.risk))
           + 0.25 · exposure_score            # 100·exp(−0.35·risk_km)
           + 0.25 · event_score               # clip(100 − Σ penalties)
           + 0.15 · fence_score               # 100·(1 − km_inside_fence/total_km)

event_score penalties:
  USER_SOS    −40   AUTO_SOS    −30
  critical    −10   warn         −4
```

Weights are tuned so the canonical Aguada → Baga safest route at
22:00 lands at ~69 (Caution / mood Rough — late-night fence dwell),
the same route at 16:00 lands at ~88 (All-clear / Smooth), and a
fastest run that triggers an auto-SOS lands ~32 (Danger / Critical).

### Mood ladder

First-match wins, top-to-bottom:

```
Critical   user_sos OR auto_sos OR trip_score < 45 OR n_critical ≥ 2
Rough      trip_score < 60 OR n_warn ≥ 3 OR n_critical ≥ 1
Watch      trip_score < 75 OR n_warn ≥ 1
Smooth     else
```

The mood is the headline glyph on the hero card — `🟢 Smooth` /
`🟡 Watch` / `🟠 Rough` / `🔴 Critical` — so the family-share
screenshot reads correctly at a glance.

### Realised corridor heat strip

Echo paints the journey's actual corridor — from `trip.heartbeats`
when a live trip was simulated, or from an evenly-spaced sample of
the planned coords priced at `safety.point_risk(now=depart_at)` as a
fallback. Per-km risk colours the strip greener / amber / rose, and a
diagonal hatch overlay flags any segment inside a geofenced risk
polygon. Hover shows the exact (km, risk, geofence?) tuple.

### Counterfactual card pack

For the same `(origin, dest, depart_at)` Echo re-plans:

| Card             | Engine                                       | Delta quoted vs actual                              |
|------------------|----------------------------------------------|-----------------------------------------------------|
| `actual`         | the heartbeat trace                           | baseline                                            |
| `fastest`        | `routing.plan_fastest_route` (α=0)           | trip-score / risk-km / ETA / distance / min-safety  |
| `safest`         | `routing.plan_safest_route` (α=4.5)          | trip-score / risk-km / ETA / distance / min-safety  |
| `forecast-safest`| `routing.plan_forecast_route` at `depart_at` | trip-score / risk-km / ETA / distance / min-safety  |

The **strongest alternative** is highlighted on the card grid. When
the actual trip already beats every alternative, Echo says so
("you took the safest available slot, no upgrade possible at that
depart").

### Alert calibration

The Live Trip Companion fires `risk_ahead` alerts when the 1.5-km
look-ahead crosses 0.45. Echo grades those predictions against the
heartbeat trace that followed:

- **True-positive** — `risk_ahead` fired and within 90 s the corridor
  actually crossed risk ≥ 0.45.
- **False-alarm** — `risk_ahead` fired but the next 90 s stayed below
  0.32 (the hysteresis recovery floor) — never reached the predicted
  threat.
- **Miss** — a heartbeat with risk ≥ 0.45 that had no upstream
  `risk_ahead` within the prior 120 s.

A Brier-style **sharpness score** (mean (predicted − actual)² across
heartbeats) bands the calibration:

```
< 0.06   Sharp     · system called it right almost every time
< 0.12   OK
< 0.20   Noisy     · over-warns
else     Off
```

An outcome-aware override promotes the band to **Sharp** when every
alert resolved into a true-positive *and* nothing slipped past
unwarned — so a single alert that persisted across multiple
heartbeats (high Brier) but ultimately matched a real event isn't
labelled "Off" just because of the persistence artefact.

### Lessons checklist

A deterministic, first-match-wins ladder of natural-language bullets
keyed to the report's own numbers. Each bullet names the WaySafe tab
the analyst should open next so the debrief deep-links into the rest
of the surface:

- `🆘 You triggered the manual SOS — open Alerts for the dispatch log.`
- `🛡 The safest route at the same depart would have been +12 pts (saving 0.30 risk-km) at +10 min. Open Plan Route and try safest next time.`
- `🚷 4 min (35%) inside geofenced risk zones. Tempo will surface a depart-time slot that threads around the corridor.`
- `⚠️ 2 critical alerts fired. Sentinel may already be tracking the cluster behind them — open Sentinel to confirm.`
- `📉 Realised safety came in −12 pts under the plan — the static score under-priced this corridor at this depart-time.`
- `🔧 Risk-ahead alerts over-warned (3 false alarms). Tighten RISK_AHEAD_THRESHOLD.`
- `📨 3 broadcasts dispatched to your trusted contacts.`

### Exports

| Format       | Use                                                                 |
|--------------|---------------------------------------------------------------------|
| **JSON**     | stable `waysafe.echo.v1` schema — full corridor + timeline + scenarios + calibration |
| **Markdown** | a paste-able trip-journal entry (~3 KB) for WhatsApp / email / Notion |

Engine in `echo.py` (~750 LOC, pure-stdlib + reuse of `safety`,
`routing`, `companion`, and optionally `forecast`). UI render lives in
`theme.render_echo`. Lives at `tabs[17]` next to Trip Log — Trip Log
lists *what happened*, Echo explains *why it scored what it scored*.

---

## 🔎 Prism — Persona-Aware Risk Lens (Day 71)

WaySafe up to Day 70 scores the corridor for the *average* traveller —
the same 78/100 for everyone. That is the single biggest blind spot in
the product. A corridor that reads *Caution* for two business travellers
on a Wednesday afternoon reads *High Risk* for a solo woman at 22:00 and
*Danger* for a family with two under-fives. **Same physics, same
incidents, same geofence — different context, different verdict.** Prism
is the *persona lens* that fixes this: it re-prices every watched point
through one of six preset traveller personas without introducing new
measurements — the same factor ledger `safety.py` already emits is
re-weighted under the chosen persona.

### Six presets

| Persona                           | Icon | Route α | Broadcast | Advisory | Notable knobs                                                            |
|-----------------------------------|------|--------:|----------:|---------:|--------------------------------------------------------------------------|
| Solo woman traveller              | ♀    |    6.0 |    20 min | **+1 rung** | late-night ×2.10 · geofence ×1.35 · help-POI ×1.30 · off-hour 22-05 penalised |
| Family with children              | 👨‍👩‍👧 |    7.5 |    15 min | **+1 rung** | help-POI ×1.40 · accident ×1.30 · remote-help penalty 9 pts >2.5 km      |
| Senior / mobility-conscious       | 🧓   |    6.5 |    25 min | **+1 rung** | reach short (2 km) · off-hour 19-07 penalised · route bias safest         |
| Business / punctual               | 💼   |    3.0 |    45 min |         — | fastest-first α · minimal remote-help penalty                            |
| Adventure / solo                  | 🎒   |    3.0 |    20 min |         — | landslide/flood ×1.30 · **broadcast tightens** at remote distance         |
| Backpacker / student group        | 🧑‍🤝‍🧑 |    3.5 |    60 min |         — | crowd = safety · bands loosened by ~2 pts per rung                        |

### Physics — how the lens actually re-prices a point

`compute_persona_lens(...)` rebuilds `safety.compute_safety`'s factor
ledger under the persona:

```
persona_factor.impact = base_factor.impact × persona_multiplier(factor.kind)
persona_penalty       = Σ persona_factor.impact (unsigned)
                      + remote_penalty  if nearest_help_km > persona.remote_help_km
                      + off_hour_penalty if depart_hour ∉ persona.preferred_hours
persona_score         = clip(100 − persona_penalty, 0, 100)
persona_band          = band(persona_score, persona.band_thresholds)   # tightened / loosened ladder
```

`geofence_mult`, `incident_mult`, `late_night_mult`, `help_poi_mult` are
the four factor-level multipliers. `severity_bumps` layers on category
bumps (family × 1.30 on accidents, adventure × 1.30 on landslides).
The `remote_penalty` fires when the nearest help POI is beyond the
persona's tolerance (senior: 2 km, family: 2.5 km, adventure: 3.5 km).
The `off_hour_penalty` fires when the depart hour sits outside the
persona's `preferred_hours` set. Nothing new is measured — the lens
consumes the same tables (`incidents`, `pois`, `geofences`) every other
surface already loads.

### Cross-persona matrix

`compute_persona_matrix(...)` scores every watched point under **every**
persona side by side, so the analyst can see at a glance *who this
corridor works for*. The Prism tab renders it as a heat-coloured table
with a bottom-row watch-list average per persona and best/worst captions:

```
Point               │ Base │ ♀ SoloW │ 👨‍👩‍👧 Family │ 🧓 Senior │ 💼 Biz │ 🎒 Adv │ 🧑‍🤝‍🧑 Group │
Aguada Cliffs       │  71  │   43    │      54     │    43   │   66  │   71  │      69     │
Baga Beach          │  80  │   62    │      65     │    62   │   77  │   80  │      79     │
Panjim              │  84  │   74    │      70     │    74   │   80  │   84  │      82     │
────────────────────┼──────┼─────────┼─────────────┼─────────┼───────┼───────┼─────────────┤
Watch-list avg      │  78  │   60    │      63     │    60   │   74  │   78  │      76     │
```

### Lessons — persona-tuned, deep-linking

Each lesson is a first-match-wins bullet keyed to *this persona's*
report:

- `🔴 3 point(s) drop to Danger under the Solo woman lens — reconsider the itinerary or wait for the advisory to clear.`
- `📉 3 points read ≥8 pts lower than the base traveller — the corridor is more sensitive to who is walking it than the raw score suggests.`
- `🚑 2 point(s) are outside the 2.5 km help-POI ring — pre-flag the nearest hospital before leaving.`
- `⏱ You're outside the persona's preferred depart window (hours 07-19). Open Tempo to sweep for a safer slot.`
- `🛡 This persona favours safest over fastest — Plan Route α = 6.0 (base is 4.5).`
- `📡 Broadcast cadence recommendation: every 20 min — set it in Live Trip Companion so Beacon receives regular pings.`
- `⚠️ Advisory forced +1 rung for this persona — the base level would understate the risk for you.`

### Checklist

Every persona ships a deterministic packing / prep checklist:

- **Solo woman:** *Share live location with 2+ trusted contacts · Screenshot the two nearest police POIs · Set 20-min broadcast cadence · Avoid depart 22:00-05:00 unless corridor ≥85 · Carry a whistle · Note the nearest 24/7 tourist help desk on arrival.*
- **Family with kids:** *Pre-plan two paediatric-capable hospitals · Pack ORS + thermometer + child paracetamol · Route via safest (α ≥ 7.5) · 15-min broadcast · Book stays scored StaySafe ≥80 with a 24/7 desk · Skip depart 21:00-06:00 unless corridor Safe.*
- **Adventure / solo:** *Download offline map tiles · 20-min broadcast (remote = help is slower) · Carry first-aid + headlamp + water + whistle + offline map · Register itinerary with Beacon · Landslide/flood severity bumped 30% — respect Sentinel escalations.*

### Exports

| Format       | Use                                                                             |
|--------------|---------------------------------------------------------------------------------|
| **JSON**     | stable `waysafe.prism.v1` schema — persona, per-point lens, factor ledger, extras, aggregate, profile knobs, lessons, checklist |
| **Markdown** | a paste-able persona brief (~2 KB) — table of points, lessons, checklist boxes — for family / duty-of-care share |

Engine in `prism.py` (~700 LOC, pure-stdlib + reuse of
`safety.compute_safety` and `utils.haversine_km`). UI render lives in
`theme.render_prism`. Lives at `tabs[18]` next to Echo — Echo debriefs
*what happened*, Prism reframes *how the day would feel for someone
else*.

---

## 🛟 Beacon — Group Safety Coordinator (Day 61)

Every other WaySafe surface treats the traveller as a single point. **Beacon
is the first surface that thinks in terms of a group** — a family, a student
trip, a business team, a tour party of 2–6 people who have temporarily split
up and need to regroup *safely* (not just *somewhere*). Beacon answers three
questions a single-point engine can't:

1. **How is the group as a whole doing right now?** Not just the worst
   member, not just the average — a composite that penalises *spread*
   (a group whose members are 4 km apart is materially less coordinated
   than the same members 200 m apart, even at identical individual scores).
2. **Where should we meet?** Not the centroid (that's a geometric trick
   that ignores risk) and not the nearest help POI (that's only safe if
   the *paths* to it are safe). Beacon evaluates four candidate sources
   and ranks them by a four-factor blend.
3. **What's the per-member plan?** For the chosen meet-point we draw a
   rendezvous **corridor** from each member, sample 8 waypoints, price
   each by `point_risk`, and surface per-member alerts — who's in danger,
   who's most isolated, whose corridor crosses a geofence.

### How it composes

| Stage | Formula | Notes |
|---|---|---|
| Per-member score | `compute_safety(lat, lon, …)` | Same physics as the rest of WaySafe. |
| Per-member isolation | `min_{j ≠ i} haversine(i, j)` | Surfaced as a chip on every member card. |
| Group spread | `max_{i, j} haversine(i, j)` | The classic "fragmentation" proxy. |
| Spread penalty | `0.0` if ≤ 0.8 km, `1.0` if ≥ 3.8 km (linear) | Tunable in `beacon.SPREAD_FREE_KM` / `SPREAD_FULL_KM`. |
| **Group score** | `0.50·min_member + 0.30·kind-weighted_mean + 0.20·(100·(1 − spread_penalty))` | Weighted mean uses `KIND_WEIGHT` (`minor`=1.25, `elder`=1.20, `guide`=0.90, others=1.00). |
| **Group band** | `Safe / Caution / High Risk / Danger` from group score | Same `_band` thresholds as `safety.compute_safety`. |
| **Mood** ladder | first match wins, `Critical > Active > Watch > Calm` | See rules below. |

### Meet-point candidate sources

| Source | How many | What it adds |
|---|---|---|
| `centroid` | 1 | The geometric "fair" pick — useful when the group is loosely scattered. |
| `help_poi` | top-5 within 4 km of centroid | Institutional refuges (police, hospital, fire, clinic, tourist help-desk) ranked by raw `compute_safety` score so we don't waste a slot on a gated hospital next to a midnight roadblock. |
| `safe_pocket` | top-3 from a 5×5 grid centred on the centroid | Catches off-beat safe corners that aren't near any institutional refuge. |
| `stable_member` | 0–N | A member who's already in a Safe band becomes a candidate (`"Stay with X"`) — sometimes the best move is to **not** make everyone walk. |

### Meet-point score

```
score = 100 · (
    0.40 · safety_at_point/100
  + 0.25 · (1 − max_path_risk)        # the chain is only as strong as
                                       # its riskiest member-walk
  + 0.20 · (1 − min(1, max_walk / 4 km))   # slowest member dominates a
                                            # real-world rendezvous
  + 0.15 · (1 − min(1, sum_walk / (4 km · n))) # load-shedding bonus
)
```

`safety_at_point` is `compute_safety` at the candidate. `max_path_risk` is
the worst `point_risk` across 5 waypoints sampled along the great-circle
line from *every* member to the candidate. `max_walk` is the haversine
distance of the slowest member; `sum_walk` of everyone combined.

### Mood ladder (first-match-wins)

- **Critical** — any member in `Danger`, **or** group score < 35, **or**
  the chosen meet-point's worst corridor risk ≥ 0.65.
- **Active** — any member in `High Risk`, **or** group score < 60,
  **or** group spread > 2.5 km.
- **Watch** — any member in `Caution`, **or** group score < 80, **or**
  group spread > 1.2 km.
- **Calm** — otherwise.

### Biggest concern

The member that maximises:
`band_weight + max(0, isolation_km − 2.5) · 10 + max(0, 70 − score) · 0.4 + 8·(kind ∈ {minor, elder})`
where `band_weight ∈ {Danger:60, High Risk:40, Caution:20, Safe:0}`.

### Rendezvous corridors

For the chosen meet-point we sample **8 waypoints** from each member's
position to the meet-point (linear interpolation — at Goa-scale corridors
≤ 4 km, this matches the great-circle line to within ~1 m), price each by
`safety.point_risk`, and emit a `Corridor` with `mean_risk`, `peak_risk`,
distance, and ETA at a `4.5 km/h` walking pace. Corridors with peak risk
≥ `0.55` get a *risky* flag, which feeds the alerts panel and the map's
risk-graded `PathLayer` (blue / amber / rose).

### What you see

- **Hero** — group ring (mood-tinted hue, conic gradient, breathing animation)
  with the mood eyebrow + group score + group band; headline ("Critical ·
  Sister (minor) needs immediate help — group score 53 (High Risk)"); a
  *biggest concern* card on the right with the member glyph, band pill, and
  isolation + nearest-help summary.
- **Four-tile strip** — Group band · Group spread (km, hue-ramped) · Mood
  (+ alert count + candidate count) · Meet at (chosen label + slowest-member
  ETA + max walk).
- **Per-member cards** — score ring + kind glyph + label + isolation chip +
  nearest-help chip (hue-ramped) + corridor distance/ETA/risk chips
  (hue-ramped by peak risk) + band chip.
- **Meet-point table** — ranked candidates with the chosen pick highlighted
  green and the secondary highlighted amber. Each row shows source pill,
  composite score, safety at point, max walk, sum walk, worst corridor risk.
- **Group map** (`pydeck`) — members as band-colored `ScatterplotLayer`,
  meet-point as a gold star, corridors as a `PathLayer` painted blue / amber
  / rose by peak risk.
- **Alerts** — severity-banded cards (rose for Danger / High Risk lines,
  amber for isolation / geofence lines, yellow for corridor warnings,
  blue for informational).
- **Plan of action** — numbered checklist that references **Refuge**,
  **Live Trip**, and **Alerts** by name when those are the right
  follow-ups, plus a fallback meet-point line and a re-Beacon cadence
  reminder.
- **Exports** — JSON (`waysafe.beacon.v1`) and Markdown for the squad
  chat / WhatsApp loop.

### Why this matters

A single-point safety engine assumes the traveller *is* the unit of
analysis. The moment two or more people are on the same trip, that
assumption breaks: the question is no longer *"am I safe?"* but *"are
**we** safe, and what do we do *together* about it?"*. Beacon closes
that gap with the same composer DNA as Pulse (Day 56), SynapseOS Pulse
(Day 59), and TITAN Pulse (Day 60) — every number on the screen comes
from an engine that already shipped; the **group lens** is the new
thing.

---

## 💓 Pulse — Today's Outlook (Day 56)

Every WaySafe surface up to Day 55 is a *forward-looking* planner —
Compass picks *where* to go, StaySafe picks *where to sleep*, Plan Route
picks *how* to get there, Tempo picks *when* to leave, Refuge picks
*where to flee*. None of them answer the question a traveller asks the
*moment they wake up*:

> "What's different in my day than it was 24 hours ago, and what
>  should I do about it before lunch?"

Pulse is that surface. It treats your day as a small portfolio of
**watched points** — typically your stay plus 1–3 planned destinations —
and re-runs every WaySafe engine for each point at **`now`** *and* at
**`now − 24 h`**, then ranks the resulting deltas into a single one-page
brief. Pulse adds **zero new physics**; every number on the screen comes
from an engine that already shipped. The *new* thing it brings is the
**temporal-delta lens** — the change-since-yesterday signal that makes a
daily brief actually worth opening.

### What gets re-run per watched point

| Engine | What Pulse asks it twice | New signal |
|---|---|---|
| `safety.compute_safety` | score at `now` (full incident set) **and** at `now − 24 h` (filter out incidents created after the cutoff) | signed Δscore + band-shift flag |
| `forecast.HazardForecaster.risk_curve` | 24-h curve for **today's** DOW + 24-h curve for **yesterday's** DOW | curve diff (mini ribbon per point) |
| `sentinel.cluster_incidents` | the cluster set is computed once globally — Pulse picks the ones whose halo edge sits within **1.5 km** of the watched point | per-point cluster pings, escalating-first |
| `refuge.find_refuge` | top option band & distance for the stay | "refuge readiness" tile |

### How the day-level summary is built

```
joint_curve[h]            = max_p forecast.risk(p, today, h)
best_outdoor_window       = argmin over h of mean(joint_curve[h : h+3])
worst_outdoor_window      = argmax over h of mean(joint_curve[h : h+3])
overall_band              = worst band across watched-point bands
overall_mood              = Critical / Active / Watch / Calm
                            (rules below — first match wins)
```

**Mood rules** (first match wins, so the worst signal sets the tone):

- **Critical** — any watched point Danger, or any intersecting cluster Critical.
- **Active**   — any watched point High Risk, or any cluster Emerging, or
  ≥ 2 watched points slipped ≥ 10 pts in 24 h.
- **Watch**    — any Caution band, or any point dropped ≥ 5 pts.
- **Calm**     — otherwise.

**Biggest mover** is the watched point that maximises a *signal* score:
`|Δscore| · 1.0  +  new_incidents_24h · 4.0  +  Σ_escalating-clusters (6 + 2·(velocity−1))  +  6·band-shift  +  4·(refuge band ∈ {High Risk, Danger})`.

### What you see

- A **hero card** — left ring shows the mean watched-point score, mood
  pill, mood-tinted glow. Headline is one sentence ("Critical morning ·
  Baga beach down 21 pts · best window 03:00–06:00"). Right card calls
  out the biggest mover with signed Δscore and a band arrow
  (Caution → High Risk).
- A **four-tile strip**: overall band · best 3-h outdoor window · total
  new incidents within 1 km in the last 24 h · refuge readiness at the
  stay (band + nearest POI + distance).
- A **24-hour joint risk ribbon** — one row of 24 cells coloured by
  `joint_curve(h)`, with the best window outlined in green, the worst
  outlined in red, and a blue line marking the current hour. Past
  hours dim to 35% opacity.
- A **per-watched-point card** — score ring, kind chip (stay /
  destination / custom), band, Δ-chip ("▼ −21 pts vs 24h ago"), cluster
  pings (escalating ones go red), a band-shift chip when the band moved,
  a plain-English changes block, a compact today-curve mini-ribbon, and
  a side panel with the point's own best 3-h window and nearest refuge.
- A **Sentinel intersections** list — de-duped across watched points,
  closest-first within each escalation tier, escalating-first overall.
- A ranked **"what changed since yesterday"** list — every per-snapshot
  change line sorted by signal magnitude so the biggest-mover's lines
  float to the top.
- A prioritised **plan-of-day** checklist that references *Tempo* and
  *Map* by name when those are the right follow-ups
  ("Re-plan any leg through Cluster #1 — pick a corridor ≥ 1.5 km away
  and prefer the Tempo winner over a now-departure.").
- **Exports** — JSON (`waysafe.pulse.v1`) and markdown for the WhatsApp
  / email family-update loop.

### Why this matters

A planner suite that only ever computes "what is" leaves the traveller
to track "what changed" in their head. Pulse closes that loop. On a calm
day it says so in one line and lets the user move on; on a day where a
Sentinel cluster has crossed Critical velocity overnight, it surfaces
the exact watched-point that touches it, names the cluster, quotes the
edge distance, and tells the user which other WaySafe tab to open next.
This is the surface a traveller opens *first* — which is why it now lives
at `tabs[0]`.

Pure-Python, zero new deps. Pulse is the first WaySafe surface that
*has no engine of its own* — it's a composer. That's the point.

---

## ⏱ Tempo — Departure-Window Optimizer (Day 51)

Every other surface in WaySafe answers a *spatial* question — where to
go, where to sleep, how to get there, where to flee. The most common
real-world planning question is *temporal*:

> "I want to be at the destination between 17:00 and 19:00 today —
>  when should I leave, and which route flavor should I take?"

The forecaster has `find_best_window` (pointwise sweep around one cell)
and the router has `find_best_departure` (sweep one alpha around one
depart-time). Neither models the corridor; neither sweeps route flavors;
neither anchors the search to a *target arrival window* with feasibility
constraints. Tempo is the optimisation + UX layer that does.

### Physics

For each `(arrival_t, alpha)` in the grid:

```
eta_alpha = baseline ETA for that alpha (probed once at window midpoint)
depart_t  = arrival_t − eta_alpha
route     = plan_forecast_route(origin, dest, forecaster, depart_t, alpha)
risk_km   = mean(forecast_blended_risk along corridor) × distance_km
composite = 100 × exp(−κ · risk_km)        # κ = 0.35
band      = All-clear ≥80 · Caution 65 · Elevated 50 · High Risk 35 · Danger <35
```

`risk_km` is the integrated exposure the traveller *actually* absorbs on
the corridor at that time — it folds in distance, hour-conditional
forecast, geofences and live-incident proximity into one number. The
exponential keeps the curve gentle for small differences (so a 0.1 risk-km
gap doesn't flip the band) and steep for big ones.

Calibration check:

| `risk_km` | composite | band      |
|----------:|----------:|:----------|
| 0.00      | 100       | All-clear |
| 0.64      |  80       | All-clear |
| 1.23      |  65       | Caution   |
| 1.98      |  50       | Elevated  |
| 3.00      |  35       | High Risk |

### Selection

- **Winner** = highest composite among **feasible** cells (where
  `depart_t ≥ now`). Ties broken by lower `risk_km`, then higher
  `min_safety`, then shorter ETA.
- **Runners-up** = next-best two distinct (arrival, flavor) cells within
  6 pts of the winner.
- **Infeasible** cells (depart in the past) are still scored and dimmed
  in the grid with a diagonal-stripe pattern, with a count footnote
  ("3/30 cells would require leaving in the past").

### Comparisons — three baselines

Every Tempo result names the winner *and* three baselines on the same
flavor for an honest comparison:

| Baseline | Definition |
|---|---|
| **Depart now** | Same-flavor cell whose `depart_t` is closest to `now` |
| **Earliest arrival** | First arrival slot in the window |
| **Latest arrival** | Last arrival slot in the window |

Each carries `Δcomposite = winner − baseline` and `Δrisk_km = baseline −
winner`. The rationale lines quote them directly:

> *"vs Latest arrival (18:41→19:00, composite 88): winner saves 0.07
>  risk-km along the 9.9 km corridor, +2 pts on the composite."*

When a baseline coincides with the winner (e.g. depart-now happens to be
optimal), it's flagged "≈ tie with winner".

### Cross-flavor rationale

If at the winner's arrival minute a *different* flavor would have scored
within 4 pts, Tempo says so explicitly — that tells the user routing
choice barely moves the needle here, and they can pick by preference. If
the gap is wider, the rationale surfaces it: *"At 00:15, the **safest**
flavor beats **fastest** by 6 pts (87 vs 81) — routing matters more than
departure timing here."*

### What the Tempo tab surfaces

1. **Hero card** — winner depart-time as a big composite-filled ring
   (hue by band), the relative `in 41 min`, the destination + arrival
   time on the right, a flavor pill with glyph (🛡 safest · ⚖ balanced ·
   🏁 fastest), and a meta strip with ETA, distance, risk-km, avg/min
   safety, and any warm-stretch warning.
2. **Heatmap grid** — rows = flavors, cols = arrival slots, each cell
   coloured by its band hue at score-proportional alpha; **winner cell
   ringed and starred**, infeasible cells dimmed with a 135° stripe
   pattern. Sub-label inside each cell shows the implied depart-time.
   A legend strip at the bottom maps colours to bands.
3. **Comparison strip** — side-by-side cards for **Winner / Depart-now /
   Earliest / Latest**. Winner card has a coloured glow; baselines show
   `▼ −2 pts · +0.07 risk-km vs winner` deltas in band-coloured chips.
4. **Rationale block** — bulleted plain-English explanations of why this
   minute beats each baseline, with concrete numbers and a forecast
   pocket call-out when relevant.
5. **Runners-up** — next-best two cells within 6 pts as compact cards
   (rank badge · times · composite · band · risk-km · distance).
6. **Winner-corridor preview** — pydeck map with the winning route in
   green and runners-up corridors faint grey, plus origin (blue) and
   destination (orange) markers.
7. **Exports** — JSON (`waysafe.tempo.v1` schema, includes the full grid
   for reproducibility) and a markdown digest for WhatsApp / email /
   Notion paste.

### What it adds over existing surfaces

| Existing | Question it answers | Gap Tempo fills |
|---|---|---|
| `Forecast.find_best_window` | Risk-vs-time at *one cell* | Doesn't model the corridor; doesn't sweep route flavors |
| `routing.find_best_departure` | Sweep depart-times for *one* alpha | One flavor only; ranks by avg/min safety, not exposure; no arrival anchoring |
| `Compass` | Which destination is safest right now | Spatial only — doesn't move in time |
| `Plan Route` | Best corridor *given* a depart-time | The depart-time is an input, not optimised |

Tempo is the **optimisation layer** that uses the existing engines as
oracles. Zero new physics: it reuses `plan_forecast_route` (which itself
reuses `safety.point_risk` and `HazardForecaster.risk_at`), so Tempo's
verdict is always consistent with the safest-A\* corridor at the chosen
depart-time.

### Headline demo — Panaji → Calangute, arrive between 17:30–19:00

On the bundled `incidents.csv` with the corridor seed, anchored at
`now = Fri 16:30`:

- Winner: depart **17:11** → arrive **17:30**, safest flavor, composite
  **90/100 · All-clear**, risk-km **0.30** along a 9.9 km corridor.
- Heatmap: **safest** and **balanced** rows hover at 88–90 across the
  window; **fastest** row sits flat at 79 — *"routing matters more than
  departure timing"* is a one-glance read.
- Comparison: depart-now is identical to the winner (anchor is 36 min
  before depart, the closest depart-slot in the window is 17:11 itself);
  latest-arrival (18:41→19:00) scores 88, +2 pts behind the winner.
- Rationale: *"Destination cell sits in a quiet forecast pocket at 17:30
  (0.01) — that pocket is why this slot wins."*

---

## 🛰️ Sentinel — Live Cluster Intel (Day 26)

Where the heatmap tells you *where* incidents are dense, Sentinel tells you
*what's escalating right now*. It's a fresh tab between **Forecast** and
**Report Hazard**, plus a persistent **Watch banner** on the Map tab that
surfaces emerging hotspots everywhere in the app.

### Pipeline

| Step | Algorithm | Notes |
|---|---|---|
| 1. cluster | pure-stdlib **DBSCAN** over haversine distance | ε km radius + min-samples; -1 = noise |
| 2. summarize | severity × recency weighted centroid + bounding radius | per-cluster category mix, severity mean, verified % |
| 3. velocity | `(recent_rate + ε) / (baseline_rate + ε)` with ε=0.005 | numerator: recent window (default 30 d); denominator: prior baseline window (default 60 d) |
| 4. classify | velocity → status | Critical ≥ 2.5×, Emerging ≥ 1.3×, Steady 0.6–1.3×, Cooling < 0.6× |
| 5. roll-up | global **Risk Pulse** | Critical / Active / Watch / Calm based on cluster mix |

A previously-dormant cluster that fires several recent incidents reads as
high velocity — exactly what you want for emergent-pattern detection. The
small ε floor on the baseline rate avoids division blow-ups for brand-new
clusters while still pushing them firmly into the Critical band.

### Velocity grades

```
velocity ≥ 2.5    →  Critical   (now > 2.5× historical pace)
velocity ≥ 1.3    →  Emerging   (heating up)
0.6 ≤ vel < 1.3   →  Steady     (active at baseline)
velocity < 0.6    →  Cooling    (slowing down)
recent_count = 0  →  Cooling    (no live signal regardless of ratio)
```

### Global Risk Pulse

```
n_critical ≥ 1                       →  Critical
n_emerging ≥ 2                       →  Active
n_emerging ≥ 1  or  n_steady ≥ 3     →  Watch
otherwise                            →  Calm
```

### UI

- **Risk-Pulse hero** — band-coloured status block with animated ring,
  one-line headline, 4 stat tiles (clusters · last-window count · prior-window
  count · velocity) and a chip strip breaking out Critical / Emerging /
  Steady / Cooling counts plus the dominant category.
- **Sentinel parameters** — collapsible expander with 4 number inputs
  (`ε km`, `min_samples`, `recent_days`, `baseline_days`) that drive a
  live re-cluster on change.
- **Cluster map** — `PolygonLayer` halos coloured by status, white centre
  markers sized by recent count, faint incident dots underneath.
- **Per-cluster cards** — status pill, centroid + radius + last-seen + peak
  hour subtitle, **velocity bar** with a `1.0×` baseline tick at 25% so the
  user reads "how far above baseline" visually, 4-cell stat grid, category
  mix tag bar, **30-day activity sparkline**, and a recommended action that
  changes wording when the user is *inside* vs *near* vs *far from* a hotspot.
- **Watch banner** — always-on top-strip on the Map tab that fires whenever
  the pulse is anything other than Calm.

### What it adds over the existing heatmap

- The heatmap shows a fixed density snapshot. Sentinel **partitions** that
  density into discrete events and **scores each by direction of travel**.
- The forecast shows expected risk by time-of-day. Sentinel shows actual
  emerging patterns **in the last window** vs the recent past.
- The safety score is a point estimate. Sentinel gives the user a one-glance
  global state plus actionable per-cluster intel.

---

## 🗺️ Multi-Stop Itinerary Planner (Day 21)

A tourist day rarely has one destination. The Itinerary tab solves the
*open-path* travelling-salesman variant — start node fixed (the user),
remaining stops re-ordered, no return-to-origin — and chains the result
into one priced schedule.

### Solver

| Step | Algorithm | Cost minimised |
|---|---|---|
| 1. seed order | greedy nearest-neighbour from the fixed start | Σ haversine_km |
| 2. refine | open-path **2-opt** (≤ 12 stops), reverses any sub-tour including the tail | Σ haversine_km |
| 3. price legs | same `plan_safest / plan_fastest / plan_forecast_route` used for single-route mode | risk-aware A* edge cost |

The depart-time of leg *k* is `arrive_at(k-1) + dwell_min(stop_k-1)` so
the *forecast-safest* variant correctly times each midpoint along the
chain.

### Composite itinerary score

```
score = clip(  Σ(km_i · avg_safety_i) / Σ km_i  −  6 · #(legs with min_safety < 35),  0, 100)
```

### Exports

- **GPX** — a single file with one `<trk>` per leg and a `<wpt>` per
  stop (works with every map app).
- **iCal `.ics`** — one `VEVENT` per **leg** (TRAVEL category) and one
  per **dwell** (DWELL category). Floating local times, `GEO:` line on
  every event so calendar UIs deep-link to a map pin. Long
  `DESCRIPTION` lines are CRLF-folded per RFC-5545.
- **Maps deeplink** — every leg's coords concatenated and down-sampled
  to ≤ 9 waypoints, opens the full day in Google Maps.

### UI

- **Hero card** — composite score ring, mode pill, total km / travel
  time / dwell, breakdown of how many legs fall in each safety band
  (Safe / Mostly Safe / Caution / High Risk / Danger).
- **Gantt timeline** — solid travel bars coloured by per-leg safety,
  hatched teal dwell bars between them, a ruler with `%H:%M` ticks
  auto-stepped (10/30/60/120 min) to the day's span.
- **Per-leg cards** — distance, ETA, avg safety, min safety, risky-km,
  safety band pill, planner notes.
- **Combined map** — every leg drawn in a distinct accent over the
  incident heatmap & geofence polygons; stops labelled `N. Name`.
- **Best start-window sweep** — re-plans the full itinerary at ±2 h
  around the chosen depart, ranked by composite score.

---

## 🧭 Live Trip Companion (round-3 closer)

The previous rounds gave the user a static *plan*. Round 3 closer makes
WaySafe **travel with the user**.

### What fires, and when

| Alert kind        | Severity     | Trigger                                                           |
|-------------------|--------------|-------------------------------------------------------------------|
| `departure`       | info         | trip starts                                                       |
| `risk_ahead`      | warn / critical | look-ahead scan finds a sample with `risk ≥ 0.45` in the next 1.5 km |
| `geofence_enter`  | warn         | current position crosses *into* a geofenced risk polygon          |
| `geofence_exit`   | info         | current position crosses *out of* a geofenced risk polygon        |
| `safer_segment`   | info         | risk ahead drops below `0.32` after a recent `risk_ahead`         |
| `auto_sos`        | critical     | no progress for `≥5 min` while inside a high-risk zone (or a manual press) |
| `arrival`         | info         | `km_travelled ≥ distance_km`                                      |

Every fired alert is deduped on `(kind, ~110 m bucket)` within a 90 s
cooldown so the same risk corridor doesn't spam the feed. Each alert can
fan out to opted-in trusted contacts; the simulated SMS body is composed
deterministically per `(alert.kind, contact.name)` and a `maps.google.com`
deeplink to the live position is included for SOS / risk dispatches.

### Position simulation

A `RouteResult` is snapshotted into a `TripPlan` with a coord prefix-sum.
Every Streamlit re-run calls `companion.tick(trip, …)` which advances
`km_travelled` by `(wall_dt · AVG_TRAVEL_KMH · speed_factor)`, interpolates
the current `(lat, lon)` along the prefix-sum, samples `point_risk` on the
next 1.5 km of path at 12 evenly-spaced offsets, evaluates geofence
membership, and emits new alerts. A real GPS feed slots into the same
`tick()` call by setting `speed_factor=1.0` and back-feeding actual
positions.

### UI

- **Live header** — conic-gradient progress ring, ETA / distance-left /
  start-time / arrival tiles, and a pulsing live-status pill.
- **Map** — planned route + trail of past heartbeats (cyan polyline) +
  current pulsing position dot with a glow halo + origin/destination
  pinpoints + the existing incident heatmap.
- **Alerts feed** — 8 most-recent alerts, severity-tinted left-border
  ribbon (info teal / warn amber / critical rose), relative timestamps.
- **Look-ahead panel** — risk at `+0.4 km / +0.9 km / +1.5 km` slices,
  hue-graded bars, dominant hazard category labelled where known.
- **Trusted-contacts strip** — chip per contact with a hash-coloured
  gradient avatar + opt-in count; `Manage contacts` expands a CSV-style
  data editor with one-click save.
- **Simulated dispatches log** — every broadcast appended live, kind-pill
  badges (`departure` teal · `arrival` mint · `auto_sos` rose).
- **Controls** — Pause / Resume / Cancel · live speed select-slider
  (1× / 2× / 4× / 8× / 16×) · `🆘 Manual SOS` · `Auto-advance` toggle that
  reruns the page every 2 s for a true *live* feel.
- **Trip Log tab** — a digest row per completed/cancelled trip (origin →
  dest, route mode, km travelled, alert breakdown chips, SOS pill if any,
  status-coloured % complete) plus JSON export and the existing PDF
  report.

---

## 🏗 Layout

```
WaySafe/
│── app.py              # Streamlit shell — Tourist / Authority / Auditor roles, 12 tabs
│── safety.py           # Live 0–100 score + heatmap weights + point_risk()
│── routing.py          # A* over priced grid + GPX + forecast-aware variant
│── forecast.py         # Empirical-Bayes spatiotemporal hazard model
│── itinerary.py        # Multi-stop planner — 2-opt order + iCal/GPX export
│── sentinel.py         # DBSCAN clusters + velocity grading + Risk Pulse
│── advisory.py         # Travel Advisory brief — fusion engine + PDF / JSON / markdown
│── compass.py          # 🆕 Destination Showdown — multi-target ranking + JSON / markdown
│── companion.py        # Live Trip Companion — trips, alerts, broadcasts
│── echo.py             # Post-Trip Debrief — composite + counterfactual + calibration
│── prism.py            # 🆕 Persona-Aware Risk Lens — 6 personas × factor rescale
│── theme.py            # Dark theme + render_* helpers
│── utils.py            # haversine, point_in_polygon, sha256, build_merkle
│── data/
│   │── incidents.csv          # seeded reports with cluster patterns
│   │── poi.csv                # hospitals / police / clinics / fire
│   │── goa_geofences.geojson  # named risk polygons
│   │── broadcasts.csv         # active authority broadcasts
│   │── sos.csv                # legacy SOS log
│   │── contacts.csv           # 🆕 trusted contacts (live editable)
│   │── notifications.csv      # 🆕 simulated SMS dispatch log (auto-grown)
│   └── uploads/               # photo evidence
│── requirements.txt
└── README.md
```

---

## ⚙️ Quick start

```bash
git clone https://github.com/Aryanharitsa/Projects.git
cd Projects/WaySafe

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py
```

### Headline demo — Aguada → Baga at Sat 22:00

1. Sidebar → set lat/lon to **15.4925, 73.7825** (Aguada cliffs).
2. **Plan Route** tab → destination *Baga* (or custom 15.55, 73.77), depart
   at **Sat 22:00**, *Use temporal forecast* on, **Plan routes**.
3. **Itinerary** tab → keep the seeded five Goa stops (Start · Aguada ·
   Calangute · Anjuna · Baga) or tweak in the editor, choose
   `forecast-safest`, **Plan itinerary**. The 2-opt re-orders the stops,
   the Gantt timeline lays out the day, and `Itinerary iCal (.ics)`
   downloads a calendar you can drop into Apple/Google/Outlook.
4. **Sentinel** tab → on the seeded data the Risk Pulse should read
   **Critical** with 5 emerging hotspots (Calangute accidents, the
   southern landslide ridge, the Panaji corridor, the Baga sub-cluster
   and the Bambolim flooding micro-cluster). Open the parameter expander
   to widen ε to 1.0 km and watch the Calangute and Baga clusters merge
   into a single super-hotspot in real time. The **Watch banner** at the
   top of the Map tab mirrors the pulse status everywhere in the app.
5. **Live Trip** tab → pick `safest` (or `forecast-safest`), choose
   `4×` simulation, **▶ Start journey**.
6. Watch:
   - departure broadcasts dispatch to the seeded contacts (Aryan, Mom, Roomie),
   - the position dot crawls through the Aguada cliff geofence —
     `geofence_enter` fires with the zone name,
   - the look-ahead panel spikes amber/rose on the Baga incident cluster
     and `risk_ahead` lands with the dominant category (`accident`) named,
   - flip *Auto-advance* on to watch alerts stream in real time,
   - `Manual SOS` (or stalling for 5 min in the geofence) triggers
     `auto_sos` + a SOS broadcast row to every contact opted into
     `auto_sos`.

---

## 📐 Math reference

**Live safety score**
```
penalty = 25·1[geofence] + Σ_recent sev·rec·dist·verified·1.6
        + 8·1[late_night] − min(3·n_help_POIs, 9)
score   = clip(100 − penalty, 0, 100)
```

**Route edge cost**
```
cost(u, v) = haversine_km(u, v) · (1 + α · risk(midpoint))
   α = 0   →  fastest         α = 4.5  →  safest
```

**Hazard forecast (empirical-Bayes)**
```
λ̂(c, t) = (Σ_{c′,t′ ∈ N(c,t)} k_{c′,t′} · K(c,t; c′,t′) + α · π_t) /
          (kernel_mass + α)
risk(c, t) = 1 − exp(−κ · λ̂(c, t)),    κ=0.85, α=3.0
```

**Live Trip auto-SOS rule**
```
fire_auto_sos ⇔ stall_min ≥ 5  ∧  in_red_zone
   in_red_zone ⇔ here_risk ≥ 0.45
                ∨ peak_risk_in_next_1.5km ≥ 0.45
                ∨ inside any geofence polygon
```

**Itinerary composite score**
```
score = clip(  Σ(km_i · avg_safety_i) / Σ km_i  −  6 · #(legs with min_safety < 35),  0, 100)
```

**Sentinel cluster velocity & status**
```
velocity = (recent_count/recent_days + ε) / (baseline_count/baseline_days + ε)   ε = 0.005

velocity ≥ 2.5   →  Critical          n_critical ≥ 1                  →  Pulse: Critical
velocity ≥ 1.3   →  Emerging          n_emerging ≥ 2                  →  Pulse: Active
0.6 ≤ v < 1.3    →  Steady            n_emerging ≥ 1 or n_steady ≥ 3  →  Pulse: Watch
velocity < 0.6   →  Cooling           otherwise                       →  Pulse: Calm
```

**Compass score (destination showdown)**
```
compass = clip( safety_score − 16·forecast_risk_at_depart − cluster_penalty, 0, 100)
cluster_penalty = min(20, Σ_overlap status_weight · severity_mean/5)
   status_weight:  Critical 12 · Emerging 6 · Steady 2 · Cooling 0
```

---

## 🗓 Almanac — Seasonal Departure Advisor (Day 96)

Every prior WaySafe surface prices *now* or *soon*:

- `safety.compute_safety` scores the corridor at this instant.
- `forecast.HazardForecaster` predicts the next 24 hours at 1-hour
  resolution.
- `tempo` sweeps a within-day departure grid.
- `odyssey / nomad / convoy / ledger` reason over trip windows the
  traveller has **already committed to**.

None of them answer the actual first question a trip-planner asks
weeks before departure:

> "I'm booking Goa for 4 nights around **May 24**. Is this a quiet
> week for this corridor, or am I walking into a seasonal peak, and
> would shifting by ±14 days materially help?"

That's a **seasonal** question, not a nowcast — the leverage is
enormous because a two-week shift can dodge the pre-monsoon landslide
window on the cliff roads, or land you the week *after* the tourist
surge instead of during it.  Almanac closes that gap.

### Physics

Almanac lives in `almanac.py` (~730 LOC, pure stdlib, zero new deps,
deterministic).

1. **Day-of-year density function** — every historical incident at
   day-of-year `d_i` contributes a Gaussian bump of width σ ≈ 4 days
   centred on `d_i`, with *wrap-around* distance so the curve is
   periodic.  This turns a sparse single-year sample into a smooth
   annual density curve without inventing any data.  Each incident's
   weight is

   ```
   w = distance_kernel × severity_factor × verified_bump
   distance_kernel = 1 / (1 + (km / 1.5)²), zeroed past 6 km
   severity_factor = 0.5 + 0.5 · (safety.CATEGORY_SEVERITY[cat] / 5)
   verified_bump   = 1.0 for verified · 0.6 for pending
   ```

2. **Seasonal event overlay** — six hand-curated Goa events declared
   as data:

   | DOY window | Event | Kind | Amplifies |
   |---|---|---|---|
   | 125–160 | Pre-monsoon landslide window | risk | landslide ×1.9, flooding ×1.2, accident ×1.15 |
   | 161–258 | Peak monsoon (flooding) | risk | flooding ×2.1, landslide ×1.5, roadblock ×1.3, accident ×1.2 |
   | 259–288 | Monsoon tail | risk | flooding ×1.4, landslide ×1.15 |
   | 289–320 | Post-monsoon quiet window | load | roadblock ×0.85, accident ×0.9 |
   | 335 → 15 | Tourist high season (wraps year-end) | load | roadblock ×1.6, accident ×1.35 |
   | 90–120 | Spring school-holiday surge | load | roadblock ×1.3, accident ×1.2 |

   Events compose *multiplicatively* per DOY into the *effective*
   combined density curve — the same DOY inside both peak monsoon
   and a hypothetical festival window would get both amplifiers.

3. **Seasonal Intensity Index (SII)** — the headline number:

   ```
   SII = 50 + 22 · ln(window_density / annual_mean_density)
   clamp SII into [0, 100]
   ```

   Calibrated so that `ratio = 1` (window matches annual mean) →
   SII 50; `ratio = 2` → SII ~65; `ratio = 4` → SII ~80; `ratio = 0.5`
   → SII ~35.  Four-way band ladder: `quiet <35 · typical <60 ·
   elevated <78 · peak ≥78`.

4. **Category shift table** — per-category deviation of the planned
   window vs annual baseline:

   ```
   lift_pct = (window_mean − annual_mean) / annual_mean × 100
   ```

   Verdicts: `surge` (≥100%), `elevated` (≥25%), `flat`, `muted`
   (≤−25%).  Each row also surfaces `share_pct` of the category
   inside the window so a +500% lift on a 0.5%-share category isn't
   mistaken for the headline.

5. **±30-day shift search** — sweep the full ±30-day range at 1-day
   steps, rank each alternate window by SII improvement, apply a
   small `+1.5 SII` weekend-preservation bonus that only breaks ties
   (a shift that materially lowers SII always wins even when it
   fragments the weekend).  Each option carries a one-line
   `top_reason` ("Skips the pre-monsoon landslide window entirely",
   "Lands inside the post-monsoon quiet window") and an honest
   `trade_off` clause ("pulls departure −8 days; lands in spring
   school-holiday surge") so the reader sees both sides.

6. **Verdict reducer** — planned SII + top shift collapses into a
   three-way tour-lead headline:

   | Verdict | Fires when | Meaning |
   |---|---|---|
   | `KEEP` | best shift < 8 SII gain | Calendar is not against you here. |
   | `SLIGHT_SHIFT` | 8..18 SII gain | Consider shifting; one band step of upside. |
   | `STRONG_SHIFT` | ≥ 18 SII gain | Materially better window exists; crosses ≥2 bands. |

7. **Confidence** — grounded in the *effective sample size* inside
   the window kernel:

   ```
   ESS = Σ_i Σ_{d ∈ window} exp(−(wraparound_delta(doy_i, d))² / 2σ²)
   HIGH ESS ≥ 6 · MEDIUM ≥ 2.5 · LOW otherwise
   ```

   A window with 0 supporting incidents ships `LOW` even when the
   events overlay flags it — the overlay tells you *what would
   happen* in a typical year, ESS tells you *how much this dataset
   actually supports that*.

8. **Determinism** — `almanac_id = "alm-" + hex(hash(destination +
   planned_start + days + generated_date))`.  Same inputs → byte-
   identical `AlmanacReport`, same shift ranking, same summary lines.
   Round-trips through `to_dict / to_json / to_markdown` under the
   `waysafe.almanac.v1` envelope.

### UI

New **Almanac** tab (position 24, right after Ledger) in the Tourist
App view.  Destination picker (4 presets: Baga Corridor, Aguada
Cliff, Panjim Old Quarter, Current location; lat / lon / radius
editable), planned window (start date + duration), include-pending
toggle, one **Compose Almanac** button.

The composed report renders as:

- **Header** — 120-px conic SII ring (accent tinted by band), band
  chip, verdict chip with arrow glyph, confidence chip, headline
  sentence, destination + window meta line.
- **Annual density strip** — 366 mini cells laid out in a 122-column
  grid coloured by relative deviation from the mean (rose for peaks,
  amber for elevated, teal for near-mean, green for troughs), with a
  2-px outline stamped on the planned window's DOYs so you can find
  it at a glance.
- **Active seasonal events** panel — per-event dot (rose for `risk`,
  purple for `load`), label, coverage %, one-line note, and up to 3
  amplifier chips (`landslide ×1.9`, `flooding ×2.1`, …).
- **Category shift** panel — one row per category with a horizontal
  fill bar (width normalised to the max lift), lift-pct colour-tinted
  by verdict, share-% right-aligned.
- **Shift options** panel — one row per alternative window with date
  + optional `weekend` chip, SII, ΔSII (green if positive), band
  pill, two-line reason + trade-off.
- **At-a-glance** — bulleted list of the 3-4 auto-composed headline
  lines.

Export row: JSON (`waysafe.almanac.v1`), Markdown seasonal brief,
Clear-Almanac.

### Sample verdict

Running Almanac against the checked-in `data/incidents.csv` for a
4-day window starting `2026-04-25` at Baga Corridor (radius 3 km)
lands at:

```
SII = 100 · band = peak · confidence = HIGH · verdict = STRONG_SHIFT
Category shift: accident +1230% (surge, 69% share) · roadblock +2563% (surge, 30%)
Active event: Spring school-holiday surge (100% coverage)
Best shift: 2026-04-04 (ΔSII +99 → quiet, weekend-preserving)
Reason: Skips the pre-monsoon landslide window entirely.
```

A degraded run (0 incidents in radius) returns a neutral 50 SII with
`LOW` confidence and no shifts — no crash, no divide-by-zero.

---

## 🎯 Vantage — Multi-Destination Head-to-Head Advisor (Day 101)

Almanac (Day 96) answered *which week* to go: given a corridor and a
planned window, is this a quiet week or a seasonal peak, and would a
±30-day shift materially help.  Every other WaySafe surface — safety,
sentinel, refuge, tempo, forecast, odyssey, nomad, convoy, ledger —
prices **one** corridor at a time.

The mirror question a trip-planner asks *in the same conversation*
Almanac answers, and that nothing else in WaySafe touches, is:

> "OK, we're keeping late-May. But for those 4 nights, should we go to
> **Baga**, or to **Aguada Cliff**, or to **Panjim Old Quarter**?
> Which is the safer bet for **our** group?"

That is a *head-to-head* question, not a single-point one — and it is
where the leverage lives.  Almanac picks the week.  **Vantage picks
the corridor for that week.**

### What Vantage does

Vantage lives in `vantage.py` (~640 LOC, pure stdlib, zero new deps,
deterministic — same `(candidates, window, incidents, weights,
generated_date)` bytes always yield the same `VantageReport` bytes).
It takes N candidate destinations (2..6), a planned window (start-date
+ days), the app's incident + POI + geofence data, and produces a
`VantageReport` with:

1. **Per-candidate SubScores across five dimensions** — every
   candidate is scored 0..100 on:

   | dimension          | default weight | what it measures |
   |--------------------|---------------:|------------------|
   | `seasonal_fit`     | 0.30           | Almanac SII flipped so quieter wins (SII 20 → fit 80). |
   | `baseline_safety`  | 0.25           | `safety.compute_safety` at a normalised 14:00 UTC clock. |
   | `cluster_calm`     | 0.20           | 100 − 15 × Σ(status_weight of each Sentinel cluster inside the corridor). |
   | `refuge_density`   | 0.15           | Weighted help-POI count in the corridor, saturated at 5 units. |
   | `predictability`   | 0.10           | Top-category dominance share (+ a Shannon-tail tie-breaker). |

   Every dimension carries a plain-English `detail` sentence and a
   `fallback` flag that flips true when the dimension had to punt to
   a neutral 50 (e.g., fewer than 3 corridor incidents for
   predictability).

2. **OverallScore** = Σ (weight × sub_score).  Weights renormalise to
   sum 1.0, so a caller passing only two overrides still gets a valid
   distribution back.  A `TOO_CLOSE_TO_CALL` verdict on the default
   weights invites the user to move the sliders — the sliders on the
   surface don't just re-rank the field, they change **which
   dimensions actually decide**.

3. **Per-dimension ranking** — every candidate ranked 1..N by every
   sub-score, exposed as the `rank_by_dim` mapping and rendered as
   the "who wins on what" chip row.  The overall winner might rank
   #3 on refuge density; the reader deserves to see that.

4. **Winner + runner-up with margin & verdict** — three-way ladder:

   * `STRONG_WINNER` — margin ≥ 10 → book it.
   * `SLIGHT_LEAD` — 3 ≤ margin < 10 → lean toward it, watch the
     runner-up's dimensions.
   * `TOO_CLOSE_TO_CALL` — margin < 3 → recompute with your own
     weights or add more candidates.

5. **Trade-off narratives** — for every non-winner, one honest
   sentence naming the top-2 dimensions where **it** beats the
   winner:

   > *"Aguada Cliff loses overall by 6.2, but wins on refuge density
   > (85 vs 55) and predictability (78 vs 62)."*

   Nothing wags the tail harder than a real trade-off surfaced
   instead of buried inside the composite.

6. **Confidence per candidate** — LOW / MEDIUM / HIGH — inherited
   from Almanac's `effective_sample_size` and floored by fallback
   dimensions (`≥ 2 fallbacks → LOW`, `1 fallback → floor MEDIUM`).

7. **Global confidence** — the *min* over per-candidate confidences,
   because a head-to-head is only as good as its weakest input.

### Physics in one page

For each candidate destination `c`:

```
alm_report  = alm.compose_almanac_report(c, window, incidents)
seasonal_fit = clip(50 − 1.0 × (alm_report.planned_sii − 50), 0..100)

now14       = normalised UTC midpoint at 14:00
baseline    = safety.compute_safety(c, incidents, geofences, pois, now14).score

weighted_R  = Σ over POIs in corridor of {hospital 1.0, police 0.85,
              fire 0.60, clinic 0.55, tourist_help 0.30}
refuge_dens = min(weighted_R, 5) / 5 × 100

clusters, _ = sn.cluster_incidents(all_incidents, now14)
pressure    = Σ over clusters whose centre is inside corridor of
              {Critical 1.0, Emerging 0.7, Steady 0.4, Cooling 0.15}
cluster_cal = clip(100 − 15 × pressure, 0..100)

top_share   = max(counts.values) / total  # counts over corridor incidents
predict     = clip(100 × top_share + 10 × (1 − H/ln 5) − 10 × (1 − top_share), 0..100)

overall     = 0.30 × seasonal_fit + 0.25 × baseline + 0.20 × cluster_cal
            + 0.15 × refuge_dens  + 0.10 × predict
```

Then across the field: rank by `overall_score`, compute
`margin = winner − runner_up`, verdict-ladder into one of three
buckets, and generate the per-runner-up trade-off sentences from the
per-dimension delta table.

### Determinism guarantees

* `vantage_id = "van-" + sha256(candidates + window + weights +
  generated_date)[:14]` — two runs on the same day with the same
  inputs return the same id.
* All floats in the JSON envelope are rounded to 2 dp so diffs are
  clean between runs.
* Candidates are de-duplicated by `(lat, lon)` at 4 dp precision
  before compute — accidental doubles don't skew the ranking.
* Weights are validated (non-negative, positive sum) and
  renormalised — a caller passing `{"seasonal_fit": 2}` gets a
  full 5-dim distribution back.

### Envelope (`waysafe.vantage.v1`)

Round-trip surface exposed by `vantage.py`:

* `compose_vantage_report(candidates, planned_start, days, *,
  incidents, pois, geofences=None, weights=None, seasonal_calendar,
  include_pending=True, now=None) → VantageReport`
* `to_dict(report) → dict`
* `to_json(report, *, indent=None) → str`
* `to_markdown(report) → str`

The Markdown export is a full tour-lead brief with a weights table, a
ranking matrix, the trade-off list, at-a-glance notes, and a
per-candidate dimension detail block.

### CLI smoke-check

```
python -m vantage           # prints the markdown for the demo
python -m vantage --json    # prints the JSON envelope
```

### UI surface

New **Vantage** tab (position 25, right after Almanac) in the Tourist
role.  Layout:

1. **Candidate field & planned window** — enable/disable up to six
   pre-seeded corridors (Baga, Aguada Cliff, Panjim, Palolem,
   Arambol, plus the traveller's current location).  Every row is a
   one-line editor (label / lat / lon / km / on).
2. **Dimension weights** — five sliders that renormalise to 1.  Move
   any of them and the composite re-ranks.
3. **Compose Vantage** — big primary button.  Requires at least two
   enabled candidates.
4. **Winner card** — big score, verdict chip, confidence chip, field
   size, and the deterministic `vantage_id`.
5. **Head-to-head grid** — one card per candidate, tinted by rank,
   with the five sub-score bars (each bar coloured by dimension and
   annotated with the candidate's rank on that dimension).
6. **Who wins on what** — per-dimension ranking chips, one row per
   dimension, ordered left-to-right by that dimension's score.
7. **Honest trade-offs** — the per-runner-up sentence list.
8. **At-a-glance** — the summary bullet list (verdict, field
   summary, winner's biggest contributor, sub-40 watch-outs).
9. **Export** — JSON (`waysafe.vantage.v1`) / Markdown / Clear.

### Sample verdict

Running Vantage against the checked-in `data/incidents.csv` for the
default field of {Baga · Aguada Cliff · Panjim Old Quarter} over a
4-day window starting `2026-05-24` at default weights lands at:

```
Verdict = SLIGHT_LEAD · global confidence = LOW · margin = 3.3
Winner  = Panjim Old Quarter  · overall 86.8
  · seasonal fit 93 · baseline 100 · cluster calm 98
  · refuge density 49 · predictability 69
Runner  = Baga Corridor       · overall 83.4
  · seasonal fit 95 (beats winner!) · baseline 100 · cluster calm 98
  · refuge density 23 · predictability 69
Trade-off: "Baga Corridor loses overall by 3.3, but wins on
             seasonal fit (95 vs 93)."
```

Which is exactly the honest read — the field is close, Baga is
seasonally *slightly* quieter but Panjim's refuge stack (a hospital
+ a police station + a fire station inside the corridor) is the
decisive dimension.  Move the "refuge density" slider down and Baga
wins; move it up and Panjim's lead widens.

A degraded run (only one enabled candidate, or a corridor with 0
supporting incidents) either raises a friendly error at the surface
or ships with `confidence = LOW` and neutral sub-scores — no crash,
no divide-by-zero.

---

## 📍 Roadmap

- [x] Real safety intelligence engine + heatmap + dark UI (round 1)
- [x] Risk-aware A\* router + dual-route UI (round 2)
- [x] AI-powered hazard forecasting (round 3 opener)
- [x] **Live Trip Companion + trusted-contacts broadcast** (round 3 closer)
- [x] **Multi-stop itinerary chaining** (2-opt order + Gantt + iCal export, Day 21)
- [x] **Sentinel — live cluster intel + emerging-hotspot alerts** (DBSCAN + velocity grading + Risk Pulse, Day 26)
- [x] **Travel Advisory — single-page pre-trip brief** (fusion engine + PDF / JSON / markdown, Day 31)
- [x] **Compass — multi-destination safety showdown** (depart-time ranking + heat-mapped matrix, Day 36)
- [x] **Almanac — seasonal departure advisor** (day-of-year density + seasonal calendar + ±30-day shift search, Day 96)
- [x] **Vantage — multi-destination head-to-head advisor** (5-dim composite with adjustable weights, verdict ladder, honest trade-off narratives, Day 101)
- [ ] Real-time push (web-sockets) instead of file-tail simulation
- [ ] Mobile-first PWA shell with native geolocation feed
- [ ] Live traffic / road-closure overlay (HERE or Mapbox)

---

## 👨‍💻 Author

Built with ❤️ by **Aryan D Haritsa** — Student @ PES University · Entrepreneur ·
AI · Full-stack · research.
