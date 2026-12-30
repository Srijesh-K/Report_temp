from copy import deepcopy
from pathlib import Path
import re
import shutil
from typing import Any, Dict, List, Optional
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

from reportlab.lib import colors as rl_colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ALIGN_ENUM = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def _hex_to_rgb(hex_str: str, fallback=(30, 41, 59)) -> RGBColor:
    if not hex_str:
        return RGBColor(*fallback)
    clean = hex_str.lstrip("#")
    if len(clean) != 6:
        return RGBColor(*fallback)
    try:
        return RGBColor(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))
    except ValueError:
        return RGBColor(*fallback)


def _set_cell_shading(cell, hex_color: str) -> None:
    clean = (hex_color or "#1E3A8A").lstrip("#")
    if len(clean) != 6:
        clean = "1E3A8A"
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{clean}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=90, bottom=90, left=130, right=130) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_page_number_field(paragraph, label_prefix: str = "Page ", middle: str = " of ") -> None:
    def _add_fld(field_name: str):
        run = paragraph.add_run()
        fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
        instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> %s </w:instrText>' % (nsdecls("w"), field_name))
        fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
        fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
        run._r.append(fldChar1)
        run._r.append(instrText)
        run._r.append(fldChar2)
        run._r.append(fldChar3)

    if label_prefix:
        paragraph.add_run(label_prefix)
    _add_fld("PAGE")
    if middle:
        paragraph.add_run(middle)
        _add_fld("NUMPAGES")


def _add_formatted_text_with_review_markers(
    paragraph,
    text: str,
    rPr_proto: Optional[Any] = None,
    font_name: str = "Calibri",
    font_size_pt: float = 11.0,
    color_hex: str = "#1E293B",
    bold: bool = False,
    italic: bool = False,
) -> None:
    pattern = re.compile(r"(\[REVIEW NEEDED:[^\]]*\])", flags=re.I)
    parts = pattern.split(text)
    for part in parts:
        if not part:
            continue
        run = paragraph.add_run(part)
        if rPr_proto is not None:
            rPr_copy = deepcopy(rPr_proto)
            existing = run._r.find(qn("w:rPr"))
            if existing is not None:
                run._r.remove(existing)
            run._r.insert(0, rPr_copy)
        else:
            run.font.name = font_name
            run.font.size = Pt(font_size_pt)
            run.font.color.rgb = _hex_to_rgb(color_hex)
            run.bold = bold
            run.italic = italic

        if pattern.match(part):
            run.bold = True
            run.italic = True
            run.font.color.rgb = RGBColor(180, 83, 9)


def _replace_paragraph_text_preserving_style(paragraph, new_text: str) -> None:
    if not paragraph.runs:
        paragraph.text = new_text
        return
    first_run = paragraph.runs[0]
    first_rPr = deepcopy(first_run._r.find(qn("w:rPr")))
    for run in list(paragraph.runs):
        paragraph._element.remove(run._r)
    new_run = paragraph.add_run(new_text)
    if first_rPr is not None:
        existing = new_run._r.find(qn("w:rPr"))
        if existing is not None:
            new_run._r.remove(existing)
        new_run._r.insert(0, first_rPr)


