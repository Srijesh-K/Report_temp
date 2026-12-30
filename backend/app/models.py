import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    organization = Column(String(255), default="", nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    settings = relationship("UserSettings", back_populates="user", uselist=False, cascade="all, delete-orphan")
    templates = relationship("Template", back_populates="user", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="user", cascade="all, delete-orphan")
    activities = relationship("ActivityLog", back_populates="user", cascade="all, delete-orphan")


class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    ai_provider = Column(String(32), default="gemini", nullable=False)
    gemini_model = Column(String(128), default="gemini-3.5-flash", nullable=False)
    openai_model = Column(String(128), default="gpt-4o-mini", nullable=False)
    encrypted_gemini_key = Column(Text, default="", nullable=False)
    encrypted_openai_key = Column(Text, default="", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="settings")


class Template(Base):
    __tablename__ = "templates"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_format = Column(String(16), nullable=False)  # pdf, docx, doc
    file_path = Column(Text, nullable=False)
    working_docx_path = Column(Text, default="", nullable=False)
    preview_pdf_path = Column(Text, default="", nullable=False)
    file_size = Column(Integer, default=0, nullable=False)
    page_count = Column(Integer, default=1, nullable=False)
    preview_images_json = Column(Text, default="[]", nullable=False)
    analysis_status = Column(String(32), default="pending", nullable=False)
    analysis_progress = Column(Integer, default=0, nullable=False)
    analysis_message = Column(String(512), default="Uploaded and ready for analysis", nullable=False)
    analysis_json = Column(Text, default="{}", nullable=False)
    is_confirmed = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="templates")
    reports = relationship("Report", back_populates="template")


class Report(Base):
    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    template_id = Column(String(36), ForeignKey("templates.id", ondelete="SET NULL"), nullable=True)
    template_name = Column(String(255), default="", nullable=False)
    title = Column(String(512), nullable=False)
    topic = Column(String(512), default="", nullable=False)
    author_details = Column(Text, default="", nullable=False)
    organization_details = Column(Text, default="", nullable=False)
    raw_notes = Column(Text, default="", nullable=False)
    additional_instructions = Column(Text, default="", nullable=False)
    supporting_files_json = Column(Text, default="[]", nullable=False)
    status = Column(String(32), default="queued", nullable=False)  # queued, generating, ready, failed
    progress = Column(Integer, default=0, nullable=False)
    progress_stage = Column(String(512), default="Initializing...", nullable=False)
    error_message = Column(Text, default="", nullable=False)
    content_json = Column(Text, default="{}", nullable=False)
    output_docx_path = Column(Text, default="", nullable=False)
    output_pdf_path = Column(Text, default="", nullable=False)
    preview_images_json = Column(Text, default="[]", nullable=False)
    page_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="reports")
    template = relationship("Template", back_populates="reports")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    action_type = Column(String(64), nullable=False)
    entity_type = Column(String(32), nullable=False)
    entity_id = Column(String(36), default="", nullable=False)
    title = Column(String(255), nullable=False)
    details = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="activities")
