import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from app.config import config


class EncryptionService:
    def __init__(self) -> None:
        key = config.get("fernet_key") or Fernet.generate_key().decode()
        self._fernet = Fernet(key.encode())

        private_pem = _decode_pem(config.get("rsa_private_key_pem", ""))
        public_pem = _decode_pem(config.get("rsa_public_key_pem", ""))

        if private_pem:
            self._private_key = serialization.load_pem_private_key(
                private_pem.encode(), password=None
            )
        else:
            self._private_key = rsa.generate_private_key(
                public_exponent=65537, key_size=2048
            )

        if public_pem:
            self._public_key_pem = public_pem
        else:
            public_key = self._private_key.public_key()
            self._public_key_pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode()

    def encrypt_at_rest(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt_at_rest(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode()).decode()

    def decrypt_from_client(self, encrypted_payload: str) -> str:
        ciphertext = base64.b64decode(encrypted_payload)
        plaintext = self._private_key.decrypt(
            ciphertext,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        return plaintext.decode()

    def hash_secret(self, plaintext: str) -> str:
        return hashlib.sha256(plaintext.encode()).hexdigest()

    def get_public_key_pem(self) -> str:
        return self._public_key_pem


def _decode_pem(value: str) -> str:
    if not value:
        return ""
    try:
        return base64.b64decode(value).decode()
    except Exception:
        return value.replace("\\n", "\n")


@lru_cache
def get_encryption_service() -> EncryptionService:
    return EncryptionService()
