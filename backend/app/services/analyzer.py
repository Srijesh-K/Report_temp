import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
import pdfplumber
import pymupdf


ALIGNMENT_MAP = {
    WD_ALIGN_PARAGRAPH.LEFT: "left",
    WD_ALIGN_PARAGRAPH.CENTER: "center",
    WD_ALIGN_PARAGRAPH.RIGHT: "right",
    WD_ALIGN_PARAGRAPH.JUSTIFY: "justify",
}


def _emu_to_inches(emu: Optional[int], default: float = 1.0) -> float:
    if emu is None:
        return default
    return round(emu / 914400.0, 2)


def _emu_to_pt(emu: Optional[int], default: float = 0.0) -> float:
    if emu is None:
        return default
    return round(emu / 12700.0, 1)


def _rgb_to_hex(rgb_obj) -> Optional[str]:
    if rgb_obj is None:
        return None
    try:
        return f"#{str(rgb_obj)}"
    except Exception:
        return None


def _normalize_pdf_font(font_name: str) -> str:
    if not font_name:
        return "Calibri"
    # Strip subset prefix like ABCDEF+Calibri-Bold
    if "+" in font_name:
        font_name = font_name.split("+", 1)[1]
    base = re.split(r"[-,]", font_name)[0].strip()
    aliases = {
        "TimesNewRomanPSMT": "Times New Roman",
        "TimesNewRomanPS": "Times New Roman",
        "TimesNewRoman": "Times New Roman",
        "ArialMT": "Arial",
        "Calibri": "Calibri",
        "Cambria": "Cambria",
        "Georgia": "Georgia",
        "Helvetica": "Arial",
        "Times": "Times New Roman",
        "Courier": "Courier New",
        "SegoeUI": "Segoe UI",
        "Roboto": "Roboto",
        "Inter": "Inter",
    }
    return aliases.get(base, base or "Calibri")


def _int_color_to_hex(color_int: Optional[int]) -> str:
    if color_int is None:
        return "#1E293B"
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    return f"#{r:02X}{g:02X}{b:02X}"


def _extract_run_style(paragraph: docx.text.paragraph.Paragraph, doc_styles) -> Dict[str, Any]:
    font_name = None
    font_size = None
    color_hex = None
    bold = None
    italic = None

    for run in paragraph.runs:
        if not run.text.strip():
            continue
        if run.font.name and not font_name:
            font_name = run.font.name
        if run.font.size and not font_size:
            font_size = _emu_to_pt(run.font.size)
        if run.font.color and run.font.color.rgb and not color_hex:
            color_hex = _rgb_to_hex(run.font.color.rgb)
        if run.bold is not None and bold is None:
            bold = run.bold
        if run.italic is not None and italic is None:
            italic = run.italic
        break

    style = paragraph.style
    while style is not None:
        try:
            if not font_name and style.font.name:
                font_name = style.font.name
            if not font_size and style.font.size:
                font_size = _emu_to_pt(style.font.size)
            if not color_hex and style.font.color and style.font.color.rgb:
                color_hex = _rgb_to_hex(style.font.color.rgb)
            if bold is None and style.font.bold is not None:
                bold = style.font.bold
            if italic is None and style.font.italic is not None:
                italic = style.font.italic
            style = style.base_style
        except Exception:
            break

    normal_style = doc_styles["Normal"] if "Normal" in doc_styles else None
    if not font_name and normal_style and normal_style.font.name:
        font_name = normal_style.font.name
    if not font_size and normal_style and normal_style.font.size:
        font_size = _emu_to_pt(normal_style.font.size)

    pf = paragraph.paragraph_format
    align = ALIGNMENT_MAP.get(paragraph.alignment, None)
    if not align and paragraph.style and paragraph.style.paragraph_format:
        align = ALIGNMENT_MAP.get(paragraph.style.paragraph_format.alignment, "left")

    has_page_break = bool(pf.page_break_before)
    if not has_page_break:
        for br in paragraph._element.findall(".//" + qn("w:br")):
            if br.get(qn("w:type")) == "page":
                has_page_break = True
                break

    return {
        "style_name": paragraph.style.name if paragraph.style else "Normal",
        "font_name": font_name or "Calibri",
        "font_size_pt": font_size or 11.0,
        "color_hex": color_hex or "#1E293B",
        "bold": bool(bold) if bold is not None else False,
        "italic": bool(italic) if italic is not None else False,
        "alignment": align or "left",
        "space_before_pt": _emu_to_pt(pf.space_before, 0.0),
        "space_after_pt": _emu_to_pt(pf.space_after, 6.0),
        "line_spacing": round(float(pf.line_spacing), 2) if isinstance(pf.line_spacing, (int, float)) else 1.15,
        "first_line_indent_in": _emu_to_inches(pf.first_line_indent, 0.0),
        "has_page_break": has_page_break,
    }


