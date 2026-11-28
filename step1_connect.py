"""STEP 1: connect to a Kaspa testnet node and print what it says.   python step1_connect.py"""
import asyncio

from kaspa_chain import get_chain


async def main():
    chain = get_chain()
    await chain.connect()
    info = await chain.info()
    for k, v in info.items():
        print(f"{k:>18}: {v}")

    if "virtual_daa_score" in info:  # show the 10 blocks/second live
        await asyncio.sleep(3)
        later = (await chain.info())["virtual_daa_score"]
        print(f"\nIn ~3 seconds the DAG grew by {later - info['virtual_daa_score']} (about 10 blocks per second).")
    await chain.close()


asyncio.run(main())
