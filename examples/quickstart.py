"""One bad delivery and one good one, on a fake chain.  Run: python examples/quickstart.py"""
import asyncio
import json

from kasescrow import Budget, Escrow, MemoryChain, result_hash

KAS = 100_000_000
CHECKS = {"required_fields": ["price", "summary"], "ranges": {"price": (0, 10)}, "min_summary_chars": 20}


async def main():
    chain = MemoryChain()
    escrow = Escrow(chain, address="escrow", private_key="unused-in-memory")
    budget = Budget(limit=int(0.8 * KAS))

    deliveries = {
        "quick-seller": (int(0.3 * KAS), {"price": 999, "summary": "ok"}),
        "careful-seller": (int(0.5 * KAS), {"price": 0.12, "summary": "Demo value, not a live market feed."}),
    }
    for seller, (price, answer) in deliveries.items():
        budget.spend(price)   # raises BudgetExceeded before any money moves
        job = await escrow.open(buyer="buyer", seller=seller, price=price,
                                payment_tx=chain.pay("escrow", price), checks=CHECKS)
        result = json.dumps(answer)
        job = await escrow.settle(job.id, result, result_hash(result))
        print(f"{seller}: {job.status} ({job.verdict})")


if __name__ == "__main__":
    asyncio.run(main())
