"""Trip PDF generation service (bonus feature).

Renders the final markdown travel plan into a downloadable PDF using ``fpdf2``
(pure-Python, no system dependencies). If ``fpdf2`` is unavailable the caller
receives ``None`` and can offer the markdown/HTML export instead.
"""

from __future__ import annotations

import re
from typing import Optional

from app.utils.logging import get_logger

logger = get_logger(__name__)


class PDFService:
    """Convert a markdown travel plan into PDF bytes."""

    def render(self, title: str, markdown: str) -> Optional[bytes]:
        """Return PDF bytes for ``markdown`` or ``None`` if unsupported.

        The renderer is intentionally lightweight: it maps markdown headings,
        list items, and paragraphs to styled text. Tables are rendered as
        monospaced pre-formatted blocks to keep the dependency surface minimal.
        """
        try:
            from fpdf import FPDF
        except ImportError:  # pragma: no cover - optional dependency
            logger.warning("pdf_unavailable")
            return None

        pdf = FPDF(format="A4")
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_title(title)

        pdf.set_font("Helvetica", "B", 18)
        pdf.multi_cell(0, 10, self._ascii(title))
        pdf.ln(2)

        for raw in markdown.splitlines():
            line = raw.rstrip()
            if not line:
                pdf.ln(3)
                continue
            self._write_line(pdf, line)

        output = pdf.output()  # fpdf2 returns a bytearray
        return bytes(output)

    def _write_line(self, pdf, line: str) -> None:
        """Render a single markdown line into the PDF."""
        text = self._ascii(self._strip_inline(line))
        if line.startswith("### "):
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(0, 8, text[4:])
        elif line.startswith("## "):
            pdf.set_font("Helvetica", "B", 15)
            pdf.multi_cell(0, 9, text[3:])
        elif line.startswith("# "):
            pdf.set_font("Helvetica", "B", 16)
            pdf.multi_cell(0, 9, text[2:])
        elif line.lstrip().startswith(("- ", "* ")):
            pdf.set_font("Helvetica", "", 11)
            pdf.multi_cell(0, 6, f"  - {text.lstrip()[2:]}")
        elif line.startswith("|"):
            pdf.set_font("Courier", "", 9)
            pdf.multi_cell(0, 5, text)
        else:
            pdf.set_font("Helvetica", "", 11)
            pdf.multi_cell(0, 6, text)

    @staticmethod
    def _strip_inline(text: str) -> str:
        """Remove markdown emphasis and link syntax for flat rendering."""
        text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
        text = re.sub(r"\*(.+?)\*", r"\1", text)
        text = re.sub(r"\[(.+?)\]\((.+?)\)", r"\1 (\2)", text)
        return text

    @staticmethod
    def _ascii(text: str) -> str:
        """Drop non-latin-1 chars (e.g. emoji) the core PDF fonts can't encode."""
        return text.encode("latin-1", "ignore").decode("latin-1")


__all__ = ["PDFService"]