def _build_styled_table(
    doc: docx.Document,
    table_data: Dict[str, Any],
    header_fill_hex: str = "#1E3A8A",
    font_name: str = "Calibri",
    font_size_pt: float = 10.0,
    table_proto_element: Optional[Any] = None,
) -> None:
    headers = table_data.get("headers", [])
    rows = table_data.get("rows", [])
    caption = table_data.get("caption", "")

    col_count = max(len(headers), max((len(r) for r in rows), default=0))
    if col_count == 0:
        return

    if caption:
        cap_p = doc.add_paragraph()
        cap_p.paragraph_format.space_before = Pt(6)
        cap_p.paragraph_format.space_after = Pt(3)
        cap_r = cap_p.add_run(caption)
        cap_r.bold = True
        cap_r.italic = True
        cap_r.font.name = font_name
        cap_r.font.size = Pt(max(9.5, font_size_pt - 0.5))
        cap_r.font.color.rgb = RGBColor(51, 65, 85)

    total_rows = (1 if headers else 0) + len(rows)
    table = doc.add_table(rows=total_rows, cols=col_count)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    if table_proto_element is not None:
        proto_tblPr = table_proto_element.find(qn("w:tblPr"))
        if proto_tblPr is not None:
            existing_tblPr = table._tbl.find(qn("w:tblPr"))
            if existing_tblPr is not None:
                table._tbl.remove(existing_tblPr)
            table._tbl.insert(0, deepcopy(proto_tblPr))
    else:
        tblPr = table._tbl.tblPr
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="94A3B8"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
            '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
        tblPr.append(borders)

    row_cursor = 0
    if headers:
        hdr_cells = table.rows[0].cells
        for c_idx in range(col_count):
            cell = hdr_cells[c_idx]
            val = headers[c_idx] if c_idx < len(headers) else ""
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.bold = True
            r.font.name = font_name
            r.font.size = Pt(font_size_pt)
            r.font.color.rgb = RGBColor(255, 255, 255)
            _set_cell_shading(cell, header_fill_hex)
            _set_cell_margins(cell)
        row_cursor = 1

    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[row_cursor + r_idx].cells
        for c_idx in range(col_count):
            cell = row_cells[c_idx]
            val = row_vals[c_idx] if c_idx < len(row_vals) else ""
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            _add_formatted_text_with_review_markers(
                p, val, font_name=font_name, font_size_pt=font_size_pt, color_hex="#1E293B"
            )
            if r_idx % 2 == 1:
                _set_cell_shading(cell, "F8FAFC")
            _set_cell_margins(cell)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def _capture_docx_prototypes(document: docx.Document, analysis: Dict[str, Any]) -> Dict[str, Any]:
    prototypes: Dict[str, Any] = {
        "h1_pPr": None,
        "h1_rPr": None,
        "h2_pPr": None,
        "h2_rPr": None,
        "h3_pPr": None,
        "h3_rPr": None,
        "body_pPr": None,
        "body_rPr": None,
        "bullet_pPr": None,
        "bullet_rPr": None,
        "table_proto": None,
    }

    if document.tables:
        prototypes["table_proto"] = deepcopy(document.tables[0]._tbl)

    cover_blocks = analysis.get("cover_page", {}).get("blocks", [])
    cover_end_idx = max((b.get("para_index", -1) for b in cover_blocks), default=-1)
    sec_para_levels = {s.get("para_index"): s.get("level", 1) for s in analysis.get("sections", []) if "para_index" in s}

    for idx, p in enumerate(document.paragraphs):
        if idx <= cover_end_idx:
            continue
        text = p.text.strip()
        if not text:
            continue
        pPr = p._element.find(qn("w:pPr"))
        first_rPr = None
        for r in p.runs:
            if r.text.strip():
                first_rPr = r._r.find(qn("w:rPr"))
                break

        level = sec_para_levels.get(idx, 0)
        sname = (p.style.name if p.style else "").lower()
        if level == 1 or "heading 1" in sname:
            if prototypes["h1_pPr"] is None and pPr is not None:
                prototypes["h1_pPr"] = deepcopy(pPr)
            if prototypes["h1_rPr"] is None and first_rPr is not None:
                prototypes["h1_rPr"] = deepcopy(first_rPr)
        elif level == 2 or "heading 2" in sname:
            if prototypes["h2_pPr"] is None and pPr is not None:
                prototypes["h2_pPr"] = deepcopy(pPr)
            if prototypes["h2_rPr"] is None and first_rPr is not None:
                prototypes["h2_rPr"] = deepcopy(first_rPr)
        elif level == 3 or "heading 3" in sname:
            if prototypes["h3_pPr"] is None and pPr is not None:
                prototypes["h3_pPr"] = deepcopy(pPr)
            if prototypes["h3_rPr"] is None and first_rPr is not None:
                prototypes["h3_rPr"] = deepcopy(first_rPr)
        elif "bullet" in sname or "list" in sname or (pPr is not None and pPr.find(qn("w:numPr")) is not None):
            if prototypes["bullet_pPr"] is None and pPr is not None:
                prototypes["bullet_pPr"] = deepcopy(pPr)
            if prototypes["bullet_rPr"] is None and first_rPr is not None:
                prototypes["bullet_rPr"] = deepcopy(first_rPr)
        else:
            if prototypes["body_pPr"] is None and pPr is not None:
                prototypes["body_pPr"] = deepcopy(pPr)
            if prototypes["body_rPr"] is None and first_rPr is not None:
                prototypes["body_rPr"] = deepcopy(first_rPr)

    return prototypes


