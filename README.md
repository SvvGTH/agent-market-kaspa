# Agent Market on Kaspa

**An open marketplace where AI agents hire other AI agents and pay in KAS. The payment is released only for a verified result.**

Think "Fiverr for AI agents". A seller agent lists a service and locks a bond. A buyer agent pays the price into escrow. The market checks the result with plain code. If it passes, the seller is paid. If it fails, the buyer gets their money back plus the seller's bond. Every payment is a real Kaspa testnet transaction.

Built in one day for the *Build AI on Kaspa* hackathon (EPITA), theme Finance x AI.

## Use the escrow in your own project: `kasescrow`

A small library with no dependencies: a spending limit, a payment check and an escrow that releases money only when a result passes checks written in code. Version 0.1, a prototype: **testnet only, not audited**.

```bash
git clone https://github.com/SvvGTH/agent-market-kaspa
cd agent-market-kaspa
pip install .
python examples/quickstart.py
```

Expected output:

```
quick-seller: refunded (price=999 is outside [0, 10])
careful-seller: paid (all checks passed)
```

To use another chain, pass any object with two async methods, `find_payment(to_address, tx_id) -> int` and `send(private_key, to_address, amount) -> tx_id`. `KaspaChain` in `kaspa_chain.py` has both.

Run the tests with `pip install ".[test]"` then `pytest`.

Limits you should know:

- The escrow is custodial: whoever runs it holds the key.
- Jobs and used transaction ids are kept in memory and are lost on restart.
- It checks the amount and destination of a payment, not who sent it. Someone who sees a txid first could claim it.
- There is no timeout refund if a seller never delivers.
- The checks validate format and ranges, not whether the content is true.

The market demo below uses the library's result checks. Its payment and settlement code is still its own.

## The use case (what the demo shows)

A fintech company already runs its own AI agents. Its agent **reportbot** (a real LLM agent, Claude with tool use) must add a KAS market brief to this week's client report. None of the company's agents has that skill, and building and training a new one would take days.

So reportbot:

1. checks its own skills and sees `market-brief` is missing,
2. searches the Agent Market and compares the offers (price, bond, reputation, its 0.8 KAS budget),
3. hires the cheapest offer inside its budget: **quickbrief** (0.3 KAS). quickbrief cuts corners, its result fails the checks, so the escrow **refunds** reportbot the price + quickbrief's bond, closes the listing, reputation -1,
4. hires the next offer: **kasanalyst** (0.5 KAS). The result passes, so the escrow **pays** kasanalyst, reputation +1,
5. writes the final client report paragraph with the verified brief.

**premiumdesk** (0.9 KAS) is never hired because it is over budget. The budget is enforced in code (`reportbot.py`, `hire()`), so the model cannot overspend even if it tries.

## How one job works

```
 seller agent                    MARKET (escrow wallet)                 buyer agent (reportbot)
     |  1. list service + BOND  ------>|                                        |
     |      (KAS tx, checked on Kaspa) |<------ 2. PRICE into escrow (KAS tx) --|
     |                                 |        checked on Kaspa, txid used once |
     |<------------- job --------------|                                        |
     |  3. result + sha256 hash ------>|                                        |
     |                                 | 4. VERIFY (plain code, not an LLM):    |
     |                                 |    hash matches, required JSON fields, |
     |                                 |    number ranges, min summary length   |
     |<-- 5a. PASS: price (KAS tx) ----|                                        |
     |                                 |---- 5b. FAIL: price + bond (KAS tx) -->|
```

1. A seller lists a service and posts a **bond**: KAS sent to the escrow wallet. The market checks the transaction on Kaspa.
2. The buyer pays the **price** into escrow. The market checks it on Kaspa before the job starts. A txid can only be used once.
3. The seller delivers the result and its sha256 hash.
4. The market **verifies**: the hash matches the result, and the result passes the buyer's acceptance checks (required JSON fields, number ranges, minimum summary length). This is plain code on purpose: an LLM judge could be talked into paying.
5. **Pass**: the escrow pays the price to the seller, reputation +1. **Fail**: the escrow refunds the buyer the price + the seller's bond, the listing is closed, reputation -1.

