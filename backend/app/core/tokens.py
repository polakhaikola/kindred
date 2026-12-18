"""Access tokens: short-lived JWTs signed with JWT_SECRET (HS256, via PyJWT).

The token names the user (sub) and the sign-in it belongs to (sid, the session family).
A valid signature is not enough: every request also checks that the family still has a
live refresh token and the user is active (app/api/deps.py), so logout and suspension
take effect at once instead of after up to 15 minutes.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt
from pydantic import SecretStr

ACCESS_TOKEN_TTL = timedelta(minutes=15)
ALGORITHM = "HS256"
ISSUER = "kindred-api"
AUDIENCE = "kindred-app"


class InvalidAccessTokenError(Exception):
    """Bad signature, expired, wrong issuer or audience, or missing claims."""


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    family_id: uuid.UUID


def issue_access_token(
    secret: SecretStr, user_id: uuid.UUID, family_id: uuid.UUID, now: datetime
) -> str:
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": str(user_id),
        "sid": str(family_id),
        "iat": now,
        "exp": now + ACCESS_TOKEN_TTL,
    }
    return jwt.encode(claims, secret.get_secret_value(), algorithm=ALGORITHM)


def read_access_token(secret: SecretStr, token: str) -> AccessClaims:
    try:
        claims = jwt.decode(
            token,
            secret.get_secret_value(),
            # A fixed list: never trust the token's own "alg" header (no "none", no RS/HS mixups).
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "sid", "iss", "aud"]},
        )
        return AccessClaims(user_id=uuid.UUID(claims["sub"]), family_id=uuid.UUID(claims["sid"]))
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise InvalidAccessTokenError from exc
