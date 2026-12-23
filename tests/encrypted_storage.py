"""Shared check that stored values are encrypted.

Random ciphertext can contain a short string such as "126" by chance, so searching it for short values fails now and then.
The stored form is checked instead: the format marker and one base64 Fernet token, nothing else, which decrypts with the keyring.
"""
from __future__ import annotations

import re

from preventvital.core import crypto


def decrypt_all(values) -> list[str]:
    values = list(values)
    assert values, "nothing was stored"
    for v in values:
        assert isinstance(v, str) and re.fullmatch(r"pv1:[A-Za-z0-9_\-]+=*", v), "value is not stored as a single ciphertext token"
    return [crypto.get_keyring().decrypt(v) for v in values]