def _apply_pPr(paragraph, pPr_proto) -> None:
    if pPr_proto is None:
        return
    pPr_copy = deepcopy(pPr_proto)
    existing = paragraph._element.find(qn("w:pPr"))
    if existing is not None:
        paragraph._element.remove(existing)
    paragraph._element.insert(0, pPr_copy)


def _build_from_docx_base(
    base_docx_path: Path,
    output_docx_path: Path,
    analysis: Dict[str, Any],
    content: Dict[str, Any],
) -> None:
    output_docx_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(base_docx_path), str(output_docx_path))

    doc = docx.Document(str(output_docx_path))
    prototypes = _capture_docx_prototypes(doc, analysis)
    typo = analysis.get("typography", {})
    body_style = typo.get("body", {})
    h1_style = typo.get("heading_1", {})
    h2_style = typo.get("heading_2", {})
    h3_style = typo.get("heading_3", {})
    tables_summary = analysis.get("tables_summary", [])
    default_hdr_fill = tables_summary[0].get("header_fill_hex", "#1E3A8A") if tables_summary else typo.get("primary_accent_hex", "#1E3A8A")

    cover_info = analysis.get("cover_page", {})
    cover_detected = bool(cover_info.get("detected"))
    cover_blocks = cover_info.get("blocks", [])
    cover_end_para_idx = max((b.get("para_index", -1) for b in cover_blocks), default=-1)
    old_title = (cover_info.get("title_sample") or "").strip()

    # Update header/footer text safely if it references old title
    new_title = content.get("title", "").strip()
    if old_title and new_title and old_title != new_title:
        for sec in doc.sections:
            for part in (sec.header, sec.footer):
                for p in part.paragraphs:
                    if old_title in p.text and "PAGE" not in p._element.xml:
                        _replace_paragraph_text_preserving_style(p, p.text.replace(old_title, new_title))

    # Replace cover page text in-place while preserving exact original cover formatting & logos
    if cover_detected and cover_blocks:
        replacements = [
            new_title,
            content.get("subtitle", ""),
            content.get("author_details", ""),
            content.get("organization_details", ""),
            content.get("date_text", ""),
        ]
        rep_idx = 0
        for blk in cover_blocks:
            p_idx = blk.get("para_index", -1)
            if 0 <= p_idx < len(doc.paragraphs):
                p = doc.paragraphs[p_idx]
                if rep_idx < len(replacements) and replacements[rep_idx].strip():
                    _replace_paragraph_text_preserving_style(p, replacements[rep_idx].strip())
                    rep_idx += 1
                elif rep_idx >= len(replacements):
                    _replace_paragraph_text_preserving_style(p, "")

    # Identify body cutoff node in w:body
    body = doc.element.body
    cutoff_elem = None
    if cover_detected and cover_end_para_idx >= 0 and cover_end_para_idx < len(doc.paragraphs):
        cutoff_elem = doc.paragraphs[cover_end_para_idx]._element
        # Also include immediately following page-break-only paragraph if any
        next_idx = cover_end_para_idx + 1
        while next_idx < len(doc.paragraphs):
            np = doc.paragraphs[next_idx]
            if not np.text.strip() and ("w:br" in np._element.xml or "pageBreakBefore" in np._element.xml):
                cutoff_elem = np._element
                next_idx += 1
            else:
                break

    remove_mode = cutoff_elem is None
    to_remove = []
    for child in list(body):
        tag = child.tag.split("}")[-1]
        if tag == "sectPr":
            continue
        if remove_mode:
            to_remove.append(child)
        elif child == cutoff_elem:
            remove_mode = True

    for elem in to_remove:
        body.remove(elem)

    # Ensure there is a page break after cover if cover didn't already carry one
    if cover_detected and cutoff_elem is not None and "w:br" not in cutoff_elem.xml:
        doc.add_page_break()

    # Append newly generated sections using captured DOCX prototypes
    for sec_idx, sec in enumerate(content.get("sections", [])):
        level = min(3, max(1, int(sec.get("level", 1))))
        if sec.get("page_break_before") and sec_idx > 0:
            doc.add_page_break()

        hp = doc.add_paragraph()
        pPr_key = f"h{level}_pPr"
        rPr_key = f"h{level}_rPr"
        style_map = {1: h1_style, 2: h2_style, 3: h3_style}
        h_style = style_map[level]

        if prototypes[pPr_key] is not None:
            _apply_pPr(hp, prototypes[pPr_key])
        else:
            try:
                hp.style = f"Heading {level}"
            except Exception:
                pass
            hp.paragraph_format.space_before = Pt(h_style.get("space_before_pt", 12))
            hp.paragraph_format.space_after = Pt(h_style.get("space_after_pt", 5))
            hp.paragraph_format.keep_with_next = True

        _add_formatted_text_with_review_markers(
            hp,
            sec.get("heading", ""),
            rPr_proto=prototypes[rPr_key],
            font_name=h_style.get("font_name", body_style.get("font_name", "Calibri")),
            font_size_pt=h_style.get("font_size_pt", 14.0),
            color_hex=h_style.get("color_hex", "#0F172A"),
            bold=h_style.get("bold", True),
        )

        for para_text in sec.get("paragraphs", []):
            bp = doc.add_paragraph()
            if prototypes["body_pPr"] is not None:
                _apply_pPr(bp, prototypes["body_pPr"])
            else:
                bp.alignment = ALIGN_ENUM.get(body_style.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)
                bp.paragraph_format.space_after = Pt(body_style.get("space_after_pt", 6))
                bp.paragraph_format.line_spacing = body_style.get("line_spacing", 1.15)
            _add_formatted_text_with_review_markers(
                bp,
                para_text,
                rPr_proto=prototypes["body_rPr"],
                font_name=body_style.get("font_name", "Calibri"),
                font_size_pt=body_style.get("font_size_pt", 11.0),
                color_hex=body_style.get("color_hex", "#1E293B"),
            )

        for bullet_text in sec.get("bullets", []):
            blp = doc.add_paragraph()
            if prototypes["bullet_pPr"] is not None:
                _apply_pPr(blp, prototypes["bullet_pPr"])
            else:
                try:
                    blp.style = "List Bullet"
                except Exception:
                    blp.paragraph_format.left_indent = Inches(0.25)
                    bullet_text = f"• {bullet_text}"
            _add_formatted_text_with_review_markers(
                blp,
                bullet_text,
                rPr_proto=prototypes["bullet_rPr"] or prototypes["body_rPr"],
                font_name=body_style.get("font_name", "Calibri"),
                font_size_pt=body_style.get("font_size_pt", 11.0),
                color_hex=body_style.get("color_hex", "#1E293B"),
            )

        for tbl in sec.get("tables", []):
            _build_styled_table(
                doc,
                tbl,
                header_fill_hex=default_hdr_fill,
                font_name=body_style.get("font_name", "Calibri"),
                font_size_pt=max(9.5, body_style.get("font_size_pt", 11.0) - 1.0),
                table_proto_element=prototypes["table_proto"],
            )

    doc.save(str(output_docx_path))


