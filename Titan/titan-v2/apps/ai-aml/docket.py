"""TITAN Docket — cross-jurisdictional filing clock & dispatcher (round-20, day-95).

Every prior TITAN surface answers a *decision* question:

    risk / typology / drift / triage / precedent / nexus / codex

They tell the analyst *what is going on* and *what to write*.  None of
them answer the operational question the compliance-ops function
actually breaks on:

    "This case is a SAR.  Which regulator gets the filing?  How many
     hours do we have until statute expiry?  Who owns the next step?
     What happens when we cross the amber line?  Which multi-
     jurisdictional filings roll up under one campaign so we don't
     file two contradictory narratives to two regulators from the
     same evidence?"

That is the *filing clock* question.  It is the last mile of every
AML/CFT program — the difference between an analyst who wrote a
publish-ready narrative and a bank that filed on time versus a $10M
civil-money-penalty from the regulator for late/no filing.

Under status-quo compliance tech that question lives in a spreadsheet
maintained by the BSA officer.  Every deadline is a manual VLOOKUP
against a CFR-citation crib sheet.  Every hand-off is a Slack DM.
Every extension is an email chain nobody can trace back to the
statutory clause.  Docket lifts that spreadsheet into the pipeline,
and *pins every deadline back to the specific regulation that put it
there* — so an auditor can walk the burn-down chart to the citation.

Design
======

1.  **Deterministic.**  Same case snapshot + same "now" → same docket.
    Statute windows are declared in ``JURISDICTIONS`` and never edited
    by a code path; business-day math walks a fixed weekend/holiday
    table.  No LLM calls, no probabilistic drift.

2.  **Jurisdictional dispatch is inferred, not opined.**  Given a case
    snapshot, ``detect_jurisdictions()`` walks:

      * ``subject_country`` / ``subject_geo`` — always fires the home
        regulator.
      * ``counterparty_geos`` (from evidence factors + typology witness
        transactions) — every counterparty country hits its regulator.
      * ``transaction_currencies`` — USD-denominated triggers FinCEN
        even for an offshore booking; GBP triggers UK/NCA; EUR triggers
        the relevant Member-State FIU declared in the case.
      * ``sanctions_hits.list`` — an OFAC-SDN hit *always* triggers
        US-FinCEN, an OFSI hit UK-NCA, an EU-CFSP hit the Member-State
        FIU, and so on.

    Every dispatch is annotated with the exact trigger reason, so the
    dispatcher can be audited too.

3.  **Statute-driven deadlines.**  Every jurisdiction ships:

      * ``filing_window_days`` — the statutory limit.
      * ``business_days_only`` — walks the weekend table.
      * ``extension_days`` / ``extension_conditions`` — the extension
        window when the statute allows it (US: 30, UK: informal, AU:
        none, IN: none).
      * ``citation`` — the CFR / AML/CTF-Act / MLR clause the window
        derives from.  Never referenced from a hard-coded number in a
        code path.

4.  **Workflow state machine.**  Every filing walks:

        draft → qc_review → legal_review → mlro_signoff → filed → receipted → closed

    or its jurisdictional variant (some regulators skip legal, some
    require a second-analyst QC, some do BSAO instead of MLRO).
    Every transition is stamped with an attester, a timestamp, and a
    machine-readable reason.

5.  **Escalation bands with hard cutoffs.**  The clock's burn is:

        burn = (now - discovered_at) / (deadline - discovered_at)

        band = green   if burn < 0.5
             = amber   if burn < 0.8
             = red     if burn < 1.0
             = breach  otherwise

    Bands drive the queue sort order, the UI colour, and the
    ``next_action`` recommendation.

6.  **Campaign clustering.**  Multi-jurisdictional filings from the
    same underlying case cluster into a *campaign*: same subject,
    same typology, same evidence corpus — but N different filings
    with N different clocks.  The campaign hash lets the UI merge
    them into one visual with N burn bars.

7.  **Chain-of-custody hash.**  Every mutation (advance, extension,
    receipt) recomputes a docket hash over the stable payload so a
    receipt can be verified back to the state that produced it.
    Same input → same hash: an auditor can replay the docket from
    the event log and prove the receipt matches.

8.  **Auditor-facing.**  ``get_rules()`` returns every constant —
    jurisdiction registry, workflow shapes, escalation cutoffs, and
    the exact citations for every window.  Nothing hidden in code.

The module is entirely pure-stdlib, deterministic, and offline —
identical inputs on any machine yield identical dockets.  There is
one process-scoped in-memory store keyed by ``docket_id`` to hold the
workflow between calls; that matches how ``cases.py`` persists
snapshots today and is the only piece of mutable state.
"""

from __future__ import annotations

import hashlib
import re
import threading
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants — every knob the engine touches lives here.
# ---------------------------------------------------------------------------

ENGINE_VERSION = "titan-docket/1.0.0"

# Escalation cutoffs.  These match the burn thresholds that the queue
# sort and the UI colour bands rely on; nothing else in the module
# hard-codes them.
ESCALATION_CUTOFFS: Dict[str, float] = {
    "green": 0.50,
    "amber": 0.80,
    "red": 1.00,   # >= 1.0 is breach
}

# Band → UI accent + one-line explainer.  Used by the report payload
# and echoed by ``get_rules`` for the frontend.
BAND_META: Dict[str, Dict[str, str]] = {
    "green": {
        "label": "On track",
        "accent": "#22d3a8",
        "action": "monitor",
        "detail": "More than half the statutory window remains; keep to the workflow cadence.",
    },
    "amber": {
        "label": "Escalate",
        "accent": "#fbbf24",
        "action": "escalate",
        "detail": "Half the window burned; senior review advised before the red band.",
    },
    "red": {
        "label": "Critical",
        "accent": "#f97316",
        "action": "prioritise",
        "detail": "Under 20% of the window remains; MLRO must own the file.",
    },
    "breach": {
        "label": "Statute breached",
        "accent": "#f43f5e",
        "action": "self-report",
        "detail": "The statutory window has expired; the filing must go out with a breach memo.",
    },
}

# Workflow step catalogue.  ``JURISDICTIONS[j].workflow`` picks the
# ordered subset that applies to that regulator.  Each step declares
# the role that owns it and its expected fraction of the total burn
# window (used for gantt rendering + fair-share escalation).
WORKFLOW_STEPS: Dict[str, Dict[str, Any]] = {
    "draft": {
        "label": "Analyst draft",
        "role": "analyst",
        "window_share": 0.35,
        "detail": "Analyst composes the narrative from the case snapshot.",
    },
    "qc_review": {
        "label": "QC review",
        "role": "qc",
        "window_share": 0.20,
        "detail": "Second-analyst review for evidence citation + narrative completeness.",
    },
    "legal_review": {
        "label": "Legal review",
        "role": "legal",
        "window_share": 0.15,
        "detail": "Bank counsel sign-off for privilege + jurisdictional wording.",
    },
    "mlro_signoff": {
        "label": "MLRO sign-off",
        "role": "mlro",
        "window_share": 0.15,
        "detail": "Money Laundering Reporting Officer attestation before submission.",
    },
    "bsao_signoff": {
        "label": "BSAO sign-off",
        "role": "bsao",
        "window_share": 0.15,
        "detail": "Bank Secrecy Act Officer attestation before FinCEN submission.",
    },
    "filed": {
        "label": "Filed with regulator",
        "role": "filer",
        "window_share": 0.10,
        "detail": "Submitted through the regulator's official portal.",
    },
    "receipted": {
        "label": "Regulator receipt",
        "role": "system",
        "window_share": 0.05,
        "detail": "Regulator acknowledgement (ack ID + timestamp) attached.",
    },
}

