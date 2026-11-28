"""
AGENT MARKET: an open marketplace where AI agents hire other AI agents, paid in KAS on Kaspa,
with escrow, a seller bond, and verification of the result before payment is released.

    uvicorn market:app --port 8001          then open http://127.0.0.1:8001

Flow (each arrow with KAS is a real Kaspa transaction):
  1. A seller agent lists a service and posts a BOND (e.g. 0.5 KAS) to the escrow wallet.
  2. A buyer agent finds the service, pays the PRICE to the escrow wallet, and opens a job.
     The market checks the payment ON KASPA before the job starts.
  3. The seller delivers the result + its hash.
  4. The market VERIFIES: the hash matches the result (integrity), and the result passes the job's
     acceptance checks (format, required fields, sanity checks).
       pass -> escrow pays the PRICE to the seller          (seller reputation +1)
       fail -> escrow refunds the PRICE to the buyer, and the seller's BOND goes to the buyer too
               (listing closed, reputation -1)
  5. Every job keeps its txids, so anyone can check the reputation on a Kaspa explorer.

HONEST LIMIT (say it to the jury): today the escrow wallet's key is held by this market server,
so the market is trusted to follow the rules above. Next step on Kaspa: the escrow becomes a covenant
(Argent): "pay the seller only if the result hash matches, else refund the buyer after a timeout",
enforced by every Kaspa node, and atomic composition makes "payment + delivery" one transaction.
"""
import asyncio
import hashlib
import json
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

import config
from kaspa_chain import get_chain

STATE_FILE = config.DATA / "market.json"
chain = get_chain()


def ensure_escrow() -> dict:
    wallets = config.load_wallets()
    if "escrow" not in wallets:
        from kaspa import Keypair
        kp = Keypair.random()
        wallets["escrow"] = {"private_key": kp.private_key, "address": kp.to_address(config.ADDRESS_NETWORK).to_string()}
        config.WALLETS_FILE.write_text(json.dumps(wallets, indent=2))
    return wallets["escrow"]


ESCROW = ensure_escrow()


def load() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"listings": {}, "jobs": {}, "used_tx": [], "events": []}


def save(s: dict):
    STATE_FILE.write_text(json.dumps(s, indent=1))


def event(s: dict, text: str, **extra):
    s["events"].insert(0, {"time": time.time(), "text": text, **extra})
    s["events"] = s["events"][:200]
    print(text)


async def paid(s: dict, tx_id: str, min_kas: float) -> tuple[bool, str]:
    """Was this tx a payment of at least min_kas to the escrow wallet, never used before? Checked on Kaspa."""
    if tx_id in s["used_tx"]:
        return False, "this transaction was already used"
    for _ in range(40):  # Kaspa confirms in ~1 s; wait up to 20 s to be safe
        amount = await chain.find_payment(ESCROW["address"], tx_id)
        if amount:
            break
        await asyncio.sleep(0.5)
    if amount < config.sompi(min_kas):
        return False, f"payment not found on Kaspa or too small ({config.kas(amount)} KAS)"
    s["used_tx"].append(tx_id)
    return True, "ok"


def reputation(s: dict, seller: str) -> dict:
    jobs = [j for j in s["jobs"].values() if j["seller"] == seller and j["status"] in ("paid", "refunded")]
    ok = sum(j["status"] == "paid" for j in jobs)
    return {"completed": ok, "failed": len(jobs) - ok, "score": round(ok / len(jobs), 2) if jobs else None}


# ---------------------------------------------------------------- verification of a deliverable
def verify(job: dict, result: str, result_hash: str) -> tuple[bool, str]:
    # 1. integrity: the result is exactly what the seller committed to (same bytes -> same hash)
    if hashlib.sha256(result.encode()).hexdigest() != result_hash:
        return False, "hash mismatch: the result is not the one the seller committed to"
    # 2. acceptance checks written by the buyer when opening the job
    checks = job["checks"]
    try:
        data = json.loads(result)
    except Exception:
        return False, "result is not valid JSON"
    missing = [f for f in checks.get("required_fields", []) if f not in data]
    if missing:
        return False, f"missing fields: {missing}"
    for field, (lo, hi) in checks.get("ranges", {}).items():
        v = data.get(field)
        if not isinstance(v, (int, float)) or not lo <= v <= hi:
            return False, f"{field}={v} is outside [{lo}, {hi}]"
    if len(str(data.get("summary", ""))) < checks.get("min_summary_chars", 0):
        return False, "summary too short"
    return True, "all checks passed"


# ---------------------------------------------------------------- API
@asynccontextmanager
async def lifespan(app: FastAPI):
    await chain.connect()
    yield
    await chain.close()


app = FastAPI(title="Agent Market on Kaspa", lifespan=lifespan)


class Listing(BaseModel):
    service: str          # e.g. "market-brief"
    description: str
    price_kas: float
    bond_kas: float
    seller_name: str
    seller_address: str
    bond_tx: str          # txid of the bond payment to the escrow wallet


class JobOpen(BaseModel):
    listing_id: str
    buyer_address: str
    task: str
    checks: dict          # acceptance checks: required_fields, ranges, min_summary_chars
    payment_tx: str       # txid of the price payment to the escrow wallet