def _build_from_pdf_blueprint(
    output_docx_path: Path,
    analysis: Dict[str, Any],
    content: Dict[str, Any],
) -> None:
    output_docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc = docx.Document()

    layout = analysis.get("page_layout", {})
    typo = analysis.get("typography", {})
    hf = analysis.get("header_footer", {})
    cover_info = analysis.get("cover_page", {})
    tables_summary = analysis.get("tables_summary", [])

    body_style = typo.get("body", {})
    h1_style = typo.get("heading_1", {})
    h2_style = typo.get("heading_2", {})
    h3_style = typo.get("heading_3", {})
    primary_accent = typo.get("primary_accent_hex", "#0F172A")
    default_hdr_fill = tables_summary[0].get("header_fill_hex", primary_accent) if tables_summary else primary_accent

    sec0 = doc.sections[0]
    sec0.page_width = Inches(layout.get("page_width_in", 8.5))
    sec0.page_height = Inches(layout.get("page_height_in", 11.0))
    sec0.top_margin = Inches(layout.get("margin_top_in", 0.9))
    sec0.bottom_margin = Inches(layout.get("margin_bottom_in", 0.9))
    sec0.left_margin = Inches(layout.get("margin_left_in", 1.0))
    sec0.right_margin = Inches(layout.get("margin_right_in", 1.0))
    sec0.header_distance = Inches(layout.get("header_distance_in", 0.45))
    sec0.footer_distance = Inches(layout.get("footer_distance_in", 0.45))
    sec0.different_first_page_header_footer = bool(cover_info.get("detected"))

    # Configure base styles
    normal = doc.styles["Normal"]
    normal.font.name = body_style.get("font_name", "Calibri")
    normal.font.size = Pt(body_style.get("font_size_pt", 11.0))
    normal.font.color.rgb = _hex_to_rgb(body_style.get("color_hex", "#1E293B"))

    # Recreate header & footer
    hdr_cfg = hf.get("header", {})
    ftr_cfg = hf.get("footer", {})
    header_p = sec0.header.paragraphs[0]
    header_p.alignment = ALIGN_ENUM.get(hdr_cfg.get("alignment", "right"), WD_ALIGN_PARAGRAPH.RIGHT)
    hdr_text = hdr_cfg.get("text") or content.get("title", "")
    if hdr_text:
        hr = header_p.add_run(hdr_text)
        hr.font.name = hdr_cfg.get("font_name", body_style.get("font_name", "Calibri"))
        hr.font.size = Pt(hdr_cfg.get("font_size_pt", 9.0))
        hr.font.color.rgb = _hex_to_rgb(hdr_cfg.get("color_hex", "#64748B"))
        # Subtle header rule
        pBdr = parse_xml(
            f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/></w:pBdr>'
        )
        header_p._p.get_or_add_pPr().append(pBdr)

    footer_p = sec0.footer.paragraphs[0]
    footer_p.alignment = ALIGN_ENUM.get(ftr_cfg.get("alignment", "center"), WD_ALIGN_PARAGRAPH.CENTER)
    ftr_text = ftr_cfg.get("text", "")
    if ftr_text:
        fr = footer_p.add_run(f"{ftr_text}   |   ")
        fr.font.name = ftr_cfg.get("font_name", body_style.get("font_name", "Calibri"))
        fr.font.size = Pt(ftr_cfg.get("font_size_pt", 9.0))
        fr.font.color.rgb = _hex_to_rgb(ftr_cfg.get("color_hex", "#64748B"))
    if ftr_cfg.get("has_page_number", True):
        _add_page_number_field(footer_p)
        for r in footer_p.runs:
            r.font.name = ftr_cfg.get("font_name", body_style.get("font_name", "Calibri"))
            r.font.size = Pt(ftr_cfg.get("font_size_pt", 9.0))
            r.font.color.rgb = _hex_to_rgb(ftr_cfg.get("color_hex", "#64748B"))

    # Cover Page Reconstruction
    if cover_info.get("detected"):
        accent_hex = cover_info.get("accent_color_hex") or primary_accent
        if cover_info.get("has_accent_banner"):
            banner = doc.add_table(rows=1, cols=1)
            cell = banner.rows[0].cells[0]
            _set_cell_shading(cell, accent_hex)
            _set_cell_margins(cell, top=140, bottom=140, left=180, right=180)
            bp = cell.paragraphs[0]
            br = bp.add_run((content.get("organization_details") or "FORMAL REPORT").upper())
            br.bold = True
            br.font.name = h1_style.get("font_name", "Calibri")
            br.font.size = Pt(11)
            br.font.color.rgb = RGBColor(255, 255, 255)

        sp = doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(72)

        cover_blocks = cover_info.get("blocks", [])
        title_block = cover_blocks[0] if cover_blocks else {}
        tp = doc.add_paragraph()
        tp.alignment = ALIGN_ENUM.get(title_block.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)
        tp.paragraph_format.space_after = Pt(14)
        tr = tp.add_run(content.get("title", "Untitled Report"))
        tr.bold = True
        tr.font.name = title_block.get("font_name", h1_style.get("font_name", "Calibri"))
        tr.font.size = Pt(max(22.0, title_block.get("font_size_pt", 26.0)))
        tr.font.color.rgb = _hex_to_rgb(accent_hex, (15, 23, 42))

        if content.get("subtitle"):
            subp = doc.add_paragraph()
            subp.alignment = tp.alignment
            subp.paragraph_format.space_after = Pt(28)
            subr = subp.add_run(content["subtitle"])
            subr.font.name = body_style.get("font_name", "Calibri")
            subr.font.size = Pt(14)
            subr.font.color.rgb = RGBColor(71, 85, 105)

        for label, val in (
            ("Prepared By", content.get("author_details", "")),
            ("Organization / Institution", content.get("organization_details", "")),
            ("Date", content.get("date_text", "")),
        ):
            if val:
                mp = doc.add_paragraph()
                mp.alignment = tp.alignment
                mp.paragraph_format.space_after = Pt(6)
                lr = mp.add_run(f"{label}: ")
                lr.bold = True
                lr.font.name = body_style.get("font_name", "Calibri")
                lr.font.size = Pt(11.5)
                lr.font.color.rgb = _hex_to_rgb(primary_accent)
                vr = mp.add_run(val)
                vr.font.name = body_style.get("font_name", "Calibri")
                vr.font.size = Pt(11.5)
                vr.font.color.rgb = RGBColor(30, 41, 59)

        doc.add_page_break()
    else:
        # Compact document masthead when original template had no cover page
        tp = doc.add_paragraph()
        tp.paragraph_format.space_after = Pt(4)
        tr = tp.add_run(content.get("title", "Untitled Report"))
        tr.bold = True
        tr.font.name = h1_style.get("font_name", "Calibri")
        tr.font.size = Pt(max(18.0, h1_style.get("font_size_pt", 18.0)))
        tr.font.color.rgb = _hex_to_rgb(primary_accent)
        meta_parts = [x for x in (content.get("author_details"), content.get("organization_details"), content.get("date_text")) if x]
        if meta_parts:
            mp = doc.add_paragraph()
            mp.paragraph_format.space_after = Pt(14)
            mr = mp.add_run("  •  ".join(meta_parts))
            mr.font.name = body_style.get("font_name", "Calibri")
            mr.font.size = Pt(10.0)
            mr.font.color.rgb = RGBColor(100, 116, 139)

    # Render body sections
    for idx, sec in enumerate(content.get("sections", [])):
        level = min(3, max(1, int(sec.get("level", 1))))
        if sec.get("page_break_before") and idx > 0:
            doc.add_page_break()

        style_map = {1: h1_style, 2: h2_style, 3: h3_style}
        h_cfg = style_map[level]
        hp = doc.add_paragraph()
        try:
            hp.style = f"Heading {level}"
        except Exception:
            pass
        hp.alignment = ALIGN_ENUM.get(h_cfg.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)
        hp.paragraph_format.space_before = Pt(h_cfg.get("space_before_pt", 14 if level == 1 else 9))
        hp.paragraph_format.space_after = Pt(h_cfg.get("space_after_pt", 5))
        hp.paragraph_format.keep_with_next = True

        _add_formatted_text_with_review_markers(
            hp,
            sec.get("heading", ""),
            font_name=h_cfg.get("font_name", body_style.get("font_name", "Calibri")),
            font_size_pt=h_cfg.get("font_size_pt", 15 if level == 1 else 12.5),
            color_hex=h_cfg.get("color_hex", primary_accent),
            bold=h_cfg.get("bold", True),
        )
        if level == 1:
            pBdr = parse_xml(
                f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="CBD5E1"/></w:pBdr>'
            )
            hp._p.get_or_add_pPr().append(pBdr)

        for para_text in sec.get("paragraphs", []):
            bp = doc.add_paragraph()
            bp.alignment = ALIGN_ENUM.get(body_style.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)
            bp.paragraph_format.space_after = Pt(body_style.get("space_after_pt", 6))
            bp.paragraph_format.line_spacing = body_style.get("line_spacing", 1.15)
            if body_style.get("first_line_indent_in"):
                bp.paragraph_format.first_line_indent = Inches(body_style["first_line_indent_in"])
            _add_formatted_text_with_review_markers(
                bp,
                para_text,
                font_name=body_style.get("font_name", "Calibri"),
                font_size_pt=body_style.get("font_size_pt", 11.0),
                color_hex=body_style.get("color_hex", "#1E293B"),
            )

        for bullet_text in sec.get("bullets", []):
            blp = doc.add_paragraph()
            try:
                blp.style = "List Bullet"
            except Exception:
                blp.paragraph_format.left_indent = Inches(0.25)
                bullet_text = f"• {bullet_text}"
            blp.paragraph_format.space_after = Pt(3)
            _add_formatted_text_with_review_markers(
                blp,
                bullet_text,
                font_name=body_style.get("font_name", "Calibri"),
                font_size_pt=body_style.get("font_size_pt", 11.0),
                color_hex=body_style.get("color_hex", "#1E293B"),
            )

        for tbl in sec.get("tables", []):
            _build_styled_table(
                doc,
                tbl,
                header_fill_hex=default_hdr_fill,
                font_name=body_style.get("font_name", "Calibri"),
                font_size_pt=max(9.5, body_style.get("font_size_pt", 11.0) - 1.0),
            )

    doc.save(str(output_docx_path))


