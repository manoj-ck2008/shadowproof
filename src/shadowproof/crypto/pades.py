"""Optional pyHanko PAdES PDF digital signature wrapper."""

import io


def sign_pdf_pades(
    pdf_bytes: bytes,
    cert_pem: bytes | None = None,
    key_pem: bytes | None = None,
) -> tuple[bytes, bool, str]:
    """Attach a PAdES signature to PDF bytes when pyHanko and cert/key PEM are provided.

    Returns (pdf_bytes, signed_ok, notice). Never crashes if signing is unconfigured.
    """
    if not cert_pem or not key_pem:
        return pdf_bytes, False, "PDF unsigned (no PAdES certificate/key configured)"

    try:
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
        from pyhanko.sign import signers
    except ImportError:
        return pdf_bytes, False, "PDF unsigned (optional [signing] pyHanko extra not installed)"

    try:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cert_path = tmp_dir / "cert.pem"
            key_path = tmp_dir / "key.pem"
            cert_path.write_bytes(cert_pem)
            key_path.write_bytes(key_pem)
            signer = signers.SimpleSigner.load(
                key_file=str(key_path),
                cert_file=str(cert_path),
                key_passphrase=None,
            )
            in_buf = io.BytesIO(pdf_bytes)
            writer = IncrementalPdfFileWriter(in_buf)
            out_buf = io.BytesIO()
            signers.sign_pdf(
                writer,
                signers.PdfSignatureMetadata(field_name="ShadowProofSig"),
                signer=signer,
                output=out_buf,
            )
            return out_buf.getvalue(), True, "PAdES signature applied"
    except Exception as e:
        return pdf_bytes, False, f"PDF unsigned (PAdES signing skipped: {e})"
