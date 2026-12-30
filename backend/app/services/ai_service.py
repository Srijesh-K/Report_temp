import json
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.auth import decrypt_secret
from app.config import (
    DEFAULT_AI_PROVIDER,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OPENAI_MODEL,
    ENV_GEMINI_API_KEY,
    ENV_OPENAI_API_KEY,
)
from app.models import UserSettings


class AIConfigurationError(RuntimeError):
    pass


DEPRECATED_GEMINI_MODELS = {"gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"}


def normalize_gemini_model(model: str) -> str:
    cleaned = (model or "").strip()
    if not cleaned or cleaned in DEPRECATED_GEMINI_MODELS:
        return DEFAULT_GEMINI_MODEL or "gemini-3.5-flash"
    return cleaned


def resolve_ai_credentials(db: Session, user_id: str) -> Tuple[str, str, str]:
    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    provider = (settings.ai_provider if settings else DEFAULT_AI_PROVIDER) or "gemini"
    if provider == "openai":
        model = (settings.openai_model if settings else DEFAULT_OPENAI_MODEL) or "gpt-4o-mini"
        key = decrypt_secret(settings.encrypted_openai_key) if settings and settings.encrypted_openai_key else ENV_OPENAI_API_KEY
        if not key:
            raise AIConfigurationError(
                "OpenAI API key is not configured. Please add your OpenAI API key in Settings (or switch to Gemini)."
            )
        return "openai", model, key

    model = normalize_gemini_model(settings.gemini_model if settings else DEFAULT_GEMINI_MODEL)
    key = decrypt_secret(settings.encrypted_gemini_key) if settings and settings.encrypted_gemini_key else ENV_GEMINI_API_KEY
    if not key:
        raise AIConfigurationError(
            "Gemini API key is not configured. Please add your Gemini API key in Settings (or configure GEMINI_API_KEY on the backend)."
        )
    return "gemini", model, key


def has_any_ai_credentials(db: Session, user_id: str) -> bool:
    try:
        resolve_ai_credentials(db, user_id)
        return True
    except AIConfigurationError:
        return False


