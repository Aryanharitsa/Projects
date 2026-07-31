"""TITAN API gateway.

Speaks to:
- ai-ocr (KYC document → IPFS pin + sha256 hash)
- AttestationRegistry (records the doc hash on-chain)
- ai-aml (delegates AML scoring; exposed here so the frontend has one base URL)

Adds two things this layer didn't have before:
- /attest/{docHash}      verifier-grade lookup of an on-chain attestation
- /attestations/recent   indexed Attested events for the explorer UI
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from web3 import Web3

# ----- config

KYC_SVC = os.getenv("KYC_SVC", "http://ai-ocr:8001")
AML_SVC = os.getenv("AML_SVC", "http://ai-aml:8002")
CHAIN_RPC = os.getenv("CHAIN_RPC", "http://hardhat:8545")
PRIV = os.getenv("ATTESTER_PRIV_KEY")
REGISTRY_FILE = os.getenv("REGISTRY_ADDRESS_FILE", "/blk/registry_address.txt")
EXPLORER_LOOKBACK_BLOCKS = int(os.getenv("EXPLORER_LOOKBACK_BLOCKS", "5000"))

with open(REGISTRY_FILE) as f:
    REGISTRY_ADDR = f.read().strip()

ABI = json.loads(open("/app/abi.json").read())

w3 = Web3(Web3.HTTPProvider(CHAIN_RPC))
contract = w3.eth.contract(address=Web3.to_checksum_address(REGISTRY_ADDR), abi=ABI)
acct = w3.eth.account.from_key(PRIV) if PRIV else None

app = FastAPI(
    title="TITAN API",
    description="KYC ingest + on-chain attestation + AML delegation.",
    version="2.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----- models


class KYCResp(BaseModel):
    ipfsCid: str
    docHash: str
    onchainTx: str
    blockNumber: int
    subject: str
    verifierId: str


class Attestation(BaseModel):
    docHash: str
    subject: str
    verifierId: str
    timestamp: int
    timestampIso: str
    found: bool
    blockNumber: Optional[int] = None
    txHash: Optional[str] = None


class RecentAttestation(BaseModel):
    docHash: str
    subject: str
    verifierId: str
    timestamp: int
    timestampIso: str
    blockNumber: int
    txHash: str


# ----- helpers


_HEX32 = re.compile(r"^0x[0-9a-fA-F]{64}$")


def _ensure_hash(h: str) -> bytes:
    if not _HEX32.match(h):
        raise HTTPException(status_code=400, detail="docHash must be 0x-prefixed 32 bytes (64 hex chars)")
    return Web3.to_bytes(hexstr=h)


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


# ----- routes


@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    chain_ok = False
    block = None
    try:
        block = w3.eth.block_number
        chain_ok = True
    except Exception:
        pass
    return {
        "ok": True,
        "service": "titan-api",
        "version": "2.0.0",
        "chain": {"connected": chain_ok, "rpc": CHAIN_RPC, "block": block, "registry": REGISTRY_ADDR},
        "attester": getattr(acct, "address", None),
    }


@app.post("/kyc/verify", response_model=KYCResp)
async def kyc_verify(
    file: UploadFile = File(...),
    subject_wallet: str = Form(...),
    verifier_id: str = Form("VERIFIER-1"),
) -> KYCResp:
    if not acct:
        raise HTTPException(status_code=500, detail="ATTESTER_PRIV_KEY not configured")

    async with httpx.AsyncClient(timeout=60) as client:
        files = {"file": (file.filename, await file.read(), file.content_type or "application/pdf")}
        data = {"subject_wallet": subject_wallet, "verifier_id": verifier_id}
        r = await client.post(f"{KYC_SVC}/kyc/verify", files=files, data=data)
        r.raise_for_status()
        body = r.json()
        if not body.get("ok"):
            raise HTTPException(status_code=400, detail=body.get("reason", "KYC failed"))

    doc_hash_bytes32 = Web3.to_bytes(hexstr=body["docHash"])
    nonce = w3.eth.get_transaction_count(acct.address)
    tx = contract.functions.attest(
        doc_hash_bytes32,
        Web3.to_checksum_address(subject_wallet),
        verifier_id,
    ).build_transaction({"from": acct.address, "nonce": nonce, "gas": 500000})
    signed = acct.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

    return KYCResp(
        ipfsCid=body["ipfsCid"],
        docHash=body["docHash"],
        onchainTx=receipt.transactionHash.hex(),
        blockNumber=receipt.blockNumber,
        subject=subject_wallet,
        verifierId=verifier_id,
    )


@app.get("/attest/{doc_hash}", response_model=Attestation)
def get_attestation(doc_hash: str) -> Attestation:
    raw = _ensure_hash(doc_hash)
    a = contract.functions.attestations(raw).call()
    # tuple: (docHash, subject, verifierId, timestamp)
    found = int.from_bytes(a[0], "big") != 0
    block_number: Optional[int] = None
    tx_hash: Optional[str] = None
    if found:
        # Pull the originating tx via the Attested event filter (cheap on dev chain).
        try:
            head = w3.eth.block_number
            from_block = max(0, head - EXPLORER_LOOKBACK_BLOCKS)
            logs = contract.events.Attested.create_filter(
                fromBlock=from_block, argument_filters={"docHash": raw}
            ).get_all_entries()
            if logs:
                block_number = logs[-1].blockNumber
                tx_hash = logs[-1].transactionHash.hex()
        except Exception:
            pass

    return Attestation(
        docHash=("0x" + a[0].hex()) if isinstance(a[0], (bytes, bytearray)) else str(a[0]),
        subject=a[1],
        verifierId=a[2],
        timestamp=int(a[3]),
        timestampIso=_iso(int(a[3])) if int(a[3]) > 0 else "",
        found=found,
        blockNumber=block_number,
        txHash=tx_hash,
    )


@app.get("/attestations/recent", response_model=List[RecentAttestation])
def recent_attestations(limit: int = 25) -> List[RecentAttestation]:
    head = w3.eth.block_number
    from_block = max(0, head - EXPLORER_LOOKBACK_BLOCKS)
    logs = contract.events.Attested.create_filter(fromBlock=from_block).get_all_entries()
    out: List[RecentAttestation] = []
    for log in logs[-limit:][::-1]:
        ts = int(log.args["timestamp"])
        out.append(
            RecentAttestation(
                docHash="0x" + log.args["docHash"].hex(),
                subject=log.args["subject"],
                verifierId=log.args["verifierId"],
                timestamp=ts,
                timestampIso=_iso(ts) if ts > 0 else "",
                blockNumber=log.blockNumber,
                txHash=log.transactionHash.hex(),
            )
        )
    return out


# ----- AML pass-through so the frontend has one origin


@app.post("/aml/score")
async def aml_score(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/score", json=payload)
        r.raise_for_status()
        return r.json()


@app.post("/aml/sar")
async def aml_sar(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/sar", json=payload)
        r.raise_for_status()
        return r.json()


@app.get("/aml/rules")
async def aml_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/rules")
        r.raise_for_status()
        return r.json()


@app.post("/aml/sanctions/screen")
async def aml_sanctions_screen(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}/aml/sanctions/screen", json=payload)
        r.raise_for_status()
        return r.json()


@app.get("/aml/sanctions/list")
async def aml_sanctions_list(limit: int = 50) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/sanctions/list", params={"limit": limit})
        r.raise_for_status()
        return r.json()


# ----- Adverse-media OSINT pass-through (round-9, day-45)


@app.get("/aml/media/rules")
async def aml_media_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/media/rules")
        r.raise_for_status()
        return r.json()


@app.post("/aml/media/screen")
async def aml_media_screen(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{AML_SVC}/aml/media/screen", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.get("/aml/media/articles")
async def aml_media_articles(
    category: Optional[str] = None,
    tier: Optional[int] = None,
    q: Optional[str] = None,
    limit: int = 100,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"limit": limit}
    if category:
        params["category"] = category
    if tier is not None:
        params["tier"] = tier
    if q:
        params["q"] = q
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/media/articles", params=params)
        r.raise_for_status()
        return r.json()


@app.get("/aml/media/articles/{article_id}")
async def aml_media_article(article_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/media/articles/{article_id}")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Typology library pass-through (round-6, day-30)


@app.get("/aml/typologies")
async def aml_typologies() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/typologies")
        r.raise_for_status()
        return r.json()


@app.post("/aml/typologies/classify")
async def aml_typologies_classify(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{AML_SVC}/aml/typologies/classify", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Model validation / backtest pass-through (round-7, day-35)


@app.get("/aml/backtest/sample")
async def aml_backtest_sample() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/backtest/sample")
        r.raise_for_status()
        return r.json()


@app.post("/aml/backtest")
async def aml_backtest(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/backtest", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Behavioral drift pass-through (round-8, day-40)


@app.get("/aml/drift/rules")
async def aml_drift_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/drift/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/drift/sample")
async def aml_drift_sample() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/drift/sample")
        r.raise_for_status()
        return r.json()


@app.post("/aml/drift")
async def aml_drift(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/drift", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Customer Risk Profile pass-through (round-10, day-50)


@app.get("/aml/profile/rules")
async def aml_profile_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/profile/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/profile/sample")
async def aml_profile_sample() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/profile/sample")
        r.raise_for_status()
        return r.json()


@app.post("/aml/profile/seed")
async def aml_profile_seed(force: bool = False) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}/aml/profile/seed", params={"force": force})
        r.raise_for_status()
        return r.json()


@app.post("/aml/profile/compute")
async def aml_profile_compute(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/profile/compute", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/profile/refresh")
async def aml_profile_refresh(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/profile/refresh", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.get("/aml/profile/portfolio")
async def aml_profile_portfolio(
    bucket: Optional[str] = None,
    refresh_label: Optional[str] = None,
    domicile: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"limit": limit, "offset": offset}
    if bucket:
        params["bucket"] = bucket
    if refresh_label:
        params["refresh_label"] = refresh_label
    if domicile:
        params["domicile"] = domicile
    if q:
        params["q"] = q
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/profile/portfolio", params=params)
        r.raise_for_status()
        return r.json()


@app.get("/aml/profile/{customer_id}")
async def aml_profile_get(customer_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/profile/{customer_id}")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/profile/{customer_id}/override")
async def aml_profile_override(customer_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}/aml/profile/{customer_id}/override", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/profile/{customer_id}/clear_override")
async def aml_profile_clear_override(customer_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}/aml/profile/{customer_id}/clear_override", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.delete("/aml/profile/{customer_id}")
async def aml_profile_delete(customer_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.delete(f"{AML_SVC}/aml/profile/{customer_id}")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- AML case management pass-through (round-3, day-15)


@app.get("/aml/cases")
async def aml_cases_list(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assignee: Optional[str] = None,
    account_id: Optional[str] = None,
    q: Optional[str] = None,
    sla: Optional[str] = None,
    include_closed: bool = True,
    limit: int = 200,
    offset: int = 0,
) -> Dict[str, Any]:
    params = {
        "include_closed": include_closed,
        "limit": limit,
        "offset": offset,
    }
    for k, v in [
        ("status", status), ("priority", priority), ("assignee", assignee),
        ("account_id", account_id), ("q", q), ("sla", sla),
    ]:
        if v is not None and v != "":
            params[k] = v
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/cases", params=params)
        r.raise_for_status()
        return r.json()


@app.post("/aml/cases/open")
async def aml_cases_open(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{AML_SVC}/aml/cases/open", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/cases/bulk_open")
async def aml_cases_bulk_open(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}/aml/cases/bulk_open", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.get("/aml/cases/stats")
async def aml_cases_stats() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/cases/stats")
        r.raise_for_status()
        return r.json()


@app.get("/aml/cases/assignees")
async def aml_cases_assignees() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/cases/assignees")
        r.raise_for_status()
        return r.json()


@app.get("/aml/cases/{case_id}")
async def aml_cases_get(case_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/cases/{case_id}")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/cases/{case_id}/transition")
async def aml_cases_transition(case_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{AML_SVC}/aml/cases/{case_id}/transition", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/cases/{case_id}/assign")
async def aml_cases_assign(case_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{AML_SVC}/aml/cases/{case_id}/assign", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/cases/{case_id}/note")
async def aml_cases_note(case_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{AML_SVC}/aml/cases/{case_id}/note", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/cases/{case_id}/sar")
async def aml_cases_sar(case_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}/aml/cases/{case_id}/sar", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.delete("/aml/cases/{case_id}")
async def aml_cases_delete(case_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.delete(f"{AML_SVC}/aml/cases/{case_id}")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.get("/aml/network/rules")
async def aml_network_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/network/rules")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/network/analyze")
async def aml_network_analyze(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/network/analyze", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/network/counterfactual")
async def aml_network_counterfactual(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/network/counterfactual", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/network/attribution")
async def aml_network_attribution(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/network/attribution", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Case-aware network panel (round-5, day-25) pass-through


@app.get("/aml/cases/{case_id}/network")
async def aml_cases_network(case_id: str, hops: int = 1) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            f"{AML_SVC}/aml/cases/{case_id}/network",
            params={"hops": hops},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.post("/aml/cases/{case_id}/network/clearing")
async def aml_cases_network_clearing(case_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{AML_SVC}/aml/cases/{case_id}/network/clearing",
            json=payload,
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Peer Lens pass-through (round-12, day-55)


@app.get("/aml/peer/rules")
async def aml_peer_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/peer/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/peer/sample")
async def aml_peer_sample() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/peer/sample")
        r.raise_for_status()
        return r.json()


@app.post("/aml/peer/analyze")
async def aml_peer_analyze(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{AML_SVC}/aml/peer/analyze", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


# ----- Pulse pass-through (round-13, day-60)


@app.get("/aml/pulse/rules")
async def aml_pulse_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/pulse/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/pulse/sample")
async def aml_pulse_sample(window_days: int = 1) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/pulse/sample", params={"window_days": window_days})
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.get("/aml/pulse")
async def aml_pulse_live(window_days: int = 1) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{AML_SVC}/aml/pulse", params={"window_days": window_days})
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", r.text))
        return r.json()


@app.get("/aml/pulse/export.md")
async def aml_pulse_export(window_days: int = 1, source: str = "auto"):
    from fastapi.responses import PlainTextResponse
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(
            f"{AML_SVC}/aml/pulse/export.md",
            params={"window_days": window_days, "source": source},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ----- Lineage pass-through (round-14, day-65)


@app.get("/aml/lineage/rules")
async def aml_lineage_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/lineage/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/lineage/seeds")
async def aml_lineage_seeds() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/lineage/seeds")
        r.raise_for_status()
        return r.json()


@app.get("/aml/lineage/sample")
async def aml_lineage_sample(
    seed: Optional[str] = None,
    direction: str = "both",
    max_depth: int = 4,
    window_days: int = 30,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "direction": direction,
        "max_depth": max_depth,
        "window_days": window_days,
    }
    if seed:
        params["seed"] = seed
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{AML_SVC}/aml/lineage/sample", params=params)
        if r.status_code >= 400:
            raise HTTPException(
                status_code=r.status_code,
                detail=r.json().get("detail", r.text),
            )
        return r.json()


@app.post("/aml/lineage/trace")
async def aml_lineage_trace(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/lineage/trace", json=payload)
        if r.status_code >= 400:
            raise HTTPException(
                status_code=r.status_code,
                detail=r.json().get("detail", r.text),
            )
        return r.json()


@app.get("/aml/lineage/export.md")
async def aml_lineage_export(
    seed: Optional[str] = None,
    direction: str = "both",
    max_depth: int = 4,
    window_days: int = 30,
):
    from fastapi.responses import PlainTextResponse
    params: Dict[str, Any] = {
        "direction": direction,
        "max_depth": max_depth,
        "window_days": window_days,
    }
    if seed:
        params["seed"] = seed
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{AML_SVC}/aml/lineage/export.md", params=params)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ----- Precedent pass-through (round-15, day-70)


@app.get("/aml/precedent/rules")
async def aml_precedent_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/precedent/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/precedent/candidates")
async def aml_precedent_candidates(
    limit: int = 100,
    include_closed: bool = False,
) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            f"{AML_SVC}/aml/precedent/candidates",
            params={"limit": limit, "include_closed": include_closed},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/precedent/case/{case_id}")
async def aml_precedent_case(
    case_id: str,
    k: int = 8,
    min_sim: float = 0.35,
) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(
            f"{AML_SVC}/aml/precedent/case/{case_id}",
            params={"k": k, "min_sim": min_sim},
        )
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.post("/aml/precedent/seed")
async def aml_precedent_seed(force: bool = False) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"{AML_SVC}/aml/precedent/seed",
            params={"force": force},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/precedent/export.md")
async def aml_precedent_export(
    case_id: str,
    k: int = 8,
    min_sim: float = 0.35,
):
    from fastapi.responses import PlainTextResponse
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(
            f"{AML_SVC}/aml/precedent/export.md",
            params={"case_id": case_id, "k": k, "min_sim": min_sim},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ----- Triage pass-through (round-16, day-75)


@app.get("/aml/triage/rules")
async def aml_triage_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/triage/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/triage/profile")
async def aml_triage_profile() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"{AML_SVC}/aml/triage/profile")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/triage/candidates")
async def aml_triage_candidates(
    limit: int = 100,
    include_closed: bool = False,
) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            f"{AML_SVC}/aml/triage/candidates",
            params={"limit": limit, "include_closed": include_closed},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/triage/case/{case_id}")
async def aml_triage_case(case_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"{AML_SVC}/aml/triage/case/{case_id}")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.post("/aml/triage/seed")
async def aml_triage_seed(force: bool = False) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"{AML_SVC}/aml/triage/seed",
            params={"force": force},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/triage/export.md")
async def aml_triage_export(case_id: str):
    from fastapi.responses import PlainTextResponse
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(
            f"{AML_SVC}/aml/triage/export.md",
            params={"case_id": case_id},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ---------------------------------------------------------------------------
# Nexus — beneficial ownership + sanctions/PEP reach (round-17, day-80)
# ---------------------------------------------------------------------------


@app.get("/aml/nexus/rules")
async def aml_nexus_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/nexus/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/nexus/sample")
async def aml_nexus_sample() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.get(f"{AML_SVC}/aml/nexus/sample")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.post("/aml/nexus/analyze")
async def aml_nexus_analyze(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.post(f"{AML_SVC}/aml/nexus/analyze", json=payload)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/nexus/candidates")
async def aml_nexus_candidates() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/nexus/candidates")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/nexus/entity/{entity_id}")
async def aml_nexus_entity(entity_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/nexus/entity/{entity_id}")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/nexus/reach/{root_id}")
async def aml_nexus_reach(root_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/nexus/reach/{root_id}")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/nexus/export.md")
async def aml_nexus_export(entity_id: str):
    from fastapi.responses import PlainTextResponse
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            f"{AML_SVC}/aml/nexus/export.md",
            params={"entity_id": entity_id},
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ---------------------------------------------------------------------------
# Horizon proxies — regulatory-change impact simulator (round-18, day-85)
# ---------------------------------------------------------------------------


@app.get("/aml/horizon/rules")
async def aml_horizon_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/horizon/rules")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/horizon/presets")
async def aml_horizon_presets() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/horizon/presets")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/horizon/sample")
async def aml_horizon_sample(preset: Optional[str] = None) -> Dict[str, Any]:
    params = {"preset": preset} if preset else {}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/horizon/sample", params=params)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.post("/aml/horizon/simulate")
async def aml_horizon_simulate(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/horizon/simulate", json=payload)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/horizon/case/{case_id}")
async def aml_horizon_case(case_id: str, preset: Optional[str] = None) -> Dict[str, Any]:
    params = {"preset": preset} if preset else {}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/horizon/case/{case_id}", params=params)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.post("/aml/horizon/explain")
async def aml_horizon_explain(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AML_SVC}/aml/horizon/explain", json=payload)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/horizon/export.md")
async def aml_horizon_export(preset: Optional[str] = None):
    from fastapi.responses import PlainTextResponse
    params = {"preset": preset} if preset else {}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/horizon/export.md", params=params)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ---------------------------------------------------------------------------
# Codex proxies — evidence-cited SAR narrative composer (round-19, day-90)
# ---------------------------------------------------------------------------


@app.get("/aml/codex/rules")
async def aml_codex_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{AML_SVC}/aml/codex/rules")
        r.raise_for_status()
        return r.json()


@app.get("/aml/codex/sample")
async def aml_codex_sample() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/codex/sample")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.post("/aml/codex/compose")
async def aml_codex_compose(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.post(f"{AML_SVC}/aml/codex/compose", json=payload)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/codex/case/{case_id}")
async def aml_codex_case(
    case_id: str,
    analyst: Optional[str] = None,
    redact: bool = False,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"redact": str(bool(redact)).lower()}
    if analyst:
        params["analyst"] = analyst
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            f"{AML_SVC}/aml/codex/case/{case_id}", params=params
        )
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/codex/export.md")
async def aml_codex_export(
    case_id: Optional[str] = None,
    analyst: Optional[str] = None,
    redact: bool = False,
):
    from fastapi.responses import PlainTextResponse
    params: Dict[str, Any] = {"redact": str(bool(redact)).lower()}
    if case_id:
        params["case_id"] = case_id
    if analyst:
        params["analyst"] = analyst
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/codex/export.md", params=params)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ---------------------------------------------------------------------------
# Docket proxies — cross-jurisdictional filing clock (round-20, day-95)
# ---------------------------------------------------------------------------


async def _docket_get(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}{path}", params=params or {})
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


async def _docket_post(path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{AML_SVC}{path}", json=payload)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/docket/rules")
async def aml_docket_rules() -> Dict[str, Any]:
    return await _docket_get("/aml/docket/rules")


@app.get("/aml/docket/sample")
async def aml_docket_sample(seed: bool = True) -> Dict[str, Any]:
    return await _docket_get("/aml/docket/sample", {"seed": str(seed).lower()})


@app.post("/aml/docket/init")
async def aml_docket_init(payload: Dict[str, Any]) -> Dict[str, Any]:
    return await _docket_post("/aml/docket/init", payload)


@app.get("/aml/docket/queue")
async def aml_docket_queue(
    jurisdiction: Optional[str] = None,
    band: Optional[str] = None,
    state: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {}
    if jurisdiction:
        params["jurisdiction"] = jurisdiction
    if band:
        params["band"] = band
    if state:
        params["state"] = state
    return await _docket_get("/aml/docket/queue", params)


@app.get("/aml/docket/campaigns")
async def aml_docket_campaigns() -> Dict[str, Any]:
    return await _docket_get("/aml/docket/campaigns")


@app.get("/aml/docket/case/{case_id}")
async def aml_docket_case(case_id: str) -> Dict[str, Any]:
    return await _docket_get(f"/aml/docket/case/{case_id}")


@app.get("/aml/docket/{docket_id}")
async def aml_docket_get(docket_id: str) -> Dict[str, Any]:
    return await _docket_get(f"/aml/docket/{docket_id}")


@app.post("/aml/docket/{docket_id}/advance")
async def aml_docket_advance(docket_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return await _docket_post(f"/aml/docket/{docket_id}/advance", payload)


@app.post("/aml/docket/{docket_id}/extend")
async def aml_docket_extend(docket_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return await _docket_post(f"/aml/docket/{docket_id}/extend", payload)


@app.post("/aml/docket/{docket_id}/receipt")
async def aml_docket_receipt(docket_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return await _docket_post(f"/aml/docket/{docket_id}/receipt", payload)


@app.post("/aml/docket/{docket_id}/withdraw")
async def aml_docket_withdraw(docket_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return await _docket_post(f"/aml/docket/{docket_id}/withdraw", payload)


@app.get("/aml/docket/{docket_id}/export.md")
async def aml_docket_export(docket_id: str):
    from fastapi.responses import PlainTextResponse
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/docket/{docket_id}/export.md")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")


# ---------------------------------------------------------------------------
# Adversary proxies — detector-evasion red-team lab (round-21, day-100)
# ---------------------------------------------------------------------------


@app.get("/aml/adversary/rules")
async def aml_adversary_rules() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/adversary/rules")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/adversary/templates")
async def aml_adversary_templates() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{AML_SVC}/aml/adversary/templates")
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.get("/aml/adversary/sample")
async def aml_adversary_sample(limit: Optional[int] = None) -> Dict[str, Any]:
    params = {"limit": limit} if limit else {}
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.get(f"{AML_SVC}/aml/adversary/sample", params=params)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@app.post("/aml/adversary/run")
async def aml_adversary_run(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{AML_SVC}/aml/adversary/run", json=payload)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise HTTPException(status_code=r.status_code, detail=detail)
        return r.json()


@app.get("/aml/adversary/export.md")
async def aml_adversary_export(
    templates: Optional[str] = None,
    limit: Optional[int] = None,
):
    from fastapi.responses import PlainTextResponse
    params: Dict[str, Any] = {}
    if templates:
        params["templates"] = templates
    if limit:
        params["limit"] = limit
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.get(
            f"{AML_SVC}/aml/adversary/export.md", params=params
        )
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return PlainTextResponse(r.text, media_type="text/markdown; charset=utf-8")
