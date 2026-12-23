"""ReportLab PDF report generator for SHADOWPROOF forensic pre-audit claims."""

import html
import io
import logging
import os
import threading
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
import qrcode

from shadowproof.crypto.pades import sign_pdf_pades
from shadowproof.report.charts import build_geo_radar_drawing, build_solar_curve_drawing

logger = logging.getLogger("shadowproof.pdf")

_UNICODE_FONT_READY: bool | None = None
_FONT_LOCK = threading.Lock()


def _ensure_unicode_fonts() -> tuple[str, str, str]:
    """Register a system TrueType Unicode font when available; fall back cleanly to Helvetica."""
    global _UNICODE_FONT_READY
    if _UNICODE_FONT_READY is True:
        return "SP-Sans", "SP-Sans-Bold", "SP-Mono"
    if _UNICODE_FONT_READY is False:
        return "Helvetica", "Helvetica-Bold", "Courier"
    with _FONT_LOCK:
        if _UNICODE_FONT_READY is True:
            return "SP-Sans", "SP-Sans-Bold", "SP-Mono"
        if _UNICODE_FONT_READY is False:
            return "Helvetica", "Helvetica-Bold", "Courier"
        candidates = [
            (
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            ),
            (
                "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/arialbd.ttf",
                "C:/Windows/Fonts/consola.ttf",
            ),
        ]
        for reg, bold, mono in candidates:
            if os.path.exists(reg) and os.path.exists(bold) and os.path.exists(mono):
                try:
                    pdfmetrics.registerFont(TTFont("SP-Sans", reg))
                    pdfmetrics.registerFont(TTFont("SP-Sans-Bold", bold))
                    pdfmetrics.registerFont(TTFont("SP-Mono", mono))
                    _UNICODE_FONT_READY = True
                    return "SP-Sans", "SP-Sans-Bold", "SP-Mono"
                except Exception as exc:
                    logger.debug("Skipping TTF font registration: %s", exc)
        _UNICODE_FONT_READY = False
        return "Helvetica", "Helvetica-Bold", "Courier"


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas for dynamic total page count and professional running headers."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))

        if self._pageNumber > 1:
            self.drawString(36, 756, "SHADOWPROOF: Forensic Pre-Audit Report")
            self.setStrokeColor(colors.HexColor("#cbd5e1"))
            self.setLineWidth(0.5)
            self.line(36, 750, 576, 750)

        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(576, 24, page_str)
        self.drawString(36, 24, "Confidential - Screening Pre-Audit Document")
        self.restoreState()


def clean_pdf_text(text: Any) -> str:
    """Sanitize text for Latin-1 / ASCII Helvetica fonts and escape XML entities."""
    if text is None:
        return ""
    s = str(text)
    s = s.replace("\u2014", " - ")
    s = s.replace("\u2013", "-")
    s = s.replace("\u2212", "-")
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2026", "...")
    s = s.replace("\u2264", "<=")
    s = s.replace("\u2265", ">=")
    s = s.replace("\xb0", " deg").replace("\u00b0", " deg")
    s = s.replace("\u2022", "*")
    s = s.replace("\u2713", "[OK]").replace("\u2714", "[OK]")
    s = s.replace("\u2717", "[FAIL]").replace("\u2718", "[FAIL]")

    safe_chars = []
    for ch in s:
        code = ord(ch)
        if code <= 255:
            safe_chars.append(ch)
        else:
            safe_chars.append("?")
    s = "".join(safe_chars)
    return html.escape(s)