def _parse_json_response(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if match:
            return json.loads(match.group(0))
        raise ValueError("AI returned invalid JSON format")


def _call_llm_json(provider: str, model: str, api_key: str, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    if provider == "openai":
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model=model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
        )
        content = resp.choices[0].message.content or "{}"
        return _parse_json_response(content)

    from google import genai
    from google.genai import types
    from google.genai.errors import ClientError

    client = genai.Client(api_key=api_key)
    active_model = normalize_gemini_model(model)
    try:
        resp = client.models.generate_content(
            model=active_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
    except ClientError as exc:
        if "404" in str(exc) or "NOT_FOUND" in str(exc):
            fallback = DEFAULT_GEMINI_MODEL or "gemini-3.5-flash"
            if active_model != fallback:
                resp = client.models.generate_content(
                    model=fallback,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        response_mime_type="application/json",
                        temperature=0.3,
                    ),
                )
            else:
                raise
        else:
            raise
    content = resp.text or "{}"
    return _parse_json_response(content)


def test_ai_connection(provider: str, model: str, api_key: str) -> str:
    data = _call_llm_json(
        provider=provider,
        model=model,
        api_key=api_key,
        system_prompt="Return a compact JSON confirmation object.",
        user_prompt='Reply with {"status": "ok", "message": "Connection verified"}',
    )
    return data.get("message", "Connection verified")


def enrich_template_analysis(
    analysis: Dict[str, Any],
    provider: str,
    model: str,
    api_key: str,
) -> Dict[str, Any]:
    compact_sections = [
        {
            "id": s.get("id"),
            "level": s.get("level"),
            "heading": s.get("heading"),
            "word_count": s.get("word_count"),
            "has_tables": s.get("has_tables"),
            "sample_excerpt": (s.get("sample_excerpt") or "")[:200],
        }
        for s in analysis.get("sections", [])[:40]
    ]

    system_prompt = (
        "You are an expert document architect and typographic analyst. "
        "Given extracted structural metadata from a reference report template, refine the section hierarchy, "
        "describe the writing style, tone, language, and summarize what each section expects so a new report "
        "can replicate the template faithfully without copying original content."
    )
    user_prompt = json.dumps(
        {
            "task": "Analyze and refine the extracted template structure.",
            "cover_page": analysis.get("cover_page", {}),
            "header_footer": analysis.get("header_footer", {}),
            "typography": analysis.get("typography", {}),
            "sections": compact_sections,
            "return_schema": {
                "writing_style": {
                    "tone": "string (e.g. Formal academic, Executive business, Technical engineering)",
                    "language": "string (e.g. English)",
                    "voice": "string (e.g. Third-person objective)",
                    "formatting_notes": "string summary of style conventions",
                },
                "cover_page_summary": "string describing cover layout and fields",
                "section_refinements": [
                    {
                        "id": "matching section id",
                        "level": 1,
                        "heading": "cleaned heading text",
                        "purpose": "brief 1-sentence guidance for what belongs in this section",
                        "recommended_word_count": 200,
                    }
                ],
            },
        },
        ensure_ascii=False,
    )

    ai_result = _call_llm_json(provider, model, api_key, system_prompt, user_prompt)

    ws = ai_result.get("writing_style")
    if isinstance(ws, dict):
        analysis["writing_style"] = {**analysis.get("writing_style", {}), **ws}

    if ai_result.get("cover_page_summary"):
        analysis.setdefault("cover_page", {})["summary"] = ai_result["cover_page_summary"]

    refinements = {r.get("id"): r for r in ai_result.get("section_refinements", []) if isinstance(r, dict) and r.get("id")}
    for sec in analysis.get("sections", []):
        ref = refinements.get(sec.get("id"))
        if ref:
            sec["level"] = int(ref.get("level", sec.get("level", 1)))
            if ref.get("heading"):
                sec["heading"] = ref["heading"]
            if ref.get("purpose"):
                sec["purpose"] = ref["purpose"]
            if ref.get("recommended_word_count"):
                sec["recommended_word_count"] = int(ref["recommended_word_count"])

    analysis["ai_enriched"] = True
    return analysis


def generate_report_content(
    template_analysis: Dict[str, Any],
    report_inputs: Dict[str, Any],
    supporting_texts: List[Dict[str, Any]],
    provider: str,
    model: str,
    api_key: str,
) -> Dict[str, Any]:
    template_sections = template_analysis.get("sections", [])
    writing_style = template_analysis.get("writing_style", {})

    supporting_bundle = [
        {"filename": item["filename"], "content": item["text"][:12000]}
        for item in supporting_texts
        if item.get("text")
    ]

    system_prompt = (
        "You are ReportForge AI, an expert enterprise and academic report writer. "
        "Your job is to generate an entirely new, cohesive, high-quality report that strictly follows the "
        "reference template's section hierarchy, tone, language, and table expectations.\n\n"
        "CRITICAL GROUNDING RULES (ZERO HALLUCINATION):\n"
        "1. NEVER invent fake facts, citations/references, statistics, metrics, dates, survey numbers, or experimental results.\n"
        "2. Base all factual claims, metrics, and specifics ONLY on the provided topic, notes, author/organization info, and supporting documents.\n"
        "3. If a section requires specific data, results, metrics, citations, or details not provided by the user, DO NOT fabricate them. "
        "Instead, clearly mark what is missing inline as `[REVIEW NEEDED: <specific missing detail>]` and also list it in `review_flags` and `missing_info_requests`.\n"
        "4. Do NOT copy sentences or subject matter from the reference template's sample excerpts; generate fresh content for the new topic.\n"
        "5. Match the template's writing style, formality, and language."
    )

    user_prompt = json.dumps(
        {
            "new_report_inputs": {
                "title": report_inputs.get("title", ""),
                "topic": report_inputs.get("topic", ""),
                "author_details": report_inputs.get("author_details", ""),
                "organization_details": report_inputs.get("organization_details", ""),
                "raw_notes": report_inputs.get("raw_notes", ""),
                "additional_instructions": report_inputs.get("additional_instructions", ""),
            },
            "supporting_materials": supporting_bundle,
            "template_blueprint": {
                "writing_style": writing_style,
                "cover_page_detected": template_analysis.get("cover_page", {}).get("detected", False),
                "sections": [
                    {
                        "id": s.get("id"),
                        "level": s.get("level", 1),
                        "heading": s.get("heading"),
                        "purpose": s.get("purpose", ""),
                        "has_tables": s.get("has_tables", False),
                        "tables_schema": s.get("tables", []),
                        "has_page_break_before": s.get("has_page_break_before", False),
                        "target_words": s.get("recommended_word_count") or max(120, min(450, s.get("word_count") or 180)),
                    }
                    for s in template_sections
                ],
            },
            "required_json_output_schema": {
                "title": "string",
                "subtitle": "string",
                "author_details": "string",
                "organization_details": "string",
                "date_text": "string (e.g. December 2026 or [REVIEW NEEDED: Report Date] if unspecified)",
                "missing_info_requests": ["list of specific information gaps the user should supply or verify"],
                "sections": [
                    {
                        "id": "must match template section id",
                        "level": 1,
                        "heading": "section heading matching template hierarchy",
                        "paragraphs": ["list of well-written paragraphs for this section"],
                        "bullets": ["optional list of concise bullet items if appropriate"],
                        "tables": [
                            {
                                "caption": "table title",
                                "headers": ["Col 1", "Col 2"],
                                "rows": [["val 1", "val 2"]],
                            }
                        ],
                        "page_break_before": False,
                        "review_flags": ["optional notes on any [REVIEW NEEDED: ...] items in this section"],
                    }
                ],
            },
        },
        ensure_ascii=False,
    )

    generated = _call_llm_json(provider, model, api_key, system_prompt, user_prompt)

    # Ensure every section has safe defaults
    normalized_sections = []
    for idx, sec in enumerate(generated.get("sections", [])):
        normalized_sections.append(
            {
                "id": sec.get("id") or f"sec_{idx + 1}",
                "level": int(sec.get("level", 1)),
                "heading": sec.get("heading") or f"Section {idx + 1}",
                "paragraphs": [str(p) for p in sec.get("paragraphs", []) if str(p).strip()],
                "bullets": [str(b) for b in sec.get("bullets", []) if str(b).strip()],
                "tables": [
                    {
                        "caption": str(t.get("caption", "")),
                        "headers": [str(h) for h in t.get("headers", [])],
                        "rows": [[str(c) for c in row] for row in t.get("rows", [])],
                    }
                    for t in sec.get("tables", [])
                    if isinstance(t, dict) and (t.get("headers") or t.get("rows"))
                ],
                "page_break_before": bool(sec.get("page_break_before", False)),
                "review_flags": [str(f) for f in sec.get("review_flags", []) if str(f).strip()],
            }
        )

    return {
        "title": generated.get("title") or report_inputs.get("title", "Untitled Report"),
        "subtitle": generated.get("subtitle") or report_inputs.get("topic", ""),
        "author_details": generated.get("author_details") or report_inputs.get("author_details", ""),
        "organization_details": generated.get("organization_details") or report_inputs.get("organization_details", ""),
        "date_text": generated.get("date_text") or "",
        "missing_info_requests": [str(m) for m in generated.get("missing_info_requests", []) if str(m).strip()],
        "sections": normalized_sections,
    }


def regenerate_section_content(
    section: Dict[str, Any],
    template_analysis: Dict[str, Any],
    report_context: Dict[str, Any],
    supporting_texts: List[Dict[str, Any]],
    user_instructions: str,
    provider: str,
    model: str,
    api_key: str,
) -> Dict[str, Any]:
    system_prompt = (
        "You are ReportForge AI. Rewrite or improve a single report section according to the user's instructions "
        "and template writing style. NEVER fabricate facts, citations, statistics, or results; mark missing specifics "
        "with `[REVIEW NEEDED: ...]` and list them in `review_flags`."
    )
    user_prompt = json.dumps(
        {
            "report_title": report_context.get("title", ""),
            "topic": report_context.get("topic", ""),
            "raw_notes": report_context.get("raw_notes", ""),
            "writing_style": template_analysis.get("writing_style", {}),
            "supporting_materials": [
                {"filename": s["filename"], "content": s["text"][:6000]} for s in supporting_texts if s.get("text")
            ],
            "current_section": section,
            "regeneration_instructions": user_instructions or "Improve clarity, structure, and alignment with the report topic.",
            "return_schema": {
                "heading": "string",
                "paragraphs": ["string"],
                "bullets": ["string"],
                "tables": [{"caption": "string", "headers": ["string"], "rows": [["string"]]}],
                "review_flags": ["string"],
            },
        },
        ensure_ascii=False,
    )
    res = _call_llm_json(provider, model, api_key, system_prompt, user_prompt)
    return {
        **section,
        "heading": res.get("heading") or section.get("heading", ""),
        "paragraphs": [str(p) for p in res.get("paragraphs", []) if str(p).strip()],
        "bullets": [str(b) for b in res.get("bullets", []) if str(b).strip()],
        "tables": [
            {
                "caption": str(t.get("caption", "")),
                "headers": [str(h) for h in t.get("headers", [])],
                "rows": [[str(c) for c in row] for row in t.get("rows", [])],
            }
            for t in res.get("tables", [])
            if isinstance(t, dict) and (t.get("headers") or t.get("rows"))
        ],
        "review_flags": [str(f) for f in res.get("review_flags", []) if str(f).strip()],
    }
