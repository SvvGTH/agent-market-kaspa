"""
STEP 5: watch the merchant address and print every payment the moment it arrives.
    python step5_watch.py        (leave running, then run step4_send.py in another terminal)
"""
import asyncio
import time

import config
from kaspa_chain import get_chain


async def main():
    merchant = config.load_wallets()["merchant"]["address"]
    chain = get_chain()
    await chain.connect()

    def on_payment(tx_id, amount):
        print(f"{time.strftime('%H:%M:%S')}  +{config.kas(amount)} KAS   tx {tx_id[:16]}...")

    await chain.watch(merchant, on_payment)
    print(f"Watching {merchant} ... (Ctrl+C to stop)")
    while True:
        await asyncio.sleep(1)


asyncio.run(main())
