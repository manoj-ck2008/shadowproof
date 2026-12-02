"""Report generation and verification exports."""

from shadowproof.crypto.canonical import compute_canonical_bytes
from shadowproof.report.pdf import NumberedCanvas, clean_pdf_text, generate_pdf_report
from shadowproof.report.verify import (
    compute_report_hash,
    render_verify_html,
    verify_report_integrity,
)

__all__ = [
    "NumberedCanvas",
    "clean_pdf_text",
    "compute_canonical_bytes",
    "compute_report_hash",
    "generate_pdf_report",
    "render_verify_html",
    "verify_report_integrity",
]
