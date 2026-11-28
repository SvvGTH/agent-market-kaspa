"""All settings in one place. Values come from the .env file (see .env.example)."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

NETWORK_ID = os.getenv("KASPA_NETWORK", "testnet-10")          # e.g. "testnet-10" or "mainnet"
ADDRESS_NETWORK = "mainnet" if NETWORK_ID == "mainnet" else "testnet"  # addresses only care about main vs test
RPC_URL = os.getenv("KASPA_RPC_URL") or None                    # None = public nodes via Resolver
MOCK = os.getenv("AGENTPAY_MOCK", "0") == "1"

# Mock mode and the real testnet keep separate files (wallets, market state), so switching modes
# never mixes fake and real wallets:  data/mock/  or  data/testnet-10/
ROOT = Path(__file__).parent
DATA = ROOT / "data" / ("mock" if MOCK else NETWORK_ID)
DATA.mkdir(parents=True, exist_ok=True)

WALLETS_FILE = DATA / "wallets.json"
AGENT_LOG = DATA / "agent_log.jsonl"

SOMPI_PER_KAS = 100_000_000  # 1 KAS = 100,000,000 sompi (like satoshis for Bitcoin)

if NETWORK_ID == "mainnet":
    raise SystemExit("This hackathon project is testnet only. Set KASPA_NETWORK=testnet-10.")


def kas(sompi: int) -> float:
    return sompi / SOMPI_PER_KAS


def sompi(kas_amount: float) -> int:
    return int(round(kas_amount * SOMPI_PER_KAS))


def load_wallets() -> dict:
    if not WALLETS_FILE.exists():
        raise SystemExit("No wallets yet. Run:  python step2_wallets.py")
    return json.loads(WALLETS_FILE.read_text())


def log_event(event: dict) -> None:
    """Append one line (with a timestamp) to data/agent_log.jsonl, handy for debugging."""
    import time
    event = {"time": time.time(), **event}
    with AGENT_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")