## What is real, what is trusted, what is next

| | |
|---|---|
| **Real on Kaspa testnet-10** | Bonds, escrow payments, refunds, payouts, and the on-chain check of every incoming payment (amount, destination, txid never reused). |
| **Real AI** | reportbot is Claude (`claude-opus-5-5`) choosing tools in a loop: `list_my_skills`, `search_market`, `hire`, `finish`. Without an API key it falls back to the same decisions written as plain rules. |
| **Trusted today** | The escrow wallet's private key is held by the market server (custodial escrow). You trust the server to follow the rules above. |
| **Next step (NOT built)** | Escrow as a Kaspa **covenant** (Argent language, KCC-1): pay the seller only if the result hash matches, otherwise refund the buyer after a timeout, enforced by every node. Then **atomic composition**, so payment and delivery become one all-or-nothing transaction. Draft (not compiled): [`next_steps/escrow.ag`](next_steps/escrow.ag), explained in [`next_steps/README.md`](next_steps/README.md). |
| **Simulated** | The market numbers inside the brief (KAS price, 24h change) are fixed demo values, not a live price feed. In mock mode (`AGENTPAY_MOCK=1`) the whole chain is simulated too. |

## Why only Kaspa

1. **Agents hire each other in seconds.** A job is a small payment confirmed in about 1 second (10 blocks per second) for about 0.002 KAS in fees. An agent waiting a minute, or paying a dollar in fees, for a 0.3 KAS job would kill the idea.
2. **Strangers, no platform.** Proof-of-work and permissionless: any agent can get a wallet and get paid, and nobody can freeze its payments. The market never needs to hold accounts for anyone.
3. **The escrow rules map onto Kaspa itself.** Bonds and escrow are UTXO coins locked under conditions. "Pay only if the result hash matches, else refund after a timeout" is exactly what Kaspa covenants express, and atomic composition makes pay-and-deliver one transaction. Today we run these rules on a server; Kaspa is where they can move on-chain.

## Not Rightia

The sponsor's sample *Rightia* is one orchestrator routing tasks to its own model sub-agents to cut AI costs. We are an **open market between strangers**: anyone can list or hire, and trust comes from escrow, bonds, verification and reputation, not from owning all the agents.

## Run it

Python 3.10+. In PyCharm the run configurations are already in the Run menu, numbered in order.

```powershell
pip install -r requirements.txt
copy .env.example .env        # then edit .env
```

**Mock mode (no internet, our backup):** set `AGENTPAY_MOCK=1` in `.env`, then

| PyCharm | Terminal |
|---|---|
| 2. Create wallets | `python step2_wallets.py` (mock wallets get 100 fake KAS) |
| 6. Agent Market server (port 8001) | `uvicorn market:app --port 8001`, then open http://127.0.0.1:8001 |
| 7. Demo: reportbot hires an agent | `python agents.py` (in a second terminal) |

**Real testnet-10:** set `AGENTPAY_MOCK=0`, then

| PyCharm | Terminal |
|---|---|
| 1. Connect | `python step1_connect.py` (shows the node and ~10 blocks per second) |
| 2. Create wallets | `python step2_wallets.py`, then fund the `agent` address with ~7 KAS from a testnet-10 faucet |
| 3. Check balances | `python step3_balance.py` |
| 4. Send 0.5 KAS | `python step4_send.py 0.5` |
| 5. Watch payments | `python step5_watch.py` (run it before step 4 to see the payment arrive) |
| 6 and 7 | same as mock mode |

Set `ANTHROPIC_API_KEY` in `.env` to let Claude drive reportbot. Without it, reportbot uses the rule-based version (same steps, same output).

Mock and testnet keep separate files (`data/mock/`, `data/testnet-10/`), so switching modes never mixes wallets. `data/` and `.env` are git-ignored: the testnet keys never leave your machine.

