"""Air-gapped local CPU OCR weighbridge slip reader (RapidOCR v3, Apache-2.0 PP-OCR models only)."""

import asyncio
from datetime import datetime
from pathlib import Path
import re

from shadowproof.checks.continuity import normalize_indian_plate
from shadowproof.core.models import Evidence, SlipFields
from shadowproof.observers.schemas import SlipRead

_GROSS_RE = re.compile(
    r"GROSS\s*(?:WT|WEIGHT)?\s*(?::|\s-\s|\s)?\s*(-?[0-9,]+(?:\.\d+)?)\s*(KG|KGS|MT|TONS|TONNES|TON|T)?\b",
    re.IGNORECASE,
)
_TARE_RE = re.compile(
    r"TARE\s*(?:WT|WEIGHT)?\s*(?::|\s-\s|\s)?\s*(-?[0-9,]+(?:\.\d+)?)\s*(KG|KGS|MT|TONS|TONNES|TON|T)?\b",
    re.IGNORECASE,
)
_NET_RE = re.compile(
    r"NET\s*(?:WT|WEIGHT)?\s*(?::|\s-\s|\s)?\s*(-?[0-9,]+(?:\.\d+)?)\s*(KG|KGS|MT|TONS|TONNES|TON|T)?\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b(\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[-/]\d{2}[-/]\d{4})\b")
_TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
_SLIP_NO_RE = re.compile(r"(?:SLIP\s*(?:NO|#)|TICKET\s*(?:NO|#))\s*[:\-]?\s*([A-Z0-9-]+)", re.IGNORECASE)


def _to_kg(raw: str | None, unit: str | None) -> float | None:
    if not raw:
        return None
    try:
        val = float(raw.replace(",", ""))
    except ValueError:
        return None
    if unit and unit.strip().upper() in ("MT", "TON", "TONS", "TONNE", "TONNES", "T"):
        return round(val * 1000.0, 2)
    return val


def _norm_date(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.replace("/", "-")
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        try:
            return datetime.strptime(s, "%Y-%m-%d").strftime("%Y-%m-%d")
        except ValueError:
            return None
    m = re.match(r"^(\d{2})-(\d{2})-(\d{4})$", s)
    if m:
        p1, p2, y = m.groups()
        n1, n2 = int(p1), int(p2)
        iso = f"{y}-{p1}-{p2}" if (n2 > 12 and n1 <= 12) else f"{y}-{p2}-{p1}"
        try:
            return datetime.strptime(iso, "%Y-%m-%d").strftime("%Y-%m-%d")
        except ValueError:
            return None
    return None


def parse_slip_ocr_text(
    lines: list[str],
    confidence: float,
    line_scores: list[float] | None = None,
) -> SlipFields:
    """Parse structured weighbridge fields from OCR text lines deterministically."""
    full_text = "\n".join(lines)
    m_gross = _GROSS_RE.search(full_text)
    m_tare = _TARE_RE.search(full_text)
    m_net = _NET_RE.search(full_text)
    gross = _to_kg(m_gross.group(1), m_gross.group(2)) if m_gross else None
    tare = _to_kg(m_tare.group(1), m_tare.group(2)) if m_tare else None
    net = _to_kg(m_net.group(1), m_net.group(2)) if m_net else None

    effective_conf = confidence
    if line_scores and len(line_scores) == len(lines):
        weight_scores = [
            float(sc)
            for ln, sc in zip(lines, line_scores)
            if _GROSS_RE.search(ln) or _TARE_RE.search(ln) or _NET_RE.search(ln)
        ]
        if weight_scores:
            effective_conf = min(weight_scores)

    m_date = _DATE_RE.search(full_text)
    m_time = _TIME_RE.search(full_text)
    m_slip = _SLIP_NO_RE.search(full_text)
    plate = normalize_indian_plate(full_text)

    legible = (gross is not None and tare is not None and net is not None) and effective_conf >= 0.55
    return SlipFields(
        slip_no=m_slip.group(1) if m_slip else None,
        date=_norm_date(m_date.group(1)) if m_date else None,
        time=f"{m_time.group(1).zfill(2)}:{m_time.group(2)}" if m_time else None,
        vehicle_no=plate,
        gross_kg=gross,
        tare_kg=tare,
        net_kg=net,
        legible=legible,
        confidence=round(effective_conf, 3),
    )


class RapidOCRSlipObserver:
    """Local Apache-2.0 CPU OCR observer for weighbridge slips (strictly default ONNX models)."""

    def __init__(self) -> None:
        self._engine = None

    def _get_engine(self):
        if self._engine is None:
            from rapidocr import RapidOCR  # type: ignore[import-not-found]
            # Strictly default Apache-2.0 PP-OCR weights (NEVER model_type='lite')
            self._engine = RapidOCR()
        return self._engine

    def read_slip_sync(self, path: Path) -> SlipRead:
        try:
            engine = self._get_engine()
        except ImportError:
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")

        try:
            result = engine(str(path))
            txts = getattr(result, "txts", None) or []
            scores = getattr(result, "scores", None) or []
            if not txts and isinstance(result, tuple) and len(result) > 0 and isinstance(result[0], list):
                txts = [item[1] for item in result[0] if len(item) >= 2]
                scores = [float(item[2]) for item in result[0] if len(item) >= 3]
            if not txts:
                return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="ocr_local", model="rapidocr-ppocr")
            score_list = [float(s) for s in scores] if scores else []
            avg_conf = sum(score_list) / len(score_list) if score_list else 0.7
            fields = parse_slip_ocr_text([str(t) for t in txts], avg_conf, line_scores=score_list or None)
            return SlipRead(fields=fields, source="ocr_local", model="rapidocr-ppocr")
        except Exception:
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        return await asyncio.to_thread(self.read_slip_sync, path)
