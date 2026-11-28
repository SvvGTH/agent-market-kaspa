"""
The spending guard: rules the agent wallet must obey BEFORE any transaction is signed.

  - max per payment
  - max per day
  - only pay allowlisted vendors

Today this runs in our own code (off-chain). Since the Toccata hard fork (June 2026) Kaspa
supports covenants: the same rules can be written into the coins themselves, so the
network rejects a bad payment even if the agent is hacked (see README, "Covenants").
"""
import json
import time

import config

STATE_FILE = config.DATA / "guard_state.json"


class SpendingGuard:
    def __init__(self, per_call_max_kas: float, daily_max_kas: float, allowed_vendors: list[str]):
        self.per_call_max = config.sompi(per_call_max_kas)
        self.daily_max = config.sompi(daily_max_kas)
        self.allowed = set(allowed_vendors)

    # spent today is saved to disk so restarting the agent doesn't reset the limit
    def _state(self) -> dict:
        today = time.strftime("%Y-%m-%d")
        if STATE_FILE.exists():
            state = json.loads(STATE_FILE.read_text())
            if state.get("day") == today:
                return state
        return {"day": today, "spent": 0}

    def spent_today(self) -> int:
        return self._state()["spent"]

    def remaining_today(self) -> int:
        return max(0, self.daily_max - self.spent_today())

    def check(self, vendor: str, amount_sompi: int) -> tuple[bool, str]:
        """Return (allowed?, reason). Call this before signing anything."""
        if vendor not in self.allowed:
            return False, f"vendor {vendor[:20]}... is not on the allowlist"
        if amount_sompi <= 0:
            return False, "amount must be positive"
        if amount_sompi > self.per_call_max:
            return False, f"{config.kas(amount_sompi)} KAS is above the per-payment limit of {config.kas(self.per_call_max)} KAS"
        if self.spent_today() + amount_sompi > self.daily_max:
            return False, f"daily limit reached ({config.kas(self.spent_today())} of {config.kas(self.daily_max)} KAS spent)"
        return True, "ok"

    def record(self, amount_sompi: int):
        state = self._state()
        state["spent"] += amount_sompi
        STATE_FILE.write_text(json.dumps(state))
