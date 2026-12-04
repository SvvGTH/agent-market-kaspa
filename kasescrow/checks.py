"""Deterministic checks on a delivered result. No model is asked for an opinion."""
import hashlib
import json


def result_hash(result: str) -> str:
    """SHA-256 of the exact bytes the seller commits to."""
    return hashlib.sha256(result.encode()).hexdigest()


def verify_result(result: str, committed_hash: str, checks: dict) -> tuple[bool, str]:
    """Return (passed, reason).

    checks may contain:
      required_fields    list of keys that must be present
      ranges             {field: (low, high)}, inclusive, numbers only
      min_summary_chars  minimum length of the "summary" field
    """
    if result_hash(result) != committed_hash:
        return False, "hash mismatch: the result is not the one the seller committed to"
    try:
        data = json.loads(result)
    except ValueError:
        return False, "result is not valid JSON"
    if not isinstance(data, dict):
        return False, "result is not a JSON object"
    missing = [f for f in checks.get("required_fields", []) if f not in data]
    if missing:
        return False, f"missing fields: {missing}"
    for field, (lo, hi) in checks.get("ranges", {}).items():
        v = data.get(field)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            return False, f"{field}={v} is outside [{lo}, {hi}]"
    if len(str(data.get("summary", ""))) < checks.get("min_summary_chars", 0):
        return False, "summary too short"
    return True, "all checks passed"