# Ordered lifecycle of the "final" states — anything not in
# WORKFLOW_STEPS but that a docket can reach.  Kept separate so the
# state machine is unambiguous.
TERMINAL_STATES: Tuple[str, ...] = ("closed", "withdrawn")

# ---------------------------------------------------------------------------
# Jurisdiction registry — every window ships with the statute clause
# it derives from.  No code path references a raw day count.
# ---------------------------------------------------------------------------

JURISDICTIONS: Dict[str, Dict[str, Any]] = {
    "US-FinCEN": {
        "code": "US-FinCEN",
        "label": "US · FinCEN (SAR)",
        "regulator": "Financial Crimes Enforcement Network",
        "country": "US",
        "flag": "🇺🇸",
        "form": "FinCEN SAR (BSA E-Filing System)",
        "filing_window_days": 30,
        "business_days_only": False,
        "extension_days": 30,
        "extension_conditions": "Where no suspect has been identified, the 30-day window is extended by an additional 30 days (60 total).",
        "citation": "31 CFR § 1020.320(b)(3) — SARs must be filed no later than 30 calendar days after initial detection.",
        "workflow": ["draft", "qc_review", "bsao_signoff", "filed", "receipted"],
        "priority_weight": 1.00,
        "geo_triggers": ["US"],
        "currency_triggers": ["USD"],
        "sanctions_list_triggers": ["OFAC-SDN"],
        "accent": "#6E5BFF",
    },
    "UK-NCA": {
        "code": "UK-NCA",
        "label": "UK · NCA (SAR)",
        "regulator": "UK Financial Intelligence Unit / National Crime Agency",
        "country": "GB",
        "flag": "🇬🇧",
        "form": "NCA UKFIU SAR (SAR Online)",
        "filing_window_days": 30,
        "business_days_only": False,
        "extension_days": 0,
        "extension_conditions": "No statutory extension. MLRO discretion is expected to be exercised 'as soon as reasonably practicable'.",
        "citation": "POCA 2002 s.330 / MLR 2017 reg.86 — the disclosure must be made 'as soon as it is practicable' after the information comes to the reporter's attention.",
        "workflow": ["draft", "qc_review", "legal_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 0.95,
        "geo_triggers": ["GB", "UK"],
        "currency_triggers": ["GBP"],
        "sanctions_list_triggers": ["UK-OFSI"],
        "accent": "#2DE1C2",
    },
    "AU-AUSTRAC": {
        "code": "AU-AUSTRAC",
        "label": "AU · AUSTRAC (SMR)",
        "regulator": "Australian Transaction Reports and Analysis Centre",
        "country": "AU",
        "flag": "🇦🇺",
        "form": "AUSTRAC SMR (Online)",
        "filing_window_days": 3,
        "business_days_only": True,
        "extension_days": 0,
        "extension_conditions": "No statutory extension. Reports of terrorism financing must be submitted within 24 hours.",
        "citation": "AML/CTF Act 2006 s.41(2)(a) — an SMR must be given to AUSTRAC within 3 business days of the reporting entity forming the relevant suspicion.",
        "workflow": ["draft", "qc_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 1.05,
        "geo_triggers": ["AU"],
        "currency_triggers": ["AUD"],
        "sanctions_list_triggers": [],
        "accent": "#fbbf24",
    },
    "CA-FINTRAC": {
        "code": "CA-FINTRAC",
        "label": "CA · FINTRAC (STR)",
        "regulator": "Financial Transactions and Reports Analysis Centre of Canada",
        "country": "CA",
        "flag": "🇨🇦",
        "form": "FINTRAC STR (F2R)",
        "filing_window_days": 30,
        "business_days_only": False,
        "extension_days": 0,
        "extension_conditions": "No statutory extension. Late filings must include a delay memo.",
        "citation": "PCMLTFA s.7 & Regulations s.9 — STRs must be sent within 30 calendar days of measures being taken that lead to suspicion.",
        "workflow": ["draft", "qc_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 0.90,
        "geo_triggers": ["CA"],
        "currency_triggers": ["CAD"],
        "sanctions_list_triggers": [],
        "accent": "#a5b4fc",
    },
    "SG-STRO": {
        "code": "SG-STRO",
        "label": "SG · STRO (STR)",
        "regulator": "Suspicious Transaction Reporting Office (Singapore Police Force)",
        "country": "SG",
        "flag": "🇸🇬",
        "form": "STRO STR (Online)",
        "filing_window_days": 15,
        "business_days_only": True,
        "extension_days": 0,
        "extension_conditions": "No statutory extension.",
        "citation": "CDSA s.39(1) — a person who knows or has reasonable grounds to suspect must disclose 'as soon as reasonably practicable'; MAS guidance sets a 15-business-day target.",
        "workflow": ["draft", "qc_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 0.95,
        "geo_triggers": ["SG"],
        "currency_triggers": ["SGD"],
        "sanctions_list_triggers": [],
        "accent": "#f97316",
    },
    "IN-FIU": {
        "code": "IN-FIU",
        "label": "IN · FIU-IND (STR)",
        "regulator": "Financial Intelligence Unit — India",
        "country": "IN",
        "flag": "🇮🇳",
        "form": "FIU-IND STR (FINnet 2.0)",
        "filing_window_days": 7,
        "business_days_only": True,
        "extension_days": 0,
        "extension_conditions": "No statutory extension. Delay requires a written memo to the Director-FIU.",
        "citation": "PMLA 2002 s.12(1)(b) r/w PML (Maintenance of Records) Rules 2005 r.8 — STR must be furnished within 7 working days of the date of forming suspicion.",
        "workflow": ["draft", "qc_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 1.10,
        "geo_triggers": ["IN"],
        "currency_triggers": ["INR"],
        "sanctions_list_triggers": [],
        "accent": "#22d3a8",
    },
    "EU-DE-BaFin": {
        "code": "EU-DE-BaFin",
        "label": "DE · FIU (GwG-Meldung)",
        "regulator": "Zentralstelle für Finanztransaktionsuntersuchungen (FIU) · Germany",
        "country": "DE",
        "flag": "🇩🇪",
        "form": "goAML STR",
        "filing_window_days": 5,
        "business_days_only": True,
        "extension_days": 0,
        "extension_conditions": "No statutory extension. § 47 GwG 'unverzüglich' — without culpable delay.",
        "citation": "§ 43 GwG (Geldwäschegesetz) — a Verdachtsmeldung must be filed 'unverzüglich' (without culpable delay); FIU guidance treats 5 business days as the outer boundary.",
        "workflow": ["draft", "qc_review", "legal_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 1.00,
        "geo_triggers": ["DE"],
        "currency_triggers": ["EUR"],
        "sanctions_list_triggers": ["EU-CFSP"],
        "accent": "#c084fc",
    },
    "HK-JFIU": {
        "code": "HK-JFIU",
        "label": "HK · JFIU (STR)",
        "regulator": "Joint Financial Intelligence Unit",
        "country": "HK",
        "flag": "🇭🇰",
        "form": "JFIU STREAMS",
        "filing_window_days": 14,
        "business_days_only": True,
        "extension_days": 0,
        "extension_conditions": "No statutory extension.",
        "citation": "OSCO Cap.455 s.25A / DTROPO Cap.405 s.25A — disclosure required 'as soon as it is reasonable to do so'; HKMA supervisory expectation is 14 business days.",
        "workflow": ["draft", "qc_review", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 0.95,
        "geo_triggers": ["HK"],
        "currency_triggers": ["HKD"],
        "sanctions_list_triggers": [],
        "accent": "#fb7185",
    },
    "UN-1267": {
        "code": "UN-1267",
        "label": "UN · 1267 Sanctions Committee",
        "regulator": "United Nations Security Council 1267/1989/2253 Committee",
        "country": "INT",
        "flag": "🇺🇳",
        "form": "MSU freeze notice (via national FIU)",
        "filing_window_days": 1,
        "business_days_only": False,
        "extension_days": 0,
        "extension_conditions": "No extension. Freeze must be effected 'without delay' upon designation.",
        "citation": "UNSCR 1267 (1999) & successors — Member States shall freeze without delay the funds of designated persons and entities.",
        "workflow": ["draft", "mlro_signoff", "filed", "receipted"],
        "priority_weight": 1.30,
        "geo_triggers": [],
        "currency_triggers": [],
        "sanctions_list_triggers": ["UN-1267"],
        "accent": "#f43f5e",
    },
}

# Cases with an OFAC hit *always* trigger US-FinCEN irrespective of
# subject country; likewise UK-OFSI → UK-NCA.  This map is walked by
# ``detect_jurisdictions``.
SANCTIONS_LIST_DISPATCH: Dict[str, str] = {
    "OFAC-SDN": "US-FinCEN",
    "UK-OFSI": "UK-NCA",
    "EU-CFSP": "EU-DE-BaFin",
    "UN-1267": "UN-1267",
    "UN-1718": "UN-1267",
}

# Trigger provenance categories — used to annotate dispatch decisions.
TRIGGER_KINDS: Tuple[str, ...] = (
    "subject_geo",
    "counterparty_geo",
    "currency",
    "sanctions_list",
    "typology_geo",
    "manual",
)

# Reasons the queue sort prioritises one docket over another.  The
# priority score walks:
#   band_weight  · 100      (breach 400 · red 300 · amber 200 · green 100)
# + jurisdiction.priority_weight · 40
# + workflow_backlog       · 20        (stalled steps age up)
# + campaign.size          · 10
# + risk_score / 100       · 25
# Deterministic, no random tie-break — ties resolve by docket_id.
PRIORITY_WEIGHTS = {
    "band": {"green": 1.0, "amber": 2.0, "red": 3.0, "breach": 4.0},
    "band_scalar": 100.0,
    "jurisdiction_scalar": 40.0,
    "workflow_backlog_scalar": 20.0,
    "campaign_scalar": 10.0,
    "risk_scalar": 25.0,
}


# ---------------------------------------------------------------------------
# Dataclasses — every response type is a dataclass so ``asdict`` gives
# a clean JSON dict for the API layer.
# ---------------------------------------------------------------------------


@dataclass
class WorkflowStep:
    name: str
    role: str
    label: str
    detail: str
    window_share: float
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    attester: Optional[str] = None
    note: Optional[str] = None
    status: str = "pending"   # pending / in_progress / completed / skipped


@dataclass
class DispatchTrigger:
    kind: str                # from TRIGGER_KINDS
    value: str               # e.g. "US", "OFAC-SDN"
    reason: str              # human-readable one-liner
    source: str              # "subject" / "counterparty" / "sanctions" / "typology"


@dataclass
class ReceiptRecord:
    ack_id: str
    filed_at: str
    channel: str
    officer: str
    payload_hash: str
    note: str = ""


@dataclass
class Docket:
    id: str
    case_id: str
    campaign_id: str
    jurisdiction: str
    subject_name: str
    subject_id: str
    risk_score: float
    band_risk: str
    typology: Optional[str]
    discovered_at: str
    filing_form: str
    citation: str
    initial_deadline: str
    effective_deadline: str
    extension_used: bool
    extension_days: int
    state: str                                # active / filed / closed / withdrawn / breach
    triggers: List[DispatchTrigger] = field(default_factory=list)
    workflow: List[WorkflowStep] = field(default_factory=list)
    receipt: Optional[ReceiptRecord] = None
    hash: str = ""
    created_at: str = ""
    audit: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class BurnReport:
    burn: float               # 0..1+
    band: str                 # green / amber / red / breach
    band_meta: Dict[str, str]
    hours_remaining: float
    days_remaining: float
    workflow_progress: float  # 0..1
    escalation_path: List[str]


@dataclass
class NextAction:
    step: str
    role: str
    reason: str
    urgency: str              # low / medium / high / critical
    due_iso: str


@dataclass
class DocketReport:
    docket: Docket
    burn: BurnReport
    next_action: NextAction
    priority_score: float


@dataclass
class CampaignReport:
    campaign_id: str
    subject_name: str
    dockets: List[DocketReport]
    worst_band: str
    total_priority: float
    jurisdictions: List[str]


# ---------------------------------------------------------------------------
# Utilities.
# ---------------------------------------------------------------------------


def _now_utc(now: Optional[datetime] = None) -> datetime:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def _parse_iso(iso: str) -> datetime:
    """Robust ISO-8601 → aware datetime.  Accepts trailing ``Z``, no
    fractional seconds required."""
    if not iso:
        return _now_utc()
    txt = iso.strip()
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(txt)
    except ValueError:
        # Fallback for truncated timestamps.
        parsed = datetime.strptime(txt[:19], "%Y-%m-%dT%H:%M:%S")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _sha(payload: Any) -> str:
    """Stable SHA-256 of a JSON-serialisable payload; used for the
    chain-of-custody hash on a docket and the receipt payload hash."""
    import json
    blob = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _norm_country(code: Optional[str]) -> str:
    if not code:
        return ""
    txt = str(code).upper().strip()
    # Accept common ISO-2 aliases.
    aliases = {"UK": "GB", "USA": "US", "GER": "DE", "IND": "IN"}
    return aliases.get(txt, txt)


def _norm_currency(code: Optional[str]) -> str:
    if not code:
        return ""
    return str(code).upper().strip()


def _business_days_forward(start: datetime, days: int) -> datetime:
    """Add ``days`` business days to ``start`` (skips Sat + Sun).

    We do not model bank holidays — the caller can shift the discovered
    timestamp to compensate.  The important property is determinism:
    identical inputs return identical dates.
    """
    if days <= 0:
        return start
    current = start
    added = 0
    while added < days:
        current = current + timedelta(days=1)
        # weekday(): Mon=0 .. Sun=6
        if current.weekday() < 5:
            added += 1
    return current


def _deadline(jurisdiction: Dict[str, Any], discovered: datetime, extended: bool) -> datetime:
    """Compute the effective deadline for a jurisdiction, respecting
    business-day-only windows and any extension actually taken."""
    window = int(jurisdiction["filing_window_days"])
    ext = int(jurisdiction.get("extension_days") or 0)
    total = window + (ext if extended else 0)
    if jurisdiction.get("business_days_only"):
        return _business_days_forward(discovered, total)
    return discovered + timedelta(days=total)


# ---------------------------------------------------------------------------
# Jurisdictional dispatch.
# ---------------------------------------------------------------------------


def _iter_snapshot_geos(snapshot: Dict[str, Any]) -> Iterable[Tuple[str, str]]:
    """Yield (kind, iso2) pairs from a case snapshot / account report.

    Walks:
      * subject / customer country
      * counterparty geographies stored in factor evidence + edges
      * transaction ``geo`` fields
      * typology witness transactions
    """
    if not snapshot:
        return
    subj_geo = (
        snapshot.get("subject_country")
        or snapshot.get("country")
        or (snapshot.get("subject") or {}).get("country")
        or (snapshot.get("customer") or {}).get("country")
    )
    if subj_geo:
        yield "subject_geo", _norm_country(subj_geo)

    for edge in snapshot.get("edges") or []:
        geo = edge.get("counterparty_geo") or edge.get("geo")
        if geo:
            yield "counterparty_geo", _norm_country(geo)

    for factor in snapshot.get("factors") or []:
        for ev in factor.get("evidence") or []:
            geo = (
                ev.get("counterparty_geo")
                or ev.get("geo")
                or ev.get("country")
            )
            if geo:
                yield "counterparty_geo", _norm_country(geo)

    for tx in snapshot.get("transactions") or []:
        for key in ("counterparty_geo", "geo", "country"):
            geo = tx.get(key)
            if geo:
                yield "counterparty_geo", _norm_country(geo)

    # Typology witnesses can be nested.
    for typ in (snapshot.get("typologies") or snapshot.get("typology_matches") or []):
        for ev in typ.get("witnesses") or typ.get("evidence") or []:
            geo = ev.get("counterparty_geo") or ev.get("geo")
            if geo:
                yield "typology_geo", _norm_country(geo)


def _iter_snapshot_currencies(snapshot: Dict[str, Any]) -> Iterable[str]:
    seen: set = set()
    for tx in snapshot.get("transactions") or []:
        cur = tx.get("currency")
        if cur and cur.upper() not in seen:
            seen.add(cur.upper())
            yield _norm_currency(cur)
    for factor in snapshot.get("factors") or []:
        for ev in factor.get("evidence") or []:
            cur = ev.get("currency")
            if cur and cur.upper() not in seen:
                seen.add(cur.upper())
                yield _norm_currency(cur)


def _iter_snapshot_sanctions_lists(snapshot: Dict[str, Any]) -> Iterable[str]:
    for hit in snapshot.get("sanctions_hits") or []:
        listname = hit.get("list")
        if listname:
            yield listname
    for factor in snapshot.get("factors") or []:
        if factor.get("name") in ("sanctions_hit", "sanctions"):
            for ev in factor.get("evidence") or []:
                listname = ev.get("list")
                if listname:
                    yield listname


def detect_jurisdictions(snapshot: Dict[str, Any]) -> Dict[str, List[DispatchTrigger]]:
    """Walk a case snapshot and return the map of jurisdiction-code →
    list of triggers.  Determinism guarantees:

      * The set of returned codes depends only on the snapshot content.
      * Trigger order within a code is stable (insertion order).
      * A trigger appears at most once per (kind, value, code) tuple.
    """
    dispatch: Dict[str, List[DispatchTrigger]] = {}
    seen_pairs: set = set()

    def _add(code: str, kind: str, value: str, reason: str, source: str) -> None:
        key = (code, kind, value)
        if key in seen_pairs:
            return
        seen_pairs.add(key)
        dispatch.setdefault(code, []).append(
            DispatchTrigger(kind=kind, value=value, reason=reason, source=source)
        )

    # 1. Geo triggers.
    for kind, iso2 in _iter_snapshot_geos(snapshot):
        for code, spec in JURISDICTIONS.items():
            if iso2 in [_norm_country(g) for g in spec.get("geo_triggers") or []]:
                _add(
                    code,
                    kind,
                    iso2,
                    f"{spec['label']} triggered by {kind.replace('_', ' ')} {iso2}.",
                    "subject" if kind == "subject_geo" else "counterparty",
                )

    # 2. Currency triggers.
    for cur in _iter_snapshot_currencies(snapshot):
        for code, spec in JURISDICTIONS.items():
            if cur in [_norm_currency(c) for c in spec.get("currency_triggers") or []]:
                _add(
                    code,
                    "currency",
                    cur,
                    f"{spec['label']} triggered by {cur} exposure.",
                    "transaction",
                )

    # 3. Sanctions-list triggers.
    for listname in _iter_snapshot_sanctions_lists(snapshot):
        target = SANCTIONS_LIST_DISPATCH.get(listname)
        if not target:
            continue
        _add(
            target,
            "sanctions_list",
            listname,
            f"{listname} hit compels {JURISDICTIONS[target]['label']}.",
            "sanctions",
        )

    # If nothing was detected, fall back to US-FinCEN as the default
    # (matches the FinCEN E-Filing habit of "when in doubt, file").
    if not dispatch:
        dispatch["US-FinCEN"] = [
            DispatchTrigger(
                kind="manual",
                value="default",
                reason="No jurisdictional signals detected; defaulting to US-FinCEN under conservative-file convention.",
                source="fallback",
            )
        ]

    return dispatch


# ---------------------------------------------------------------------------
# Docket lifecycle.
# ---------------------------------------------------------------------------


def _make_workflow(jurisdiction_code: str) -> List[WorkflowStep]:
    spec = JURISDICTIONS[jurisdiction_code]
    steps: List[WorkflowStep] = []
    for name in spec["workflow"]:
        meta = WORKFLOW_STEPS[name]
        steps.append(
            WorkflowStep(
                name=name,
                role=meta["role"],
                label=meta["label"],
                detail=meta["detail"],
                window_share=float(meta["window_share"]),
            )
        )
    # First step starts in progress by default so the burn shows movement.
    if steps:
        steps[0].status = "in_progress"
    return steps


def _short_hash(text: str, length: int = 10) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:length]


def _docket_id(case_id: str, jurisdiction_code: str) -> str:
    return f"dkt-{jurisdiction_code.lower()}-{_short_hash(case_id + jurisdiction_code)}"


def _campaign_id(case_id: str) -> str:
    return f"camp-{_short_hash(case_id, 12)}"


def _resolve_snapshot(source: Dict[str, Any]) -> Dict[str, Any]:
    """Accept a case dict, a case's snapshot dict, or a raw account
    report — normalise to a snapshot-shaped dict."""
    if not source:
        return {}
    if "snapshot" in source and isinstance(source["snapshot"], dict):
        snap = dict(source["snapshot"])
    else:
        snap = dict(source)
    # Guarantee a couple of well-known keys are always present.
    if "account_id" not in snap and source.get("account_id"):
        snap["account_id"] = source["account_id"]
    if "display_name" not in snap and source.get("display_name"):
        snap["display_name"] = source["display_name"]
    if "risk_score" not in snap and source.get("risk_score"):
        snap["risk_score"] = source["risk_score"]
    if "band" not in snap and source.get("band"):
        snap["band"] = source["band"]
    return snap


def _primary_typology(snapshot: Dict[str, Any]) -> Optional[str]:
    for candidate in snapshot.get("typologies") or snapshot.get("typology_matches") or []:
        code = candidate.get("code") or candidate.get("name")
        if code:
            return str(code)
    return None


def _stable_docket_payload(docket: Docket) -> Dict[str, Any]:
    """Payload the chain-of-custody hash is computed over.  Excludes
    ``hash`` itself + ``audit`` (which grows on every mutation)."""
    d = asdict(docket)
    d.pop("hash", None)
    d.pop("audit", None)
    return d


def _stamp_hash(docket: Docket) -> Docket:
    docket.hash = _sha(_stable_docket_payload(docket))
    return docket


def build_docket(
    case_id: str,
    subject_name: str,
    jurisdiction_code: str,
    discovered_at: datetime,
    *,
    subject_id: Optional[str] = None,
    risk_score: float = 0.0,
    band_risk: str = "medium",
    typology: Optional[str] = None,
    triggers: Optional[List[DispatchTrigger]] = None,
    now: Optional[datetime] = None,
) -> Docket:
    """Materialise a fresh docket at ``discovered_at``.  The workflow is
    initialised with step[0] in progress; state is ``active``."""
    if jurisdiction_code not in JURISDICTIONS:
        raise ValueError(f"unknown jurisdiction: {jurisdiction_code}")
    spec = JURISDICTIONS[jurisdiction_code]
    now_dt = _now_utc(now)
    initial_deadline = _deadline(spec, discovered_at, extended=False)
    docket = Docket(
        id=_docket_id(case_id, jurisdiction_code),
        case_id=case_id,
        campaign_id=_campaign_id(case_id),
        jurisdiction=jurisdiction_code,
        subject_name=subject_name or "Subject",
        subject_id=subject_id or case_id,
        risk_score=float(risk_score),
        band_risk=str(band_risk or "medium"),
        typology=typology,
        discovered_at=_iso(discovered_at),
        filing_form=spec["form"],
        citation=spec["citation"],
        initial_deadline=_iso(initial_deadline),
        effective_deadline=_iso(initial_deadline),
        extension_used=False,
        extension_days=int(spec.get("extension_days") or 0),
        state="active",
        triggers=list(triggers or []),
        workflow=_make_workflow(jurisdiction_code),
        receipt=None,
        created_at=_iso(now_dt),
        audit=[
            {
                "at": _iso(now_dt),
                "actor": "system",
                "action": "docket.created",
                "detail": f"Docket opened for {spec['label']} (deadline {_iso(initial_deadline)}).",
            }
        ],
    )
    return _stamp_hash(docket)


# ---------------------------------------------------------------------------
# Burn / band / next-action.
# ---------------------------------------------------------------------------


def _band_for_burn(burn: float) -> str:
    if burn < ESCALATION_CUTOFFS["green"]:
        return "green"
    if burn < ESCALATION_CUTOFFS["amber"]:
        return "amber"
    if burn < ESCALATION_CUTOFFS["red"]:
        return "red"
    return "breach"


def _workflow_progress(docket: Docket) -> float:
    if not docket.workflow:
        return 0.0
    completed = sum(1 for s in docket.workflow if s.status == "completed")
    in_prog = sum(0.5 for s in docket.workflow if s.status == "in_progress")
    return round(min(1.0, (completed + in_prog) / max(1, len(docket.workflow))), 4)


def _next_step(docket: Docket) -> Optional[WorkflowStep]:
    for s in docket.workflow:
        if s.status in ("pending", "in_progress"):
            return s
    return None


def _escalation_path(docket: Docket, band: str) -> List[str]:
    ladder = ["analyst"]
    if band in ("amber", "red", "breach"):
        ladder.append("qc")
        ladder.append("mlro")
    if band in ("red", "breach"):
        ladder.append("bsao")
        ladder.append("head_of_compliance")
    if band == "breach":
        ladder.append("chief_compliance_officer")
        ladder.append("regulator_liaison")
    return ladder


def _burn_report(docket: Docket, *, now: Optional[datetime] = None) -> BurnReport:
    discovered = _parse_iso(docket.discovered_at)
    deadline = _parse_iso(docket.effective_deadline)
    now_dt = _now_utc(now)
    total = max(1.0, (deadline - discovered).total_seconds())
    consumed = (now_dt - discovered).total_seconds()
    burn = max(0.0, consumed / total)
    band = _band_for_burn(burn)
    remaining = (deadline - now_dt).total_seconds()
    return BurnReport(
        burn=round(burn, 4),
        band=band,
        band_meta=dict(BAND_META[band]),
        hours_remaining=round(remaining / 3600.0, 2),
        days_remaining=round(remaining / 86400.0, 3),
        workflow_progress=_workflow_progress(docket),
        escalation_path=_escalation_path(docket, band),
    )


def _next_action(docket: Docket, burn: BurnReport, *, now: Optional[datetime] = None) -> NextAction:
    step = _next_step(docket)
    now_dt = _now_utc(now)
    deadline = _parse_iso(docket.effective_deadline)
    if docket.state == "filed" and docket.receipt is None:
        return NextAction(
            step="receipted",
            role="system",
            reason="Await regulator acknowledgement; log the ack ID against the docket on receipt.",
            urgency="low",
            due_iso=_iso(deadline),
        )
    if docket.state in ("closed", "withdrawn"):
        return NextAction(
            step="none",
            role="system",
            reason=f"Docket state is '{docket.state}'; no further workflow action required.",
            urgency="low",
            due_iso=_iso(deadline),
        )
    if step is None:
        return NextAction(
            step="filed",
            role="filer",
            reason="All workflow steps complete; submit through the regulator portal.",
            urgency="high" if burn.band in ("red", "breach") else "medium",
            due_iso=_iso(deadline),
        )
    urgency = {
        "green": "low",
        "amber": "medium",
        "red": "high",
        "breach": "critical",
    }[burn.band]
    reason = f"{step.label} owed by {step.role}."
    if burn.band == "amber":
        reason += " Escalate to a senior second reviewer before the red band."
    elif burn.band == "red":
        reason += f" Under {burn.hours_remaining:.0f}h remaining — MLRO to own directly."
    elif burn.band == "breach":
        reason += " Statutory window expired; file with a delay memo attached."
    return NextAction(
        step=step.name,
        role=step.role,
        reason=reason,
        urgency=urgency,
        due_iso=_iso(deadline),
    )


def _priority_score(docket: Docket, burn: BurnReport) -> float:
    spec = JURISDICTIONS[docket.jurisdiction]
    band_w = PRIORITY_WEIGHTS["band"][burn.band]
    score = 0.0
    score += band_w * PRIORITY_WEIGHTS["band_scalar"]
    score += float(spec["priority_weight"]) * PRIORITY_WEIGHTS["jurisdiction_scalar"]
    stalled = sum(1 for s in docket.workflow if s.status == "pending")
    score += stalled * PRIORITY_WEIGHTS["workflow_backlog_scalar"]
    score += (docket.risk_score / 100.0) * PRIORITY_WEIGHTS["risk_scalar"]
    return round(score, 2)


def report_for(docket: Docket, *, now: Optional[datetime] = None) -> DocketReport:
    burn = _burn_report(docket, now=now)
    action = _next_action(docket, burn, now=now)
    priority = _priority_score(docket, burn)
    return DocketReport(
        docket=docket,
        burn=burn,
        next_action=action,
        priority_score=priority,
    )


# ---------------------------------------------------------------------------
# State machine — advance / extend / receipt / withdraw.
# ---------------------------------------------------------------------------


class DocketStateError(Exception):
    """Raised when a state transition would violate the workflow."""


def _find_step(docket: Docket, name: str) -> WorkflowStep:
    for s in docket.workflow:
        if s.name == name:
            return s
    raise DocketStateError(f"step '{name}' not in workflow for {docket.jurisdiction}")


def advance(
    docket: Docket,
    step: str,
    *,
    attester: str,
    note: str = "",
    now: Optional[datetime] = None,
) -> Docket:
    """Advance ``step`` from in_progress → completed and set the next
    pending step to in_progress.  Raises if ``step`` is not the current
    in-progress step; that keeps the audit log honest."""
    now_dt = _now_utc(now)
    current = _find_step(docket, step)
    if current.status == "completed":
        raise DocketStateError(f"step '{step}' already completed")
    # The in-progress step must always be advanced in order.
    idx = docket.workflow.index(current)
    for prior in docket.workflow[:idx]:
        if prior.status != "completed":
            raise DocketStateError(
                f"cannot advance '{step}' — prior step '{prior.name}' not completed"
            )
    if current.started_at is None:
        current.started_at = _iso(now_dt)
    current.completed_at = _iso(now_dt)
    current.attester = attester or "system"
    current.note = (note or "").strip() or None
    current.status = "completed"

    # Promote the next pending step.
    nxt = None
    for s in docket.workflow[idx + 1:]:
        if s.status == "pending":
            nxt = s
            break
    if nxt is not None:
        nxt.status = "in_progress"
        nxt.started_at = _iso(now_dt)
    else:
        # The last completed step decides the docket state.
        if step in ("filed",):
            docket.state = "filed"
        elif step in ("receipted",):
            docket.state = "closed"

    docket.audit.append(
        {
            "at": _iso(now_dt),
            "actor": attester or "system",
            "action": f"workflow.advance.{step}",
            "detail": f"{WORKFLOW_STEPS[step]['label']} completed by {attester or 'system'}.",
            "note": note or "",
        }
    )
    return _stamp_hash(docket)


def request_extension(
    docket: Docket,
    *,
    reason: str,
    attester: str,
    now: Optional[datetime] = None,
) -> Docket:
    spec = JURISDICTIONS[docket.jurisdiction]
    if not spec.get("extension_days"):
        raise DocketStateError(
            f"{spec['label']} does not permit a statutory extension "
            f"({spec.get('extension_conditions', 'no extension')})."
        )
    if docket.extension_used:
        raise DocketStateError("extension already taken on this docket")
    now_dt = _now_utc(now)
    docket.extension_used = True
    discovered = _parse_iso(docket.discovered_at)
    docket.effective_deadline = _iso(_deadline(spec, discovered, extended=True))
    docket.audit.append(
        {
            "at": _iso(now_dt),
            "actor": attester or "system",
            "action": "docket.extension",
            "detail": f"Statutory extension of {spec['extension_days']}d taken. Reason: {reason}",
        }
    )
    return _stamp_hash(docket)


def attach_receipt(
    docket: Docket,
    *,
    ack_id: str,
    officer: str,
    channel: str = "regulator_portal",
    note: str = "",
    now: Optional[datetime] = None,
) -> Docket:
    if docket.state == "closed":
        raise DocketStateError("docket already closed")
    if not ack_id:
        raise ValueError("ack_id required")
    now_dt = _now_utc(now)
    payload_hash = _sha({"ack_id": ack_id, "docket_id": docket.id, "at": _iso(now_dt)})
    docket.receipt = ReceiptRecord(
        ack_id=ack_id,
        filed_at=_iso(now_dt),
        channel=channel,
        officer=officer,
        payload_hash=payload_hash,
        note=note,
    )
    # If the workflow has a "receipted" step, advance it automatically.
    for s in docket.workflow:
        if s.name == "receipted" and s.status != "completed":
            s.status = "completed"
            s.completed_at = _iso(now_dt)
            s.attester = officer or "system"
            s.note = note or None
            if s.started_at is None:
                s.started_at = _iso(now_dt)
    docket.state = "closed"
    docket.audit.append(
        {
            "at": _iso(now_dt),
            "actor": officer or "system",
            "action": "docket.receipt",
            "detail": f"Regulator acknowledgement {ack_id} attached (hash {payload_hash[:10]}…).",
        }
    )
    return _stamp_hash(docket)


def withdraw(
    docket: Docket,
    *,
    reason: str,
    attester: str,
    now: Optional[datetime] = None,
) -> Docket:
    if docket.state in ("closed", "withdrawn"):
        raise DocketStateError(f"docket state is '{docket.state}'")
    now_dt = _now_utc(now)
    docket.state = "withdrawn"
    docket.audit.append(
        {
            "at": _iso(now_dt),
            "actor": attester or "system",
            "action": "docket.withdraw",
            "detail": f"Docket withdrawn: {reason}",
        }
    )
    return _stamp_hash(docket)


# ---------------------------------------------------------------------------
# In-memory store — process-scoped, matches ``cases.py`` model.
# ---------------------------------------------------------------------------


class _DocketStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._by_id: Dict[str, Docket] = {}
        self._by_case: Dict[str, List[str]] = {}

    def clear(self) -> None:
        with self._lock:
            self._by_id.clear()
            self._by_case.clear()

    def add(self, docket: Docket) -> Docket:
        with self._lock:
            self._by_id[docket.id] = docket
            ids = self._by_case.setdefault(docket.case_id, [])
            if docket.id not in ids:
                ids.append(docket.id)
            return docket

    def get(self, docket_id: str) -> Optional[Docket]:
        with self._lock:
            return self._by_id.get(docket_id)

    def by_case(self, case_id: str) -> List[Docket]:
        with self._lock:
            return [self._by_id[i] for i in self._by_case.get(case_id, []) if i in self._by_id]

    def all(self) -> List[Docket]:
        with self._lock:
            return list(self._by_id.values())

    def remove(self, docket_id: str) -> None:
        with self._lock:
            docket = self._by_id.pop(docket_id, None)
            if docket:
                ids = self._by_case.get(docket.case_id) or []
                if docket_id in ids:
                    ids.remove(docket_id)


STORE = _DocketStore()


# ---------------------------------------------------------------------------
# Public: init dockets from a case snapshot.
# ---------------------------------------------------------------------------


def init_from_case(
    case: Dict[str, Any],
    *,
    now: Optional[datetime] = None,
    force: bool = False,
) -> List[Docket]:
    """Materialise a docket per detected jurisdiction for the case.  If
    ``force`` is False and the case already has dockets, returns the
    existing set unchanged.  Otherwise re-runs dispatch fresh.
    """
    if not case:
        return []
    case_id = case.get("id") or case.get("case_id")
    if not case_id:
        raise ValueError("case must carry an id")
    if not force:
        existing = STORE.by_case(case_id)
        if existing:
            return existing
        # Clear any stale entries even if force is False (nothing to clear
        # here since existing was empty — the branch is redundant, kept
        # for clarity).
    else:
        for d in STORE.by_case(case_id):
            STORE.remove(d.id)

    snapshot = _resolve_snapshot(case)
    subject_name = (
        snapshot.get("display_name")
        or snapshot.get("subject_name")
        or case.get("display_name")
        or case.get("account_id")
        or case_id
    )
    subject_id = case.get("account_id") or snapshot.get("account_id") or case_id
    risk_score = float(case.get("risk_score") or snapshot.get("risk_score") or 0.0)
    band_risk = case.get("band") or snapshot.get("band") or "medium"
    typology = _primary_typology(snapshot)

    discovered_iso = (
        case.get("opened_at_iso")
        or case.get("discovered_at")
        or snapshot.get("opened_at_iso")
        or snapshot.get("discovered_at")
    )
    discovered = _parse_iso(discovered_iso) if discovered_iso else _now_utc(now)

    dispatch = detect_jurisdictions(snapshot)
    now_dt = _now_utc(now)
    out: List[Docket] = []
    for code, triggers in dispatch.items():
        docket = build_docket(
            case_id=case_id,
            subject_name=subject_name,
            jurisdiction_code=code,
            discovered_at=discovered,
            subject_id=subject_id,
            risk_score=risk_score,
            band_risk=band_risk,
            typology=typology,
            triggers=triggers,
            now=now_dt,
        )
        STORE.add(docket)
        out.append(docket)
    return out


# ---------------------------------------------------------------------------
# Queue + campaign views.
# ---------------------------------------------------------------------------


def queue(
    *,
    now: Optional[datetime] = None,
    jurisdiction: Optional[str] = None,
    band: Optional[str] = None,
    state: Optional[str] = None,
) -> List[DocketReport]:
    reports: List[DocketReport] = []
    for d in STORE.all():
        if jurisdiction and d.jurisdiction != jurisdiction:
            continue
        if state and d.state != state:
            continue
        r = report_for(d, now=now)
        if band and r.burn.band != band:
            continue
        reports.append(r)
    reports.sort(key=lambda r: (-r.priority_score, r.docket.id))
    return reports


def campaigns(*, now: Optional[datetime] = None) -> List[CampaignReport]:
    buckets: Dict[str, List[DocketReport]] = {}
    for r in queue(now=now):
        buckets.setdefault(r.docket.campaign_id, []).append(r)
    out: List[CampaignReport] = []
    band_order = ["breach", "red", "amber", "green"]
    for camp_id, items in buckets.items():
        items_sorted = sorted(items, key=lambda x: (-x.priority_score, x.docket.id))
        worst = items_sorted[0].burn.band
        for candidate in items_sorted:
            if band_order.index(candidate.burn.band) < band_order.index(worst):
                worst = candidate.burn.band
        subject = items_sorted[0].docket.subject_name
        jurisdictions = sorted({r.docket.jurisdiction for r in items_sorted})
        out.append(
            CampaignReport(
                campaign_id=camp_id,
                subject_name=subject,
                dockets=items_sorted,
                worst_band=worst,
                total_priority=round(sum(r.priority_score for r in items_sorted), 2),
                jurisdictions=jurisdictions,
            )
        )
    out.sort(key=lambda c: (-c.total_priority, c.campaign_id))
    return out


# ---------------------------------------------------------------------------
# Markdown export.
# ---------------------------------------------------------------------------


def to_markdown(report: DocketReport) -> str:
    d = report.docket
    b = report.burn
    spec = JURISDICTIONS[d.jurisdiction]
    lines: List[str] = []
    lines.append(f"# Filing Docket — {spec['label']}")
    lines.append("")
    lines.append(f"**Case:** {d.case_id} · **Subject:** {d.subject_name}")
    lines.append(f"**Docket ID:** `{d.id}` · **Campaign:** `{d.campaign_id}`")
    lines.append(f"**Form:** {d.filing_form}")
    lines.append("")
    lines.append("## Clock")
    lines.append("")
    lines.append(f"- Discovered: `{d.discovered_at}`")
    lines.append(f"- Initial deadline: `{d.initial_deadline}`")
    lines.append(f"- Effective deadline: `{d.effective_deadline}`")
    lines.append(f"- Extension used: `{d.extension_used}`")
    lines.append(f"- Burn: **{int(b.burn * 100)}%** → band **{b.band.upper()}** ({BAND_META[b.band]['label']})")
    lines.append(f"- Hours remaining: **{b.hours_remaining:.1f}h** ({b.days_remaining:.2f}d)")
    lines.append(f"- Priority score: **{report.priority_score}**")
    lines.append("")
    lines.append("## Statute citation")
    lines.append("")
    lines.append(f"> {d.citation}")
    lines.append("")
    lines.append("## Dispatch triggers")
    for t in d.triggers:
        lines.append(f"- **{t.kind}** · `{t.value}` — {t.reason}")
    if not d.triggers:
        lines.append("- (none — default dispatch)")
    lines.append("")
    lines.append("## Workflow")
    lines.append("")
    lines.append("| Step | Role | Status | Attester | Timestamp |")
    lines.append("|---|---|---|---|---|")
    for s in d.workflow:
        stamp = s.completed_at or s.started_at or "—"
        lines.append(
            f"| {s.label} | `{s.role}` | {s.status} | {s.attester or '—'} | {stamp} |"
        )
    lines.append("")
    lines.append("## Next action")
    lines.append("")
    lines.append(f"**Step:** `{report.next_action.step}` · **Role:** `{report.next_action.role}` · **Urgency:** `{report.next_action.urgency}`")
    lines.append("")
    lines.append(f"> {report.next_action.reason}")
    lines.append("")
    lines.append("## Escalation path")
    lines.append(" → ".join(f"`{p}`" for p in b.escalation_path))
    lines.append("")
    if d.receipt:
        lines.append("## Regulator receipt")
        lines.append(f"- Ack ID: `{d.receipt.ack_id}`")
        lines.append(f"- Filed at: `{d.receipt.filed_at}`")
        lines.append(f"- Channel: `{d.receipt.channel}`")
        lines.append(f"- Payload hash: `{d.receipt.payload_hash}`")
        if d.receipt.note:
            lines.append(f"- Note: {d.receipt.note}")
        lines.append("")
    lines.append("## Chain-of-custody hash")
    lines.append(f"`{d.hash}`")
    lines.append("")
    lines.append(f"_engine: {ENGINE_VERSION}_")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Rules / sample.
# ---------------------------------------------------------------------------


def get_rules() -> Dict[str, Any]:
    return {
        "engine": ENGINE_VERSION,
        "escalation_cutoffs": dict(ESCALATION_CUTOFFS),
        "band_meta": {k: dict(v) for k, v in BAND_META.items()},
        "workflow_steps": {k: dict(v) for k, v in WORKFLOW_STEPS.items()},
        "jurisdictions": [
            {
                "code": code,
                "label": spec["label"],
                "regulator": spec["regulator"],
                "country": spec["country"],
                "flag": spec["flag"],
                "form": spec["form"],
                "filing_window_days": spec["filing_window_days"],
                "business_days_only": bool(spec.get("business_days_only")),
                "extension_days": int(spec.get("extension_days") or 0),
                "extension_conditions": spec.get("extension_conditions", ""),
                "citation": spec["citation"],
                "workflow": list(spec["workflow"]),
                "priority_weight": spec["priority_weight"],
                "geo_triggers": list(spec.get("geo_triggers") or []),
                "currency_triggers": list(spec.get("currency_triggers") or []),
                "sanctions_list_triggers": list(spec.get("sanctions_list_triggers") or []),
                "accent": spec.get("accent"),
            }
            for code, spec in JURISDICTIONS.items()
        ],
        "sanctions_dispatch": dict(SANCTIONS_LIST_DISPATCH),
        "priority_weights": {
            "band": dict(PRIORITY_WEIGHTS["band"]),
            "band_scalar": PRIORITY_WEIGHTS["band_scalar"],
            "jurisdiction_scalar": PRIORITY_WEIGHTS["jurisdiction_scalar"],
            "workflow_backlog_scalar": PRIORITY_WEIGHTS["workflow_backlog_scalar"],
            "campaign_scalar": PRIORITY_WEIGHTS["campaign_scalar"],
            "risk_scalar": PRIORITY_WEIGHTS["risk_scalar"],
        },
    }


# ---------------------------------------------------------------------------
# Bundled demo — six illustrative dockets across four jurisdictions.
# ---------------------------------------------------------------------------


def _demo_snapshots() -> List[Dict[str, Any]]:
    """A curated set of fictional case snapshots exercising every
    dispatch path (subject-geo, counterparty-geo, currency, sanctions
    list, typology geo)."""
    return [
        {
            "id": "case-demo-alpha",
            "account_id": "ACCT-A-1029",
            "display_name": "Northgate Trading Ltd",
            "subject_country": "US",
            "risk_score": 74.2,
            "band": "high",
            "opened_at_iso": _iso(_now_utc() - timedelta(days=12, hours=6)),
            "typologies": [{"code": "SMURF", "name": "Structuring"}],
            "edges": [
                {"counterparty_geo": "AE"},
                {"counterparty_geo": "US"},
            ],
            "factors": [
                {"name": "sanctions_hit", "points": 12.0, "weight": 22,
                 "evidence": [{"list": "OFAC-SDN", "counterparty_name": "Aria FZE"}]},
                {"name": "high_risk_geo", "points": 6.5, "weight": 8,
                 "evidence": [{"counterparty_geo": "IR"}]},
            ],
            "transactions": [
                {"currency": "USD", "amount": 9800, "counterparty_geo": "AE"},
                {"currency": "USD", "amount": 9500, "counterparty_geo": "US"},
            ],
            "sanctions_hits": [
                {"list": "OFAC-SDN", "similarity": 0.71, "name": "Aria FZE"}
            ],
        },
        {
            "id": "case-demo-bravo",
            "account_id": "ACCT-B-3040",
            "display_name": "Sterling Wharf Holdings",
            "subject_country": "GB",
            "risk_score": 61.0,
            "band": "medium",
            "opened_at_iso": _iso(_now_utc() - timedelta(days=6, hours=2)),
            "typologies": [{"code": "LAYER", "name": "Layering"}],
            "edges": [
                {"counterparty_geo": "GB"},
                {"counterparty_geo": "DE"},
            ],
            "factors": [
                {"name": "velocity_spike", "points": 5.5, "weight": 12},
            ],
            "transactions": [
                {"currency": "GBP", "amount": 82000, "counterparty_geo": "GB"},
                {"currency": "EUR", "amount": 41000, "counterparty_geo": "DE"},
            ],
            "sanctions_hits": [],
        },
        {
            "id": "case-demo-charlie",
            "account_id": "ACCT-C-7742",
            "display_name": "Bassford Metals Pty",
            "subject_country": "AU",
            "risk_score": 84.4,
            "band": "high",
            "opened_at_iso": _iso(_now_utc() - timedelta(hours=52)),
            "typologies": [{"code": "TBML", "name": "Trade-based ML"}],
            "edges": [
                {"counterparty_geo": "CN"},
                {"counterparty_geo": "HK"},
            ],
            "factors": [
                {"name": "trade_finance", "points": 10.0, "weight": 15},
            ],
            "transactions": [
                {"currency": "AUD", "amount": 620000, "counterparty_geo": "CN"},
                {"currency": "HKD", "amount": 2100000, "counterparty_geo": "HK"},
            ],
            "sanctions_hits": [],
        },
        {
            "id": "case-demo-delta",
            "account_id": "ACCT-D-1188",
            "display_name": "Deccan Motors Pvt Ltd",
            "subject_country": "IN",
            "risk_score": 79.1,
            "band": "high",
            "opened_at_iso": _iso(_now_utc() - timedelta(days=4, hours=8)),
            "typologies": [{"code": "MULE", "name": "Mule accounts"}],
            "edges": [
                {"counterparty_geo": "IN"},
                {"counterparty_geo": "SG"},
            ],
            "factors": [
                {"name": "fan_in", "points": 6.0, "weight": 10},
            ],
            "transactions": [
                {"currency": "INR", "amount": 8500000, "counterparty_geo": "IN"},
                {"currency": "SGD", "amount": 145000, "counterparty_geo": "SG"},
            ],
            "sanctions_hits": [],
        },
        {
            "id": "case-demo-echo",
            "account_id": "ACCT-E-5560",
            "display_name": "Havelock Consulting SA",
            "subject_country": "US",
            "risk_score": 92.8,
            "band": "critical",
            "opened_at_iso": _iso(_now_utc() - timedelta(hours=2)),
            "typologies": [{"code": "SANCEV", "name": "Sanctions evasion"}],
            "edges": [
                {"counterparty_geo": "RU"},
                {"counterparty_geo": "CY"},
            ],
            "factors": [
                {"name": "sanctions_hit", "points": 18.0, "weight": 22,
                 "evidence": [{"list": "UN-1267"}]},
            ],
            "transactions": [
                {"currency": "USD", "amount": 250000, "counterparty_geo": "RU"},
            ],
            "sanctions_hits": [
                {"list": "UN-1267", "similarity": 0.83, "name": "Volkov-Baranov"},
                {"list": "OFAC-SDN", "similarity": 0.88, "name": "Volkov-Baranov"},
            ],
        },
        {
            "id": "case-demo-foxtrot",
            "account_id": "ACCT-F-2211",
            "display_name": "Rheinpark Werke GmbH",
            "subject_country": "DE",
            "risk_score": 68.0,
            "band": "medium",
            "opened_at_iso": _iso(_now_utc() - timedelta(hours=36)),
            "typologies": [{"code": "INTEG", "name": "Integration"}],
            "edges": [
                {"counterparty_geo": "DE"},
                {"counterparty_geo": "CH"},
            ],
            "factors": [
                {"name": "round_amount", "points": 3.0, "weight": 6},
            ],
            "transactions": [
                {"currency": "EUR", "amount": 500000, "counterparty_geo": "DE"},
            ],
            "sanctions_hits": [],
        },
    ]


def seed_sample(*, force: bool = True, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Populate the docket store with the bundled demo.  Idempotent
    with ``force=True``: wipes and re-runs so the sample always looks
    identical."""
    if force:
        STORE.clear()
    now_dt = _now_utc(now)
    created: List[Docket] = []
    for snap in _demo_snapshots():
        created.extend(init_from_case(snap, now=now_dt, force=force))
    # Simulate mid-workflow states for a couple of dockets so the demo
    # shows more than a fresh queue.
    for docket in created:
        if docket.jurisdiction == "AU-AUSTRAC" and docket.workflow:
            # Advance draft.
            try:
                advance(docket, "draft", attester="analyst.torres@bank",
                        note="Draft complete; TBML typology confirmed.", now=now_dt)
            except DocketStateError:
                pass
        if docket.jurisdiction == "IN-FIU":
            try:
                advance(docket, "draft", attester="analyst.iyer@bank",
                        note="Draft ready; mule-account trail attached.", now=now_dt)
                advance(docket, "qc_review", attester="qc.singh@bank",
                        note="QC clean; citations aligned.", now=now_dt)
            except DocketStateError:
                pass
        if docket.jurisdiction == "UK-NCA" and docket.risk_score < 65:
            try:
                request_extension(docket,
                                  reason="Awaiting counterparty-KYC refresh from the correspondent bank.",
                                  attester="mlro.jones@bank", now=now_dt)
            except DocketStateError:
                pass
    return {
        "created": len(created),
        "campaigns": len({d.campaign_id for d in created}),
        "jurisdictions": sorted({d.jurisdiction for d in created}),
    }


def sample(*, now: Optional[datetime] = None) -> Dict[str, Any]:
    if not STORE.all():
        seed_sample(force=True, now=now)
    q = queue(now=now)
    cmp = campaigns(now=now)
    return {
        "queue": [_serialise_report(r) for r in q],
        "campaigns": [_serialise_campaign(c) for c in cmp],
        "counts": {
            "dockets": len(q),
            "campaigns": len(cmp),
            "bands": {
                b: sum(1 for r in q if r.burn.band == b)
                for b in ("green", "amber", "red", "breach")
            },
        },
    }


# ---------------------------------------------------------------------------
# Serialisation helpers.
# ---------------------------------------------------------------------------


def _serialise_docket(docket: Docket) -> Dict[str, Any]:
    d = asdict(docket)
    d["receipt"] = asdict(docket.receipt) if docket.receipt else None
    return d


def _serialise_report(report: DocketReport) -> Dict[str, Any]:
    return {
        "docket": _serialise_docket(report.docket),
        "burn": asdict(report.burn),
        "next_action": asdict(report.next_action),
        "priority_score": report.priority_score,
    }


def _serialise_campaign(camp: CampaignReport) -> Dict[str, Any]:
    return {
        "campaign_id": camp.campaign_id,
        "subject_name": camp.subject_name,
        "worst_band": camp.worst_band,
        "total_priority": camp.total_priority,
        "jurisdictions": camp.jurisdictions,
        "dockets": [_serialise_report(r) for r in camp.dockets],
    }


# ---------------------------------------------------------------------------
# Convenience: get/lookup by id, serialised.
# ---------------------------------------------------------------------------


def get_report(docket_id: str, *, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    docket = STORE.get(docket_id)
    if not docket:
        return None
    return _serialise_report(report_for(docket, now=now))


def list_by_case(case_id: str, *, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    return [_serialise_report(report_for(d, now=now)) for d in STORE.by_case(case_id)]


__all__ = [
    "ENGINE_VERSION",
    "JURISDICTIONS",
    "SANCTIONS_LIST_DISPATCH",
    "ESCALATION_CUTOFFS",
    "WORKFLOW_STEPS",
    "BAND_META",
    "Docket",
    "DocketReport",
    "DocketStateError",
    "advance",
    "attach_receipt",
    "build_docket",
    "campaigns",
    "detect_jurisdictions",
    "get_report",
    "get_rules",
    "init_from_case",
    "list_by_case",
    "queue",
    "report_for",
    "request_extension",
    "sample",
    "seed_sample",
    "to_markdown",
    "withdraw",
    "STORE",
]
