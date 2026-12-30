import json
import shutil
from pathlib import Path
from typing import Any, Dict, List
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import get_current_user, log_activity
from app.config import PREVIEWS_DIR, REPORTS_DIR, SUPPORTING_DIR
from app.database import SessionLocal, get_db
from app.models import Report, Template, User
from app.schemas import ReportContentUpdate, ReportOut, SectionRegenerateRequest
from app.services.ai_service import (
    AIConfigurationError,
    generate_report_content,
    regenerate_section_content,
    resolve_ai_credentials,
)
from app.services.converter import convert_docx_to_pdf, render_pdf_to_images
from app.services.generator import build_report_docx, render_docx_to_pdf_reportlab
from app.services.supporting import extract_supporting_text

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _to_report_out(r: Report) -> ReportOut:
    images = json.loads(r.preview_images_json or "[]")
    preview_urls = [f"/api/reports/{r.id}/pages/{i + 1}" for i in range(len(images))]
    supporting = json.loads(r.supporting_files_json or "[]")
    safe_supporting = [
        {"filename": s.get("filename", ""), "size": s.get("size", 0), "chars": s.get("chars", 0)}
        for s in supporting
    ]
    return ReportOut(
        id=r.id,
        template_id=r.template_id,
        template_name=r.template_name,
        title=r.title,
        topic=r.topic,
        author_details=r.author_details,
        organization_details=r.organization_details,
        raw_notes=r.raw_notes,
        additional_instructions=r.additional_instructions,
        supporting_files=safe_supporting,
        status=r.status,
        progress=r.progress,
        progress_stage=r.progress_stage,
        error_message=r.error_message,
        content=json.loads(r.content_json or "{}"),
        preview_urls=preview_urls,
        page_count=r.page_count,
        has_docx=bool(r.output_docx_path and Path(r.output_docx_path).exists()),
        has_pdf=bool(r.output_pdf_path and Path(r.output_pdf_path).exists()),
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


def _render_report_artifacts(report: Report, template: Template | None, content: Dict[str, Any]) -> None:
    report_dir = REPORTS_DIR / report.id
    report_dir.mkdir(parents=True, exist_ok=True)
    docx_out = report_dir / "report.docx"
    pdf_out = report_dir / "report.pdf"
    preview_dir = PREVIEWS_DIR / "reports" / report.id

    analysis = json.loads(template.analysis_json or "{}") if template else {"source_format": "pdf", "sections": []}
    tpl_format = template.file_format if template else "pdf"
    base_docx = Path(template.working_docx_path) if template and template.working_docx_path else None

    build_report_docx(
        template_format=tpl_format,
        base_docx_path=base_docx,
        output_docx_path=docx_out,
        analysis=analysis,
        content=content,
    )
    convert_docx_to_pdf(docx_out, pdf_out, fallback_render_fn=render_docx_to_pdf_reportlab)
    page_count, img_paths = render_pdf_to_images(pdf_out, preview_dir)

    report.output_docx_path = str(docx_out)
    report.output_pdf_path = str(pdf_out)
    report.page_count = page_count
    report.preview_images_json = json.dumps([str(p) for p in img_paths])


def _run_generation_job(report_id: str, user_id: str) -> None:
    db = SessionLocal()
    try:
        report = db.query(Report).filter(Report.id == report_id, Report.user_id == user_id).first()
        if not report:
            return
        template = db.query(Template).filter(Template.id == report.template_id).first()
        if not template:
            report.status = "failed"
            report.error_message = "Associated template no longer exists."
            db.commit()
            return

        report.status = "generating"
        report.progress = 20
        report.progress_stage = "Reading supporting materials and template blueprint..."
        db.commit()

        supporting_meta = json.loads(report.supporting_files_json or "[]")
        supporting_texts = []
        for item in supporting_meta:
            p = Path(item.get("path", ""))
            if p.exists():
                supporting_texts.append(extract_supporting_text(p))

        report.progress = 45
        report.progress_stage = "Generating template-aligned report content with AI..."
        db.commit()

        provider, model, api_key = resolve_ai_credentials(db, user_id)
        analysis = json.loads(template.analysis_json or "{}")
        content = generate_report_content(
            template_analysis=analysis,
            report_inputs={
                "title": report.title,
                "topic": report.topic,
                "author_details": report.author_details,
                "organization_details": report.organization_details,
                "raw_notes": report.raw_notes,
                "additional_instructions": report.additional_instructions,
            },
            supporting_texts=supporting_texts,
            provider=provider,
            model=model,
            api_key=api_key,
        )

        report.content_json = json.dumps(content)
        report.progress = 75
        report.progress_stage = "Preserving template formatting and building DOCX..."
        db.commit()

        _render_report_artifacts(report, template, content)

        report.progress = 100
        report.progress_stage = "Report ready for preview, editing, and export"
        report.status = "ready"
        db.commit()

        log_activity(
            db,
            user_id,
            "report_generated",
            "report",
            report.id,
            f"Generated report: {report.title}",
            f"Template: {report.template_name} • {report.page_count} page(s)",
        )
    except Exception as exc:
        report = db.query(Report).filter(Report.id == report_id).first()
        if report:
            report.status = "failed"
            report.error_message = str(exc)
            report.progress_stage = "Generation failed"
            db.commit()
    finally:
        db.close()


@router.post("/generate", response_model=ReportOut)
async def create_and_generate_report(
    background_tasks: BackgroundTasks,
    template_id: str = Form(...),
    title: str = Form(...),
    topic: str = Form(""),
    author_details: str = Form(""),
    organization_details: str = Form(""),
    raw_notes: str = Form(""),
    additional_instructions: str = Form(""),
    supporting_files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tpl = db.query(Template).filter(Template.id == template_id, Template.user_id == current_user.id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Selected template not found")

    if tpl.analysis_status not in ("analyzed", "confirmed"):
        raise HTTPException(status_code=400, detail="Please analyze the template before generating a report")

    try:
        resolve_ai_credentials(db, current_user.id)
    except AIConfigurationError as cfg_err:
        raise HTTPException(status_code=400, detail=str(cfg_err))

    report = Report(
        user_id=current_user.id,
        template_id=tpl.id,
        template_name=tpl.name,
        title=title.strip(),
        topic=topic.strip(),
        author_details=author_details.strip(),
        organization_details=organization_details.strip(),
        raw_notes=raw_notes.strip(),
        additional_instructions=additional_instructions.strip(),
        status="generating",
        progress=10,
        progress_stage="Queued for generation...",
    )
    db.add(report)
    db.flush()

    sup_dir = SUPPORTING_DIR / report.id
    sup_dir.mkdir(parents=True, exist_ok=True)
    saved_supporting = []
    for idx, uf in enumerate(supporting_files):
        if not uf.filename:
            continue
        raw = await uf.read()
        if not raw:
            continue
        safe_name = Path(uf.filename).name
        dest = sup_dir / f"{idx + 1}_{safe_name}"
        dest.write_bytes(raw)
        extracted = extract_supporting_text(dest, max_chars=2000)
        saved_supporting.append(
            {
                "filename": safe_name,
                "size": len(raw),
                "chars": extracted["chars"],
                "path": str(dest),
            }
        )

    report.supporting_files_json = json.dumps(saved_supporting)
    db.commit()
    db.refresh(report)

    background_tasks.add_task(_run_generation_job, report.id, current_user.id)
    return _to_report_out(report)


@router.get("", response_model=List[ReportOut])
def list_reports(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Report)
        .filter(Report.user_id == current_user.id)
        .order_by(Report.updated_at.desc())
        .all()
    )
    return [_to_report_out(r) for r in rows]


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return _to_report_out(report)


@router.put("/{report_id}", response_model=ReportOut)
def update_report_content(
    report_id: str,
    payload: ReportContentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    content = json.loads(report.content_json or "{}")
    if payload.title is not None:
        report.title = payload.title.strip() or report.title
        content["title"] = report.title
    if payload.subtitle is not None:
        content["subtitle"] = payload.subtitle
    if payload.author_details is not None:
        report.author_details = payload.author_details
        content["author_details"] = payload.author_details
    if payload.organization_details is not None:
        report.organization_details = payload.organization_details
        content["organization_details"] = payload.organization_details
    if payload.date_text is not None:
        content["date_text"] = payload.date_text
    if payload.missing_info_requests is not None:
        content["missing_info_requests"] = payload.missing_info_requests

    content["sections"] = payload.sections
    report.content_json = json.dumps(content)

    template = db.query(Template).filter(Template.id == report.template_id).first() if report.template_id else None
    _render_report_artifacts(report, template, content)
    db.commit()
    db.refresh(report)

    log_activity(
        db,
        current_user.id,
        "report_edited",
        "report",
        report.id,
        f"Edited report: {report.title}",
        f"Updated sections and rebuilt {report.page_count} page(s)",
    )
    return _to_report_out(report)


@router.post("/{report_id}/regenerate-section", response_model=ReportOut)
def regenerate_section(
    report_id: str,
    payload: SectionRegenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    try:
        provider, model, api_key = resolve_ai_credentials(db, current_user.id)
    except AIConfigurationError as cfg_err:
        raise HTTPException(status_code=400, detail=str(cfg_err))

    content = json.loads(report.content_json or "{}")
    sections = content.get("sections", [])
    target_idx = next((i for i, s in enumerate(sections) if s.get("id") == payload.section_id), None)
    if target_idx is None:
        raise HTTPException(status_code=404, detail="Section not found")

    template = db.query(Template).filter(Template.id == report.template_id).first() if report.template_id else None
    analysis = json.loads(template.analysis_json or "{}") if template else {}

    supporting_meta = json.loads(report.supporting_files_json or "[]")
    supporting_texts = []
    for item in supporting_meta:
        p = Path(item.get("path", ""))
        if p.exists():
            supporting_texts.append(extract_supporting_text(p))

    updated_sec = regenerate_section_content(
        section=sections[target_idx],
        template_analysis=analysis,
        report_context={
            "title": report.title,
            "topic": report.topic,
            "raw_notes": report.raw_notes,
        },
        supporting_texts=supporting_texts,
        user_instructions=payload.instructions,
        provider=provider,
        model=model,
        api_key=api_key,
    )
    sections[target_idx] = updated_sec
    content["sections"] = sections
    report.content_json = json.dumps(content)

    _render_report_artifacts(report, template, content)
    db.commit()
    db.refresh(report)

    log_activity(
        db,
        current_user.id,
        "section_regenerated",
        "report",
        report.id,
        f"Regenerated section in {report.title}",
        f"Section: {updated_sec.get('heading', '')}",
    )
    return _to_report_out(report)


@router.get("/{report_id}/pages/{page_num}")
def get_report_page_image(
    report_id: str,
    page_num: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    images = json.loads(report.preview_images_json or "[]")
    if page_num < 1 or page_num > len(images):
        raise HTTPException(status_code=404, detail="Page preview not found")
    raw_img = images[page_num - 1]
    img_path = Path(raw_img) if raw_img else None
    if not img_path or not img_path.is_file():
        raise HTTPException(status_code=404, detail="Page preview missing")
    return FileResponse(str(img_path), media_type="image/png")


@router.get("/{report_id}/download/{fmt}")
def download_report(
    report_id: str,
    fmt: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    fmt_clean = fmt.lower()
    if fmt_clean not in ("docx", "pdf"):
        raise HTTPException(status_code=400, detail="Unsupported export format")

    raw_path = report.output_docx_path if fmt_clean == "docx" else report.output_pdf_path
    file_path = Path(raw_path) if raw_path else None
    if not file_path or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=report.error_message or f"{fmt_clean.upper()} file has not been generated yet",
        )

    safe_title = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in report.title).strip() or "report"
    media_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if fmt_clean == "docx"
        else "application/pdf"
    )
    log_activity(
        db,
        current_user.id,
        "report_exported",
        "report",
        report.id,
        f"Exported {fmt_clean.upper()}: {report.title}",
        f"Downloaded {safe_title}.{fmt_clean}",
    )
    return FileResponse(str(file_path), media_type=media_type, filename=f"{safe_title}.{fmt_clean}")


@router.delete("/{report_id}")
def delete_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    title = report.title
    shutil.rmtree(REPORTS_DIR / report.id, ignore_errors=True)
    shutil.rmtree(SUPPORTING_DIR / report.id, ignore_errors=True)
    shutil.rmtree(PREVIEWS_DIR / "reports" / report.id, ignore_errors=True)
    db.delete(report)
    db.commit()

    log_activity(
        db,
        current_user.id,
        "report_deleted",
        "report",
        report_id,
        f"Deleted report: {title}",
        "Removed generated documents and supporting files",
    )
    return {"ok": True}
