from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.database import Base, engine
from app.routers import auth, dashboard, reports, settings, templates

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ReportForge AI API",
    description="Template-aware AI report generation backend",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(templates.router)
app.include_router(reports.router)
app.include_router(dashboard.router)
app.include_router(settings.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ReportForge AI"}