def _heading_level_from_docx_para(p: docx.text.paragraph.Paragraph, style_info: Dict[str, Any], body_size: float) -> int:
    sname = (p.style.name if p.style else "").lower()
    if "heading 1" in sname or sname == "title":
        return 1
    if "heading 2" in sname or sname == "subtitle":
        return 2
    if "heading 3" in sname:
        return 3
    m = re.match(r"heading\s*(\d+)", sname)
    if m:
        return min(3, max(1, int(m.group(1))))

    text = p.text.strip()
    if not text or len(text) > 120 or text.endswith("."):
        return 0
    # Heuristic for unstyled headings (bold + larger font or numbered heading)
    if style_info["bold"] and style_info["font_size_pt"] >= body_size + 2:
        return 1 if style_info["font_size_pt"] >= body_size + 5 else 2
    if style_info["bold"] and re.match(r"^(\d+\.)+\s+[A-Z]", text):
        dots = text.split()[0].count(".")
        return min(3, max(1, dots))
    return 0


def _extract_docx_header_footer(section) -> Dict[str, Any]:
    def _read_part(part) -> Dict[str, Any]:
        texts = []
        has_page_num = False
        align = "left"
        font_name = "Calibri"
        font_size = 9.5
        color_hex = "#64748B"
        for p in part.paragraphs:
            t = p.text.strip()
            if t:
                texts.append(t)
                if p.alignment in ALIGNMENT_MAP:
                    align = ALIGNMENT_MAP[p.alignment]
                for r in p.runs:
                    if r.font.name:
                        font_name = r.font.name
                    if r.font.size:
                        font_size = _emu_to_pt(r.font.size, 9.5)
                    if r.font.color and r.font.color.rgb:
                        color_hex = _rgb_to_hex(r.font.color.rgb) or color_hex
            xml_str = p._element.xml
            if "PAGE" in xml_str or "NUMPAGES" in xml_str:
                has_page_num = True
        for tbl in part.tables:
            for row in tbl.rows:
                row_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if row_txt:
                    texts.append(row_txt)
                if "PAGE" in tbl._element.xml:
                    has_page_num = True
        return {
            "text": " | ".join(texts),
            "has_page_number": has_page_num,
            "alignment": align,
            "font_name": font_name,
            "font_size_pt": font_size,
            "color_hex": color_hex,
        }

    return {
        "different_first_page": bool(section.different_first_page_header_footer),
        "header": _read_part(section.header),
        "footer": _read_part(section.footer),
    }


def _extract_table_schema(table: docx.table.Table) -> Dict[str, Any]:
    rows_data = []
    header_fill = None
    for r_idx, row in enumerate(table.rows[:8]):
        cells_text = [c.text.strip().replace("\n", " ") for c in row.cells]
        rows_data.append(cells_text)
        if r_idx == 0 and row.cells:
            shd = row.cells[0]._tc.xpath(".//w:shd/@w:fill")
            if shd and shd[0] not in ("auto", "clear"):
                header_fill = f"#{shd[0]}"

    headers = rows_data[0] if rows_data else []
    return {
        "column_count": len(table.columns) if table.columns else len(headers),
        "row_count": len(table.rows),
        "headers": headers,
        "header_fill_hex": header_fill or "#1E3A8A",
        "style_name": table.style.name if table.style else "Table Grid",
    }


