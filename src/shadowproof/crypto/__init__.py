"""Cryptographic primitives for SHADOWPROOF."""

from shadowproof.crypto.bundle import BundleVerificationResult, export_spbundle, verify_spbundle
from shadowproof.crypto.canonical import compute_canonical_bytes, compute_canonical_hash
from shadowproof.crypto.pades import sign_pdf_pades
from shadowproof.crypto.signing import Ed25519Signer

__all__ = [
    "BundleVerificationResult",
    "Ed25519Signer",
    "compute_canonical_bytes",
    "compute_canonical_hash",
    "export_spbundle",
    "sign_pdf_pades",
    "verify_spbundle",
]
