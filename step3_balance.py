"""
STEP 3: check balances. Fund the AGENT address first from a testnet faucet:
  - open the testnet-10 faucet (link in README / ask on the Kaspa Discord), paste the agent address
  - wait a few seconds, then run:   python step3_balance.py
"""
import asyncio

import config
from kaspa_chain import get_chain


async def main():
    chain = get_chain()
    await chain.connect()
    for name, w in config.load_wallets().items():
        bal = await chain.balance(w["address"])
        print(f"{name:>8}: {config.kas(bal):>12.4f} KAS   {w['address']}")
    await chain.close()


asyncio.run(main())
