import csv
from pathlib import Path
from typing import Dict, Any
import docx
import pymupdf


def extract_supporting_text(file_path: Path, max_chars: int = 40000) -> Dict[str, Any]:
    ext = file_path.suffix.lower()
    text = ""
    if ext in (".txt", ".md", ".json", ".log"):
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    elif ext == ".csv":
        rows = []
        with file_path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
            reader = csv.reader(f)
            for idx, row in enumerate(reader):
                rows.append(" | ".join(row))
                if idx >= 200:
                    rows.append("... (truncated)")
                    break
        text = "\n".join(rows)
    elif ext == ".pdf":
        doc = pymupdf.open(str(file_path))
        parts = []
        try:
            for page in doc:
                parts.append(page.get_text("text"))
                if sum(len(p) for p in parts) >= max_chars:
                    break
        finally:
            doc.close()
        text = "\n".join(parts)
    elif ext == ".docx":
        document = docx.Document(str(file_path))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        for tbl in document.tables:
            for row in tbl.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        text = "\n".join(parts)
    else:
        text = file_path.read_text(encoding="utf-8", errors="ignore")

    cleaned = text.strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "\n... [truncated]"

    return {
        "filename": file_path.name,
        "chars": len(cleaned),
        "text": cleaned,
    }
