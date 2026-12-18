"""Keyed hashes for values that must be matched but never stored: codes, emails, IPs,
refresh tokens.

HMAC-SHA256 with AUTH_HMAC_KEY. A 6-digit code has only a million values, so a plain
hash in a stolen database would be reversed in seconds; without the key it cannot be.
Each use has its own purpose label, so a code hash can never match an email hash.
"""

import hmac
from enum import StrEnum
from hashlib import sha256

from pydantic import SecretStr


class HashPurpose(StrEnum):
    EMAIL = "email"  # also the planned key for banned_identities.email_hmac
    OTP_CODE = "otp-code"
    RATE_LIMIT_IP = "rate-limit-ip"
    REFRESH_TOKEN = "refresh-token"  # noqa: S105 (a label, not a secret)


def keyed_hash(key: SecretStr, purpose: HashPurpose, *parts: str | bytes) -> bytes:
    mac = hmac.new(key.get_secret_value().encode(), purpose.value.encode(), sha256)
    for part in parts:
        data = part.encode() if isinstance(part, str) else part
        # Length prefix, so ("ab", "c") and ("a", "bc") hash differently.
        mac.update(len(data).to_bytes(4, "big"))
        mac.update(data)
    return mac.digest()


def same_hash(a: bytes, b: bytes) -> bool:
    """Constant-time comparison, so response timing does not leak how much matched."""
    return hmac.compare_digest(a, b)
