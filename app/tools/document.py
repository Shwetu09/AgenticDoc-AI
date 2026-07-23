"""Document Generator Tool using python-docx for styled Word document output."""

import os
import re
from datetime import datetime
from typing import List, Optional
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from app.core.config import settings
from app.core.logger import logger
from app.models.response import SectionContent


class DocumentGenerator:
    """Renders structured document content into professional Microsoft Word (.docx) files."""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = output_dir or settings.OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)

    def generate_docx(
        self,
        title: str,
        document_type: str,
        assumptions: List[str],
        sections: List[SectionContent]
    ) -> str:
        """Create and format a Word document from complete, untruncated sections."""
        logger.info(f"📄 [Document Generator] Writing Word document: '{title}' ({document_type}) with {len(sections)} sections...")

        doc = Document()

        # Set standard margins (1 inch)
        for sec_doc in doc.sections:
            sec_doc.top_margin = Inches(1.0)
            sec_doc.bottom_margin = Inches(1.0)
            sec_doc.left_margin = Inches(1.0)
            sec_doc.right_margin = Inches(1.0)

        # Base Font Configuration
        style_normal = doc.styles['Normal']
        style_normal.font.name = 'Calibri'
        style_normal.font.size = Pt(11)
        style_normal.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

        # Document Header / Title Block
        title_p = doc.add_paragraph()
        title_run = title_p.add_run(title)
        title_run.font.name = 'Arial'
        title_run.font.size = Pt(24)
        title_run.font.bold = True
        title_run.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
        title_p.paragraph_format.space_after = Pt(4)

        # Meta Subtitle
        meta_p = doc.add_paragraph()
        meta_run = meta_p.add_run(f"Type: {document_type}  |  Generated: {datetime.now().strftime('%B %d, %Y')}")
        meta_run.font.size = Pt(10)
        meta_run.font.italic = True
        meta_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        meta_p.paragraph_format.space_after = Pt(18)

        self._add_horizontal_rule(doc)

        # Assumptions Section
        if assumptions:
            h_assump = doc.add_paragraph()
            r_assump = h_assump.add_run("Executive Assumptions & Scope Boundaries")
            r_assump.font.name = 'Arial'
            r_assump.font.size = Pt(14)
            r_assump.font.bold = True
            r_assump.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
            h_assump.paragraph_format.space_before = Pt(12)
            h_assump.paragraph_format.space_after = Pt(6)

            for assumption in assumptions:
                p_a = doc.add_paragraph(style='List Bullet')
                p_a.add_run(assumption)
                p_a.paragraph_format.space_after = Pt(3)

            doc.add_paragraph().paragraph_format.space_after = Pt(12)

        # Render Each Document Section
        for section in sections:
            logger.info(f"📄 [Document Generator] Rendering Section '{section.section_title}' ({len(section.content)} chars)")

            # Section Heading
            h_sec = doc.add_paragraph()
            r_sec = h_sec.add_run(section.section_title)
            r_sec.font.name = 'Arial'
            r_sec.font.size = Pt(16)
            r_sec.font.bold = True
            r_sec.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
            h_sec.paragraph_format.space_before = Pt(16)
            h_sec.paragraph_format.space_after = Pt(8)

            # Render Full Paragraphs
            self._render_text_content(doc, section.content)

            # Render Table if present
            if section.has_table and section.table_data:
                self._render_table(doc, section.table_data.headers, section.table_data.rows)

        # Output File Save
        safe_title = re.sub(r'[^a-zA-Z0-9_\-]', '_', title.lower())[:40].strip('_')
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_title}_{timestamp}.docx"
        filepath = os.path.join(self.output_dir, filename)

        doc.save(filepath)
        logger.info(f"✅ [Document Generator] Successfully saved complete Word document to '{filepath}'")
        return filepath

    def _render_text_content(self, doc: Document, content: str):
        """Parse text/markdown lines into docx paragraphs without truncating."""
        lines = content.split("\n")
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            if stripped.startswith(("- ", "* ", "• ")):
                p = doc.add_paragraph(style='List Bullet')
                p.add_run(stripped[2:].strip())
                p.paragraph_format.space_after = Pt(3)
            elif re.match(r"^\d+\.\s+", stripped):
                p = doc.add_paragraph(style='List Number')
                clean_text = re.sub(r"^\d+\.\s+", "", stripped)
                p.add_run(clean_text)
                p.paragraph_format.space_after = Pt(3)
            else:
                p = doc.add_paragraph()
                p.add_run(stripped)
                p.paragraph_format.space_after = Pt(6)

    def _render_table(self, doc: Document, headers: List[str], rows: List[List[str]]):
        """Render styled table with header shading and grid borders."""
        if not headers or not rows:
            return

        table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True

        hdr_cells = table.rows[0].cells
        for i, header_text in enumerate(headers):
            hdr_cells[i].text = header_text
            self._set_cell_background(hdr_cells[i], "1B365D")
            for p in hdr_cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for run in p.runs:
                    run.font.bold = True
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                    run.font.size = Pt(10)

        for r_idx, row_data in enumerate(rows):
            row_cells = table.rows[r_idx + 1].cells
            bg_color = "F0F4F8" if r_idx % 2 == 1 else "FFFFFF"
            for c_idx, cell_value in enumerate(row_data):
                if c_idx < len(row_cells):
                    row_cells[c_idx].text = str(cell_value)
                    self._set_cell_background(row_cells[c_idx], bg_color)
                    for p in row_cells[c_idx].paragraphs:
                        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                        for run in p.runs:
                            run.font.size = Pt(10)

        doc.add_paragraph().paragraph_format.space_after = Pt(12)

    def _set_cell_background(self, cell, hex_color: str):
        """Set shading background color for docx table cell."""
        shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
        cell._tc.get_or_add_tcPr().append(shading_elm)

    def _add_horizontal_rule(self, doc: Document):
        """Add divider line in docx."""
        p = doc.add_paragraph()
        pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="1" w:color="CCCCCC"/></w:pBdr>')
        p._p.get_or_add_pPr().append(pBdr)
        p.paragraph_format.space_after = Pt(12)


document_generator = DocumentGenerator()
