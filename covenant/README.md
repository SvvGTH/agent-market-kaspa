# Covenant stretch goal: the spending limit enforced by Kaspa itself

Status: DRAFT, written from the Argent template, not compiled yet. Timebox: 13:00 to 14:30, then stop.

Why: today our guard (guard.py) runs in our Python code. If the agent's machine is hacked, the attacker can skip it.
With a covenant, the rule lives in the coins: every Kaspa node rejects a transaction that breaks it.

Needs: Linux, macOS, or WSL on Windows (the setup script is bash), Rust (rustup.rs), git. First build is slow,
so start `./setup` as early as possible.

1. `git clone https://github.com/argent-lang/argent-template` next to an empty folder, `cd argent-template`, `./setup`
2. `./argentc build ag/counter.ag` and `cargo run` must work first (the example)
3. Copy `allowance.ag` to `ag/` and `allowance.rs` to `src/bin/`
4. `./argentc build ag/allowance.ag` then `./argentc inspect build/allowance` (screenshot it for the slides)
5. `cargo run --bin allowance` (builds one pay transition locally)

The template runs in Argent's LOCAL runtime: it does not connect to Kaspa or send anything. That is fine for the pitch:
"we wrote and compiled the covenant; deploying it on testnet is the next step".
If a compile error is unclear, ask Romain (@IzioDev) on Discord #help-desk with the error and the .ag file.
