"""
GitHub token encryption (Phase 5).

Tokens are encrypted at rest with Fernet (AES-128-CBC + HMAC).
The key comes from the GITHUB_TOKEN_KEY environment variable; when
it is not set, a key is derived from SECRET_KEY (dev fallback — the
docs say so plainly, and rotating SECRET_KEY then makes stored
tokens unreadable, which is the safe failure mode). The plaintext
token is never stored, never logged and never returned by any API.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet():
    key = settings.GITHUB_TOKEN_KEY
    if key:
        return Fernet(key.encode())
    # Dev fallback: derive a stable key from SECRET_KEY.
    digest = hashlib.sha256(
        settings.SECRET_KEY.encode() + b"|devsync-github-token-key|"
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_token(token):
    """Encrypt a plaintext token for storage. Empty token -> empty string."""
    if not token:
        return ""
    return _fernet().encrypt(token.encode()).decode()


def decrypt_token(encrypted):
    """Decrypt a stored token. Returns "" when nothing was stored."""
    if not encrypted:
        return ""
    try:
        return _fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken:
        # The key changed (e.g. SECRET_KEY rotated): the token is
        # unreadable, so treat it as missing rather than crashing.
        return ""
