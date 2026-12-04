"""Custodial escrow and spending limit. All amounts are integers in sompi (1 KAS = 100,000,000)."""
import asyncio
import uuid
from dataclasses import dataclass
from typing import Protocol

from .checks import verify_result


class Chain(Protocol):
    async def find_payment(self, to_address: str, tx_id: str) -> int: ...
    async def send(self, private_key: str, to_address: str, amount: int) -> str: ...


class EscrowError(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class Budget:
    """A hard spending limit for an agent. Call spend() before sending any money."""

    def __init__(self, limit: int):
        self.limit = limit
        self.spent = 0

    def spend(self, amount: int) -> None:
        if amount <= 0:
            raise ValueError("amount must be positive")
        if self.spent + amount > self.limit:
            raise BudgetExceeded(f"{amount} requested, {self.limit - self.spent} left")
        self.spent += amount


@dataclass
class Job:
    id: str
    buyer: str
    seller: str
    price: int
    bond: int
    checks: dict
    status: str = "funded"   # funded -> settling -> paid | refunded | unknown
    verdict: str = ""
    release_tx: str = ""


class Escrow:
    """Holds the price (and an optional seller bond) until the result passes the checks.

    State lives in memory, in one process. The escrow key is held by whoever runs this code.
    """

    def __init__(self, chain: Chain, address: str, private_key: str,
                 confirm_attempts: int = 40, confirm_delay: float = 0.5):
        self.chain = chain
        self.address = address
        self._key = private_key
        self.confirm_attempts = confirm_attempts
        self.confirm_delay = confirm_delay
        self.jobs: dict[str, Job] = {}
        self._used: set[str] = set()

    async def _check_payment(self, tx_id: str, minimum: int) -> None:
        amount = 0
        for attempt in range(self.confirm_attempts):
            amount = await self.chain.find_payment(self.address, tx_id)
            if amount:
                break
            if attempt + 1 < self.confirm_attempts:
                await asyncio.sleep(self.confirm_delay)
        if amount < minimum:
            raise EscrowError(f"payment {tx_id} not found or too small")

    async def open(self, *, buyer: str, seller: str, price: int, payment_tx: str,
                   checks: dict, bond: int = 0, bond_tx: str | None = None) -> Job:
        if price <= 0 or bond < 0:
            raise EscrowError("price must be positive and bond cannot be negative")
        if bond and not bond_tx:
            raise EscrowError("a bond needs its transaction id")
        txs = [payment_tx] + ([bond_tx] if bond else [])
        if len(set(txs)) != len(txs) or self._used.intersection(txs):
            raise EscrowError("transaction already used")
        # Reserve before the first await, so two concurrent calls cannot both claim one payment.
        self._used.update(txs)
        try:
            await self._check_payment(payment_tx, price)
            if bond:
                await self._check_payment(bond_tx, bond)
        except BaseException:
            self._used.difference_update(txs)
            raise
        job = Job(uuid.uuid4().hex[:8], buyer, seller, price, bond, checks)
        self.jobs[job.id] = job
        return job

    async def settle(self, job_id: str, result: str, committed_hash: str) -> Job:
        """Pass: seller gets price + bond. Fail: buyer gets price + bond."""
        job = self.jobs.get(job_id)
        if job is None or job.status != "funded":
            raise EscrowError("job not open")
        passed, verdict = verify_result(result, committed_hash, job.checks)
        job.status, job.verdict = "settling", verdict   # set before awaiting: no double payout
        to = job.seller if passed else job.buyer
        try:
            job.release_tx = await self.chain.send(self._key, to, job.price + job.bond)
        except BaseException:
            job.status = "unknown"   # the transaction may have left; check the chain before retrying
            raise
        job.status = "paid" if passed else "refunded"
        return job


class MemoryChain:
    """A fake chain for tests and examples. No network, no keys, no fees."""

    def __init__(self):
        self.txs: dict[str, tuple[str, int]] = {}

    def pay(self, to_address: str, amount: int) -> str:
        tx_id = uuid.uuid4().hex
        self.txs[tx_id] = (to_address, amount)
        return tx_id

    async def find_payment(self, to_address: str, tx_id: str) -> int:
        to, amount = self.txs.get(tx_id, (None, 0))
        return amount if to == to_address else 0

    async def send(self, private_key: str, to_address: str, amount: int) -> str:
        return self.pay(to_address, amount)
