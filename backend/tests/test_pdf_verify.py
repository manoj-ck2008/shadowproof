"""Tests for ReportLab Platypus PDF generation and verification endpoint."""

import asyncio
import io
from pypdf import PdfReader
from starlette.testclient import TestClient

from app.core.store import CaseStore
from app.core.pipeline import analyze_case
from app.ai.client import GeminiObserver
from app.report.pdf import generate_pdf_report
from app.main import app

client = TestClient(app)


def test_pdf_generation_case_a():
    """Verify Case A generates a valid, parsable PDF containing required forensic sections and disclaimers."""
    store = CaseStore()
    case_id = store.create_case_from_demo("caseA")
    observer = GeminiObserver(offline_mode=True)

    report = asyncio.run(analyze_case(case_id, store, observer))
    rep_dict = report.model_dump(mode="json")

    pdf_bytes = generate_pdf_report(rep_dict, store)
    assert len(pdf_bytes) > 5000

    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1

    extracted_text = ""
    for page in reader.pages:
        extracted_text += page.extract_text() or ""

    # Required sections and contents
    normalized_text = " ".join(extracted_text.split())
    assert "SHADOWPROOF" in normalized_text
    assert "FORENSIC PRE-AUDIT REPORT" in normalized_text
    assert case_id in normalized_text
    assert "Five Core Forensic Questions" in normalized_text
    assert "Are Digital Content Credentials intact?" in normalized_text
    assert "Vector Physical Diagrams" in normalized_text
    assert "4 MATERIAL INCONSISTENCIES DETECTED" in normalized_text

    # Mandatory sun disclaimer verbatim
    mandatory_phrase = "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right."
    assert mandatory_phrase in normalized_text

    # Mandatory honest limit verbatim
    honest_phrase = "Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence"
    assert honest_phrase in normalized_text

    # Report hash presence
    assert report.report_hash[:16] in normalized_text

    # Verify T-02 fixed fields and multi-item aggregation (Light row must show FAIL)
    assert "Apex Green Recyclers Ltd" in normalized_text
    assert "2026-09" in normalized_text
    assert "13.0287, 77.5199" in normalized_text
    assert "Unknown" not in normalized_text
    assert "Solar and lighting conflict in A1" in normalized_text
    light_section = normalized_text.split("Can the light and the time coexist?")[1].split("Can the numbers coexist?")[0]
    assert "FAIL" in light_section
    assert "PASS" not in light_section


def test_pdf_generation_case_b():
    """Verify Case B generates a clean PDF report with LOW band outcome."""
    store = CaseStore()
    case_id = store.create_case_from_demo("caseB")
    observer = GeminiObserver(offline_mode=True)

    report = asyncio.run(analyze_case(case_id, store, observer))
    rep_dict = report.model_dump(mode="json")

    pdf_bytes = generate_pdf_report(rep_dict, store)
    assert len(pdf_bytes) > 5000

    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1

    extracted_text = ""
    for page in reader.pages:
        extracted_text += page.extract_text() or ""

    normalized_text = " ".join(extracted_text.split())
    assert "NO MATERIAL INCONSISTENCY DETECTED" in normalized_text


def test_api_pdf_endpoint():
    """Verify GET /api/cases/{case_id}/report.pdf downloads valid PDF bytes."""
    store = CaseStore()
    case_id = store.create_case_from_demo("caseA")
    observer = GeminiObserver(offline_mode=True)
    asyncio.run(analyze_case(case_id, store, observer))

    response = client.get(f"/api/cases/{case_id}/report.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert len(response.content) > 5000

    # 404 for missing case
    res_404 = client.get("/api/cases/non-existent-case-id/report.pdf")
    assert res_404.status_code == 404
