# Next step: the escrow as a Kaspa covenant (draft, not compiled)

`escrow.ag` is a sketch in **Argent**, a language for Kaspa covenants that compiles to Silverscript.
It is **not part of the running demo** and **we have not compiled it yet**. It shows where the escrow in
`market.py` goes next.

## The problem it solves

Today the escrow wallet's private key sits on the market server. The rules (pay the seller if the result
passes, refund buyer + bond if it fails) are Python code we promise to run. A dishonest or hacked server
could send the KAS anywhere.

## The idea

The job's KAS (buyer's price + seller's bond) sits in one covenant coin (UTXO). A covenant is a coin with
rules attached: every Kaspa node rejects a transaction that spends it without following the rules.
The coin can be spent in exactly three ways:

| Entry | Who can trigger it | Where the KAS must go |
|---|---|---|
| `release(result, ...)` | anyone holding the result + the verifier's signature | the **seller** (price + bond), only if `blake2b(result) == result_hash` |
| `reject(...)` | the market verifier's signature | the **buyer** (price + the seller's bond) |
| `refund(...)` | the buyer alone, **after the deadline** | the **buyer** (price + bond) |

Each entry checks the public key against a stored hash (`blake2b(pubkey) == buyer`), checks the signature
(`checkSig`), then checks output 0 of the spending transaction: it must pay the right person
(`new ScriptPubKeyP2PK(pk)`) nearly all the coin's value (`self.value` minus at most 0.01 KAS of fee).
`emits none` means the covenant ends after that payment.

## What this buys us

- The market still says pass or fail (its verifier signature), but it **can no longer take the money**:
  the only possible destinations are the seller and the buyer.
- If the market goes offline, the buyer gets everything back after the deadline, with no server.
- The hash check binds the payout to the exact result the seller committed to.

## Honest limits of this draft

- Not compiled. Two Silverscript features (`tx.daa` with a state field as the deadline, and
  `ScriptPubKeyP2PK` used inside an Argent entry) are documented in Silverscript but not yet tried inside Argent.
- The acceptance checks (JSON fields, number ranges) stay off-chain: the covenant trusts the verifier's
  signature for "is the brief good". It only removes the verifier's power to steal.
- Creating the covenant (the buyer's price and the seller's bond going in together) is not written.
  Doing that in one all-or-nothing transaction is what Kaspa's atomic composition is for.
- `release` does not stop at the deadline. If the seller is late, release and refund race. Silverscript only
  allows `tx.daa` in a "not before" check (`>=`), so "release only before the deadline" needs another approach
  (still to research).

## How to try compiling it (Linux, macOS or WSL)

```bash
git clone https://github.com/argent-lang/argent-template
cd argent-template && ./setup            # first build is slow
cp ../agentpay/next_steps/escrow.ag ag/
./argentc build ag/escrow.ag
./argentc inspect build/escrow
```

If a compile error is unclear, ask in the Kaspa Discord #help-desk with the error and this file.