def generate_pdf_report(report_dict: dict[str, Any], store: Any | None = None) -> bytes:
    """Generate a forensic PDF report from a CaseReport dictionary."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=40,
        bottomMargin=40,
    )

    font_reg, font_bold, font_mono = _ensure_unicode_fonts()
    use_unicode = font_reg != "Helvetica"

    def _fmt(val: Any) -> str:
        if use_unicode:
            return html.escape("" if val is None else str(val))
        return clean_pdf_text(val)

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName=font_bold,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "DocSubTitle",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    heading2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName=font_bold,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
    )
    body_bold = ParagraphStyle("DocBodyBold", parent=body_style, fontName=font_bold)
    body_muted = ParagraphStyle(
        "DocBodyMuted",
        parent=body_style,
        textColor=colors.HexColor("#64748b"),
        fontSize=7.5,
        leading=10,
    )
    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=body_style,
        fontName=font_bold,
        fontSize=8,
        textColor=colors.HexColor("#1e293b"),
    )
    mono_style = ParagraphStyle("MonoStyle", parent=body_style, fontName=font_mono, fontSize=7.5, leading=10)

    story = []

    thresholds_dict = report_dict.get("thresholds") or {}
    profile_display = (
        thresholds_dict.get("display_name")
        or report_dict.get("case", {}).get("profile_id")
        or "General Field Audit"
    )
    story.append(Paragraph("SHADOWPROOF", title_style))
    story.append(
        Paragraph(
            f"FORENSIC PRE-AUDIT REPORT ({_fmt(str(profile_display).upper())})",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0f172a"), spaceAfter=10))

    case_info = report_dict.get("case", {})
    case_id = case_info.get("id", "Unknown")
    recycler = case_info.get("recycler", "Unknown")
    period = case_info.get("period", "Unknown")
    plant_lat = case_info.get("plant_lat")
    plant_lon = case_info.get("plant_lon")
    coords_str = (
        f"{float(plant_lat):.4f}, {float(plant_lon):.4f}"
        if plant_lat is not None and plant_lon is not None
        else "Unspecified"
    )
    claimed_t = case_info.get("claimed_bundle_t", 0.0)
    monthly_t = case_info.get("claimed_monthly_t", 0.0)
    capacity_t = case_info.get("capacity_t_per_month", 0.0)
    generated_at = report_dict.get("generated_at", "")
    elapsed_ms = report_dict.get("elapsed_ms", 0)
    band_label = report_dict.get("band_label", "")
    mat_count = report_dict.get("material_inconsistencies", 0)
    warnings_count = report_dict.get("warnings", 0)

    case_table_data = [
        [
            Paragraph(f"<b>Case ID:</b> {_fmt(case_id)}", body_style),
            Paragraph(f"<b>Coordinates:</b> {_fmt(coords_str)}", body_style),
            Paragraph(f"<b>Generated:</b> {_fmt(str(generated_at)[:19])} UTC", body_style),
        ],
        [
            Paragraph(f"<b>Facility:</b> {_fmt(recycler)}", body_style),
            Paragraph(f"<b>Period:</b> {_fmt(period)}", body_style),
            Paragraph(f"<b>Duration:</b> {elapsed_ms} ms", body_style),
        ],
        [
            Paragraph(f"<b>Claimed Tonnage:</b> {claimed_t:.2f} t", body_style),
            Paragraph(f"<b>Monthly Claim / Cap:</b> {monthly_t:.2f} / {capacity_t:.2f} t", body_style),
            Paragraph(f"<b>AI Observer Mode:</b> {_fmt(report_dict.get('ai_status', 'off')).upper()}", body_style),
        ],
    ]

    case_table = Table(case_table_data, colWidths=[180, 180, 180])
    case_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(case_table)
    story.append(Spacer(1, 10))

    band_code = str(report_dict.get("band") or ("HIGH" if mat_count >= 2 else ("REVIEW" if mat_count == 1 or warnings_count >= 2 else "LOW")))
    noun = "INCONSISTENCY" if mat_count == 1 else "INCONSISTENCIES"
    warn_noun = "WARNING" if warnings_count == 1 else "WARNINGS"
    if band_code == "HIGH":
        band_bg = colors.HexColor("#fef2f2")
        band_border = colors.HexColor("#ef4444")
        band_text_color = colors.HexColor("#991b1b")
        status_headline = f"{mat_count} MATERIAL {noun} DETECTED"
        status_sub = "Review Priority: HIGH. Claims do not reconcile across physical and document constraints."
    elif band_code == "REVIEW":
        band_bg = colors.HexColor("#fffbeb")
        band_border = colors.HexColor("#f59e0b")
        band_text_color = colors.HexColor("#92400e")
        if mat_count > 0:
            status_headline = f"AUDIT STATUS: {band_label.upper()} ({mat_count} MATERIAL {noun})"
        else:
            status_headline = f"AUDIT STATUS: {band_label.upper()} ({warnings_count} {warn_noun})"
        status_sub = "Review Priority: REVIEW. Deviations detected; recommended for human auditor inspection."
    else:
        band_bg = colors.HexColor("#f0fdf4")
        band_border = colors.HexColor("#22c55e")
        band_text_color = colors.HexColor("#166534")
        status_headline = "NO MATERIAL INCONSISTENCY DETECTED"
        status_sub = "All tested physical, arithmetic, spatial, and document constraints reconcile cleanly."

    banner_data = [
        [
            Paragraph(
                f"<font size='11' color='{band_text_color.hexval()}'><b>{_fmt(status_headline)}</b></font><br/>"
                f"<font size='8' color='{colors.HexColor('#475569').hexval()}'>{_fmt(status_sub)}</font>",
                body_style,
            )
        ]
    ]
    banner_table = Table(banner_data, colWidths=[540])
    banner_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), band_bg),
        ("BOX", (0, 0), (-1, -1), 1.0, band_border),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(banner_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Five Core Forensic Questions</b>", heading2_style))

    results = report_dict.get("results", [])

    def get_group_status(check_ids: list[str]) -> tuple[str, str]:
        matching = [r for r in results if r.get("id") in check_ids]
        if any(r.get("status") == "fail" for r in matching):
            failing = [r.get("title", "") for r in matching if r.get("status") == "fail"]
            return "FAIL", "; ".join(failing)
        if any(r.get("status") == "warn" for r in matching):
            warning = [r.get("title", "") for r in matching if r.get("status") == "warn"]
            return "WARN", "; ".join(warning)
        if matching and all(r.get("status") == "info" for r in matching):
            return "INFO", "Insufficient inputs / unassessed"
        return "PASS", "Consistent"

    q_data = [
        [
            Paragraph("Forensic Inquiry", table_header_style),
            Paragraph("Checks", table_header_style),
            Paragraph("Status", table_header_style),
            Paragraph("Summary", table_header_style),
        ]
    ]

    questions_map = [
        ("Can the light and the time coexist?", ["sun_scene", "metadata", "editing", "weather_scene"]),
        ("Can the numbers coexist?", ["slip_math", "tonnage_match", "capacity", "energy_balance", "continuity"]),
        ("Can the images coexist?", ["duplicate"]),
        ("Can the places and times coexist?", ["geo"]),
        ("Are Digital Content Credentials intact?", ["provenance"]),
    ]

    for q_text, c_list in questions_map:
        st, summ = get_group_status(c_list)
        if st == "FAIL":
            st_color = "#dc2626"
            st_badge = "FAIL"
        elif st == "WARN":
            st_color = "#d97706"
            st_badge = "WARN"
        elif st == "INFO":
            st_color = "#1d4ed8"
            st_badge = "INFO"
        else:
            st_color = "#16a34a"
            st_badge = "PASS"

        q_data.append([
            Paragraph(_fmt(q_text), body_bold),
            Paragraph(_fmt(", ".join(c_list)), mono_style),
            Paragraph(f"<font color='{st_color}'><b>{st_badge}</b></font>", body_bold),
            Paragraph(_fmt(summ), body_style),
        ])

    q_table = Table(q_data, colWidths=[160, 110, 60, 210])
    q_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(q_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("<b>Detailed Forensic Findings &amp; Derivations</b>", heading2_style))

    for res in results:
        status_val = res.get("status", "info")
        cid = res.get("id", "")
        title = res.get("title", "")
        summary = res.get("summary", "")
        evidence_ids = res.get("evidence_ids", [])
        threshold_note = res.get("threshold_note")
        derivation = res.get("derivation", [])

        if status_val == "fail":
            header_bg = colors.HexColor("#fee2e2")
            badge_color = "#b91c1c"
            badge_text = "[FAIL]"
        elif status_val == "warn":
            header_bg = colors.HexColor("#fef3c7")
            badge_color = "#b45309"
            badge_text = "[WARN]"
        elif status_val == "pass":
            header_bg = colors.HexColor("#dcfce7")
            badge_color = "#15803d"
            badge_text = "[PASS]"
        else:
            header_bg = colors.HexColor("#dbeafe")
            badge_color = "#1d4ed8"
            badge_text = "[INFO]"

        finding_header = [
            [
                Paragraph(
                    f"<font color='{badge_color}'><b>{badge_text}</b></font> "
                    f"<b>{_fmt(title)}</b> "
                    f"<font color='#64748b' size='7.5'>({_fmt(cid)})</font>",
                    body_style,
                ),
                Paragraph(
                    f"<font color='#64748b'>Evidence: {_fmt(', '.join(evidence_ids) if evidence_ids else 'Case scope')}</font>",
                    body_style,
                ),
            ]
        ]
        finding_head_table = Table(finding_header, colWidths=[380, 160])
        finding_head_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), header_bg),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))

        flowables_for_finding = [finding_head_table, Spacer(1, 2), Paragraph(_fmt(summary), body_style), Spacer(1, 3)]

        if derivation:
            d_rows = [
                [
                    Paragraph("#", table_header_style),
                    Paragraph("Source", table_header_style),
                    Paragraph("Derivation Step", table_header_style),
                ]
            ]
            for s_idx, step in enumerate(derivation, start=1):
                source_tag = step.get("tag") or ("[AI reading]" if step.get("kind") == "ai" else "[Computed]")
                d_rows.append([
                    Paragraph(str(s_idx), mono_style),
                    Paragraph(_fmt(source_tag), mono_style),
                    Paragraph(_fmt(step.get("text", "")), body_style),
                ])

            d_table = Table(d_rows, colWidths=[24, 116, 400])
            d_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#f1f5f9")),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]))
            flowables_for_finding.append(d_table)

        if cid == "sun_scene" and status_val == "fail":
            flowables_for_finding.append(Spacer(1, 3))
            flowables_for_finding.append(Paragraph(
                "<i>This does not prove manipulation. It shows that the supplied timestamp "
                "and the observed lighting cannot both be right.</i>",
                body_muted,
            ))
            flowables_for_finding.append(Paragraph(
                "<i>Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ.</i>",
                body_muted,
            ))

        if threshold_note:
            flowables_for_finding.append(Spacer(1, 2))
            flowables_for_finding.append(Paragraph(
                f"<b>Threshold note:</b> {_fmt(threshold_note)}",
                body_muted,
            ))

        flowables_for_finding.append(Spacer(1, 6))
        story.append(KeepTogether(flowables_for_finding))

    # Vector forensic diagrams section
    chart_flowables: list[Any] = []
    for res in results:
        if res.get("id") == "sun_scene" and (res.get("status") in ("fail", "warn") or not chart_flowables):
            d_sun = build_solar_curve_drawing(res)
            if d_sun is not None:
                chart_flowables.append(d_sun)
                chart_flowables.append(Spacer(1, 6))
                break
    geo_cfg = thresholds_dict.get("geo") or {}
    plant_pass_m = float(geo_cfg.get("plant_pass_m", 150.0))
    plant_warn_m = float(geo_cfg.get("plant_warn_m", 500.0))
    for res in results:
        if res.get("id") == "geo" and res.get("scope") == "case":
            d_geo = build_geo_radar_drawing(
                case_info, res, plant_pass_m=plant_pass_m, plant_warn_m=plant_warn_m
            )
            if d_geo is not None:
                chart_flowables.append(d_geo)
                chart_flowables.append(Spacer(1, 6))
                break
    if chart_flowables:
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>Vector Physical Diagrams</b>", heading2_style))
        story.extend(chart_flowables)

    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>Evidence Appendix</b>", heading2_style))

    evidence_list = report_dict.get("evidence", [])
    ev_table_data = [
        [
            Paragraph("ID", table_header_style),
            Paragraph("Kind", table_header_style),
            Paragraph("Role", table_header_style),
            Paragraph("Timestamp", table_header_style),
            Paragraph("Location / Details", table_header_style),
            Paragraph("SHA-256", table_header_style),
        ]
    ]

    for ev in evidence_list:
        eid = ev.get("id", "")
        ekind = ev.get("kind", "")
        erole = ev.get("role") or ""
        exif = ev.get("exif") or {}
        time_taken = exif.get("taken_local") or "N/A"
        lat = exif.get("lat")
        lon = exif.get("lon")

        if lat is not None and lon is not None:
            loc_str = f"{lat:.4f}, {lon:.4f}"
        else:
            slip_data = ev.get("slip") or {}
            net_kg = slip_data.get("net_kg")
            loc_str = f"Net: {net_kg} kg" if net_kg is not None else "No coordinates"

        sha_short = (ev.get("sha256") or "")[:12] + "..."

        ev_table_data.append([
            Paragraph(_fmt(eid), body_bold),
            Paragraph(_fmt(ekind), body_style),
            Paragraph(_fmt(erole), body_style),
            Paragraph(_fmt(str(time_taken)[:19]), body_style),
            Paragraph(_fmt(loc_str), body_style),
            Paragraph(_fmt(sha_short), mono_style),
        ])

    ev_table = Table(ev_table_data, colWidths=[36, 44, 70, 130, 140, 120])
    ev_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ev_table)
    story.append(Spacer(1, 8))

    if store and hasattr(store, "get_thumbnail_path"):
        thumb_images = []
        for ev in evidence_list:
            eid = ev.get("id", "")
            t_path = store.get_thumbnail_path(case_id, eid)
            if t_path and t_path.exists():
                try:
                    img_flowable = Image(str(t_path), width=72, height=54, kind="proportional")
                    thumb_images.append((eid, img_flowable))
                except Exception:
                    pass

        if thumb_images:
            story.append(Paragraph("<b>Thumbnails</b>", body_bold))
            story.append(Spacer(1, 2))
            grid_rows: list[list[Any]] = []
            row_items: list[Any] = []
            for tid, timg in thumb_images:
                cell_flowables: list[Any] = [
                    timg,
                    Paragraph(f"<font size='7' color='#64748b'>{_fmt(tid)}</font>", body_style),
                ]
                row_items.append(cell_flowables)
                if len(row_items) == 4:
                    grid_rows.append(row_items)
                    row_items = []
            if row_items:
                while len(row_items) < 4:
                    row_items.append("")
                grid_rows.append(row_items)

            g_table = Table(grid_rows, colWidths=[135, 135, 135, 135])
            g_table.setStyle(TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(g_table)
            story.append(Spacer(1, 8))

    story.append(Spacer(1, 4))
    report_hash = report_dict.get("report_hash", "")
    base_url = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    verify_url = f"{base_url}/verify/{report_hash}"

    qr_img = qrcode.make(verify_url)
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)
    qr_flowable = Image(qr_buf, width=70, height=70)

    sig_info = report_dict.get("signature")
    sig_line = ""
    if isinstance(sig_info, dict) and sig_info.get("key_fingerprint"):
        sig_line = f"<br/><b>Ed25519 Key:</b> <font name='{font_mono}' size='7'>{_fmt(sig_info.get('key_fingerprint'))}</font>"

    verify_left_content = [
        Paragraph("<b>Cryptographic Integrity Verification</b>", body_bold),
        Spacer(1, 2),
        Paragraph(
            f"<b>Canonical SHA-256:</b> <font name='{font_mono}' size='7'>{_fmt(report_hash)}</font>{sig_line}",
            body_style,
        ),
        Spacer(1, 2),
        Paragraph(
            f"<b>Verify URL:</b> <font name='{font_mono}' size='7'>{_fmt(verify_url)}</font>",
            body_style,
        ),
        Spacer(1, 3),
        Paragraph(
            "Scan the QR code or visit the verification URL to confirm document integrity against the canonical record. "
            "Integrity status MATCH verifies the report structure has not been altered since generation.",
            body_muted,
        ),
        Spacer(1, 3),
        Paragraph(
            f"<b>Honest Limits:</b> Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence, "
            f"not sophisticated post-processing. The stronger standard is cryptographically signed capture at source (C2PA). "
            f"Domain profile: {_fmt(profile_display)}. Screening aid only; human auditor corroboration required.",
            body_muted,
        ),
    ]

    verify_table = Table([[verify_left_content, qr_flowable]], colWidths=[450, 90])
    verify_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))

    story.append(KeepTogether([verify_table]))
    doc.build(story, canvasmaker=NumberedCanvas)
    pdf_bytes = buf.getvalue()

    cert_file = os.environ.get("SHADOWPROOF_PADES_CERT", "").strip()
    key_file = os.environ.get("SHADOWPROOF_PADES_KEY", "").strip()
    if cert_file and key_file and os.path.exists(cert_file) and os.path.exists(key_file):
        with open(cert_file, "rb") as cf, open(key_file, "rb") as kf:
            pdf_bytes, signed_ok, notice = sign_pdf_pades(pdf_bytes, cert_pem=cf.read(), key_pem=kf.read())
        if not signed_ok:
            logger.warning("PDF PAdES signing skipped: %s", notice)
    return pdf_bytes
