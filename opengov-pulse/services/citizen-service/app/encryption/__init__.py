"""
End-to-end encryption utilities for whistleblower channel.
"""

import os
import base64
import hashlib
from typing import Tuple

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend


class WhistleblowerEncryption:
    """
    Hybrid encryption for whistleblower reports.
    Uses RSA for key exchange and AES-256-GCM for content encryption.
    """

    def __init__(self, private_key_pem: str = None, public_key_pem: str = None):
        self._private_key = None
        self._public_key = None

        if private_key_pem:
            self._private_key = serialization.load_pem_private_key(
                private_key_pem.encode(),
                password=None,
                backend=default_backend(),
            )
            self._public_key = self._private_key.public_key()
        elif public_key_pem:
            self._public_key = serialization.load_pem_public_key(
                public_key_pem.encode(),
                backend=default_backend(),
            )

    @classmethod
    def generate_key_pair(cls) -> Tuple[str, str]:
        """Generate a new RSA key pair."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=4096,
            backend=default_backend(),
        )

        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()

        public_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode()

        return private_pem, public_pem

    @staticmethod
    def get_key_fingerprint(public_key_pem: str) -> str:
        """Get SHA-256 fingerprint of a public key."""
        return hashlib.sha256(public_key_pem.encode()).hexdigest()

    def encrypt(self, plaintext: str) -> Tuple[bytes, bytes, bytes]:
        """
        Encrypt content using hybrid encryption.
        Returns: (encrypted_content, encrypted_key, nonce)
        """
        if not self._public_key:
            raise ValueError("Public key required for encryption")

        symmetric_key = os.urandom(32)
        nonce = os.urandom(12)

        aesgcm = AESGCM(symmetric_key)
        encrypted_content = aesgcm.encrypt(nonce, plaintext.encode(), None)

        encrypted_key = self._public_key.encrypt(
            symmetric_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )

        return encrypted_content, encrypted_key, nonce

    def decrypt(self, encrypted_content: bytes, encrypted_key: bytes, nonce: bytes) -> str:
        """
        Decrypt content using hybrid encryption.
        """
        if not self._private_key:
            raise ValueError("Private key required for decryption")

        symmetric_key = self._private_key.decrypt(
            encrypted_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )

        aesgcm = AESGCM(symmetric_key)
        plaintext = aesgcm.decrypt(nonce, encrypted_content, None)

        return plaintext.decode()

    def encrypt_for_storage(self, plaintext: str) -> bytes:
        """
        Encrypt and pack into a single bytes object for database storage.
        Format: [key_len:2][encrypted_key][nonce:12][encrypted_content]
        """
        encrypted_content, encrypted_key, nonce = self.encrypt(plaintext)

        key_len = len(encrypted_key).to_bytes(2, "big")
        return key_len + encrypted_key + nonce + encrypted_content

    def decrypt_from_storage(self, packed_data: bytes) -> str:
        """
        Unpack and decrypt from database storage format.
        """
        key_len = int.from_bytes(packed_data[:2], "big")
        encrypted_key = packed_data[2:2 + key_len]
        nonce = packed_data[2 + key_len:2 + key_len + 12]
        encrypted_content = packed_data[2 + key_len + 12:]

        return self.decrypt(encrypted_content, encrypted_key, nonce)


_encryption_instance = None
_public_key_pem = None


def get_encryption() -> WhistleblowerEncryption:
    """Get the encryption instance (public key only for regular operation)."""
    global _encryption_instance, _public_key_pem

    if _encryption_instance is None:
        public_key = os.getenv("WHISTLEBLOWER_PUBLIC_KEY")

        if not public_key:
            _, public_key = WhistleblowerEncryption.generate_key_pair()
            print("WARNING: Using auto-generated encryption key. Set WHISTLEBLOWER_PUBLIC_KEY in production.")

        _public_key_pem = public_key
        _encryption_instance = WhistleblowerEncryption(public_key_pem=public_key)

    return _encryption_instance


def get_public_key() -> str:
    """Get the public key PEM."""
    get_encryption()
    return _public_key_pem


def get_decryption(private_key_pem: str) -> WhistleblowerEncryption:
    """Get encryption instance with private key for decryption (authorized users only)."""
    return WhistleblowerEncryption(private_key_pem=private_key_pem)
