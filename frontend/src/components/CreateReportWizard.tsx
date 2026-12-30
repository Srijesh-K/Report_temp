"use client";

import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  AlertCircle,
  AlertTriangle,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Check,
  CheckCircle2,
  Download,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  Layers,
  Loader2,
  Plus,
  Printer,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
  UploadCloud,
  Wand2,
} from "lucide-react";
import { api, authUrl } from "@/lib/api";
import type { Report, ReportSection, Template, TemplateSectionSchema } from "@/lib/types";
import DocumentPagePreview from "./DocumentPagePreview";

const STEPS = [
  { num: 1, label: "Upload Template" },
  { num: 2, label: "Analyze Structure" },
  { num: 3, label: "Report Details" },
  { num: 4, label: "AI Generation" },
  { num: 5, label: "Preview & Edit" },
  { num: 6, label: "Export Report" },
];

interface CreateReportWizardProps {
  savedTemplates: Template[];
  initialTemplate?: Template | null;
  initialReport?: Report | null;
  initialStep?: number;
  onDataChanged: () => void;
  onGoToSettings: () => void;
}

function formatBytes(bytes: number): string {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function CreateReportWizard({
  savedTemplates,
  initialTemplate = null,
  initialReport = null,
  initialStep = 1,
  onDataChanged,
  onGoToSettings,
}: CreateReportWizardProps) {
  const [step, setStep] = useState<number>(initialStep);
  const [error, setError] = useState<string>("");

  // Step 1 & 2 state
  const [template, setTemplate] = useState<Template | null>(initialTemplate);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [editableTplName, setEditableTplName] = useState(initialTemplate?.name || "");
  const [editableTplSections, setEditableTplSections] = useState<TemplateSectionSchema[]>(
    initialTemplate?.analysis?.sections || []
  );
  const [confirming, setConfirming] = useState(false);
  const tplInputRef = useRef<HTMLInputElement | null>(null);

  // Step 3 state
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("");
  const [authorDetails, setAuthorDetails] = useState("");
  const [organizationDetails, setOrganizationDetails] = useState("");
  const [rawNotes, setRawNotes] = useState("");
  const [additionalInstructions, setAdditionalInstructions] = useState("");
  const [supportingFiles, setSupportingFiles] = useState<File[]>([]);
  const supInputRef = useRef<HTMLInputElement | null>(null);

  // Step 4, 5, 6 state
  const [report, setReport] = useState<Report | null>(initialReport);
  const [editTitle, setEditTitle] = useState("");
  const [editSubtitle, setEditSubtitle] = useState("");
  const [editAuthor, setEditAuthor] = useState("");
  const [editOrg, setEditOrg] = useState("");
  const [editDate, setEditDate] = useState("");
  const [editSections, setEditSections] = useState<ReportSection[]>([]);
  const [savingEdits, setSavingEdits] = useState(false);
  const [regenTargetId, setRegenTargetId] = useState<string | null>(null);
  const [regenPrompt, setRegenPrompt] = useState("");
  const [regeneratingId, setRegeneratingId] = useState<string | null>(null);
  const [previewMode, setPreviewMode] = useState<"generated" | "template">("generated");
  const [previewVersion, setPreviewVersion] = useState<number>(Date.now());

  // Sync when parent opens a specific template or report
  useEffect(() => {
    if (initialReport) {
      setReport(initialReport);
      setTitle(initialReport.title || "");
      setTopic(initialReport.topic || "");
      setAuthorDetails(initialReport.author_details || "");
      setOrganizationDetails(initialReport.organization_details || "");
      setRawNotes(initialReport.raw_notes || "");
      setAdditionalInstructions(initialReport.additional_instructions || "");
      syncReportEditor(initialReport);
      setStep(
        initialReport.status === "generating" || initialReport.status === "failed"
          ? 4
          : initialStep || 5
      );
      const matchedTpl = savedTemplates.find((t) => t.id === initialReport.template_id) || null;
      if (matchedTpl) setTemplate(matchedTpl);
    } else if (initialTemplate) {
      setTemplate(initialTemplate);
      setEditableTplName(initialTemplate.name);
      setEditableTplSections(initialTemplate.analysis?.sections || []);
      setStep(initialStep || (initialTemplate.is_confirmed ? 3 : 2));
    }
  }, [initialTemplate, initialReport, initialStep, savedTemplates]);

  const syncReportEditor = (rep: Report) => {
    const c = rep.content || {};
    setEditTitle(c.title || rep.title || "");
    setEditSubtitle(c.subtitle || rep.topic || "");
    setEditAuthor(c.author_details || rep.author_details || "");
    setEditOrg(c.organization_details || rep.organization_details || "");
    setEditDate(c.date_text || "");
    setEditSections((c.sections || []).map((s) => ({ ...s })));
  };

  // Poll template processing or analysis while active
  useEffect(() => {
    if (!template || (template.analysis_status !== "analyzing" && template.analysis_status !== "processing")) return;
    const timer = setInterval(async () => {
      try {
        const fresh = await api.getTemplate(template.id);
        setTemplate(fresh);
        if (fresh.analysis_status !== "analyzing" && fresh.analysis_status !== "processing") {
          setEditableTplName(fresh.name);
          setEditableTplSections(fresh.analysis?.sections || []);
          onDataChanged();
        }
      } catch {
        // ignore transient polling error
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [template?.id, template?.analysis_status, onDataChanged]);

  // Poll report generation while generating
  useEffect(() => {
    if (!report || report.status !== "generating") return;
    const timer = setInterval(async () => {
      try {
        const fresh = await api.getReport(report.id);
        setReport(fresh);
        if (fresh.status === "ready") {
          syncReportEditor(fresh);
          setPreviewVersion(Date.now());
          setStep(5);
          onDataChanged();
        } else if (fresh.status === "failed") {
          setError(fresh.error_message || "Report generation failed");
        }
      } catch {
        // ignore transient polling error
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [report?.id, report?.status, onDataChanged]);

  const handleTemplateUpload = async (file: File) => {
    setError("");
    setUploading(true);
    try {
      const uploaded = await api.uploadTemplate(file);
      setTemplate(uploaded);
      setEditableTplName(uploaded.name);
      setEditableTplSections([]);
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload template");
    } finally {
      setUploading(false);
    }
  };

  const handleSelectSavedTemplate = (tpl: Template) => {
    setError("");
    setTemplate(tpl);
    setEditableTplName(tpl.name);
    setEditableTplSections(tpl.analysis?.sections || []);
  };

  const handleStartAnalysis = async () => {
    if (!template) return;
    setError("");
    try {
      const updated = await api.analyzeTemplate(template.id);
      setTemplate(updated);
      setStep(2);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start template analysis");
    }
  };

  const handleConfirmStructure = async () => {
    if (!template) return;
    setConfirming(true);
    setError("");
    try {
      const updatedAnalysis = {
        ...template.analysis,
        sections: editableTplSections,
      };
      const confirmed = await api.confirmTemplate(template.id, {
        name: editableTplName.trim() || template.name,
        analysis: updatedAnalysis,
      });
      setTemplate(confirmed);
      onDataChanged();
      setStep(3);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm template");
    } finally {
      setConfirming(false);
    }
  };

  const handleGenerateReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!template) return;
    if (!title.trim()) {
      setError("Please enter a report title.");
      return;
    }
    setError("");
    const fd = new FormData();
    fd.append("template_id", template.id);
    fd.append("title", title.trim());
    fd.append("topic", topic.trim());
    fd.append("author_details", authorDetails.trim());
    fd.append("organization_details", organizationDetails.trim());
    fd.append("raw_notes", rawNotes.trim());
    fd.append("additional_instructions", additionalInstructions.trim());
    supportingFiles.forEach((f) => fd.append("supporting_files", f));

    try {
      const created = await api.generateReport(fd);
      setReport(created);
      setStep(4);
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to launch report generation");
    }
  };

  const handleSaveReportEdits = async () => {
    if (!report) return;
    setSavingEdits(true);
    setError("");
    try {
      const updated = await api.updateReport(report.id, {
        title: editTitle,
        subtitle: editSubtitle,
        author_details: editAuthor,
        organization_details: editOrg,
        date_text: editDate,
        sections: editSections,
      });
      setReport(updated);
      syncReportEditor(updated);
      setPreviewVersion(Date.now());
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save report changes");
    } finally {
      setSavingEdits(false);
    }
  };

  const handleRegenerateSection = async (sectionId: string) => {
    if (!report) return;
    setRegeneratingId(sectionId);
    setError("");
    try {
      // Save current edits first so AI sees latest context
      await api.updateReport(report.id, {
        title: editTitle,
        subtitle: editSubtitle,
        author_details: editAuthor,
        organization_details: editOrg,
        date_text: editDate,
        sections: editSections,
      });
      const updated = await api.regenerateSection(report.id, {
        section_id: sectionId,
        instructions: regenPrompt,
      });
      setReport(updated);
      syncReportEditor(updated);
      setPreviewVersion(Date.now());
      setRegenTargetId(null);
      setRegenPrompt("");
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to regenerate section");
    } finally {
      setRegeneratingId(null);
    }
  };

  const updateTplSection = (idx: number, patch: Partial<TemplateSectionSchema>) => {
    setEditableTplSections((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const moveTplSection = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= editableTplSections.length) return;
    const copy = [...editableTplSections];
    [copy[idx], copy[target]] = [copy[target], copy[idx]];
    setEditableTplSections(copy);
  };

  const updateEditSection = (idx: number, patch: Partial<ReportSection>) => {
    setEditSections((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const moveEditSection = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= editSections.length) return;
    const copy = [...editSections];
    [copy[idx], copy[target]] = [copy[target], copy[idx]];
    setEditSections(copy);
  };

  const canGoToStep = (target: number) => {
    if (target === 1) return true;
    if (target === 2) return Boolean(template);
    if (target === 3) return Boolean(template && (template.analysis_status === "analyzed" || template.is_confirmed));
    if (target === 4) return Boolean(report);
    if (target === 5 || target === 6) return Boolean(report && report.status === "ready");
    return false;
  };

  return (
    <div className="space-y-6">
      {/* 6-step Progress Stepper */}
      <div className="no-print overflow-x-auto rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs">
        <div className="flex min-w-[680px] items-center justify-between gap-2">
          {STEPS.map((s, idx) => {
            const active = step === s.num;
            const completed = step > s.num && canGoToStep(s.num);
            const reachable = canGoToStep(s.num);
            return (
              <div key={s.num} className="flex flex-1 items-center">
                <button
                  type="button"
                  disabled={!reachable}
                  onClick={() => reachable && setStep(s.num)}
                  className={`flex items-center gap-2.5 rounded-xl px-2.5 py-1.5 text-left transition ${
                    reachable ? "cursor-pointer hover:bg-slate-50" : "cursor-not-allowed opacity-50"
                  }`}
                >
                  <div
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold transition ${
                      active
                        ? "bg-blue-600 text-white shadow-sm shadow-blue-600/30"
                        : completed
                        ? "bg-emerald-600 text-white"
                        : "bg-slate-100 text-slate-500"
                    }`}
                  >
                    {completed ? <Check className="h-4 w-4" /> : s.num}
                  </div>
                  <span
                    className={`text-xs font-semibold ${
                      active ? "text-blue-700" : completed ? "text-slate-800" : "text-slate-500"
                    }`}
                  >
                    {s.label}
                  </span>
                </button>
                {idx < STEPS.length - 1 && <div className="mx-2 h-px flex-1 bg-slate-200" />}
              </div>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 px-5 py-3.5 text-sm text-red-800">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="h-5 w-5 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
          {error.toLowerCase().includes("api key") && (
            <button
              type="button"
              onClick={onGoToSettings}
              className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
            >
              Open Settings
            </button>
          )}
        </div>
      )}

      {/* STEP 1: UPLOAD REFERENCE TEMPLATE */}
      {step === 1 && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-5">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                const file = e.dataTransfer.files?.[0];
                if (file) handleTemplateUpload(file);
              }}
              onClick={() => tplInputRef.current?.click()}
              className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition ${
                dragActive
                  ? "border-blue-600 bg-blue-50/70"
                  : "border-slate-300 bg-white hover:border-blue-400 hover:bg-slate-50/60"
              }`}
            >
              <input
                ref={tplInputRef}
                type="file"
                accept=".pdf,.docx,.doc"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) handleTemplateUpload(file);
                }}
              />
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                {uploading ? <Loader2 className="h-7 w-7 animate-spin" /> : <UploadCloud className="h-7 w-7" />}
              </div>
              <h3 className="mt-4 text-base font-bold text-slate-900">
                {uploading ? "Processing & rendering preview..." : "Upload Reference Report Template"}
              </h3>
              <p className="mt-1.5 text-xs text-slate-500">
                Drag and drop your PDF, DOCX, or DOC file here, or click to browse.
              </p>
              <div className="mt-4 flex justify-center gap-2">
                {["PDF", "DOCX", "DOC"].map((ext) => (
                  <span key={ext} className="rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-bold text-slate-600">
                    {ext}
                  </span>
                ))}
              </div>
            </div>

            {savedTemplates.length > 0 && (
              <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
                <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Or Reuse a Saved Template
                </h4>
                <div className="mt-3 max-h-60 space-y-2 overflow-y-auto pr-1">
                  {savedTemplates.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => handleSelectSavedTemplate(t)}
                      className={`flex w-full items-center justify-between rounded-xl border px-3.5 py-2.5 text-left transition ${
                        template?.id === t.id
                          ? "border-blue-600 bg-blue-50/70"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">{t.name}</p>
                        <p className="text-xs text-slate-500">
                          {t.file_format.toUpperCase()} • {t.page_count} page(s) •{" "}
                          {t.is_confirmed ? "Confirmed" : t.analysis_status}
                        </p>
                      </div>
                      <span className="ml-2 shrink-0 text-xs font-semibold text-blue-600">
                        {template?.id === t.id ? "Selected" : "Select"}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="space-y-4 lg:col-span-7">
            {template ? (
              <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
                  <div className="flex items-center gap-3">
                    <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-white">
                      <FileText className="h-5 w-5 text-blue-400" />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-slate-900">{template.original_filename}</p>
                      <p className="text-xs text-slate-500">
                        {template.file_format.toUpperCase()} • {formatBytes(template.file_size)} •{" "}
                        {template.page_count} page(s)
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {template.is_confirmed && (
                      <button
                        type="button"
                        onClick={() => setStep(3)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        Use Confirmed Structure <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={template.analysis_status === "processing"}
                      onClick={handleStartAnalysis}
                      className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-60"
                    >
                      {template.analysis_status === "processing" ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Sparkles className="h-4 w-4" />
                      )}
                      {template.analysis_status === "processing" ? "Rendering Previews..." : "Analyze Template"}
                    </button>
                  </div>
                </div>

                {template.analysis_status === "processing" ? (
                  <div className="flex h-[360px] flex-col items-center justify-center rounded-2xl border border-slate-200 bg-slate-50/70 p-8 text-center">
                    <Loader2 className="h-9 w-9 animate-spin text-blue-600" />
                    <p className="mt-4 text-sm font-bold text-slate-900">{template.analysis_message}</p>
                    <div className="mt-4 h-2 w-64 overflow-hidden rounded-full bg-slate-200">
                      <div
                        className="h-full rounded-full bg-blue-600 transition-all duration-500"
                        style={{ width: `${template.analysis_progress}%` }}
                      />
                    </div>
                  </div>
                ) : template.analysis_status === "failed" ? (
                  <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
                    {template.analysis_message}
                  </div>
                ) : (
                  <DocumentPagePreview
                    previewUrls={template.preview_urls}
                    title={`Reference Template Preview (${template.page_count} pages)`}
                    maxHeightClass="h-[440px]"
                  />
                )}
              </div>
            ) : (
              <div className="flex h-full min-h-[380px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center">
                <Layers className="h-10 w-10 text-slate-300" />
                <p className="mt-3 text-sm font-semibold text-slate-700">Template Preview Area</p>
                <p className="mt-1 max-w-sm text-xs text-slate-500">
                  Upload a reference report on the left or pick a saved template to inspect its pages and start AI structure analysis.
                </p>
              </div>
            )}
          </div>
        </motion.div>
      )}

      {/* STEP 2: AI TEMPLATE ANALYSIS & CONFIRMATION */}
      {step === 2 && template && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
          {template.analysis_status === "analyzing" ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center shadow-xs">
              <Loader2 className="mx-auto h-10 w-10 animate-spin text-blue-600" />
              <h3 className="mt-4 text-lg font-bold text-slate-900">Analyzing Reference Template...</h3>
              <p className="mt-1 text-sm text-slate-500">{template.analysis_message}</p>
              <div className="mx-auto mt-6 h-2.5 max-w-md overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-blue-600 transition-all duration-500"
                  style={{ width: `${template.analysis_progress}%` }}
                />
              </div>
              <p className="mt-2 text-xs font-semibold text-blue-600">{template.analysis_progress}%</p>
            </div>
          ) : (
            <>
              {template.analysis?.ai_note && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-5 py-3.5 text-xs text-amber-900">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                    <span>{template.analysis.ai_note}</span>
                  </div>
                  <button
                    type="button"
                    onClick={onGoToSettings}
                    className="rounded-lg bg-amber-600 px-3 py-1.5 font-semibold text-white hover:bg-amber-700"
                  >
                    Configure AI Key
                  </button>
                </div>
              )}

              {/* Extracted Style & Layout Summary Cards */}
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Page Layout & Margins</p>
                  <p className="mt-2 text-sm font-bold text-slate-900">
                    {template.analysis?.page_layout?.page_width_in || 8.5}&quot; ×{" "}
                    {template.analysis?.page_layout?.page_height_in || 11}&quot; (
                    {template.analysis?.page_layout?.orientation || "portrait"})
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Margins: T {template.analysis?.page_layout?.margin_top_in}&quot; • B{" "}
                    {template.analysis?.page_layout?.margin_bottom_in}&quot; • L{" "}
                    {template.analysis?.page_layout?.margin_left_in}&quot; • R{" "}
                    {template.analysis?.page_layout?.margin_right_in}&quot;
                  </p>
                </div>

                <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Typography & Palette</p>
                  <p className="mt-2 text-sm font-bold text-slate-900">
                    {template.analysis?.typography?.body?.font_name || "Calibri"}{" "}
                    {template.analysis?.typography?.body?.font_size_pt || 11}pt
                  </p>
                  <div className="mt-2 flex items-center gap-2 text-xs text-slate-600">
                    <span
                      className="inline-block h-4 w-4 rounded border border-slate-300"
                      style={{ backgroundColor: template.analysis?.typography?.primary_accent_hex || "#0F172A" }}
                    />
                    <span>H1: {template.analysis?.typography?.heading_1?.font_size_pt || 16}pt</span>
                    <span>• H2: {template.analysis?.typography?.heading_2?.font_size_pt || 13}pt</span>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Headers, Footers & Cover</p>
                  <p className="mt-2 text-sm font-bold text-slate-900">
                    {template.analysis?.cover_page?.detected ? "Cover Page Preserved" : "Standard Masthead"}
                  </p>
                  <p className="mt-1 truncate text-xs text-slate-600">
                    Header: {template.analysis?.header_footer?.header?.text || "None"} • Page #{" "}
                    {template.analysis?.page_numbering?.enabled ? "Enabled" : "Off"}
                  </p>
                </div>

                <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Style & Visual Elements</p>
                  <p className="mt-2 truncate text-sm font-bold text-slate-900">
                    {template.analysis?.writing_style?.tone || "Formal Report"}
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    {template.analysis?.visual_elements?.table_count || 0} table(s) •{" "}
                    {template.analysis?.visual_elements?.image_count || 0} image(s)
                  </p>
                </div>
              </div>

              {/* Editable Structure Confirmation */}
              <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      Review & Confirm Extracted Section Hierarchy
                    </h3>
                    <p className="text-xs text-slate-500">
                      Adjust section titles, heading levels, or page breaks before generating your new report.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleStartAnalysis}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Re-Analyze
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setEditableTplSections((prev) => [
                          ...prev,
                          {
                            id: `sec_${Date.now()}`,
                            level: 1,
                            heading: "New Section",
                            has_page_break_before: false,
                            purpose: "",
                          },
                        ])
                      }
                      className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Section
                    </button>
                  </div>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Saved Template Name
                  </label>
                  <input
                    type="text"
                    value={editableTplName}
                    onChange={(e) => setEditableTplName(e.target.value)}
                    className="w-full max-w-md rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2 text-sm font-semibold text-slate-900 outline-none focus:border-blue-500 focus:bg-white"
                  />
                </div>

                <div className="space-y-2.5">
                  {editableTplSections.map((sec, idx) => (
                    <div
                      key={sec.id + idx}
                      className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-3"
                    >
                      <select
                        value={sec.level}
                        onChange={(e) => updateTplSection(idx, { level: Number(e.target.value) })}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-700"
                      >
                        <option value={1}>H1</option>
                        <option value={2}>H2</option>
                        <option value={3}>H3</option>
                      </select>

                      <input
                        type="text"
                        value={sec.heading}
                        onChange={(e) => updateTplSection(idx, { heading: e.target.value })}
                        className="min-w-[200px] flex-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-900 outline-none focus:border-blue-500"
                      />

                      <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600">
                        <input
                          type="checkbox"
                          checked={Boolean(sec.has_page_break_before)}
                          onChange={(e) => updateTplSection(idx, { has_page_break_before: e.target.checked })}
                          className="rounded border-slate-300 text-blue-600"
                        />
                        Page Break
                      </label>

                      {sec.has_tables && (
                        <span className="rounded-md bg-indigo-50 px-2 py-1 text-[11px] font-semibold text-indigo-700">
                          Table Expected
                        </span>
                      )}

                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => moveTplSection(idx, -1)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-white"
                        >
                          <ArrowUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => moveTplSection(idx, 1)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-white"
                        >
                          <ArrowDown className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditableTplSections((prev) => prev.filter((_, i) => i !== idx))}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                  <button
                    type="button"
                    onClick={() => setStep(1)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <ArrowLeft className="h-4 w-4" /> Back
                  </button>
                  <button
                    type="button"
                    disabled={confirming}
                    onClick={handleConfirmStructure}
                    className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-60"
                  >
                    {confirming ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                    Confirm Template & Continue
                  </button>
                </div>
              </div>
            </>
          )}
        </motion.div>
      )}

      {/* STEP 3: PROVIDE NEW REPORT INFORMATION */}
      {step === 3 && template && (
        <motion.form
          onSubmit={handleGenerateReport}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h3 className="text-lg font-bold text-slate-900">Enter New Report Information</h3>
              <p className="text-xs text-slate-500">
                Using template <span className="font-semibold text-slate-800">{template.name}</span> (
                {template.analysis?.sections?.length || 0} sections)
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> Zero-Hallucination Grounding Active
            </span>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                New Report Title *
              </label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Q4 Cloud Infrastructure Security Assessment"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Report Topic / Subject
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g. Zero-Trust Network Architecture Migration"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Student / Author Details
              </label>
              <input
                type="text"
                value={authorDetails}
                onChange={(e) => setAuthorDetails(e.target.value)}
                placeholder="e.g. Jordan Patel, Principal Systems Architect"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Organization / Institution Details
              </label>
              <input
                type="text"
                value={organizationDetails}
                onChange={(e) => setOrganizationDetails(e.target.value)}
                placeholder="e.g. Northstar Engineering Lab"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Supporting Documents / Reference Materials (Optional)
            </label>
            <div
              onClick={() => supInputRef.current?.click()}
              className="cursor-pointer rounded-xl border border-dashed border-slate-300 bg-slate-50/60 px-4 py-5 text-center transition hover:border-blue-400 hover:bg-blue-50/30"
            >
              <input
                ref={supInputRef}
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.md,.csv"
                className="hidden"
                onChange={(e) => {
                  const files = Array.from(e.target.files || []);
                  if (files.length) setSupportingFiles((prev) => [...prev, ...files]);
                }}
              />
              <p className="text-xs font-semibold text-slate-700">
                Click to attach supporting PDF, DOCX, TXT, MD, or CSV files
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Facts, tables, and data from these files will ground the AI output.
              </p>
            </div>
            {supportingFiles.length > 0 && (
              <div className="mt-2.5 flex flex-wrap gap-2">
                {supportingFiles.map((f, i) => (
                  <span
                    key={f.name + i}
                    className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                  >
                    {f.name} ({formatBytes(f.size)})
                    <button
                      type="button"
                      onClick={() => setSupportingFiles((prev) => prev.filter((_, idx) => idx !== i))}
                      className="text-slate-400 hover:text-red-600"
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Raw Content, Findings, Data, or Notes
            </label>
            <textarea
              rows={6}
              value={rawNotes}
              onChange={(e) => setRawNotes(e.target.value)}
              placeholder="Paste raw observations, metrics, bullet notes, methodology steps, or draft findings here. ReportForge AI will NEVER fabricate stats—anything missing will be clearly flagged [REVIEW NEEDED]."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/60 p-4 text-sm outline-none focus:border-blue-500 focus:bg-white"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Additional Instructions
            </label>
            <textarea
              rows={2}
              value={additionalInstructions}
              onChange={(e) => setAdditionalInstructions(e.target.value)}
              placeholder="e.g. Emphasize executive recommendations and include a risk comparison table."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
            />
          </div>

          <div className="flex items-center justify-between border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <ArrowLeft className="h-4 w-4" /> Back to Structure
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white shadow-md shadow-blue-600/20 hover:bg-blue-700"
            >
              <Wand2 className="h-4 w-4" /> Generate New Report
            </button>
          </div>
        </motion.form>
      )}

      {/* STEP 4: AI REPORT GENERATION PROGRESS */}
      {step === 4 && report && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="mx-auto max-w-2xl rounded-2xl border border-slate-200/80 bg-white p-10 text-center shadow-xs"
        >
          {report.status === "failed" ? (
            <>
              <AlertCircle className="mx-auto h-12 w-12 text-red-500" />
              <h3 className="mt-4 text-lg font-bold text-slate-900">Generation Failed</h3>
              <p className="mt-2 text-sm text-red-600">{report.error_message || "An unexpected error occurred."}</p>
              <div className="mt-6 flex justify-center gap-3">
                <button
                  type="button"
                  onClick={() => setStep(3)}
                  className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Edit Inputs & Retry
                </button>
                <button
                  type="button"
                  onClick={onGoToSettings}
                  className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
                >
                  Check AI Settings
                </button>
              </div>
            </>
          ) : (
            <>
              <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                <Loader2 className="h-8 w-8 animate-spin" />
              </div>
              <h3 className="mt-5 text-xl font-bold text-slate-900">Forging Your Report</h3>
              <p className="mt-1.5 text-sm text-slate-500">{report.progress_stage}</p>
              <div className="mx-auto mt-6 h-3 max-w-md overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-blue-600 transition-all duration-500"
                  style={{ width: `${report.progress}%` }}
                />
              </div>
              <p className="mt-2 text-xs font-bold text-blue-600">{report.progress}% Complete</p>
            </>
          )}
        </motion.div>
      )}

      {/* STEP 5: PREVIEW AND EDIT */}
      {step === 5 && report && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
          {Boolean(report.content?.missing_info_requests?.length) && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                <div>
                  <p className="text-sm font-bold text-amber-900">
                    Review Needed — Missing Information Requested by AI
                  </p>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-amber-800">
                    {report.content.missing_info_requests?.map((req, idx) => (
                      <li key={idx}>{req}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="grid gap-6 xl:grid-cols-12">
            {/* Editor column */}
            <div className="space-y-4 xl:col-span-6">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-white px-5 py-3.5 shadow-xs">
                <h3 className="text-sm font-bold text-slate-900">Interactive Report Editor</h3>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={savingEdits}
                    onClick={handleSaveReportEdits}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
                  >
                    {savingEdits ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                    Save & Refresh Preview
                  </button>
                  <button
                    type="button"
                    onClick={() => setStep(6)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    Export <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {/* Cover / Report Details */}
              <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-3">
                <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Report Metadata & Cover Details</p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <input
                    type="text"
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    placeholder="Report Title"
                    className="rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-sm font-semibold outline-none focus:border-blue-500 focus:bg-white sm:col-span-2"
                  />
                  <input
                    type="text"
                    value={editSubtitle}
                    onChange={(e) => setEditSubtitle(e.target.value)}
                    placeholder="Subtitle / Topic"
                    className="rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white sm:col-span-2"
                  />
                  <input
                    type="text"
                    value={editAuthor}
                    onChange={(e) => setEditAuthor(e.target.value)}
                    placeholder="Author"
                    className="rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white"
                  />
                  <input
                    type="text"
                    value={editOrg}
                    onChange={(e) => setEditOrg(e.target.value)}
                    placeholder="Organization"
                    className="rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white"
                  />
                  <input
                    type="text"
                    value={editDate}
                    onChange={(e) => setEditDate(e.target.value)}
                    placeholder="Date"
                    className="rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs outline-none focus:border-blue-500 focus:bg-white sm:col-span-2"
                  />
                </div>
              </div>

              {/* Editable Sections */}
              <div className="space-y-4">
                {editSections.map((sec, idx) => (
                  <div key={sec.id + idx} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-1 items-center gap-2">
                        <select
                          value={sec.level}
                          onChange={(e) => updateEditSection(idx, { level: Number(e.target.value) })}
                          className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 text-xs font-bold text-slate-700"
                        >
                          <option value={1}>H1</option>
                          <option value={2}>H2</option>
                          <option value={3}>H3</option>
                        </select>
                        <input
                          type="text"
                          value={sec.heading}
                          onChange={(e) => updateEditSection(idx, { heading: e.target.value })}
                          className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-bold text-slate-900 outline-none focus:border-blue-500"
                        />
                      </div>

                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => setRegenTargetId(regenTargetId === sec.id ? null : sec.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                        >
                          <RefreshCw className="h-3 w-3" /> Regenerate
                        </button>
                        <button
                          type="button"
                          onClick={() => moveEditSection(idx, -1)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
                        >
                          <ArrowUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => moveEditSection(idx, 1)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
                        >
                          <ArrowDown className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditSections((prev) => prev.filter((_, i) => i !== idx))}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    {regenTargetId === sec.id && (
                      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-blue-200 bg-blue-50/70 p-3">
                        <input
                          type="text"
                          value={regenPrompt}
                          onChange={(e) => setRegenPrompt(e.target.value)}
                          placeholder="Instructions for regenerating this section (e.g. make more concise, add summary table)..."
                          className="min-w-[200px] flex-1 rounded-lg border border-blue-200 bg-white px-3 py-1.5 text-xs outline-none"
                        />
                        <button
                          type="button"
                          disabled={regeneratingId === sec.id}
                          onClick={() => handleRegenerateSection(sec.id)}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
                        >
                          {regeneratingId === sec.id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Sparkles className="h-3.5 w-3.5" />
                          )}
                          Apply AI Rewrite
                        </button>
                      </div>
                    )}

                    {Boolean(sec.review_flags?.length) && (
                      <div className="rounded-lg bg-amber-50 px-3 py-2 text-[11px] text-amber-800">
                        <strong>Needs Review:</strong> {sec.review_flags.join(" • ")}
                      </div>
                    )}

                    <div>
                      <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-400">
                        Paragraphs (separate paragraphs with a blank line)
                      </label>
                      <textarea
                        rows={4}
                        value={(sec.paragraphs || []).join("\n\n")}
                        onChange={(e) =>
                          updateEditSection(idx, {
                            paragraphs: e.target.value.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean),
                          })
                        }
                        className="w-full rounded-xl border border-slate-200 bg-slate-50/40 p-3 text-xs leading-relaxed text-slate-800 outline-none focus:border-blue-500 focus:bg-white"
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-400">
                        Bullet Points (one per line)
                      </label>
                      <textarea
                        rows={2}
                        value={(sec.bullets || []).join("\n")}
                        onChange={(e) =>
                          updateEditSection(idx, {
                            bullets: e.target.value.split("\n").map((b) => b.trim()).filter(Boolean),
                          })
                        }
                        className="w-full rounded-xl border border-slate-200 bg-slate-50/40 p-2.5 text-xs text-slate-800 outline-none focus:border-blue-500 focus:bg-white"
                      />
                    </div>

                    {/* Editable Tables */}
                    {(sec.tables || []).map((tbl, tIdx) => (
                      <div key={tIdx} className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <input
                            type="text"
                            value={tbl.caption}
                            onChange={(e) => {
                              const nextTables = [...sec.tables];
                              nextTables[tIdx] = { ...tbl, caption: e.target.value };
                              updateEditSection(idx, { tables: nextTables });
                            }}
                            placeholder="Table caption"
                            className="flex-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold"
                          />
                          <button
                            type="button"
                            onClick={() =>
                              updateEditSection(idx, {
                                tables: sec.tables.filter((_, i) => i !== tIdx),
                              })
                            }
                            className="text-xs text-red-600 hover:underline"
                          >
                            Remove Table
                          </button>
                        </div>
                        <div className="overflow-x-auto">
                          <table className="w-full border-collapse text-xs">
                            <thead>
                              <tr>
                                {tbl.headers.map((h, hIdx) => (
                                  <th key={hIdx} className="border border-slate-300 bg-slate-900 p-1">
                                    <input
                                      type="text"
                                      value={h}
                                      onChange={(e) => {
                                        const nextHdrs = [...tbl.headers];
                                        nextHdrs[hIdx] = e.target.value;
                                        const nextTables = [...sec.tables];
                                        nextTables[tIdx] = { ...tbl, headers: nextHdrs };
                                        updateEditSection(idx, { tables: nextTables });
                                      }}
                                      className="w-full bg-transparent px-1.5 py-0.5 text-white outline-none"
                                    />
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {tbl.rows.map((row, rIdx) => (
                                <tr key={rIdx}>
                                  {row.map((cell, cIdx) => (
                                    <td key={cIdx} className="border border-slate-200 bg-white p-1">
                                      <input
                                        type="text"
                                        value={cell}
                                        onChange={(e) => {
                                          const nextRows = tbl.rows.map((rw, ri) =>
                                            ri === rIdx ? rw.map((cl, ci) => (ci === cIdx ? e.target.value : cl)) : rw
                                          );
                                          const nextTables = [...sec.tables];
                                          nextTables[tIdx] = { ...tbl, rows: nextRows };
                                          updateEditSection(idx, { tables: nextTables });
                                        }}
                                        className="w-full px-1.5 py-0.5 text-slate-800 outline-none"
                                      />
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    ))}

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                        <input
                          type="checkbox"
                          checked={Boolean(sec.page_break_before)}
                          onChange={(e) => updateEditSection(idx, { page_break_before: e.target.checked })}
                          className="rounded border-slate-300 text-blue-600"
                        />
                        Start on New Page
                      </label>
                      <button
                        type="button"
                        onClick={() =>
                          updateEditSection(idx, {
                            tables: [
                              ...(sec.tables || []),
                              {
                                caption: "Summary Table",
                                headers: ["Item", "Details", "Status"],
                                rows: [["[REVIEW NEEDED]", "[REVIEW NEEDED]", "Pending"]],
                              },
                            ],
                          })
                        }
                        className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline"
                      >
                        <FileSpreadsheet className="h-3.5 w-3.5" /> + Add Table
                      </button>
                    </div>
                  </div>
                ))}

                <button
                  type="button"
                  onClick={() =>
                    setEditSections((prev) => [
                      ...prev,
                      {
                        id: `sec_${Date.now()}`,
                        level: 1,
                        heading: "New Section",
                        paragraphs: ["Enter section content here."],
                        bullets: [],
                        tables: [],
                        page_break_before: false,
                        review_flags: [],
                      },
                    ])
                  }
                  className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-slate-300 bg-white py-3 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700"
                >
                  <Plus className="h-4 w-4" /> Add New Section
                </button>
              </div>
            </div>

            {/* Live Rendered Page Preview Column */}
            <div className="space-y-4 xl:col-span-6">
              <div className="sticky top-4 space-y-3">
                {template?.preview_urls?.length ? (
                  <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-1.5 shadow-2xs">
                    <button
                      type="button"
                      onClick={() => setPreviewMode("generated")}
                      className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                        previewMode === "generated" ? "bg-blue-600 text-white" : "text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      Generated Report ({report.page_count} pages)
                    </button>
                    <button
                      type="button"
                      onClick={() => setPreviewMode("template")}
                      className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                        previewMode === "template" ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      Reference Template ({template.page_count} pages)
                    </button>
                  </div>
                ) : null}

                <DocumentPagePreview
                  previewUrls={
                    previewMode === "generated" ? report.preview_urls : template?.preview_urls || []
                  }
                  title={
                    previewMode === "generated"
                      ? `Generated Report Preview (${report.page_count} pages)`
                      : `Original Reference Template (${template?.page_count || 0} pages)`
                  }
                  cacheBuster={previewMode === "generated" ? previewVersion : ""}
                  maxHeightClass="h-[640px]"
                />
              </div>
            </div>
          </div>
        </motion.div>
      )}

      {/* STEP 6: EXPORT REPORT */}
      {step === 6 && report && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
          <div className="no-print rounded-2xl border border-slate-200/80 bg-white p-8 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-6">
              <div className="flex items-center gap-3.5">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                  <FileCheck2 className="h-6 w-6" />
                </div>
                <div>
                  <h3 className="text-xl font-bold text-slate-900">{report.title}</h3>
                  <p className="text-xs text-slate-500">
                    Preserved from template: <span className="font-semibold">{report.template_name}</span> •{" "}
                    {report.page_count} rendered page(s)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setStep(5)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Back to Preview & Edit
              </button>
            </div>

            <div className="mt-6 grid gap-4 md:grid-cols-3">
              <a
                href={authUrl(`/api/reports/${report.id}/download/docx`)}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-slate-50/70 p-6 transition hover:border-blue-400 hover:bg-blue-50/40"
              >
                <div>
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-600 text-white">
                    <Download className="h-5 w-5" />
                  </div>
                  <h4 className="mt-4 text-base font-bold text-slate-900">Download as DOCX</h4>
                  <p className="mt-1 text-xs text-slate-600">
                    Fully editable Microsoft Word file with preserved template styles, margins, headers, footers, and tables.
                  </p>
                </div>
                <span className="mt-5 text-xs font-bold text-blue-600">Download .docx →</span>
              </a>

              <a
                href={authUrl(`/api/reports/${report.id}/download/pdf`)}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-slate-50/70 p-6 transition hover:border-blue-400 hover:bg-blue-50/40"
              >
                <div>
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-white">
                    <FileText className="h-5 w-5 text-blue-400" />
                  </div>
                  <h4 className="mt-4 text-base font-bold text-slate-900">Download as PDF</h4>
                  <p className="mt-1 text-xs text-slate-600">
                    Print-ready PDF matching the exact visual layout and page numbering of your reference report.
                  </p>
                </div>
                <span className="mt-5 text-xs font-bold text-slate-900">Download .pdf →</span>
              </a>

              <button
                type="button"
                onClick={() => window.print()}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-slate-50/70 p-6 text-left transition hover:border-blue-400 hover:bg-blue-50/40"
              >
                <div>
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-600 text-white">
                    <Printer className="h-5 w-5" />
                  </div>
                  <h4 className="mt-4 text-base font-bold text-slate-900">Print Report</h4>
                  <p className="mt-1 text-xs text-slate-600">
                    Print every rendered report page cleanly with proper page breaks directly from your browser.
                  </p>
                </div>
                <span className="mt-5 text-xs font-bold text-emerald-700">Open Print Dialog →</span>
              </button>
            </div>
          </div>

          {/* Printable pages container (visible on print and compact gallery below) */}
          <div className="no-print">
            <DocumentPagePreview
              previewUrls={report.preview_urls}
              title={`Final Export Preview (${report.page_count} pages)`}
              cacheBuster={previewVersion}
              maxHeightClass="h-[520px]"
            />
          </div>

          <div className="hidden print-only">
            {report.preview_urls.map((url, idx) => (
              <div key={url + idx} className="print-page">
                <img
                  src={authUrl(`${url}?v=${previewVersion}`)}
                  alt={`Report Page ${idx + 1}`}
                  className="w-full"
                />
              </div>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  );
}
