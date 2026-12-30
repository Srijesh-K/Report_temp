import json
import shutil
from pathlib import Path
from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import get_current_user, log_activity
from app.config import PREVIEWS_DIR, TEMPLATES_DIR
from app.database import SessionLocal, get_db
from app.models import Template, User
from app.schemas import TemplateConfirmRequest, TemplateOut
from app.services.ai_service import (
    AIConfigurationError,
    enrich_template_analysis,
    resolve_ai_credentials,
)
from app.services.analyzer import analyze_docx_template, analyze_pdf_template
from app.services.converter import (
    convert_doc_to_docx,
    convert_docx_to_pdf,
    render_pdf_to_images,
)
from app.services.generator import render_docx_to_pdf_reportlab

router = APIRouter(prefix="/api/templates", tags=["templates"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}


def _to_template_out(t: Template) -> TemplateOut:
    images = json.loads(t.preview_images_json or "[]")
    preview_urls = [f"/api/templates/{t.id}/pages/{i + 1}" for i in range(len(images))]
    return TemplateOut(
        id=t.id,
        name=t.name,
        original_filename=t.original_filename,
        file_format=t.file_format,
        file_size=t.file_size,
        page_count=t.page_count,
        preview_urls=preview_urls,
        analysis_status=t.analysis_status,
        analysis_progress=t.analysis_progress,
        analysis_message=t.analysis_message,
        analysis=json.loads(t.analysis_json or "{}"),
        is_confirmed=t.is_confirmed,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


def _run_analysis_job(template_id: str, user_id: str) -> None:
    db = SessionLocal()
    try:
        tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == user_id).first()
        if not tpl:
            return
        tpl.analysis_status = "analyzing"
        tpl.analysis_progress = 20
        tpl.analysis_message = "Extracting layout, fonts, margins, headers, and hierarchy..."
        db.commit()

        if tpl.file_format == "pdf":
            analysis = analyze_pdf_template(Path(tpl.file_path))
        else:
            docx_path = Path(tpl.working_docx_path or tpl.file_path)
            analysis = analyze_docx_template(docx_path, tpl.page_count)

        tpl.analysis_progress = 65
        tpl.analysis_message = "Running AI semantic structure & writing-style analysis..."
        db.commit()

        try:
            provider, model, api_key = resolve_ai_credentials(db, user_id)
            analysis = enrich_template_analysis(analysis, provider, model, api_key)
            tpl.analysis_message = "AI template analysis complete. Please review and confirm the structure."
        except AIConfigurationError as cfg_err:
            analysis["ai_note"] = str(cfg_err)
            tpl.analysis_message = (
                "Structural extraction complete. Add a Gemini or OpenAI API key in Settings to enable AI semantic enrichment & generation."
            )
        except Exception as ai_err:
            analysis["ai_note"] = f"AI enrichment skipped: {ai_err}"
            tpl.analysis_message = "Structural extraction complete (AI semantic enrichment encountered an issue)."

        tpl.analysis_json = json.dumps(analysis)
        tpl.analysis_status = "analyzed"
        tpl.analysis_progress = 100
        db.commit()

        log_activity(
            db,
            user_id,
            "template_analyzed",
            "template",
            tpl.id,
            f"Analyzed template: {tpl.name}",
            f"{len(analysis.get('sections', []))} sections detected across {tpl.page_count} page(s)",
        )
    except Exception as exc:
        tpl = db.query(Template).filter(Template.id == template_id).first()
        if tpl:
            tpl.analysis_status = "failed"
            tpl.analysis_progress = 0
            tpl.analysis_message = f"Analysis failed: {exc}"
            db.commit()
    finally:
        db.close()


def _process_uploaded_template_job(template_id: str, user_id: str, ext: str) -> None:
    db = SessionLocal()
    try:
        tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == user_id).first()
        if not tpl:
            return
        tpl_dir = TEMPLATES_DIR / tpl.id
        orig_path = Path(tpl.file_path)

        tpl.analysis_progress = 30
        tpl.analysis_message = "Converting document and rendering page previews..."
        db.commit()

        if ext == ".doc":
            working_docx = tpl_dir / "converted.docx"
            convert_doc_to_docx(orig_path, working_docx)
            tpl.working_docx_path = str(working_docx)
            preview_pdf = tpl_dir / "preview.pdf"
            convert_docx_to_pdf(working_docx, preview_pdf, fallback_render_fn=render_docx_to_pdf_reportlab)
            tpl.preview_pdf_path = str(preview_pdf)
        elif ext == ".docx":
            tpl.working_docx_path = str(orig_path)
            preview_pdf = tpl_dir / "preview.pdf"
            convert_docx_to_pdf(orig_path, preview_pdf, fallback_render_fn=render_docx_to_pdf_reportlab)
            tpl.preview_pdf_path = str(preview_pdf)
        else:
            tpl.preview_pdf_path = str(orig_path)

        tpl.analysis_progress = 75
        tpl.analysis_message = "Generating page preview images..."
        db.commit()

        preview_dir = PREVIEWS_DIR / "templates" / tpl.id
        page_count, img_paths = render_pdf_to_images(Path(tpl.preview_pdf_path), preview_dir)
        tpl.page_count = page_count
        tpl.preview_images_json = json.dumps([str(p) for p in img_paths])
        tpl.analysis_status = "pending"
        tpl.analysis_progress = 100
        tpl.analysis_message = "Uploaded and ready to analyze"
        db.commit()

        log_activity(
            db,
            user_id,
            "template_uploaded",
            "template",
            tpl.id,
            f"Uploaded template: {tpl.name}",
            f"{tpl.file_format.upper()} • {tpl.page_count} page(s)",
        )
    except Exception as exc:
        tpl = db.query(Template).filter(Template.id == template_id).first()
        if tpl:
            tpl.analysis_status = "failed"
            tpl.analysis_progress = 0
            tpl.analysis_message = f"Failed to process uploaded document: {exc}"
            db.commit()
    finally:
        db.close()