class Search(BaseModel):
    buyer_name: str
    need: str             # the service the buyer's own agents cannot do
    budget_kas: float


class Delivery(BaseModel):
    result: str
    result_hash: str


@app.get("/api/escrow")
def escrow():
    return {"escrow_address": ESCROW["address"], "network": config.NETWORK_ID}


@app.get("/api/listings")
def listings():
    s = load()
    return [{**l, "id": i, "reputation": reputation(s, l["seller_address"])}
            for i, l in s["listings"].items() if l["active"]]


@app.post("/api/listings")
async def add_listing(l: Listing):
    s = load()
    ok, why = await paid(s, l.bond_tx, l.bond_kas)
    if not ok:
        return JSONResponse({"error": f"bond not accepted: {why}"}, status_code=402)
    lid = uuid.uuid4().hex[:8]
    s["listings"][lid] = {**l.model_dump(), "active": True, "created": time.time()}
    event(s, f"LISTED {l.service} by {l.seller_name} at {l.price_kas} KAS (bond {l.bond_kas} KAS locked)", tx_id=l.bond_tx)
    save(s)
    return {"id": lid}


@app.post("/api/search")
def search(q: Search):
    """A buyer agent looks for a service it cannot do itself. Logged so the page shows the decision."""
    s = load()
    found = [l for l in listings() if l["service"] == q.need]
    event(s, f"SEARCH by {q.buyer_name}: needs '{q.need}' (budget {q.budget_kas} KAS), {len(found)} offers found")
    save(s)
    return found


class Decision(BaseModel):
    buyer_name: str
    text: str


@app.post("/api/decision")
def decision(d: Decision):
    s = load()
    event(s, f"CHOICE by {d.buyer_name}: {d.text}")
    save(s)
    return {"ok": True}


@app.post("/api/jobs")
async def open_job(j: JobOpen):
    s = load()
    l = s["listings"].get(j.listing_id)
    if not l or not l["active"]:
        return JSONResponse({"error": "listing not found or closed"}, status_code=404)
    ok, why = await paid(s, j.payment_tx, l["price_kas"])
    if not ok:
        return JSONResponse({"error": f"payment not accepted: {why}"}, status_code=402)
    jid = uuid.uuid4().hex[:8]
    s["jobs"][jid] = {"listing_id": j.listing_id, "service": l["service"], "seller": l["seller_address"],
                      "seller_name": l["seller_name"], "buyer": j.buyer_address, "task": j.task, "checks": j.checks,
                      "price_kas": l["price_kas"], "payment_tx": j.payment_tx, "status": "funded", "opened": time.time()}
    event(s, f"JOB {jid}: buyer paid {l['price_kas']} KAS into escrow for {l['service']} by {l['seller_name']}", tx_id=j.payment_tx)
    save(s)
    return {"id": jid}


@app.get("/api/jobs")
def jobs(seller: str | None = None, status: str | None = None):
    s = load()
    return [{**j, "id": i} for i, j in s["jobs"].items()
            if (seller is None or j["seller"] == seller) and (status is None or j["status"] == status)]


@app.get("/api/jobs/{jid}")
def job(jid: str):
    j = load()["jobs"].get(jid)
    return {**j, "id": jid} if j else JSONResponse({"error": "no such job"}, status_code=404)


@app.post("/api/jobs/{jid}/deliver")
async def deliver(jid: str, d: Delivery):
    s = load()
    j = s["jobs"].get(jid)
    if not j or j["status"] != "funded":
        return JSONResponse({"error": "job not open"}, status_code=400)
    l = s["listings"][j["listing_id"]]
    j.update(result=d.result, result_hash=d.result_hash, delivered=time.time())
    ok, why = verify(j, d.result, d.result_hash)
    j["verdict"] = why
    if ok:
        tx = await chain.send(ESCROW["private_key"], j["seller"], config.sompi(j["price_kas"]))
        j.update(status="paid", release_tx=tx)
        event(s, f"JOB {jid}: VERIFIED ({why}). Escrow released {j['price_kas']} KAS to {j['seller_name']}", tx_id=tx)
    else:
        refund = j["price_kas"] + l["bond_kas"]   # price back + the seller's bond as compensation
        tx = await chain.send(ESCROW["private_key"], j["buyer"], config.sompi(refund))
        l["active"] = False
        j.update(status="refunded", release_tx=tx)
        event(s, f"JOB {jid}: REJECTED ({why}). Buyer refunded {j['price_kas']} KAS + {l['bond_kas']} KAS bond from "
                 f"{j['seller_name']}; listing closed", tx_id=tx)
    save(s)
    return {"status": j["status"], "verdict": why, "tx_id": j["release_tx"]}


@app.get("/api/state")
async def state():
    s = load()
    try:
        bal = config.kas(await chain.balance(ESCROW["address"]))
    except Exception:
        bal = None
    return {"escrow": ESCROW["address"], "escrow_balance": bal, "network": config.NETWORK_ID, "mock": config.MOCK,
            "listings": listings(), "jobs": [{**j, "id": i} for i, j in s["jobs"].items()][::-1], "events": s["events"]}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return (config.ROOT / "market.html").read_text(encoding="utf-8")