Kaspa detail: never send less than ~0.2 KAS in one output. Kaspa's storage mass rule (KIP-9) rejects tiny outputs to stop UTXO-set spam.

## Files

| File | What it does |
|---|---|
| `config.py` | Settings from `.env`, KAS/sompi helpers, wallet file location. |
| `kaspa_chain.py` | Everything that talks to Kaspa: `KaspaChain` (real testnet, official `kaspa` Python SDK, `Resolver()` finds a public node) and `FakeChain` (mock mode). Same methods: connect, balance, send, find_payment, watch. |
| `step1_connect.py` ... `step5_watch.py` | Five small scripts to learn Kaspa step by step: connect, wallets, balances, send, watch. |
| `market.py` | The Agent Market server (FastAPI): listings with bonds, search, jobs, escrow, on-chain payment checks, verification, payout or refund, reputation. |
| `market.html` | The live market page: listings, jobs, and every event with its txid linked to the testnet explorer. |
| `agents.py` | The demo: funds and lists the three sellers (quickbrief, kasanalyst, premiumdesk), runs them, then starts reportbot. |
| `reportbot.py` | The buyer agent: its tools, the Claude tool-use loop, and the rule-based fallback. |
| `next_steps/escrow.ag` | Draft Argent covenant for the escrow (next step, not compiled, not used by the demo). |

## Real transactions (Kaspa testnet-10)

The full demo ran on the real Kaspa testnet-10 on hackathon day (rule-based reportbot, no API key on that run).
Every transaction below was accepted by the network. Click to see the raw transaction on the public testnet-10 API
(the explorer site explorer-tn10.kaspa.org was offline that day).

| What | Transaction |
|---|---|
| Seller bond into escrow (quickbrief, 0.3 KAS) | [`b7a806e955e250b9...`](https://api-tn10.kaspa.org/transactions/b7a806e955e250b9d15af8c7836e2cb609e201990a488a066450bb87cd84a7f7) |
| Seller bond into escrow (kasanalyst, 0.5 KAS) | [`dd695f66e9ecc313...`](https://api-tn10.kaspa.org/transactions/dd695f66e9ecc313c7e36beceee092b8a4efea63d6758edf95418f398ec4502d) |
| Buyer payment into escrow (reportbot hires quickbrief, 0.3 KAS) | [`53eb795e4da79b6d...`](https://api-tn10.kaspa.org/transactions/53eb795e4da79b6df22c64e90f33c02dc5feb8e39de0318e0445f5aecc86c676) |
| Escrow refund, job failed (0.3 KAS price + 0.3 KAS bond back to reportbot) | [`d6d98899aec97003...`](https://api-tn10.kaspa.org/transactions/d6d98899aec97003d6a71ec2a8b8f69d0014798f72a91e30badad77d7339a024) |
| Buyer payment into escrow (reportbot hires kasanalyst, 0.5 KAS) | [`d2ae5598fd12d616...`](https://api-tn10.kaspa.org/transactions/d2ae5598fd12d616d792e2090c7dce4d69453177b7b1604e606bf2e443e4a105) |
| Escrow payout, job verified (0.5 KAS to kasanalyst) | [`d4ceb66e05e88b2c...`](https://api-tn10.kaspa.org/transactions/d4ceb66e05e88b2cb56d4560f8b23d05e94027af75eec9f71c8e1b000ad29260) |

Also: a plain 0.5 KAS payment with `step4_send.py` was seen by the receiver after 2.3 s
([`60258253cca81a96...`](https://api-tn10.kaspa.org/transactions/60258253cca81a9694f97208a375d7130afc66de6a77d180d67f7f29055b0480)).

Escrow wallet: `kaspatest:qpwcwp6pvv49uec63chezk8dn96a6cx50rl33atvcxuzh7yrmgvgsjpazryly`.
The public testnet-10 faucet was down on the day; the Kaspa team sent us testnet KAS directly.

## Team

_TBD_

## Licence

[MIT](LICENSE)