def analyze_docx_template(docx_path: Path, page_count: int) -> Dict[str, Any]:
    document = docx.Document(str(docx_path))
    sec0 = document.sections[0]

    page_layout = {
        "page_width_in": _emu_to_inches(sec0.page_width, 8.5),
        "page_height_in": _emu_to_inches(sec0.page_height, 11.0),
        "orientation": "landscape" if sec0.page_width > sec0.page_height else "portrait",
        "margin_top_in": _emu_to_inches(sec0.top_margin, 1.0),
        "margin_bottom_in": _emu_to_inches(sec0.bottom_margin, 1.0),
        "margin_left_in": _emu_to_inches(sec0.left_margin, 1.0),
        "margin_right_in": _emu_to_inches(sec0.right_margin, 1.0),
        "header_distance_in": _emu_to_inches(sec0.header_distance, 0.5),
        "footer_distance_in": _emu_to_inches(sec0.footer_distance, 0.5),
        "page_count": page_count,
    }

    hf = _extract_docx_header_footer(sec0)

    # First pass: compute dominant body font size
    size_counter: Counter = Counter()
    font_counter: Counter = Counter()
    for p in document.paragraphs:
        if len(p.text.strip()) > 25:
            st = _extract_run_style(p, document.styles)
            size_counter[st["font_size_pt"]] += len(p.text)
            font_counter[st["font_name"]] += len(p.text)

    body_font_size = size_counter.most_common(1)[0][0] if size_counter else 11.0
    body_font_name = font_counter.most_common(1)[0][0] if font_counter else "Calibri"

    # Iterate body elements in order (paragraphs + tables)
    body = document.element.body
    para_map = {p._element: p for p in document.paragraphs}
    table_map = {t._element: t for t in document.tables}

    cover_blocks: List[Dict[str, Any]] = []
    sections: List[Dict[str, Any]] = []
    tables_summary: List[Dict[str, Any]] = []

    # Pre-scan early paragraphs to detect an explicit cover page break
    cover_break_idx = -1
    early_words = 0
    for idx, p in enumerate(document.paragraphs[:18]):
        st_early = _extract_run_style(p, document.styles)
        txt_early = p.text.strip()
        if st_early["has_page_break"] and idx > 0 and early_words < 180:
            cover_break_idx = idx
            break
        if txt_early:
            early_words += len(txt_early.split())

    current_section: Optional[Dict[str, Any]] = None
    found_first_heading = False
    cover_ended_by_break = False
    all_body_text: List[str] = []
    h1_styles: List[Dict[str, Any]] = []
    h2_styles: List[Dict[str, Any]] = []
    h3_styles: List[Dict[str, Any]] = []
    body_styles: List[Dict[str, Any]] = []

    image_count = len(document.inline_shapes)
    para_idx = -1

    for child in body:
        tag = child.tag.split("}")[-1]
        if tag == "p" and child in para_map:
            para_idx += 1
            p = para_map[child]
            text = p.text.strip()
            st = _extract_run_style(p, document.styles)
            level = _heading_level_from_docx_para(p, st, body_font_size)

            if cover_break_idx >= 0 and not cover_ended_by_break:
                if para_idx < cover_break_idx:
                    if text:
                        cover_blocks.append({"para_index": para_idx, "text": text, **st})
                    continue
                if para_idx == cover_break_idx:
                    if text:
                        cover_blocks.append({"para_index": para_idx, "text": text, **st})
                    cover_ended_by_break = True
                    continue

            if not found_first_heading and not cover_ended_by_break:
                sname_l = (p.style.name if p.style else "").lower()
                if sname_l in ("title", "subtitle") or (para_idx <= 12 and level == 0):
                    if text:
                        cover_blocks.append({"para_index": para_idx, "text": text, **st})
                    continue
                if level >= 1:
                    found_first_heading = True

            if not text:
                continue

            all_body_text.append(text)
            if level >= 1:
                found_first_heading = True
                if level == 1:
                    h1_styles.append(st)
                elif level == 2:
                    h2_styles.append(st)
                else:
                    h3_styles.append(st)
                current_section = {
                    "id": f"sec_{len(sections) + 1}",
                    "level": level,
                    "heading": text,
                    "para_index": para_idx,
                    "style": st,
                    "has_page_break_before": st["has_page_break"],
                    "sample_excerpt": "",
                    "word_count": 0,
                    "has_tables": False,
                    "tables": [],
                    "purpose": "",
                }
                sections.append(current_section)
            else:
                body_styles.append(st)
                if current_section is None:
                    current_section = {
                        "id": f"sec_{len(sections) + 1}",
                        "level": 1,
                        "heading": "Introduction",
                        "para_index": para_idx,
                        "style": st,
                        "has_page_break_before": False,
                        "sample_excerpt": "",
                        "word_count": 0,
                        "has_tables": False,
                        "tables": [],
                        "purpose": "",
                    }
                    sections.append(current_section)
                current_section["word_count"] += len(text.split())
                if len(current_section["sample_excerpt"]) < 260:
                    sep = " " if current_section["sample_excerpt"] else ""
                    current_section["sample_excerpt"] = (current_section["sample_excerpt"] + sep + text)[:260]

        elif tag == "tbl" and child in table_map:
            tbl = table_map[child]
            schema = _extract_table_schema(tbl)
            tables_summary.append(schema)
            if current_section is not None:
                current_section["has_tables"] = True
                current_section["tables"].append(schema)

    has_cover_page = bool(cover_ended_by_break or hf["different_first_page"] or len(cover_blocks) >= 2)
    if not has_cover_page and cover_blocks:
        # Move non-cover early paragraphs into an opening section
        intro_text = " ".join(b["text"] for b in cover_blocks)
        sections.insert(
            0,
            {
                "id": "sec_0",
                "level": 1,
                "heading": "Executive Summary",
                "para_index": 0,
                "style": cover_blocks[0],
                "has_page_break_before": False,
                "sample_excerpt": intro_text[:260],
                "word_count": len(intro_text.split()),
                "has_tables": False,
                "tables": [],
                "purpose": "Opening summary section",
            },
        )
        cover_blocks = []

    def _pick(lst, fallback):
        return lst[0] if lst else fallback

    default_body = _pick(
        body_styles,
        {
            "font_name": body_font_name,
            "font_size_pt": body_font_size,
            "color_hex": "#1E293B",
            "alignment": "left",
            "line_spacing": 1.15,
            "space_after_pt": 6.0,
            "first_line_indent_in": 0.0,
        },
    )
    default_h1 = _pick(
        h1_styles,
        {
            "font_name": body_font_name,
            "font_size_pt": max(16.0, body_font_size + 6),
            "color_hex": "#0F172A",
            "bold": True,
            "alignment": "left",
            "space_before_pt": 14.0,
            "space_after_pt": 6.0,
        },
    )
    default_h2 = _pick(
        h2_styles,
        {
            "font_name": body_font_name,
            "font_size_pt": max(13.0, body_font_size + 3),
            "color_hex": "#1E3A8A",
            "bold": True,
            "alignment": "left",
            "space_before_pt": 10.0,
            "space_after_pt": 4.0,
        },
    )
    default_h3 = _pick(
        h3_styles,
        {
            "font_name": body_font_name,
            "font_size_pt": max(11.5, body_font_size + 1),
            "color_hex": "#334155",
            "bold": True,
            "alignment": "left",
            "space_before_pt": 8.0,
            "space_after_pt": 3.0,
        },
    )

    total_words = sum(len(t.split()) for t in all_body_text)
    return {
        "source_format": "docx",
        "page_layout": page_layout,
        "typography": {
            "body": default_body,
            "heading_1": default_h1,
            "heading_2": default_h2,
            "heading_3": default_h3,
            "primary_accent_hex": default_h1.get("color_hex") or "#0F172A",
            "secondary_accent_hex": default_h2.get("color_hex") or "#1E3A8A",
        },
        "header_footer": hf,
        "page_numbering": {
            "enabled": hf["footer"]["has_page_number"] or hf["header"]["has_page_number"],
            "location": "header" if hf["header"]["has_page_number"] else "footer",
            "alignment": hf["footer"]["alignment"] if hf["footer"]["has_page_number"] else "right",
            "format": "Page {PAGE} of {NUMPAGES}",
        },
        "cover_page": {
            "detected": has_cover_page,
            "blocks": cover_blocks[:12],
            "title_sample": cover_blocks[0]["text"] if cover_blocks else "",
            "has_accent_banner": False,
        },
        "sections": sections,
        "tables_summary": tables_summary,
        "visual_elements": {
            "image_count": image_count,
            "table_count": len(tables_summary),
        },
        "writing_style": {
            "tone": "Formal professional report",
            "language": "English",
            "total_words": total_words,
            "avg_section_words": round(total_words / max(1, len(sections))),
        },
        "ai_enriched": False,
    }


