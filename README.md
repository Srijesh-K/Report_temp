# ReportForge AI

**ReportForge AI** is a full-stack, template-aware AI report generation SaaS application. Upload any existing reference report (`PDF`, `DOCX`, or `DOC`), extract its structure, typography, margins, headers/footers, cover page, tables, and writing style, and generate brand-new reports that preserve the reference document's visual identity.

## Architecture

- **Frontend (`frontend/`)**: Next.js 15 (App Router), TypeScript, Tailwind CSS v4, Framer Motion, Lucide Icons.
- **Backend (`backend/`)**: Python FastAPI, SQLAlchemy (SQLite by default), JWT authentication, encrypted API key storage (`cryptography.Fernet`), `python-docx`, `PyMuPDF`, `pdfplumber`, `ReportLab`, and Microsoft Word COM / LibreOffice headless conversion.
- **AI Providers**: Google Gemini API (`google-genai`) and OpenAI API (`openai`), configured securely on the backend.

## Workflow

1. **Upload Reference Template**: Drag-and-drop `PDF`, `DOCX`, or `DOC` files (or reuse saved templates), inspect page count and rendered page previews.
2. **AI Template Analysis**: Extracts page dimensions, margins, typography, color palette, headers/footers, page numbering, cover page blocks, tables, and section hierarchy—with interactive confirmation before generation.
3. **Provide New Report Information**: Enter title, topic, author/student details, organization/institution, supporting documents (`PDF`, `DOCX`, `TXT`, `MD`, `CSV`), raw notes, and instructions.
4. **AI Report Generation**: Generates fresh content grounded strictly in provided inputs (never fabricating facts, references, statistics, or results; missing specifics are marked `[REVIEW NEEDED: ...]`), then builds the report using the original DOCX base or PDF layout blueprint.
5. **Preview & Edit**: Edit metadata, paragraphs, bullets, and tables; add/remove/reorder sections; regenerate individual sections with AI; inspect every rendered page and compare against the original template.
6. **Export**: Download as `.docx`, download as `.pdf`, or print directly.

## Running Locally

### 1. Backend (FastAPI)

```bash
cd backend
pip install -r requirements.txt
copy .env.example .env   # Optional: set GEMINI_API_KEY / OPENAI_API_KEY or configure in Settings UI
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## Deploying to Production (Vercel + Backend)

1. **Backend (`backend/Dockerfile` / `render.yaml`)**: Deploy the FastAPI service (which includes LibreOffice headless for DOCX/DOC → PDF conversion) on Render, Railway, or Fly.io.
2. **Frontend (Vercel)**:
   - In Vercel Dashboard → **Settings → General → Root Directory**, set it to **`frontend`** and save (Framework Preset: **Next.js**).
   - Set **`BACKEND_URL`** in Vercel Environment Variables to your deployed FastAPI URL (e.g., `https://reportforge-ai-backend.onrender.com`), then **Redeploy**.
