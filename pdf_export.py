"""
pdf_export.py
Document exportation service for MedAssist AI.
Generates PDF files using fpdf2, alongside plain TXT and Markdown exports.
Enforces character encoding safety to prevent crashes with Hindi/Unicode content.
"""

import logging
from datetime import datetime
from typing import List, Dict, Any
from fpdf import FPDF
import config

logger = logging.getLogger(__name__)


class MedicalPDFReport(FPDF):
    """Custom FPDF layout generator for professional medical summaries."""

    def header(self):
        self.set_fill_color(0, 123, 255)
        self.rect(0, 0, 210, 4, "F")

        self.set_font("helvetica", "B", 14)
        self.set_text_color(0, 123, 255)
        self.cell(100, 10, "MEDASSIST AI", ln=0, align="L")

        self.set_font("helvetica", "", 9)
        self.set_text_color(128, 128, 128)
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cell(0, 10, f"Generated: {current_time}", ln=1, align="R")

        self.set_draw_color(220, 220, 220)
        self.line(10, 20, 200, 20)
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_draw_color(220, 220, 220)
        self.line(10, 282, 200, 282)

        self.set_font("helvetica", "I", 7)
        self.set_text_color(180, 50, 50)
        warning_text = (
            "Disclaimer: This document is for informational purposes only and "
            "does not replace professional medical advice, diagnosis, or treatment."
        )
        self.cell(150, 10, warning_text, align="L")

        self.set_font("helvetica", "", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="R")


def clean_text_for_latin_pdf(text: str) -> str:
    if not text:
        return ""

    clean = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )

    has_unicode = any(ord(ch) > 255 for ch in clean)

    if has_unicode:
        filtered = "".join(ch if ord(ch) <= 255 else "?" for ch in clean)
        filtered += (
            "\n\n[Note: Unicode characters were replaced with '?' "
            "because the default PDF font supports only Latin characters.]"
        )
        return filtered

    return clean


def export_chat_to_pdf(chat_title: str, messages: List[Dict[str, Any]]) -> bytes:
    logger.info(f"Generating PDF for {chat_title}")

    pdf = MedicalPDFReport()
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_font("helvetica", "B", 18)
    pdf.set_text_color(33, 37, 41)

    pdf.multi_cell(
        0,
        10,
        f"Medical Consultation: {clean_text_for_latin_pdf(chat_title)}",
    )
    pdf.ln(5)

    for msg in messages:

        if isinstance(msg, dict):
            role = msg.get("role", "user")
            content = msg.get("content", "")
            timestamp = msg.get("timestamp", "")

        elif isinstance(msg, str):
            role = "user"
            content = msg
            timestamp = ""

        else:
            role = getattr(msg, "role", "user")
            content = getattr(msg, "content", str(msg))
            timestamp = getattr(msg, "timestamp", "")

        time_label = ""

        if timestamp:
            try:
                dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
                time_label = dt.strftime(" [%H:%M]")
            except Exception:
                time_label = f" [{timestamp}]"

        cleaned_content = clean_text_for_latin_pdf(str(content))

        if role == "user":

            pdf.set_fill_color(240, 244, 248)

            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 6, f"Patient Inquiry{time_label}", ln=1, fill=True)

            pdf.set_font("helvetica", "", 10)
            pdf.multi_cell(0, 5, cleaned_content, fill=True)

        else:

            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 6, f"MedAssist AI Advice{time_label}", ln=1)

            pdf.set_font("helvetica", "", 10)
            pdf.multi_cell(0, 5, cleaned_content)

        pdf.ln(4)

    return bytes(pdf.output(dest="S"))


def export_chat_to_txt(chat_title: str, messages: List[Dict[str, Any]]) -> str:

    lines = []

    lines.append("=" * 60)
    lines.append("MEDASSIST AI - CHAT TRANSCRIPT")
    lines.append(f"Session Title: {chat_title}")
    lines.append(
        f"Exported At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    lines.append("=" * 60)
    lines.append("")

    for msg in messages:

        if isinstance(msg, dict):
            role = "Patient" if msg.get("role") == "user" else "MedAssist AI"
            timestamp = msg.get("timestamp", "")
            content = msg.get("content", "")

        elif isinstance(msg, str):
            role = "Patient"
            timestamp = ""
            content = msg

        else:
            role = (
                "Patient"
                if getattr(msg, "role", "user") == "user"
                else "MedAssist AI"
            )
            timestamp = getattr(msg, "timestamp", "")
            content = getattr(msg, "content", str(msg))

        lines.append(f"[{timestamp}] {role}:")
        lines.append("-" * 30)
        lines.append(str(content).strip())
        lines.append("")
        lines.append("_" * 50)
        lines.append("")

    return "\n".join(lines)


def export_chat_to_md(chat_title: str, messages: List[Dict[str, Any]]) -> str:

    lines = []

    lines.append("# MedAssist AI Chat Summary")
    lines.append(f"**Session:** {chat_title}")
    lines.append(
        f"**Date Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    lines.append("---")

    for msg in messages:

        if isinstance(msg, dict):
            role = msg.get("role", "user")
            content = msg.get("content", "")

        elif isinstance(msg, str):
            role = "user"
            content = msg

        else:
            role = getattr(msg, "role", "user")
            content = getattr(msg, "content", str(msg))

        heading = "**Patient**" if role == "user" else "**MedAssist AI**"

        lines.append(f"### {heading}")

        if role == "user":
            lines.append("> " + str(content).strip().replace("\n", "\n> "))
        else:
            lines.append(str(content).strip())

        lines.append("")

    return "\n".join(lines)