def analyze_pdf_template(pdf_path: Path) -> Dict[str, Any]:
    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)
    first_page = doc.load_page(0)
    rect = first_page.rect
    page_w_in = round(rect.width / 72.0, 2)
    page_h_in = round(rect.height / 72.0, 2)

    # Collect span statistics across pages
    font_size_weights: Counter = Counter()
    font_name_weights: Counter = Counter()
    body_color_weights: Counter = Counter()
    heading_color_candidates: Counter = Counter()
    x0_list: List[float] = []
    x1_list: List[float] = []
    top_bands: List[str] = []
    bottom_bands: List[str] = []
    image_count = 0
    cover_blocks: List[Dict[str, Any]] = []
    cover_accent_colors: List[str] = []

    raw_lines: List[Dict[str, Any]] = []

    try:
        for p_idx in range(page_count):
            page = doc.load_page(p_idx)
            image_count += len(page.get_images())
            ph = page.rect.height
            pw = page.rect.width

            if p_idx == 0:
                for drw in page.get_drawings():
                    fill = drw.get("fill")
                    if fill and len(fill) == 3:
                        hx = "#{:02X}{:02X}{:02X}".format(
                            int(fill[0] * 255), int(fill[1] * 255), int(fill[2] * 255)
                        )
                        if hx.upper() not in ("#FFFFFF", "#FEFEFE", "#000000"):
                            cover_accent_colors.append(hx)

            text_dict = page.get_text("dict")
            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans", [])
                    if not spans:
                        continue
                    line_text = "".join(s.get("text", "") for s in spans).strip()
                    if not line_text:
                        continue
                    bbox = line.get("bbox", [72, 72, pw - 72, 90])
                    y0, y1 = bbox[1], bbox[3]
                    x0, x1 = bbox[0], bbox[2]

                    # Detect repeating header/footer zones (skip page 0 if cover)
                    if y0 < ph * 0.085:
                        if p_idx > 0 or page_count == 1:
                            top_bands.append(line_text)
                        continue
                    if y1 > ph * 0.915:
                        if p_idx > 0 or page_count == 1:
                            bottom_bands.append(line_text)
                        continue

                    main_span = max(spans, key=lambda s: len(s.get("text", "")))
                    f_name = _normalize_pdf_font(main_span.get("font", "Calibri"))
                    f_size = round(float(main_span.get("size", 11.0)), 1)
                    flags = int(main_span.get("flags", 0))
                    is_bold = bool(flags & 16) or ("bold" in main_span.get("font", "").lower())
                    is_italic = bool(flags & 2) or ("italic" in main_span.get("font", "").lower())
                    color_hex = _int_color_to_hex(main_span.get("color"))

                    # Approximate alignment
                    center_x = (x0 + x1) / 2.0
                    if abs(center_x - pw / 2.0) < 28 and (x1 - x0) < pw * 0.65:
                        align = "center"
                    elif x0 > pw * 0.45 and x1 > pw * 0.75:
                        align = "right"
                    elif (x1 - x0) > pw * 0.68:
                        align = "justify"
                    else:
                        align = "left"

                    x0_list.append(x0)
                    x1_list.append(x1)
                    font_size_weights[f_size] += len(line_text)
                    font_name_weights[f_name] += len(line_text)
                    if len(line_text) > 35:
                        body_color_weights[color_hex] += len(line_text)
                    elif is_bold or f_size >= 13:
                        heading_color_candidates[color_hex] += 1

                    raw_lines.append(
                        {
                            "page": p_idx,
                            "text": line_text,
                            "x0": x0,
                            "y0": y0,
                            "font_name": f_name,
                            "font_size_pt": f_size,
                            "bold": is_bold,
                            "italic": is_italic,
                            "color_hex": color_hex,
                            "alignment": align,
                        }
                    )
    finally:
        doc.close()

    body_font_size = font_size_weights.most_common(1)[0][0] if font_size_weights else 11.0
    body_font_name = font_name_weights.most_common(1)[0][0] if font_name_weights else "Calibri"
    body_color = body_color_weights.most_common(1)[0][0] if body_color_weights else "#1E293B"
    primary_accent = (
        heading_color_candidates.most_common(1)[0][0]
        if heading_color_candidates
        else (cover_accent_colors[0] if cover_accent_colors else "#0F172A")
    )

    # Estimate left/right margins from 10th/90th percentile of x0/x1
    left_margin_in = round(min(x0_list) / 72.0, 2) if x0_list else 1.0
    left_margin_in = max(0.5, min(1.5, left_margin_in))
    right_margin_in = round((rect.width - max(x1_list)) / 72.0, 2) if x1_list else 1.0
    right_margin_in = max(0.5, min(1.5, right_margin_in))

    # Extract tables per page with pdfplumber
    tables_by_page: Dict[int, List[Dict[str, Any]]] = {}
    tables_summary: List[Dict[str, Any]] = []
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for p_idx, p in enumerate(pdf.pages):
                extracted = p.extract_tables() or []
                for tbl in extracted:
                    clean_rows = [
                        [(cell or "").strip().replace("\n", " ") for cell in row]
                        for row in tbl
                        if any((cell or "").strip() for cell in row)
                    ]
                    if not clean_rows:
                        continue
                    schema = {
                        "column_count": len(clean_rows[0]),
                        "row_count": len(clean_rows),
                        "headers": clean_rows[0],
                        "header_fill_hex": primary_accent if primary_accent != "#000000" else "#1E3A8A",
                        "style_name": "Grid",
                    }
                    tables_by_page.setdefault(p_idx, []).append(schema)
                    tables_summary.append(schema)
    except Exception:
        pass

    # Detect cover page on page 0
    page0_lines = [ln for ln in raw_lines if ln["page"] == 0]
    page1_plus_lines = [ln for ln in raw_lines if ln["page"] > 0]
    has_cover = False
    if page_count > 1 and page0_lines:
        avg_p0_size = sum(l["font_size_pt"] for l in page0_lines) / len(page0_lines)
        if len(page0_lines) <= 18 or avg_p0_size > body_font_size + 1.5:
            has_cover = True
            for ln in page0_lines[:12]:
                cover_blocks.append(ln)

    content_lines = page1_plus_lines if has_cover else raw_lines

    # Identify heading tiers above body font size
    larger_sizes = sorted(
        {ln["font_size_pt"] for ln in content_lines if ln["font_size_pt"] >= body_font_size + 1.5 and len(ln["text"]) <= 120},
        reverse=True,
    )
    h1_thresh = larger_sizes[0] if len(larger_sizes) >= 1 else body_font_size + 4.0
    h2_thresh = larger_sizes[1] if len(larger_sizes) >= 2 else body_font_size + 1.5

    sections: List[Dict[str, Any]] = []
    current_sec: Optional[Dict[str, Any]] = None
    seen_pages_for_tables = set()

    for ln in content_lines:
        txt = ln["text"]
        fs = ln["font_size_pt"]
        is_heading = False
        level = 0
        if len(txt) <= 120 and not txt.endswith("."):
            if fs >= h1_thresh - 0.5:
                is_heading, level = True, 1
            elif fs >= h2_thresh - 0.5 and (ln["bold"] or fs > body_font_size + 1.0):
                is_heading, level = True, 2
            elif ln["bold"] and (re.match(r"^(\d+\.)+\s+", txt) or txt.isupper() or len(txt.split()) <= 8):
                is_heading, level = True, 2 if not re.match(r"^\d+\.\d+\.\d+", txt) else 3

        if is_heading:
            current_sec = {
                "id": f"sec_{len(sections) + 1}",
                "level": level,
                "heading": txt,
                "page": ln["page"] + 1,
                "style": {
                    "font_name": ln["font_name"],
                    "font_size_pt": fs,
                    "color_hex": ln["color_hex"],
                    "bold": ln["bold"],
                    "italic": ln["italic"],
                    "alignment": ln["alignment"],
                    "space_before_pt": 12.0 if level == 1 else 8.0,
                    "space_after_pt": 5.0,
                },
                "has_page_break_before": False,
                "sample_excerpt": "",
                "word_count": 0,
                "has_tables": False,
                "tables": [],
                "purpose": "",
            }
            if ln["page"] in tables_by_page and ln["page"] not in seen_pages_for_tables:
                current_sec["has_tables"] = True
                current_sec["tables"].extend(tables_by_page[ln["page"]])
                seen_pages_for_tables.add(ln["page"])
            sections.append(current_sec)
        else:
            if current_sec is None:
                current_sec = {
                    "id": f"sec_{len(sections) + 1}",
                    "level": 1,
                    "heading": "Executive Summary",
                    "page": ln["page"] + 1,
                    "style": {
                        "font_name": body_font_name,
                        "font_size_pt": max(15.0, body_font_size + 4),
                        "color_hex": primary_accent,
                        "bold": True,
                        "italic": False,
                        "alignment": "left",
                        "space_before_pt": 12.0,
                        "space_after_pt": 5.0,
                    },
                    "has_page_break_before": False,
                    "sample_excerpt": "",
                    "word_count": 0,
                    "has_tables": False,
                    "tables": [],
                    "purpose": "",
                }
                sections.append(current_sec)
            current_sec["word_count"] += len(txt.split())
            if len(current_sec["sample_excerpt"]) < 260:
                sep = " " if current_sec["sample_excerpt"] else ""
                current_sec["sample_excerpt"] = (current_sec["sample_excerpt"] + sep + txt)[:260]
            if ln["page"] in tables_by_page and ln["page"] not in seen_pages_for_tables:
                current_sec["has_tables"] = True
                current_sec["tables"].extend(tables_by_page[ln["page"]])
                seen_pages_for_tables.add(ln["page"])

    if not sections:
        sections.append(
            {
                "id": "sec_1",
                "level": 1,
                "heading": "1. Introduction",
                "style": {
                    "font_name": body_font_name,
                    "font_size_pt": max(15.0, body_font_size + 4),
                    "color_hex": primary_accent,
                    "bold": True,
                    "alignment": "left",
                },
                "has_page_break_before": False,
                "sample_excerpt": "",
                "word_count": 200,
                "has_tables": bool(tables_summary),
                "tables": tables_summary[:1],
                "purpose": "Opening overview",
            }
        )

    # Clean repeating header/footer text (ignore pure page numbers)
    def _clean_band(items: List[str]) -> Tuple[str, bool]:
        has_num = any(re.search(r"(page\s*\d+|\b\d+\b)", it, re.I) for it in items)
        non_num = [re.sub(r"page\s*\d+(\s*of\s*\d+)?", "", it, flags=re.I).strip(" |-•") for it in items]
        non_num = [x for x in non_num if x and not x.isdigit()]
        most_common = Counter(non_num).most_common(1)[0][0] if non_num else ""
        return most_common, has_num

    hdr_text, hdr_num = _clean_band(top_bands)
    ftr_text, ftr_num = _clean_band(bottom_bands)
    total_words = sum(s["word_count"] for s in sections)

    return {
        "source_format": "pdf",
        "page_layout": {
            "page_width_in": page_w_in,
            "page_height_in": page_h_in,
            "orientation": "landscape" if page_w_in > page_h_in else "portrait",
            "margin_top_in": 0.9,
            "margin_bottom_in": 0.9,
            "margin_left_in": left_margin_in,
            "margin_right_in": right_margin_in,
            "header_distance_in": 0.45,
            "footer_distance_in": 0.45,
            "page_count": page_count,
        },
        "typography": {
            "body": {
                "font_name": body_font_name,
                "font_size_pt": body_font_size,
                "color_hex": body_color,
                "alignment": "justify" if any(l["alignment"] == "justify" for l in content_lines[:30]) else "left",
                "line_spacing": 1.15,
                "space_after_pt": 6.0,
                "first_line_indent_in": 0.0,
            },
            "heading_1": {
                "font_name": body_font_name,
                "font_size_pt": h1_thresh,
                "color_hex": primary_accent,
                "bold": True,
                "alignment": "left",
                "space_before_pt": 14.0,
                "space_after_pt": 6.0,
            },
            "heading_2": {
                "font_name": body_font_name,
                "font_size_pt": h2_thresh,
                "color_hex": primary_accent,
                "bold": True,
                "alignment": "left",
                "space_before_pt": 10.0,
                "space_after_pt": 4.0,
            },
            "heading_3": {
                "font_name": body_font_name,
                "font_size_pt": max(11.5, body_font_size + 1),
                "color_hex": "#334155",
                "bold": True,
                "alignment": "left",
                "space_before_pt": 8.0,
                "space_after_pt": 3.0,
            },
            "primary_accent_hex": primary_accent,
            "secondary_accent_hex": cover_accent_colors[1] if len(cover_accent_colors) > 1 else "#2563EB",
        },
        "header_footer": {
            "different_first_page": has_cover,
            "header": {
                "text": hdr_text,
                "has_page_number": hdr_num,
                "alignment": "right",
                "font_name": body_font_name,
                "font_size_pt": 9.0,
                "color_hex": "#64748B",
            },
            "footer": {
                "text": ftr_text,
                "has_page_number": ftr_num or True,
                "alignment": "center",
                "font_name": body_font_name,
                "font_size_pt": 9.0,
                "color_hex": "#64748B",
            },
        },
        "page_numbering": {
            "enabled": bool(ftr_num or hdr_num or page_count > 1),
            "location": "header" if hdr_num and not ftr_num else "footer",
            "alignment": "center",
            "format": "Page {PAGE} of {NUMPAGES}",
        },
        "cover_page": {
            "detected": has_cover,
            "blocks": cover_blocks,
            "title_sample": cover_blocks[0]["text"] if cover_blocks else "",
            "has_accent_banner": bool(cover_accent_colors),
            "accent_color_hex": cover_accent_colors[0] if cover_accent_colors else primary_accent,
        },
        "sections": sections,
        "tables_summary": tables_summary,
        "visual_elements": {
            "image_count": image_count,
            "table_count": len(tables_summary),
        },
        "writing_style": {
            "tone": "Formal technical / academic report",
            "language": "English",
            "total_words": total_words,
            "avg_section_words": round(total_words / max(1, len(sections))),
        },
        "ai_enriched": False,
    }
