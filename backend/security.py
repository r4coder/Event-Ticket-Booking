import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password, stored):
    salt, digest = stored.split(":")
    candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(candidate, bytes.fromhex(digest))


def issue_token(user_id, secret):
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=8), "aud": "eventline"},
        secret,
        algorithm="HS256",
    )


def read_token(token, secret):
    claims = jwt.decode(
        token, secret, algorithms=["HS256"], audience="eventline",
        options={"require": ["exp", "iat", "sub", "aud"]},
    )
    return int(claims["sub"])
