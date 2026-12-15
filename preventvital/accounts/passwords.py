"""Password hashing (Argon2id) and password policy."""
from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# A short list of very common passwords that otherwise pass the length rule.
# Production should also check a breached-password corpus (NIST SP 800-63B 5.1.1.2).
COMMON_PASSWORDS = {
    "password1234", "password12345", "passwordpassword", "123456789012", "qwertyuiop12",
    "iloveyou1234", "welcome12345", "letmein12345", "adminadmin12", "administrator",
    "123456123456", "111111111111", "abcdefghijkl", "qwertyqwerty", "passw0rd1234",
}


class Passwords:
    def __init__(self, cfg: dict) -> None:
        self._hasher = PasswordHasher(time_cost=cfg["ARGON2_TIME_COST"], memory_cost=cfg["ARGON2_MEMORY_COST"],
                                      parallelism=cfg["ARGON2_PARALLELISM"])
        self.min_length = cfg["PASSWORD_MIN_LENGTH"]
        self.max_length = cfg["PASSWORD_MAX_LENGTH"]
        # Verified against when the account does not exist, so response time does not reveal it.
        self._dummy_hash = self._hasher.hash("dummy-password-for-timing-equalisation")

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, stored_hash: str | None, password: str) -> bool:
        try:
            return self._hasher.verify(stored_hash or self._dummy_hash, password) and stored_hash is not None
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, stored_hash: str) -> bool:
        return self._hasher.check_needs_rehash(stored_hash)

    def policy_errors(self, password, email: str | None = None) -> list[str]:
        if not isinstance(password, str):
            return ["Password must be text."]
        errors = []
        if len(password) < self.min_length:
            errors.append(f"Password must be at least {self.min_length} characters.")
        if len(password) > self.max_length:
            errors.append(f"Password must be at most {self.max_length} characters.")
        lowered = password.lower()
        if lowered in COMMON_PASSWORDS or len(set(password)) < 4:
            errors.append("Password is too common or too simple.")
        if email and (lowered == email.lower() or lowered == email.split("@")[0].lower()):
            errors.append("Password must not be your email address.")
        return errors
