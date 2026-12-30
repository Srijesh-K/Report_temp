from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class UserRegister(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    organization: str = Field(default="", max_length=255)


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    organization: str
    created_at: datetime

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class TemplateConfirmRequest(BaseModel):
    name: Optional[str] = None
    analysis: Optional[Dict[str, Any]] = None


class TemplateOut(BaseModel):
    id: str
    name: str
    original_filename: str
    file_format: str
    file_size: int
    page_count: int
    preview_urls: List[str]
    analysis_status: str
    analysis_progress: int
    analysis_message: str
    analysis: Dict[str, Any]
    is_confirmed: bool
    created_at: datetime
    updated_at: datetime


class ReportTable(BaseModel):
    caption: str = ""
    headers: List[str] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)


class ReportSection(BaseModel):
    id: str
    level: int = 1
    heading: str
    paragraphs: List[str] = Field(default_factory=list)
    bullets: List[str] = Field(default_factory=list)
    tables: List[ReportTable] = Field(default_factory=list)
    page_break_before: bool = False
    review_flags: List[str] = Field(default_factory=list)


class ReportContentUpdate(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    author_details: Optional[str] = None
    organization_details: Optional[str] = None
    date_text: Optional[str] = None
    sections: List[Dict[str, Any]]
    missing_info_requests: Optional[List[str]] = None


class SectionRegenerateRequest(BaseModel):
    section_id: str
    instructions: str = ""


class ReportOut(BaseModel):
    id: str
    template_id: Optional[str]
    template_name: str
    title: str
    topic: str
    author_details: str
    organization_details: str
    raw_notes: str
    additional_instructions: str
    supporting_files: List[Dict[str, Any]]
    status: str
    progress: int
    progress_stage: str
    error_message: str
    content: Dict[str, Any]
    preview_urls: List[str]
    page_count: int
    has_docx: bool
    has_pdf: bool
    created_at: datetime
    updated_at: datetime


class SettingsOut(BaseModel):
    ai_provider: str
    gemini_model: str
    openai_model: str
    has_gemini_key: bool
    has_openai_key: bool
    gemini_key_masked: str
    openai_key_masked: str
    using_env_gemini_fallback: bool
    using_env_openai_fallback: bool


class SettingsUpdate(BaseModel):
    ai_provider: Optional[str] = None
    gemini_model: Optional[str] = None
    openai_model: Optional[str] = None
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    clear_gemini_key: bool = False
    clear_openai_key: bool = False


class ActivityOut(BaseModel):
    id: str
    action_type: str
    entity_type: str
    entity_id: str
    title: str
    details: str
    created_at: datetime
