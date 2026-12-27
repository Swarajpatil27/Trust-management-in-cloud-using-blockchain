import json
import hashlib
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from .models import ChainEvent, TrustScore, User, SystemSetting

# Event weight definitions per PRD Section 8 Table
# Positive evidence (a) vs Negative evidence (b)
EVENT_TRUST_WEIGHTS: Dict[str, Tuple[str, str, float]] = {
    # (target_entity_type, parameter 'a' or 'b', base_weight)
    "FILE_UPLOADED": ("user", "a", 1.0),
    "FILE_SHARED": ("user", "a", 1.0),
    "AUTHORIZED_ACCESS": ("user", "a", 1.0),
    "FAILED_LOGIN_REPEATED": ("user", "b", 1.0),
    "UNAUTHORIZED_ACCESS": ("user", "b", 3.0),
    "REVOKED_ACCESS_ATTEMPT": ("user", "b", 3.0),
    # Provider events
    "INTEGRITY_PASSED": ("provider", "a", 1.0),
    "POSITIVE_FEEDBACK": ("provider", "a", 1.0),
    "HASH_MISMATCH": ("provider", "b", 5.0),
    "INTEGRITY_FAILED": ("provider", "b", 5.0),
    "STORAGE_DOWNTIME": ("provider", "b", 2.0),
    "DOWNLOAD_FAILURE": ("provider", "b", 2.0),
}

HALF_LIFE_DAYS = 30.0


def compute_time_decay_weight(event_time: datetime, reference_time: datetime) -> float:
    """
    PRD Section 8:
    weight is multiplied by 0.5 ^ (age_days / 30) (half-life 30 days).
    """
    if event_time.tzinfo is None:
        event_time = event_time.replace(tzinfo=timezone.utc)
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)

    age_seconds = max(0.0, (reference_time - event_time).total_seconds())
    age_days = age_seconds / 86400.0
    return float(0.5 ** (age_days / HALF_LIFE_DAYS))


def compute_beta_score_from_events(
    events: List[Dict[str, Any]],
    reference_time: datetime = None,
) -> Dict[str, Any]:
    """
    Pure, deterministic Beta reputation calculation per PRD Section 8:
      - Prior: a = 1.0, b = 1.0
      - Each event adds decayed weight to a or b
      - score = 100 * a / (a + b)
      - evidence_hash = SHA-256 of canonical JSON array of contributing event IDs & types
    """
    ref_time = reference_time or datetime.now(timezone.utc)
    a = 1.0
    b = 1.0
    evidence_items = []

    for ev in events:
        ev_type = ev.get("type", "")
        if ev_type not in EVENT_TRUST_WEIGHTS:
            continue

        _, param, base_weight = EVENT_TRUST_WEIGHTS[ev_type]
        created_at = ev.get("created_at") or ref_time
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))

        decay = compute_time_decay_weight(created_at, ref_time)
        effective_delta = round(base_weight * decay, 6)

        if param == "a":
            a += effective_delta
        else:
            b += effective_delta

        evidence_items.append(
            {
                "id": ev.get("id"),
                "type": ev_type,
                "param": param,
                "base_weight": base_weight,
                "decay": round(decay, 6),
                "delta": effective_delta,
                "tx_hash": ev.get("tx_hash"),
                "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at),
            }
        )

    raw_score = 100.0 * a / (a + b)
    score = round(raw_score, 2)

    canonical_ids = [
        {"id": item["id"], "type": item["type"], "param": item["param"], "delta": item["delta"]}
        for item in evidence_items
    ]
    canonical_bytes = json.dumps(canonical_ids, sort_keys=True, separators=(",", ":")).encode("utf-8")
    evidence_hash = "0x" + hashlib.sha256(canonical_bytes).hexdigest()

    return {
        "score": score,
        "score_uint8": int(round(score)),
        "a": round(a, 4),
        "b": round(b, 4),
        "evidence_hash": evidence_hash,
        "evidence_items": evidence_items,
    }


def get_trust_thresholds(db: Session) -> Dict[str, int]:
    """Reads configurable trust thresholds from DB (defaults: 70 / 40 / 20 per PRD Section 8)."""
    defaults = {
        "trusted_threshold": 70,
        "restricted_threshold": 40,
        "blocked_threshold": 20,
    }
    rows = db.query(SystemSetting).all()
    for row in rows:
        if row.key in defaults:
            try:
                defaults[row.key] = int(row.value)
            except ValueError:
                pass
    return defaults


def classify_trust_tier(score: float, thresholds: Dict[str, int] = None) -> str:
    """
    PRD Section 8:
    - 70 or above = Trusted
    - 40 to 69 = Neutral
    - below 40 = Restricted
    - below 20 = Blocked
    """
    t = thresholds or {"trusted_threshold": 70, "restricted_threshold": 40, "blocked_threshold": 20}
    if score < t["blocked_threshold"]:
        return "Blocked"
    if score < t["restricted_threshold"]:
        return "Restricted"
    if score < t["trusted_threshold"]:
        return "Neutral"
    return "Trusted"
