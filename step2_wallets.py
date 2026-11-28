"""
STEP 2: create two testnet wallets: the agent (the company's buyer, the one you fund)
and the merchant (just a test receiver for steps 4 and 5).
    python step2_wallets.py
A wallet is just a random private key. The address is derived from it.
Keys are saved in data/<mode>/wallets.json (data/mock or data/testnet-10). TESTNET ONLY: never reuse these keys for real money.
"""
import json

from kaspa import Keypair

import config

if config.WALLETS_FILE.exists():
    print("Wallets already exist (delete the wallets.json file in data/ to start over):")
else:
    wallets = {}
    for name in ("agent", "merchant"):
        kp = Keypair.random()                       # a new random private key
        address = kp.to_address(config.ADDRESS_NETWORK).to_string()
        wallets[name] = {"private_key": kp.private_key, "address": address}
    config.WALLETS_FILE.write_text(json.dumps(wallets, indent=2))
    print(f"Created {config.WALLETS_FILE.relative_to(config.ROOT)}:")

    if config.MOCK:  # in fake mode, give the agent 100 pretend KAS straight away
        from kaspa_chain import FakeChain
        FakeChain().faucet(wallets["agent"]["address"], config.sompi(100))
        print("(mock mode: agent funded with 100 fake KAS)")

for name, w in config.load_wallets().items():
    print(f"  {name:>8}: {w['address']}")
