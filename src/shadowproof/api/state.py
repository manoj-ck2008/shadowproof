"""Shared API runtime state: SQLite WAL repository and operator Ed25519 signing key."""

import os
from pathlib import Path

from shadowproof.core.paths import get_root_dir
from shadowproof.crypto.signing import Ed25519Signer
from shadowproof.storage.sqlite_repo import SQLiteCaseRepository

_DATA_DIR = Path(
    os.environ.get("SHADOWPROOF_DATA_DIR")
    or os.environ.get("DATA_DIR")
    or str(get_root_dir() / "data")
)
store = SQLiteCaseRepository(data_dir=_DATA_DIR)


def get_operator_signer() -> tuple[Ed25519Signer, bytes]:
    """Load or lazily generate the operator Ed25519 signing keypair."""
    key_dir = _DATA_DIR / "keys"
    priv_path = Path(os.environ.get("SHADOWPROOF_SIGNING_KEY", str(key_dir / "operator.key.pem")))
    if priv_path.name.endswith(".key.pem"):
        pub_path = priv_path.with_name(priv_path.name[: -len(".key.pem")] + ".pub.pem")
    else:
        pub_path = priv_path.with_suffix(".pub.pem")
    if priv_path.exists() and pub_path.exists():
        signer = Ed25519Signer.from_pem_file(priv_path)
        return signer, pub_path.read_bytes()

    priv_p, pub_p, _ = Ed25519Signer.generate_keypair_files(key_dir, name="operator")
    signer = Ed25519Signer.from_pem_file(priv_p)
    return signer, pub_p.read_bytes()
