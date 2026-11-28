"""
Everything that talks to the Kaspa blockchain lives here.

Two implementations with the same methods:
  - KaspaChain: the real thing (Kaspa testnet, via the official `kaspa` Python SDK)
  - FakeChain:  a pretend blockchain stored in data/fake_ledger.json (AGENTPAY_MOCK=1)

Use get_chain() and you don't need to care which one you got.
"""
import asyncio
import hashlib
import json
import time

import config


class KaspaChain:
    """Real Kaspa. Talks to a node over a WebSocket (wRPC)."""

    def __init__(self):
        from kaspa import NetworkId, Resolver, RpcClient

        if config.RPC_URL:  # your own node
            self.client = RpcClient(url=config.RPC_URL, network_id=NetworkId(config.NETWORK_ID))
        else:               # public node network: the Resolver picks a healthy public node
            self.client = RpcClient(resolver=Resolver(), network_id=NetworkId(config.NETWORK_ID))

    async def connect(self):
        if self.client.is_connected:
            return
        try:
            await asyncio.wait_for(self.client.connect(timeout_duration=10_000, strategy="fallback"), 30)
        except Exception as e:
            raise SystemExit(
                f"Could not reach a Kaspa {config.NETWORK_ID} node ({type(e).__name__}). "
                "Check your internet, try again, set KASPA_RPC_URL to another node, "
                "or practise offline with AGENTPAY_MOCK=1."
            )

    async def info(self) -> dict:
        info = await self.client.get_server_info()
        return {
            "node": self.client.url,
            "network": info["networkId"],
            "version": info["serverVersion"],
            "synced": info["isSynced"],
            "has_utxo_index": info["hasUtxoIndex"],  # needed to look up balances by address
            "virtual_daa_score": info["virtualDaaScore"],  # grows ~10 per second (10 blocks/s)
        }

    async def balance(self, address: str) -> int:
        """Balance in sompi (sum of all unspent outputs, UTXOs, at this address)."""
        res = await self.client.get_balance_by_address({"address": address})
        return res["balance"]

    async def send(self, private_key_hex: str, to_address: str, amount_sompi: int) -> str:
        """Build, sign and submit a payment. Returns the transaction id."""
        from kaspa import Generator, PrivateKey

        key = PrivateKey(private_key_hex)
        my_address = key.to_address(config.ADDRESS_NETWORK).to_string()

        # 1. Fetch our coins (UTXOs). Kaspa has no "account balance": you own a set of unspent outputs.
        utxos = (await self.client.get_utxos_by_addresses({"addresses": [my_address]}))["entries"]
        if not utxos:
            raise RuntimeError(f"No funds at {my_address}. Use the faucet first (step 3).")
        utxos.sort(key=lambda e: e["utxoEntry"]["amount"], reverse=True)

        # 2. The Generator picks inputs, adds the fee and sends the change back to us.
        generator = Generator(
            network_id=config.NETWORK_ID,
            entries=utxos,
            change_address=my_address,
            outputs=[{"address": to_address, "amount": amount_sompi}],
            priority_fee=0,  # extra tip for miners; 0 is fine on testnet
        )

        # 3. Sign each transaction with our private key and broadcast it.
        tx_id = None
        for pending in generator:
            pending.sign([key])
            tx_id = await pending.submit(self.client)

        # 4. Wait until the node has accepted it (~1 s on Kaspa). Otherwise the next payment from this
        #    wallet could pick the same coins again (the node only updates our UTXO list after acceptance).
        for _ in range(60):
            if await self.find_payment(to_address, tx_id):
                break
            await asyncio.sleep(0.5)
        return tx_id

    async def find_payment(self, to_address: str, tx_id: str) -> int:
        """How many sompi did transaction `tx_id` pay to `to_address`? 0 if not found (yet)."""
        res = await self.client.get_utxos_by_addresses({"addresses": [to_address]})
        return sum(
            e["utxoEntry"]["amount"]
            for e in res["entries"]
            if e["outpoint"]["transactionId"] == tx_id
        )

    async def watch(self, address: str, on_payment):
        """Call on_payment(tx_id, amount_sompi) every time coins arrive at `address`."""
        from kaspa import Address

        def handler(event):
            # event = {"type": "UtxosChanged", "added": [...], "removed": [...]}
            for e in event.get("added", []):
                if e.get("address") == address:
                    on_payment(e["outpoint"]["transactionId"], e["utxoEntry"]["amount"])

        self.client.add_event_listener("utxos-changed", handler)
        await self.client.subscribe_utxos_changed([Address(address)])

    async def close(self):
        if self.client.is_connected:
            await self.client.disconnect()


class FakeChain:
    """A pretend blockchain in a JSON file. Same methods as KaspaChain. For practice and demo backup."""

    FEE = 2036 * 100  # mimic a real testnet fee (~0.002 KAS)
    FILE = config.DATA / "fake_ledger.json"

    def _load(self) -> dict:
        if self.FILE.exists():
            return json.loads(self.FILE.read_text())
        return {"balances": {}, "txs": []}

    def _save(self, ledger: dict):
        self.FILE.write_text(json.dumps(ledger, indent=1))

    async def connect(self):
        pass

    async def info(self) -> dict:
        return {"node": "fake (AGENTPAY_MOCK=1)", "network": config.NETWORK_ID, "synced": True}

    async def balance(self, address: str) -> int:
        return self._load()["balances"].get(address, 0)

    def faucet(self, address: str, amount_sompi: int):
        ledger = self._load()
        ledger["balances"][address] = ledger["balances"].get(address, 0) + amount_sompi
        self._save(ledger)

    async def send(self, private_key_hex: str, to_address: str, amount_sompi: int) -> str:
        from kaspa import PrivateKey

        sender = PrivateKey(private_key_hex).to_address(config.ADDRESS_NETWORK).to_string()
        ledger = self._load()
        if ledger["balances"].get(sender, 0) < amount_sompi + self.FEE:
            raise RuntimeError(f"Insufficient funds at {sender}")
        tx_id = hashlib.sha256(f"{sender}{to_address}{amount_sompi}{time.time()}".encode()).hexdigest()
        ledger["balances"][sender] -= amount_sompi + self.FEE
        ledger["balances"][to_address] = ledger["balances"].get(to_address, 0) + amount_sompi
        ledger["txs"].append({"id": tx_id, "from": sender, "to": to_address, "amount": amount_sompi})
        self._save(ledger)
        await asyncio.sleep(1)  # pretend confirmation time (~1 s on Kaspa)
        return tx_id

    async def find_payment(self, to_address: str, tx_id: str) -> int:
        return sum(t["amount"] for t in self._load()["txs"] if t["id"] == tx_id and t["to"] == to_address)

    async def watch(self, address: str, on_payment):
        async def poll():
            seen = len(self._load()["txs"])
            while True:
                txs = self._load()["txs"]
                for t in txs[seen:]:
                    if t["to"] == address:
                        on_payment(t["id"], t["amount"])
                seen = len(txs)
                await asyncio.sleep(0.5)

        self._task = asyncio.create_task(poll())

    async def close(self):
        pass


def get_chain():
    return FakeChain() if config.MOCK else KaspaChain()
