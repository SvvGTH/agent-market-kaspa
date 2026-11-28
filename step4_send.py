"""
STEP 4: send a payment from the agent to the merchant.
    python step4_send.py 0.5
Note: Kaspa rejects very small outputs (below about 0.2 KAS) because of the "storage mass" rule
(KIP-9), which stops people from bloating the UTXO set with dust. So use 0.2 KAS or more.
"""
import asyncio
import sys
import time

import config
from kaspa_chain import get_chain


async def main():
    amount = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
    w = config.load_wallets()
    chain = get_chain()
    await chain.connect()

    start = time.time()
    tx_id = await chain.send(w["agent"]["private_key"], w["merchant"]["address"], config.sompi(amount))
    print(f"Sent {amount} KAS. Transaction id: {tx_id}")

    # wait until the merchant can see it
    while not await chain.find_payment(w["merchant"]["address"], tx_id):
        await asyncio.sleep(0.5)
    print(f"Merchant sees the payment after {time.time() - start:.1f} s")
    await chain.close()


asyncio.run(main())
