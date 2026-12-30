import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import List, Tuple
import pymupdf

_COM_LOCK = threading.Lock()


def find_libreoffice() -> str | None:
    for candidate in (
        shutil.which("soffice"),
        shutil.which("libreoffice"),
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ):
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def has_ms_word() -> bool:
    if os.name != "nt":
        return False
    for path in (
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files\Microsoft Office\Office15\WINWORD.EXE",
    ):
        if os.path.exists(path):
            return True
    try:
        import win32com.client  # noqa: F401
        return True
    except Exception:
        return False


def _word_convert(input_path: Path, output_path: Path, file_format: int) -> None:
    """
    Use Microsoft Word COM automation safely under a lock.
    file_format: 17 = wdFormatPDF, 16 = wdFormatDocumentDefault (.docx)
    """
    import pythoncom
    import win32com.client

    with _COM_LOCK:
        pythoncom.CoInitialize()
        word = None
        doc = None
        try:
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            doc = word.Documents.Open(
                str(input_path.resolve()),
                ReadOnly=True,
                AddToRecentFiles=False,
                ConfirmConversions=False,
            )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            doc.SaveAs2(str(output_path.resolve()), FileFormat=file_format)
        finally:
            if doc is not None:
                try:
                    doc.Close(SaveChanges=False)
                except Exception:
                    pass
            if word is not None:
                try:
                    word.Quit(SaveChanges=False)
                except Exception:
                    pass
            pythoncom.CoUninitialize()


def _libreoffice_convert(input_path: Path, output_dir: Path, target_ext: str) -> Path:
    soffice = find_libreoffice()
    if not soffice:
        raise RuntimeError("LibreOffice is not installed")
    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        soffice,
        "--headless",
        "--norestore",
        "--convert-to",
        target_ext,
        "--outdir",
        str(output_dir.resolve()),
        str(input_path.resolve()),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if res.returncode != 0:
        raise RuntimeError(f"LibreOffice conversion failed: {res.stderr or res.stdout}")
    expected = output_dir / f"{input_path.stem}.{target_ext}"
    if not expected.exists():
        raise RuntimeError("LibreOffice did not produce expected output file")
    return expected


def convert_doc_to_docx(doc_path: Path, output_docx: Path) -> Path:
    output_docx.parent.mkdir(parents=True, exist_ok=True)
    soffice = find_libreoffice()
    if soffice:
        converted = _libreoffice_convert(doc_path, output_docx.parent, "docx")
        if converted.resolve() != output_docx.resolve():
            shutil.move(str(converted), str(output_docx))
        return output_docx
    if has_ms_word():
        _word_convert(doc_path, output_docx, 16)
        return output_docx
    raise RuntimeError(
        "Cannot convert legacy .doc file because neither LibreOffice nor Microsoft Word is installed on this server."
    )


def convert_docx_to_pdf(docx_path: Path, output_pdf: Path, fallback_render_fn=None) -> Path:
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    soffice = find_libreoffice()
    if soffice:
        try:
            converted = _libreoffice_convert(docx_path, output_pdf.parent, "pdf")
            if converted.resolve() != output_pdf.resolve():
                shutil.move(str(converted), str(output_pdf))
            return output_pdf
        except Exception:
            pass
    if has_ms_word():
        try:
            _word_convert(docx_path, output_pdf, 17)
            if output_pdf.exists():
                return output_pdf
        except Exception:
            pass
    if fallback_render_fn is not None:
        fallback_render_fn(docx_path, output_pdf)
        return output_pdf
    raise RuntimeError(
        "Could not convert DOCX to PDF: neither LibreOffice nor Microsoft Word succeeded."
    )


def render_pdf_to_images(pdf_path: Path, output_dir: Path, dpi: int = 115, max_pages: int = 60) -> Tuple[int, List[Path]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    for existing in output_dir.glob("page_*.png"):
        try:
            existing.unlink()
        except Exception:
            pass

    doc = pymupdf.open(str(pdf_path))
    total_pages = len(doc)
    zoom = dpi / 72.0
    matrix = pymupdf.Matrix(zoom, zoom)
    image_paths: List[Path] = []
    try:
        for idx in range(min(total_pages, max_pages)):
            page = doc.load_page(idx)
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            out_file = output_dir / f"page_{idx + 1:03d}.png"
            pix.save(str(out_file))
            image_paths.append(out_file)
    finally:
        doc.close()

    return total_pages, image_paths
