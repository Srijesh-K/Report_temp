import json
import shutil
import tempfile
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from fastapi.testclient import TestClient

from app.main import app
from app.services.analyzer import analyze_docx_template, analyze_pdf_template
from app.services.converter import convert_docx_to_pdf, render_pdf_to_images
from app.services.generator import build_report_docx, render_docx_to_pdf_reportlab


def create_sample_docx(path: Path) -> None:
    doc = docx.Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.85)
    sec.bottom_margin = Inches(0.85)
    sec.left_margin = Inches(0.95)
    sec.right_margin = Inches(0.95)
    sec.different_first_page_header_footer = True

    hdr = sec.header.paragraphs[0]
    hr = hdr.add_run("Reference Annual Engineering Report")
    hr.font.name = "Calibri"
    hr.font.size = Pt(9)

    ftr = sec.footer.paragraphs[0]
    fr = ftr.add_run("Confidential • Page 1")
    fr.font.size = Pt(9)

    # Cover page
    t = doc.add_paragraph()
    tr = t.add_run("Reference Cloud Modernization Blueprint")
    tr.bold = True
    tr.font.size = Pt(24)
    tr.font.color.rgb = RGBColor(15, 23, 42)

    sub = doc.add_paragraph()
    sr = sub.add_run("Prepared by Reference Architecture Group")
    sr.font.size = Pt(13)

    doc.add_page_break()

    h1 = doc.add_paragraph(style="Heading 1")
    r1 = h1.add_run("1. Executive Summary")
    r1.font.color.rgb = RGBColor(30, 58, 138)
    doc.add_paragraph("Original template summary text describing reference methodology.")

    h2 = doc.add_paragraph(style="Heading 2")
    h2.add_run("1.1 Key Metrics Overview")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.rows[0].cells[0].text = "Metric"
    tbl.rows[0].cells[1].text = "Value"
    tbl.rows[1].cells[0].text = "Latency"
    tbl.rows[1].cells[1].text = "12ms"

    h1b = doc.add_paragraph(style="Heading 1")
    h1b.add_run("2. Conclusion & Next Steps")
    doc.add_paragraph("Original concluding remarks.")

    doc.save(str(path))


