import asyncio
import json

import pytest

from kasescrow import Budget, BudgetExceeded, Escrow, EscrowError, MemoryChain, result_hash, verify_result

GOOD = json.dumps({"price": 1})
CHECKS = {"required_fields": ["price"], "ranges": {"price": (0, 10)}}


def make():
    chain = MemoryChain()
    return chain, Escrow(chain, "escrow", "key", confirm_attempts=1)


async def opened(chain, escrow, **kw):
    return await escrow.open(buyer="b", seller="s", price=100, payment_tx=chain.pay("escrow", 100),
                             checks=CHECKS, **kw)


@pytest.mark.parametrize("result", ["nope", "[1]", '"price"', "{}", '{"price": 11}',
                                    '{"price": true}', '{"price": NaN}'])
def test_bad_results_are_rejected(result):
    assert verify_result(result, result_hash(result), CHECKS)[0] is False


def test_hash_mismatch_is_rejected():
    assert verify_result(GOOD, result_hash("other"), CHECKS)[0] is False


@pytest.mark.parametrize("result,status,receiver", [(GOOD, "paid", "s"), ("{}", "refunded", "b")])
def test_settlement_sends_price_and_bond(result, status, receiver):
    async def run():
        chain, escrow = make()
        job = await opened(chain, escrow, bond=50, bond_tx=chain.pay("escrow", 50))
        job = await escrow.settle(job.id, result, result_hash(result))
        assert job.status == status
        assert chain.txs[job.release_tx] == (receiver, 150)
    asyncio.run(run())


def test_payment_cannot_be_reused_even_concurrently():
    async def run():
        chain, escrow = make()
        tx = chain.pay("escrow", 100)
        call = lambda: escrow.open(buyer="b", seller="s", price=100, payment_tx=tx, checks=CHECKS)
        out = await asyncio.gather(call(), call(), return_exceptions=True)
        assert sum(isinstance(o, EscrowError) for o in out) == 1
        assert len(escrow.jobs) == 1
    asyncio.run(run())


def test_concurrent_settle_pays_once():
    class SlowChain(MemoryChain):
        async def send(self, *args):
            await asyncio.sleep(0.01)
            return await super().send(*args)

    async def run():
        chain = SlowChain()
        escrow = Escrow(chain, "escrow", "key", confirm_attempts=1)
        job = await opened(chain, escrow)
        out = await asyncio.gather(*[escrow.settle(job.id, GOOD, result_hash(GOOD)) for _ in range(2)],
                                   return_exceptions=True)
        assert sum(isinstance(o, EscrowError) for o in out) == 1
        assert sum(to == "s" for to, _ in chain.txs.values()) == 1
    asyncio.run(run())


def test_small_payment_is_refused_and_released_for_retry():
    async def run():
        chain, escrow = make()
        tx = chain.pay("escrow", 99)
        for _ in range(2):
            with pytest.raises(EscrowError, match="too small"):
                await escrow.open(buyer="b", seller="s", price=100, payment_tx=tx, checks=CHECKS)
    asyncio.run(run())


def test_budget_is_a_hard_limit():
    budget = Budget(100)
    budget.spend(60)
    with pytest.raises(BudgetExceeded):
        budget.spend(41)
    with pytest.raises(ValueError):
        budget.spend(-10)
    assert budget.spent == 60
