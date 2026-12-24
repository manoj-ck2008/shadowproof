"""Ed25519 asymmetric signing and verification for SHADOWPROOF reports."""

import base64
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from shadowproof.core.models import SignatureEnvelope


class Ed25519Signer:
    """Signs canonical 32-byte SHA-256 report digests with an Ed25519 keypair."""

    def __init__(self, private_key: Ed25519PrivateKey):
        self._private_key = private_key
        self._public_key = private_key.public_key()

    @classmethod
    def generate(cls) -> "Ed25519Signer":
        return cls(Ed25519PrivateKey.generate())

    @classmethod
    def generate_keypair_files(cls, out_dir: Path, name: str = "shadowproof") -> tuple[Path, Path, str]:
        """Generate Ed25519 PEM keypair in out_dir with restrictive permissions on private key."""
        out_dir.mkdir(parents=True, exist_ok=True)
        signer = cls.generate()
        priv_path = out_dir / f"{name}.key.pem"
        pub_path = out_dir / f"{name}.pub.pem"

        priv_pem = signer.private_pem()
        pub_pem = signer.public_pem()

        priv_path.write_bytes(priv_pem)
        try:
            os.chmod(priv_path, 0o600)
        except OSError:
            pass
        pub_path.write_bytes(pub_pem)
        return priv_path, pub_path, signer.key_fingerprint()

    @classmethod
    def from_pem_file(cls, private_key_path: Path) -> "Ed25519Signer":
        priv_bytes = private_key_path.read_bytes()
        key = serialization.load_pem_private_key(priv_bytes, password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise TypeError("Provided key is not an Ed25519 private key")
        return cls(key)

    def private_pem(self) -> bytes:
        return self._private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )

    def public_pem(self) -> bytes:
        return self._public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    @staticmethod
    def fingerprint_from_public_key(pub_key: Ed25519PublicKey) -> str:
        der = pub_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return f"sha256:{hashlib.sha256(der).hexdigest()[:32]}"

    @classmethod
    def fingerprint_from_pem(cls, pub_pem: bytes) -> str:
        pub_key = serialization.load_pem_public_key(pub_pem)
        if not isinstance(pub_key, Ed25519PublicKey):
            raise TypeError("Provided key is not an Ed25519 public key")
        return cls.fingerprint_from_public_key(pub_key)

    def key_fingerprint(self) -> str:
        return self.fingerprint_from_public_key(self._public_key)

    def sign_hash(self, report_hash_hex: str, canon_version: str = "jcs-rfc8785-v1") -> SignatureEnvelope:
        digest = bytes.fromhex(report_hash_hex)
        sig_bytes = self._private_key.sign(digest)
        return SignatureEnvelope(
            algorithm="Ed25519",
            canon_version=canon_version,
            key_fingerprint=self.key_fingerprint(),
            signed_at=datetime.now(timezone.utc).isoformat(),
            value_b64=base64.b64encode(sig_bytes).decode("ascii"),
        )

    def sign_payload(self, payload: dict) -> tuple[str, str]:
        """Sign an arbitrary JSON-canonical dictionary (RFC 8785) for auditor override records."""
        import rfc8785

        digest = hashlib.sha256(rfc8785.dumps(payload)).digest()
        sig_bytes = self._private_key.sign(digest)
        return base64.b64encode(sig_bytes).decode("ascii"), self.key_fingerprint()

    @staticmethod
    def verify_payload_signature(payload: dict, signature_b64: str, pubkey_pem: bytes) -> bool:
        """Verify an Ed25519 signature over an RFC 8785 canonical JSON payload."""
        import rfc8785

        try:
            pub_key = serialization.load_pem_public_key(pubkey_pem)
            if not isinstance(pub_key, Ed25519PublicKey):
                return False
            digest = hashlib.sha256(rfc8785.dumps(payload)).digest()
            sig_bytes = base64.b64decode(signature_b64.encode("ascii"), validate=True)
            pub_key.verify(sig_bytes, digest)
            return True
        except (InvalidSignature, ValueError, TypeError, UnicodeEncodeError):
            return False

    @staticmethod
    def verify_hash_signature(report_hash_hex: str, signature_b64: str, pubkey_pem: bytes) -> bool:
        try:
            pub_key = serialization.load_pem_public_key(pubkey_pem)
            if not isinstance(pub_key, Ed25519PublicKey):
                return False
            digest = bytes.fromhex(report_hash_hex)
            sig_bytes = base64.b64decode(signature_b64.encode("ascii"), validate=True)
            pub_key.verify(sig_bytes, digest)
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False
