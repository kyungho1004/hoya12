"""Authenticated encryption for session-scoped graph records. No default key."""
import os
import hashlib
import hmac

def _cipher():
    from cryptography.fernet import Fernet
    key = os.environ.get("BLOODMAP_STORAGE_KEY", "")
    if not key:
        raise RuntimeError("Storage key not configured")
    return Fernet(key.encode("ascii"))

def _binding(uid):
    if not isinstance(uid, str) or not uid:
        raise ValueError("Missing storage identity")
    return hashlib.sha256(uid.encode("utf-8")).digest()

def seal(payload, uid):
    return _cipher().encrypt(_binding(uid) + payload)

def unseal(token, uid):
    data = _cipher().decrypt(token)
    if not hmac.compare_digest(data[:32], _binding(uid)):
        raise ValueError("Storage identity mismatch")
    return data[32:]
