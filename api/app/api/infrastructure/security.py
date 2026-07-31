import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet

from app.config import config


class EncryptionService:
    def __init__(self) -> None:
        self._fernet = Fernet(config["fernet_key"].encode())

    def encrypt_at_rest(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt_at_rest(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode()).decode()

    def hash_secret(self, plaintext: str) -> str:
        return hashlib.sha256(plaintext.encode()).hexdigest()


@lru_cache
def get_encryption_service() -> EncryptionService:
    return EncryptionService()
