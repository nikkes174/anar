from __future__ import annotations

import hashlib
import hmac
import secrets


def generate_password_hash(password: str) -> str:
    method = "scrypt:32768:8:1"
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt.encode("utf-8"), n=32768, r=8, p=1,
        maxmem=128 * 1024 * 1024,
    ).hex()
    return f"{method}${salt}${digest}"


def check_password_hash(encoded: str, password: str) -> bool:
    try:
        method, salt, expected = encoded.split("$", 2)
        if method.startswith("scrypt:"):
            _, n, r, p = method.split(":")
            actual = hashlib.scrypt(
                password.encode("utf-8"), salt=salt.encode("utf-8"),
                n=int(n), r=int(r), p=int(p), maxmem=128 * 1024 * 1024,
            ).hex()
        elif method.startswith("pbkdf2:"):
            _, digest_name, iterations = method.split(":")
            actual = hashlib.pbkdf2_hmac(
                digest_name, password.encode("utf-8"), salt.encode("utf-8"), int(iterations)
            ).hex()
        else:
            return False
    except (ValueError, TypeError, OverflowError):
        return False
    return hmac.compare_digest(actual, expected)
