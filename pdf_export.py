"""
pdf_export.py
Document exportation service for MedAssist AI.
Generates PDF files using fpdf2, alongside plain TXT and Markdown exports.
Enforces character encoding safety to prevent crashes with Hindi/Unicode content.
"""

import logging
from datetime import datetime
from typing import List, Dict, Any
from fpdf import FPDF  # type: ignore[import-not-found]
import config

logger = logging.getLogger(__name__)

class MedicalPDFReport(FPDF):
    """Custom FPDF layout generator for professional medical summaries."""
    
    def header(self):
        # Draw top accent bar
        self.set_fill_color(0, 123, 255) # Primary Blue
        self.rect(0, 0, 210, 4, 'F')
        
        # Title Branding
        self.set_font("helvetica", "B", 14)
        self.set_text_color(0, 123, 255)
        self.cell(100, 10, "MEDASSIST AI", ln=0, align="L")
        
        # Date and App Metadata
        self.set_font("helvetica", "", 9)
        self.set_text_color(128, 128, 128)
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cell(0, 10, f"Generated: {current_time}", ln=1, align="R")
        
        # Sub-header separator line
        self.set_draw_color(220, 220, 220)
        self.line(10, 20, 200, 20)
        self.ln(5)

    def footer(self):
        # Position footer at 1.5 cm from bottom
        self.set_y(-15)
        self.set_draw_color(220, 220, 220)
        self.line(10, 282, 200, 282)
        
        # Standard Medical Warning in footer
        self.set_font("helvetica", "I", 7)
        self.set_text_color(180, 50, 50)
        warning_text = (
            "Disclaimer: This document is for informational purposes only and does not replace "
            "professional medical advice, diagnosis, or treatment."
        )
        self.cell(150, 10, warning_text, align="L")
        
        # Page numbers
        self.set_font("helvetica", "", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="R")


def clean_text_for_latin_pdf(text: str) -> str:
    """
    Standard fonts in FPDF (like Helvetica) only support Latin-1 encoding.
    This helper replaces Hindi or other non-latin unicode characters to avoid FPDF encode crashes.
    """
    if not text:
        return ""
    # Map common characters or transcribe Hindi notes generally for PDF representation
    # Replace newlines for flow inside Cell bounds
    clean = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    
    # Check if there are non-latin characters (e.g. Hindi) and append a helpful translation note if so
    has_unicode = any(ord(char) > 255 for char in clean)
    if has_unicode:
        # Filter non-latin characters to prevent fpdf encoding crash
        filtered = "".join(char if ord(char) <= 255 else "?" for char in clean)
        # Add translation disclaimer
        filtered += "\n\n[Note: This PDF transcript contained Hindi/Unicode characters replaced by '?' due to standard PDF font limits. Please download TXT or Markdown format for full multilingual character display.]"
        return filtered
    return clean


def export_chat_to_pdf(chat_title: str, messages: List[Dict[str, Any]]) -> bytes:
    """
    Converts a list of chat messages into a stylized, multi-page PDF document.
    Returns bytes representing the raw PDF binary.
    """
    logger.info(f"Generating PDF document for chat: {chat_title}")
    
    pdf = MedicalPDFReport()
    pdf.alias_nb_pages()
    pdf.add_page()
    
    # 1. Main Title Header
    pdf.set_font("helvetica", "B", 18)
    pdf.set_text_color(33, 37, 41) # Dark grey
    # We clean text to avoid encoding failures
    clean_title = clean_text_for_latin_pdf(chat_title)
    pdf.multi_cell(0, 10, f"Medical Consultation: {clean_title}")
    pdf.ln(5)
    
    # 2. Render each message
    for msg in messages:
        # Handle different message formats safely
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

        # Format Timestamp label
        time_label = ""
        if timestamp:
            try:
                # Expect 'YYYY-MM-DD HH:MM:SS' format from SQL
                dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
                time_label = dt.strftime(" [%H:%M]")
            except Exception:
                time_label = f" [{timestamp}]"

        cleaned_content = clean_text_for_latin_pdf(content)

        # User block style
        if role == "user":
            pdf.set_fill_color(240, 244, 248) # Very light blue-grey
            pdf.set_text_color(50, 50, 50)

            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 6, f"Patient Inquiry{time_label}", ln=1, fill=True)

            pdf.set_font("helvetica", "", 10)
            pdf.multi_cell(0, 5, cleaned_content, fill=True)
            pdf.ln(4)

        # Assistant block style
        else:
            pdf.set_fill_color(255, 255, 255)
            pdf.set_text_color(33, 37, 41)

            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 6, f"MedAssist AI Advice{time_label}", ln=1)

            pdf.set_font("helvetica", "", 10)
            pdf.multi_cell(0, 5, cleaned_content)
            pdf.ln(4)

    # Output PDF as raw bytes
    # Use dest='S' to return as string, then encode to latin-1 for binary
    return pdf.output(dest='S').encode('latin-1')


def export_chat_to_txt(chat_title: str, messages: List[Dict[str, Any]]) -> str:
    """Converts chat messages into a clean, text-file format (retains Hindi characters)."""
    lines = []
    lines.append("=" * 60)
    lines.append(f"MEDASSIST AI - CHAT TRANSCRIPT")
    lines.append(f"Session Title: {chat_title}")
    lines.append(f"Exported At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 60)
    lines.append("\n")
    
    for msg in messages:
        role = "Patient" if msg.get("role") == "user" else "MedAssist AI"
        timestamp = msg.get("timestamp", "")
        content = msg.get("content", "")
        
        lines.append(f"[{timestamp}] {role}:")
        lines.append("-" * 30)
        lines.append(content.strip())
        lines.append("\n" + "_" * 50 + "\n")
        
    return "\n".join(lines)


def export_chat_to_md(chat_title: str, messages: List[Dict[str, Any]]) -> str:
    """Converts chat messages into standard Markdown layout with metadata summaries."""
    lines = []
    lines.append(f"# MedAssist AI Chat Summary")
    lines.append(f"**Session:** {chat_title}  ")
    lines.append(f"**Date Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
    lines.append("---")
    
    for msg in messages:
        role = "**Patient**" if msg.get("role") == "user" else "**MedAssist AI**"
        content = msg.get("content", "")
        
        # User messages represented as quotes, AI as standard blocks
        if msg.get("role") == "user":
            lines.append(f"### {role}")
            lines.append(f"> {content.strip().replace('\n', '\n> ')}")
        else:
            lines.append(f"### {role}")
            lines.append(content.strip())
        lines.append("\n")
        
    return "\n".join(lines)
