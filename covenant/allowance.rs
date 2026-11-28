// DRAFT, NOT COMPILED YET. Copy to argent-template/src/bin/allowance.rs and copy allowance.ag to
// argent-template/ag/allowance.ag, then:  cargo run --bin allowance
// Based on src/bin/counter.rs from the template. Builds (locally, no network) one "pay" transition:
// budget 2 KAS, per-call max 0.5 KAS, the agent pays 0.2 KAS.
use argent::build_file;
use argent_runtime::{EntryCall, TxBuilder, TxContext, args, state};
use argent_template::{DemoResult, demo_outpoint, print_tx_summary};
use kaspa_consensus_core::{Hash, tx::CovenantBinding};

fn main() -> DemoResult<()> {
    let artifact = build_file("ag/allowance.ag", "build/allowance")?;
    let builder = TxBuilder::new(&artifact)?;

    let sompi: i64 = 100_000_000;
    let per_call_max = sompi / 2;      // 0.5 KAS
    let remaining = 2 * sompi;         // 2 KAS budget
    let amount = sompi / 5;            // pay 0.2 KAS

    let before = state! { per_call_max: per_call_max, remaining: remaining };
    let after = state! { per_call_max: per_call_max, remaining: remaining - amount };

    let value_before: u64 = 2 * sompi as u64;      // KAS locked in the covenant
    let value_after: u64 = value_before - amount as u64;
    let covenant_id = Hash::from_bytes([0x42; 32]);
    let outpoint = demo_outpoint(0x11, 0);

    let utxo = builder.covenant_utxo("Allowance", before.clone(), value_before, 0, false, Some(covenant_id))?;
    let context = TxContext::new()
        .actor_input("Allowance", before, EntryCall::new("pay").args(args![amount]), outpoint, utxo, 0)
        .actor_output("Allowance", after, CovenantBinding::new(0, covenant_id), value_after);

    let tx = builder.build(&context)?;
    println!("built Allowance::pay (0.2 KAS out, 1.8 KAS budget left)");
    print_tx_summary(&tx);

    // Try to break the rule: pay 1 KAS (above the 0.5 KAS per-call max). This should FAIL.
    // Copy the block above with amount = sompi and check that build() or the script check refuses it.
    Ok(())
}