@router.post("/upload", response_model=TemplateOut)
async def upload_template(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = file.filename or "template.pdf"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file format. Please upload PDF, DOCX, or DOC.")

    tpl = Template(
        user_id=current_user.id,
        name=Path(filename).stem,
        original_filename=filename,
        file_format=ext.lstrip("."),
        file_path="",
        analysis_status="processing",
        analysis_progress=10,
        analysis_message="File uploaded. Preparing page previews...",
    )
    db.add(tpl)
    db.flush()

    tpl_dir = TEMPLATES_DIR / tpl.id
    tpl_dir.mkdir(parents=True, exist_ok=True)
    orig_path = tpl_dir / f"original{ext}"

    content_bytes = await file.read()
    if not content_bytes:
        shutil.rmtree(tpl_dir, ignore_errors=True)
        db.rollback()
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    orig_path.write_bytes(content_bytes)

    tpl.file_path = str(orig_path)
    tpl.file_size = len(content_bytes)
    db.commit()
    db.refresh(tpl)

    background_tasks.add_task(_process_uploaded_template_job, tpl.id, current_user.id, ext)
    return _to_template_out(tpl)


@router.get("", response_model=List[TemplateOut])
def list_templates(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Template)
        .filter(Template.user_id == current_user.id)
        .order_by(Template.updated_at.desc())
        .all()
    )
    return [_to_template_out(r) for r in rows]


@router.get("/{template_id}", response_model=TemplateOut)
def get_template(
    template_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == current_user.id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    return _to_template_out(tpl)


@router.get("/{template_id}/pages/{page_num}")
def get_template_page_image(
    template_id: str,
    page_num: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == current_user.id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    images = json.loads(tpl.preview_images_json or "[]")
    if page_num < 1 or page_num > len(images):
        raise HTTPException(status_code=404, detail="Preview page not found")
    raw_img = images[page_num - 1]
    img_path = Path(raw_img) if raw_img else None
    if not img_path or not img_path.is_file():
        raise HTTPException(status_code=404, detail="Preview file missing")
    return FileResponse(str(img_path), media_type="image/png")


@router.post("/{template_id}/analyze", response_model=TemplateOut)
def analyze_template(
    template_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == current_user.id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")

    tpl.analysis_status = "analyzing"
    tpl.analysis_progress = 10
    tpl.analysis_message = "Starting template analysis..."
    db.commit()
    db.refresh(tpl)

    background_tasks.add_task(_run_analysis_job, tpl.id, current_user.id)
    return _to_template_out(tpl)


@router.post("/{template_id}/confirm", response_model=TemplateOut)
def confirm_template(
    template_id: str,
    payload: TemplateConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == current_user.id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")

    if payload.name and payload.name.strip():
        tpl.name = payload.name.strip()
    if payload.analysis is not None:
        tpl.analysis_json = json.dumps(payload.analysis)
    tpl.is_confirmed = True
    tpl.analysis_status = "confirmed"
    tpl.analysis_message = "Template structure confirmed and saved"
    db.commit()
    db.refresh(tpl)

    log_activity(
        db,
        current_user.id,
        "template_confirmed",
        "template",
        tpl.id,
        f"Confirmed template: {tpl.name}",
        "Saved reusable template blueprint",
    )
    return _to_template_out(tpl)


@router.delete("/{template_id}")
def delete_template(
    template_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == current_user.id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")

    name = tpl.name
    shutil.rmtree(TEMPLATES_DIR / tpl.id, ignore_errors=True)
    shutil.rmtree(PREVIEWS_DIR / "templates" / tpl.id, ignore_errors=True)
    db.delete(tpl)
    db.commit()

    log_activity(
        db,
        current_user.id,
        "template_deleted",
        "template",
        template_id,
        f"Deleted template: {name}",
        "Removed uploaded file and preview assets",
    )
    return {"ok": True}