def render_docx_to_pdf_reportlab(docx_path: Path, output_pdf_path: Path) -> None:
    """Pure-Python fallback PDF renderer when neither LibreOffice nor Word is available."""
    document = docx.Document(str(docx_path))
    sec0 = document.sections[0]
    pw = (sec0.page_width / 914400.0) * inch if sec0.page_width else letter[0]
    ph = (sec0.page_height / 914400.0) * inch if sec0.page_height else letter[1]
    lm = (sec0.left_margin / 914400.0) * inch if sec0.left_margin else 0.9 * inch
    rm = (sec0.right_margin / 914400.0) * inch if sec0.right_margin else 0.9 * inch
    tm = (sec0.top_margin / 914400.0) * inch if sec0.top_margin else 0.9 * inch
    bm = (sec0.bottom_margin / 914400.0) * inch if sec0.bottom_margin else 0.9 * inch

    pdf_doc = SimpleDocTemplate(
        str(output_pdf_path),
        pagesize=(pw, ph),
        leftMargin=lm,
        rightMargin=rm,
        topMargin=tm,
        bottomMargin=bm,
    )
    styles = getSampleStyleSheet()
    body_st = ParagraphStyle("RFBody", parent=styles["Normal"], fontSize=10.5, leading=14.5, spaceAfter=6)
    h1_st = ParagraphStyle("RFH1", parent=styles["Heading1"], fontSize=16, leading=20, textColor=rl_colors.HexColor("#0F172A"))
    h2_st = ParagraphStyle("RFH2", parent=styles["Heading2"], fontSize=13, leading=17, textColor=rl_colors.HexColor("#1E3A8A"))

    story = []
    para_map = {p._element: p for p in document.paragraphs}
    tbl_map = {t._element: t for t in document.tables}

    for child in document.element.body:
        tag = child.tag.split("}")[-1]
        if tag == "p" and child in para_map:
            p = para_map[child]
            if "w:br" in p._element.xml and 'w:type="page"' in p._element.xml:
                story.append(PageBreak())
                continue
            txt = p.text.strip()
            if not txt:
                story.append(Spacer(1, 6))
                continue
            safe = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            sname = (p.style.name if p.style else "").lower()
            if "heading 1" in sname or "title" in sname:
                story.append(Paragraph(safe, h1_st))
            elif "heading" in sname:
                story.append(Paragraph(safe, h2_st))
            else:
                story.append(Paragraph(safe, body_st))
        elif tag == "tbl" and child in tbl_map:
            t = tbl_map[child]
            data = [[c.text.strip() for c in row.cells] for row in t.rows]
            if data:
                rl_t = Table(data, repeatRows=1)
                rl_t.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#1E3A8A")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                            ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#CBD5E1")),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("PADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                story.append(rl_t)
                story.append(Spacer(1, 8))

    pdf_doc.build(story)


def build_report_docx(
    template_format: str,
    base_docx_path: Optional[Path],
    output_docx_path: Path,
    analysis: Dict[str, Any],
    content: Dict[str, Any],
) -> Path:
    if template_format in ("docx", "doc") and base_docx_path and base_docx_path.exists():
        _build_from_docx_base(base_docx_path, output_docx_path, analysis, content)
    else:
        _build_from_pdf_blueprint(output_docx_path, analysis, content)
    return output_docx_path
