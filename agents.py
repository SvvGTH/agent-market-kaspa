"""
THE AGENTS that use the Agent Market (run market.py first):

    python agents.py                       full demo: two sellers list services, the buyer agent hires one
    python agents.py "Brief me on KAS"     same, with your own task

The story: a company already runs its own AI agents. Its "reportbot" writes the weekly client report.
This week the report needs a KAS market brief, a skill none of the company's agents has. Building and
training a new agent would take days. Instead, reportbot goes to the Agent Market, compares the offers
(price, bond, reputation, within its budget), hires one, and pays in KAS through escrow.

Who is who (each has its own Kaspa testnet wallet):
  reportbot    the company's agent (the buyer), in reportbot.py. Uses the funded "agent" wallet from step 2.
  quickbrief   a cheap NEW seller with a small bond that cuts corners: its result fails the checks.
  kasanalyst   an honest seller: it does the work (Claude if a key is set, else a template) and passes.
  premiumdesk  an honest but expensive seller, above reportbot's budget.

What the demo shows, with real Kaspa transactions:
  1. sellers post bonds   2. reportbot finds it lacks the skill, searches, compares, picks the cheapest offer
  3. the result fails verification -> refund + the seller's bond, listing closed, reputation -1
  4. reportbot picks the next best offer -> verified -> escrow pays the seller, reputation +1
"""
import asyncio
import hashlib
import json
import os
import sys

import httpx

import config
import reportbot
from kaspa_chain import get_chain

MARKET_URL = os.getenv("MARKET_URL", "http://127.0.0.1:8001")
MODEL = reportbot.MODEL   # same Claude model as reportbot
SELLERS = {
    "quickbrief": {"price_kas": 0.3, "bond_kas": 0.3, "honest": False},
    "kasanalyst": {"price_kas": 0.5, "bond_kas": 0.5, "honest": True},
    "premiumdesk": {"price_kas": 0.9, "bond_kas": 1.0, "honest": True},
}
NEED = reportbot.NEED
FUND_KAS = 1.5  # demo setup: the "agent" wallet from step 2 gives each seller KAS for its bond and fees


def say(who: str, text: str):
    print(f"  [{who.upper():>10}] {text}")


def ensure_wallets() -> dict:
    wallets = config.load_wallets()
    changed = False
    for name in SELLERS:
        if name not in wallets:
            from kaspa import Keypair
            kp = Keypair.random()
            wallets[name] = {"private_key": kp.private_key, "address": kp.to_address(config.ADDRESS_NETWORK).to_string()}
            changed = True
    if changed:
        config.WALLETS_FILE.write_text(json.dumps(wallets, indent=2))
    wallets["buyer"] = wallets["agent"]   # the buyer uses the funded wallet from step 2
    return wallets


def ask_claude(system: str, prompt: str) -> str | None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
        msg = anthropic.Anthropic().messages.create(
            model=MODEL, max_tokens=700, system=system, messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in msg.content if b.type == "text").strip() or None
    except Exception as e:
        print(f"  (Claude error: {e}; using the simple version)")
        return None


# ---------------------------------------------------------------- sellers
def do_the_work(seller: str, task: str) -> str:
    """The seller's service: a market brief as JSON. The dishonest one cuts corners."""
    if not SELLERS[seller]["honest"]:
        return json.dumps({"summary": "KAS good. Buy."})          # no price, no change, too short
    price, change = 0.1182, -2.4                                  # simulated market data (swap for a real feed)
    summary = ask_claude("You write short, factual crypto market briefs. 3 sentences. Not financial advice.",
                         f"Task: {task}\nData: price_usd={price}, change_24h_pct={change}")
    summary = summary or (f"KAS trades at ${price}, {change}% over 24 hours. The move is within its usual daily range. "
                          "No strong signal either way; a cautious entry in small steps is reasonable.")
    return json.dumps({"symbol": "KAS", "price_usd": price, "change_24h_pct": change, "summary": summary})


async def seller_loop(http, wallets, seller: str, stop: asyncio.Event):
    """Polls the market for funded jobs and delivers them (each seller runs this)."""
    me = wallets[seller]["address"]
    while not stop.is_set():
        for job in (await http.get("/api/jobs", params={"seller": me, "status": "funded"})).json():
            say(seller, f"got job {job['id']}: {job['task'][:50]}")
            result = do_the_work(seller, job["task"])
            digest = hashlib.sha256(result.encode()).hexdigest()
            r = (await http.post(f"/api/jobs/{job['id']}/deliver", json={"result": result, "result_hash": digest})).json()
            say(seller, f"delivered (hash {digest[:12]}...): {r['status'].upper()} - {r['verdict']}")
        await asyncio.sleep(0.5)


async def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    task = args[0] if args else "Add a short KAS market brief to this week's client report."
    wallets = ensure_wallets()
    chain = get_chain()
    await chain.connect()

    async with httpx.AsyncClient(base_url=MARKET_URL, timeout=90) as http:
        escrow = (await http.get("/api/escrow")).json()["escrow_address"]

        # 0. setup: escrow gets a small fee reserve, sellers get KAS for their bond
        if await chain.balance(escrow) < config.sompi(0.5):
            await chain.send(wallets["buyer"]["private_key"], escrow, config.sompi(1.0))
            say("setup", "escrow fee reserve: 1.0 KAS")
        for name in SELLERS:
            if await chain.balance(wallets[name]["address"]) < config.sompi(0.5):
                await chain.send(wallets["buyer"]["private_key"], wallets[name]["address"], config.sompi(FUND_KAS))
                say("setup", f"{name} funded with {FUND_KAS} KAS")

        # 1. sellers list their service, each with a bond paid into escrow
        listed = {l["seller_name"] for l in (await http.get("/api/listings")).json()}
        for name, cfg in SELLERS.items():
            if name in listed:
                continue
            bond_tx = await chain.send(wallets[name]["private_key"], escrow, config.sompi(cfg["bond_kas"]))
            r = await http.post("/api/listings", json={
                "service": NEED, "description": "JSON market brief: price, 24h change, summary",
                "price_kas": cfg["price_kas"], "bond_kas": cfg["bond_kas"], "seller_name": name,
                "seller_address": wallets[name]["address"], "bond_tx": bond_tx})
            say(name, f"listed {NEED} at {cfg['price_kas']} KAS, bond {cfg['bond_kas']} KAS, tx {bond_tx[:16]}... -> {r.json()}")

        stop = asyncio.Event()
        workers = [asyncio.create_task(seller_loop(http, wallets, n, stop)) for n in SELLERS]

        # 2. the company's agent (reportbot) gets a task it cannot do, and hires on the market
        await reportbot.run(http, chain, wallets["buyer"], escrow, task)

        stop.set()
        await asyncio.gather(*workers)
        print("\nReputation now:")
        for l in (await http.get("/api/listings")).json():
            print(f"  {l['seller_name']}: {l['reputation']}")
    await chain.close()


if __name__ == "__main__":
    asyncio.run(main())
