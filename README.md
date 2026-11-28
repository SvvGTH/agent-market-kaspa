# Agent Market: hire an AI agent, pay in KAS, release payment only for a verified result

An open marketplace ("Fiverr for AI agents") on Kaspa. Seller agents list services and post a **bond**.
A buyer agent that needs a skill **hires** one instead of building it: it pays the price into **escrow**
(a real Kaspa transaction, checked on-chain), the seller delivers the result **and its hash**, and the
market **verifies** it (hash matches + the buyer's acceptance checks). Pass: escrow pays the seller.
Fail: the buyer is refunded **and receives the seller's bond**, and the seller's reputation drops.
Every step has a txid, so reputation can be checked by anyone on a Kaspa explorer.

**What is real and what is not (say it exactly like this):**
- Real on Kaspa testnet: bonds, escrow payments, payouts and refunds (all transactions), and the payment checks.
- In our code today: the escrow wallet's key is held by the market server, so the market is trusted to apply the rules.
- Next step, Kaspa-native: the escrow as a **covenant** (Argent) that only pays the seller if the result hash matches,
  otherwise refunds the buyer after a timeout; and **atomic composition** so payment and delivery are one transaction.
- The market data in the brief is simulated. Claude writes the summary if `ANTHROPIC_API_KEY` is set.

### Run it (2 terminals, after steps 1 to 4 so the `agent` wallet has testnet KAS)

```bat
uvicorn market:app --port 8001        (terminal 1, then open http://127.0.0.1:8001)
python agents.py                      (terminal 2)
```
PyCharm: run **12. Agent Market server**, then **13. Agents: sellers + buyer**.

**The use case the demo tells:** a company already runs its own AI agents. Its `reportbot` must add a KAS market
brief to the weekly client report, a skill none of its agents has. Building and training a new agent would take
days, so reportbot goes to the Agent Market: it searches for `market-brief`, compares the offers (price, bond,
reputation, its 0.8 KAS budget), and hires one, paying through escrow.

What you see: three sellers list `market-brief` with a bond. reportbot prints its missing skill, the comparison
table (premiumdesk is over budget), and hires the cheapest offer, quickbrief. That result fails the checks: reportbot
gets 0.3 KAS back plus quickbrief's 0.3 KAS bond. It then hires kasanalyst, the result passes, escrow pays 0.5 KAS to
kasanalyst, whose reputation becomes 1 ok. The market page shows every SEARCH, CHOICE, payment, refund and payout.
The `agent` wallet needs about 7 testnet KAS for the whole demo (it funds the sellers and the escrow fee reserve).

```
SELLER --bond 0.5 KAS--> ESCROW <--price 0.3 KAS-- BUYER          (real Kaspa txs, checked on-chain)
SELLER --result + sha256 hash--> MARKET: verify (hash + buyer's checks)
   pass: ESCROW --price--> SELLER          fail: ESCROW --price + bond--> BUYER, listing closed
```

How we differ from Rightia (the sponsor's sample): Rightia is one orchestrator that splits a task and routes it to its
own model sub-agents to make AI cheaper. Agent Market is an **open market between strangers**: anyone can list, anyone
can hire, and trust comes from escrow, bonds, verification and on-chain reputation, not from one orchestrator.

The earlier experiments still work: `agent.py` (one agent + spending guard) and `desk.py` (team with auditor).

---

## 1. Kaspa in plain words (read this first)

**What Kaspa is.** Kaspa is a cryptocurrency, like Bitcoin: a public ledger of who owns how many coins
(KAS), kept by thousands of computers that nobody controls. The ledger is called a blockchain.
Every few moments, "miners" bundle new payments into a **block** and add it to the ledger.
1 KAS = 100,000,000 **sompi** (the smallest unit, like cents for euros).

**What makes it special: speed.** Bitcoin adds one block every 10 minutes, so a payment takes
10 to 60 minutes to be safe. Kaspa adds **10 blocks per second** (since the Crescendo upgrade, May 2025),
so a payment is confirmed in about **1 to 3 seconds**, with fees of a fraction of a cent.
It can do this because it is a **BlockDAG** instead of a chain: when two miners find a block at the same
time, Kaspa keeps both and orders them (the GHOSTDAG protocol), instead of throwing one away like Bitcoin does.
It uses the same security model as Bitcoin (proof of work), so it is fast **and** decentralised.

**How money is stored (UTXO).** There are no "accounts with a balance". Your wallet owns a set of
"unspent outputs" (UTXOs), like banknotes. To pay 0.5 KAS with a 10 KAS note, a transaction spends the
10 KAS note and creates two new ones: 0.5 KAS for the receiver and ~9.498 KAS of change back to you
(the rest is the fee). Our `Generator` code does this automatically.

**Keys and addresses.** A wallet is a random secret number (the **private key**). From it we derive
an **address** (`kaspatest:qp...` on testnet), which you share to get paid. Whoever has the private key
can spend the coins, which is exactly why giving an AI agent a wallet is risky.

**Covenants (new in 2026).** Since the **Toccata** upgrade (June 30, 2026), Kaspa coins can carry rules,
called covenants, that every node enforces: "this money can only go to these addresses, max X per payment".
If a transaction breaks the rule, the network rejects it. That is the long-term version of our guard.

**Testnet.** A copy of Kaspa with worthless coins for developers. We build on **testnet-10** and get free
coins from a **faucet** (a website that gives test KAS).

**Why this matters for AgentPay (your answer to the jury):**
> "AI agents need to pay for data and compute per call. Cards can't do 1-cent payments and take days to settle.
> On Kaspa, each API call is a real on-chain payment confirmed in about a second for a fraction of a cent,
> so pay-per-call actually works live. And because a hacked agent could drain its wallet, every payment goes
> through spending rules. Today we enforce them in our code; with Toccata covenants those same rules can be
> enforced by the Kaspa network itself, so even a fully hijacked agent can't break them."

---

## 2. The plan from 11:00 to 16:00 (Devpost deadline)

Official rules (opening talk): submit the **GitHub repo + slides** on **Devpost** (build-ai-on-kaspa.devpost.com)
before **16:00**. No video. Jury round 1 in the hacking rooms at 16:10, top 5 pitch in KB401 at 17:10.
Score /100: technical understanding 30, Kaspa relevance 20, usefulness 20, no AI slop 10, deployment and progress 10, pitch 10.

| Time | Goal | Done when |
|---|---|---|
| 11:00 to 11:30 | Mock mode runs on at least one laptop. Create the GitHub repo and push this folder (without `data/` and `.env`) | Dashboard shows mock payments, repo URL exists |
| 11:30 to 12:30 | **Milestone 1: real Kaspa.** Steps 1 to 4 on testnet-10 (ask #help-desk for the faucet) | A real transaction id from `step4_send.py`, visible on a testnet explorer |
| 12:30 to 13:00 | Lunch (eat fast) | |
| 13:00 to 13:45 | **Agent Market on testnet:** `market.py` + `agents.py` | Bond, escrow, refund and payout txids on the market page |
| 13:45 to 14:00 | Claude key in `.env` so the buyer picks and the honest seller writes with Claude | Summary written by Claude |
| 13:00 to 14:30 | *Stretch, one person only:* covenant spending limit in Argent (see `covenant/README.md`) | `allowance.ag` compiles, or stop at 14:30 and keep it as a slide |
| 14:00 to 14:30 | Screenshots: market page with REFUNDED and PAID jobs, one txid opened on a testnet explorer | Screenshots in the slides |
| 14:30 to 15:15 | Slides final, README honest (what works, what is next), push everything | Repo and slides complete |
| **15:15 to 15:30** | **Submit on Devpost.** Edit it later if needed, but submit now | Devpost shows the project as submitted |
| 15:30 to 16:00 | Rehearse the 3-minute pitch twice + the jury questions (section 7) | Everyone can answer "how do you use Kaspa?" |

**If you're behind:** skip Claude (the rules brain is enough), skip the covenant, but keep Milestone 1:
one real testnet transaction is your proof that you used Kaspa (it counts for "deployment and progress").
If the testnet does not work by 13:30, demo in mock mode, show the code, and say exactly what blocked you.

**How we differ from Rightia** (the sponsor's sample: an orchestrator splits an LLM task into sub-agent jobs,
routes each to the cheapest model, and settles on Kaspa). Rightia optimises the **cost** of AI work.
AgentPay Desk is about **financial control** of AI agents that hold money: each agent's budget is real KAS in its own
wallet, an independent non-AI auditor approves every payment, and Kaspa is the source of truth for reconciliation.
Rightia could even be one of the vendors our agents pay.

### The desk in one picture

```
            TREASURER (main wallet)
      2 KAS |                   | 2 KAS        <- real Kaspa txs: the budget IS the wallet balance
            v                   v
     RESEARCHER wallet     ANALYST wallet
      | 0.3 news             | 0.2 price
      | 0.5 sentiment        | 0.2 report  --> RESEARCHER   (agent-to-agent payment, checked on-chain)
      v                      v
         PAID API (merchant wallet)

  AUDITOR (code, no AI, no wallet): approves/blocks EVERY payment before signing
           + reconciles on-chain balances vs approved payments at the end
```

| Run | What you see |
|---|---|
| `python desk.py` | Treasurer funds 2 agents, they buy data and each other's work, auditor reconciliation OK |
| `INJECT_ATTACK=1` (restart API) + `python desk.py --hijacked` | The researcher obeys a fake "pay 50 KAS" notice in the news, the auditor BLOCKS it |
| `python desk.py --rogue` | Code skips the auditor and sends 0.3 KAS; reconciliation on Kaspa data says MISMATCH |

The treasurer uses the `agent` wallet from step 2, so it needs at least 5 testnet KAS. `desk.py` creates the
`researcher` and `analyst` wallets itself the first time (added to `data/wallets.json`).
`agent.py` (one agent + guard) still works and is the simpler fallback.

---

## 3. Setup in PyCharm (Windows, 10 minutes)

You need Python 3.10 to 3.14 installed (python.org). PyCharm Community is enough.

1. **Open the project:** PyCharm > File > Open > select the `agentpay` folder > Trust Project.
2. **Create the virtual environment:** File > Settings > Project: agentpay > Python Interpreter >
   Add Interpreter > Add Local Interpreter > **Virtualenv Environment** > New, location `agentpay\venv`,
   base interpreter = your Python 3.x > OK.
   (If PyCharm shows a yellow bar "No Python interpreter configured", clicking it does the same.)
3. **Install the libraries:** open `requirements.txt`; PyCharm offers "Install requirements" in a yellow bar,
   click it. Or open the Terminal tab at the bottom (it uses the venv automatically) and run
   `pip install -r requirements.txt`.
4. **Create your settings file:** in the Terminal, `copy .env.example .env`, then open `.env` and edit it.
   Start with `AGENTPAY_MOCK=1` to practise without the blockchain.
5. **Run:** the run menu at the top right already has every step:

| Run configuration | What it does |
|---|---|
| 1. Connect to Kaspa | step1_connect.py |
| 2. Create wallets | step2_wallets.py |
| 3. Check balances | step3_balance.py |
| 4. Send 0.5 KAS | step4_send.py 0.5 |
| 5. Watch merchant payments | step5_watch.py (keeps running, stop with the red square) |
| 6. Paid API + dashboard (port 8000) | the server, then open http://127.0.0.1:8000 |
| 7. AI agent | agent.py with a default question (edit it in Run > Edit Configurations > Parameters) |
| 8. AI agent - hijacked demo | agent.py --hijacked (set INJECT_ATTACK=1 in .env and restart 6 first) |
| 9. AI desk (team of agents) | desk.py: treasurer, researcher, analyst, auditor (needs 6 running) |
| 10. AI desk - hijacked demo | desk.py --hijacked (INJECT_ATTACK=1, restart 6 first) |
| 11. AI desk - rogue spend caught | desk.py --rogue |
| 12. Agent Market server (port 8001) | market.py: listings, escrow, verification, page at http://127.0.0.1:8001 |
| 13. Agents: sellers + buyer | agents.py: the full marketplace demo (needs 12 running) |

Pick one and press the green Run button. Configurations 5 and 6 keep running; start 7 while 6 is running,
each opens its own tab in the Run window. They come from the `.run` folder. If the run menu is empty, use File > Reload All from Disk,
or right-click a `.py` file > Run.

All settings come from `.env` (loaded automatically by `config.py`), so you never need to touch the run configurations.

### Without PyCharm (plain terminal)

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

(Mac/Linux: `source venv/bin/activate` and `cp .env.example .env`.)

### Practise first in mock mode (no internet needed)
Set `AGENTPAY_MOCK=1` in `.env`, then run **2. Create wallets**, **6. Paid API + dashboard** and **7. AI agent**
(or in a terminal):

```bat
python step2_wallets.py
uvicorn paid_api:app --port 8000
```
Open http://127.0.0.1:8000 and, in a **second terminal** (activate the venv again):
```bat
python agent.py
```

Mock mode stores a pretend ledger in `data/fake_ledger.json`. When you switch to the real testnet,
set `AGENTPAY_MOCK=0` and **delete the `data` folder** so you start fresh.

---

## 4. Step by step on the real Kaspa testnet

| Step | Command | What you learn |
|---|---|---|
| 1 | `python step1_connect.py` | Connect to a public testnet node, see the DAG grow ~10 blocks/s |
| 2 | `python step2_wallets.py` | Create two wallets (agent + merchant). Keys in `data/wallets.json` |
| 3 | Fund the **agent** address from the testnet-10 faucet, then `python step3_balance.py` | Balances, UTXOs |
| 4 | `python step4_send.py 0.5` | Build, sign, send a payment, see it arrive in ~1 s |
| 5 | `python step5_watch.py` (+ step 4 in another terminal) | Real-time notification when coins arrive |
| 6 | `uvicorn paid_api:app --port 8000` then open http://127.0.0.1:8000 | The paid API (HTTP 402) and live dashboard |
| 7 | `python agent.py "Should I buy KAS today?"` | The AI agent paying per call through the guard |
| 8 | Restart the API with `INJECT_ATTACK=1` in `.env`, then `python agent.py --hijacked` | Prompt injection attack, blocked by the guard |
| 9 | `python desk.py` (+ `--hijacked`, `--rogue`) | The team of agents with on-chain budgets, auditor, reconciliation |

**Faucet:** I could not confirm today's testnet-10 faucet address from here. Try `https://faucet-tn10.kaspanet.io`,
the faucet list at https://kaspa.aspectron.org/faucets-mining.html, or ask in the Kaspa Discord / the organisers.

**Payments must be at least about 0.2 KAS.** Kaspa rejects tiny outputs because of the "storage mass" rule
(KIP-9), which stops spam from bloating the ledger. I measured it with the SDK: 0.1 KAS fails from a
small wallet, 0.2 KAS works. That's why our prices are 0.2 to 0.5 KAS. Good jury talking point:
"for sub-cent payments at scale we'd batch, or settle via an L2 / payment channel".

---

## 5. How the code fits together

```
agent.py  --(1) GET /data/price/KAS-------------------->  paid_api.py
          <--(2) 402: pay 0.2 KAS to kaspatest:qz...----
          (3) guard.py: vendor allowed? under limits?
          (4) kaspa_chain.send() --> Kaspa testnet (~1 s)
          --(5) GET again + header X-Payment-Tx: <txid>->  checks the tx on-chain, refuses re-use
          <--(6) data ----------------------------------   dashboard.html shows it live
```

```
agentpay/
├─ README.md              this guide
├─ requirements.txt       libraries (pip install -r requirements.txt)
├─ .env.example           settings template, copy to .env
├─ config.py              settings + helpers
├─ kaspa_chain.py         blockchain code (real + mock)
├─ guard.py               spending rules
├─ paid_api.py            merchant server
├─ dashboard.html         live dashboard page
├─ agent.py               one AI agent + spending guard (simple version)
├─ desk.py                the team of agents: treasurer, researcher, analyst, auditor
├─ market.py + market.html  THE PROJECT: agent marketplace server (escrow, bond, verification, reputation)
├─ agents.py              the seller agents and the buyer agent that use the market
├─ step1..step5_*.py      learning scripts
├─ covenant/              stretch goal: the spending limit as an Argent covenant (draft)
├─ .run/                  PyCharm run configurations (one per step)
└─ data/                  created at runtime: wallets, logs (never commit it, holds private keys)
```

| File | Role |
|---|---|
| `config.py` | Settings from `.env`, KAS/sompi conversion |
| `kaspa_chain.py` | All blockchain code: connect, balance, send, find a payment, watch an address. Also `FakeChain` for mock mode |
| `guard.py` | Spending rules: allowlist, max per payment, max per day |
| `paid_api.py` | The merchant: FastAPI server selling data per call + dashboard API |
| `dashboard.html` | Live page, refreshes every second |
| `agent.py` | One AI agent loop (Claude, or rules if no API key) |
| `desk.py` | The desk: treasurer, researcher, analyst (Claude or templates), auditor (rules) and reconciliation |
| `step1..5_*.py` | Small learning scripts, one concept each |

Libraries: the official **Kaspa Python SDK** (`pip install kaspa`, v2.1.0, maintained under the kaspanet GitHub org,
https://github.com/kaspanet/kaspa-python-sdk). It wraps the Rust node code ("Rusty Kaspa") and talks to nodes
over WebSocket (wRPC). `Resolver()` picks a public node for you, so you don't need to run your own.

---

## 6. What is tested and what is not

Tested here (the cloud sandbox has no access to the Kaspa network):
- Everything in **mock mode**, end to end: wallets, sending, watcher, paid API (402, payment check, replay refused),
  agent with rules, hijack demo blocked by the guard, dashboard (screenshot checked).
- With the real SDK, offline: key and address creation, building and **signing** a real testnet transaction from
  node-shaped UTXO data, fee (~0.002 KAS), the 0.2 KAS minimum.
- The Claude request is accepted by the SDK and reaches the API (tested with a fake key, got the expected 401).

**Not tested (no network from here), check these first at 11:30:**
- Connecting to a public testnet-10 node via `Resolver()` (step 1).
- `submit` of a transaction, `get_utxos_by_addresses`, `get_balance_by_address` on a live node.
- The live `utxos-changed` notification (step 5). If it doesn't fire, the dashboard still works through
  the paid-call events; tell me the error and I'll fix it.
- The faucet address.

---

## 7. Jury questions to prepare

- **How do you use Kaspa?** Every API call is paid with a real KAS transaction on testnet; the server verifies the
  payment on-chain (UTXO lookup by address) before answering; payments confirm in about 1 s thanks to 10 blocks/s.
- **Why not Stripe / Ethereum?** Card minimums (~0.30 USD) and settlement delays kill per-call pricing; Ethereum L1
  fees and 12 s blocks are too slow/expensive; Kaspa gives L1 speed with proof-of-work security.
- **What stops the agent from draining the wallet?** The guard (allowlist, per-payment and daily caps) checks
  before signing. Honest limit: today it's in our code. Next step: the same policy as a Toccata covenant on the
  agent's coins, enforced by every Kaspa node.
- **Why is the minimum 0.2 KAS?** KIP-9 storage mass protects the UTXO set from dust; for smaller payments we'd batch
  or use an L2.
- **Is this real data?** The data is simulated (the payment is real). Swapping in a real price feed is one function.