def run_tests() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="rf_test_"))
    try:
        sample_docx = tmp_dir / "ref_template.docx"
        sample_pdf = tmp_dir / "ref_template.pdf"
        create_sample_docx(sample_docx)

        # Test DOCX -> PDF conversion (MS Word COM / fallback)
        convert_docx_to_pdf(sample_docx, sample_pdf, fallback_render_fn=render_docx_to_pdf_reportlab)
        assert sample_pdf.exists() and sample_pdf.stat().st_size > 1000, "Sample PDF not created"

        # Test analyzer on both DOCX and PDF
        docx_analysis = analyze_docx_template(sample_docx, page_count=2)
        assert len(docx_analysis["sections"]) >= 2, f"Expected >=2 DOCX sections, got {docx_analysis['sections']}"
        assert docx_analysis["cover_page"]["detected"] is True, "DOCX cover page not detected"

        pdf_analysis = analyze_pdf_template(sample_pdf)
        assert pdf_analysis["page_layout"]["page_count"] >= 2, "PDF page count mismatch"
        assert len(pdf_analysis["sections"]) >= 1, "PDF sections missing"

        # Test template-aware document generation for BOTH DOCX-base and PDF-blueprint
        sample_content = {
            "title": "AI Observability Rollout Report",
            "subtitle": "Telemetry & Tracing Architecture",
            "author_details": "Srijesh Sharma",
            "organization_details": "Acme Systems",
            "date_text": "December 2026",
            "missing_info_requests": ["Production p99 baseline latency"],
            "sections": [
                {
                    "id": "sec_1",
                    "level": 1,
                    "heading": "1. Executive Summary",
                    "paragraphs": [
                        "This report outlines the rollout of distributed tracing. Baseline p99 metric is [REVIEW NEEDED: Provide measured baseline p99]."
                    ],
                    "bullets": ["Unified OpenTelemetry collector", "Trace sampling pipeline"],
                    "tables": [
                        {
                            "caption": "Table 1: Rollout Phases",
                            "headers": ["Phase", "Target"],
                            "rows": [["Phase 1", "Staging"], ["Phase 2", "Production"]],
                        }
                    ],
                    "page_break_before": False,
                    "review_flags": ["Missing p99 baseline"],
                },
                {
                    "id": "sec_2",
                    "level": 1,
                    "heading": "2. Conclusion & Next Steps",
                    "paragraphs": ["Proceed with staging validation prior to full rollout."],
                    "bullets": [],
                    "tables": [],
                    "page_break_before": False,
                    "review_flags": [],
                },
            ],
        }

        out_docx_from_docx = tmp_dir / "gen_from_docx.docx"
        build_report_docx("docx", sample_docx, out_docx_from_docx, docx_analysis, sample_content)
        reloaded = docx.Document(str(out_docx_from_docx))
        full_text = "\n".join(p.text for p in reloaded.paragraphs)
        assert "AI Observability Rollout Report" in full_text
        assert "Original template summary text" not in full_text
        assert len(reloaded.tables) >= 1

        out_pdf_from_docx = tmp_dir / "gen_from_docx.pdf"
        convert_docx_to_pdf(out_docx_from_docx, out_pdf_from_docx, fallback_render_fn=render_docx_to_pdf_reportlab)
        pages_cnt, imgs = render_pdf_to_images(out_pdf_from_docx, tmp_dir / "previews_docx")
        assert pages_cnt >= 2 and len(imgs) == pages_cnt

        out_docx_from_pdf = tmp_dir / "gen_from_pdf.docx"
        build_report_docx("pdf", None, out_docx_from_pdf, pdf_analysis, sample_content)
        assert out_docx_from_pdf.exists() and out_docx_from_pdf.stat().st_size > 2000

        # Test FastAPI endpoints via TestClient
        client = TestClient(app)
        reg = client.post(
            "/api/auth/register",
            json={
                "email": "e2e_test_user@example.com",
                "password": "Password123!",
                "full_name": "E2E Tester",
                "organization": "Test Org",
            },
        )
        if reg.status_code == 409:
            reg = client.post(
                "/api/auth/login",
                json={"email": "e2e_test_user@example.com", "password": "Password123!"},
            )
        assert reg.status_code in (200, 201), reg.text
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Settings mask check
        st_res = client.put(
            "/api/settings",
            headers=headers,
            json={"ai_provider": "gemini", "gemini_api_key": "AIzaSyTestSecret123456"},
        )
        assert st_res.status_code == 200
        assert "AIzaSyTestSecret123456" not in st_res.text
        assert st_res.json()["has_gemini_key"] is True
        client.put("/api/settings", headers=headers, json={"clear_gemini_key": True})

        # Upload & confirm template via API
        with sample_docx.open("rb") as f:
            up_res = client.post(
                "/api/templates/upload",
                headers=headers,
                files={"file": ("ref_template.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            )
        assert up_res.status_code == 200, up_res.text
        tpl_id = up_res.json()["id"]
        tpl_state = client.get(f"/api/templates/{tpl_id}", headers=headers)
        assert tpl_state.status_code == 200
        assert tpl_state.json()["page_count"] >= 2
        assert tpl_state.json()["analysis_status"] == "pending"

        # Fetch rendered page image
        pg_res = client.get(f"/api/templates/{tpl_id}/pages/1", headers=headers)
        assert pg_res.status_code == 200 and pg_res.headers["content-type"] == "image/png"

        # Confirm structure
        conf_res = client.post(
            f"/api/templates/{tpl_id}/confirm",
            headers=headers,
            json={"name": "Confirmed Ref", "analysis": docx_analysis},
        )
        assert conf_res.status_code == 200 and conf_res.json()["is_confirmed"] is True

        # Dashboard overview & activity
        ov = client.get("/api/dashboard/overview", headers=headers)
        assert ov.status_code == 200 and ov.json()["stats"]["total_templates"] >= 1

        # Verify downloading a report with empty output_pdf_path returns 404 (not 500)
        from app.database import SessionLocal
        from app.models import Report
        db = SessionLocal()
        try:
            me = client.get("/api/auth/me", headers=headers).json()
            failed_rep = Report(
                user_id=me["id"],
                template_id=tpl_id,
                template_name="Confirmed Ref",
                title="Failed Report Check",
                status="failed",
                error_message="Test error",
            )
            db.add(failed_rep)
            db.commit()
            db.refresh(failed_rep)
            dl_fail = client.get(f"/api/reports/{failed_rep.id}/download/pdf", headers=headers)
            assert dl_fail.status_code == 404, f"Expected 404, got {dl_fail.status_code}"
            client.delete(f"/api/reports/{failed_rep.id}", headers=headers)
        finally:
            db.close()

        # Clean up test template
        del_res = client.delete(f"/api/templates/{tpl_id}", headers=headers)
        assert del_res.status_code == 200

        print("ALL E2E PIPELINE CHECKS PASSED")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    run_tests()
