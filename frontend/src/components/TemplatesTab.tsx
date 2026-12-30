"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  CheckCircle2,
  Eye,
  FilePlus2,
  FileText,
  FolderKanban,
  Loader2,
  Trash2,
} from "lucide-react";
import { api, authUrl } from "@/lib/api";
import type { Template } from "@/lib/types";

interface TemplatesTabProps {
  templates: Template[];
  onRefresh: () => void;
  onUseTemplate: (template: Template) => void;
  onInspectTemplate: (template: Template) => void;
  onNewTemplateClick: () => void;
}

export default function TemplatesTab({
  templates,
  onRefresh,
  onUseTemplate,
  onInspectTemplate,
  onNewTemplateClick,
}: TemplatesTabProps) {
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const handleDelete = async (tpl: Template) => {
    if (!confirm(`Delete template "${tpl.name}" and its preview assets?`)) return;
    setDeletingId(tpl.id);
    try {
      await api.deleteTemplate(tpl.id);
      onRefresh();
    } finally {
      setDeletingId(null);
    }
  };

  if (templates.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white py-16 px-6 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
          <FolderKanban className="h-7 w-7" />
        </div>
        <h3 className="mt-4 text-lg font-bold text-slate-900">No Reference Templates Yet</h3>
        <p className="mt-2 max-w-md text-sm text-slate-500">
          Upload a reference PDF, DOCX, or DOC report to extract its structure and formatting for unlimited reuse.
        </p>
        <button
          type="button"
          onClick={onNewTemplateClick}
          className="mt-6 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
        >
          <FilePlus2 className="h-4 w-4" /> Upload First Template
        </button>
      </div>
    );
  }

  return (
    <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
      {templates.map((tpl, idx) => (
        <motion.div
          key={tpl.id}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: idx * 0.04 }}
          className="flex flex-col overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-xs transition hover:shadow-md"
        >
          <div className="relative h-44 overflow-hidden border-b border-slate-100 bg-slate-100">
            {tpl.preview_urls?.[0] ? (
              <img
                src={authUrl(tpl.preview_urls[0])}
                alt={tpl.name}
                className="h-full w-full object-cover object-top"
              />
            ) : (
              <div className="flex h-full items-center justify-center text-slate-300">
                <FileText className="h-12 w-12" />
              </div>
            )}
            <span className="absolute left-3 top-3 rounded-lg bg-slate-900/85 px-2.5 py-1 text-[11px] font-bold uppercase text-white">
              {tpl.file_format}
            </span>
            <span
              className={`absolute right-3 top-3 inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                tpl.is_confirmed
                  ? "bg-emerald-600 text-white"
                  : tpl.analysis_status === "analyzed"
                  ? "bg-blue-600 text-white"
                  : "bg-slate-700 text-white"
              }`}
            >
              {tpl.is_confirmed && <CheckCircle2 className="h-3 w-3" />}
              {tpl.is_confirmed ? "Confirmed" : tpl.analysis_status}
            </span>
          </div>

          <div className="flex flex-1 flex-col p-5">
            <h3 className="truncate text-base font-bold text-slate-900">{tpl.name}</h3>
            <p className="mt-1 truncate text-xs text-slate-500">
              {tpl.original_filename} • {tpl.page_count} page(s) •{" "}
              {tpl.analysis?.sections?.length || 0} sections
            </p>
            <p className="mt-2 line-clamp-2 text-xs text-slate-600">
              {tpl.analysis?.typography?.body?.font_name || "Standard"} {tpl.analysis?.typography?.body?.font_size_pt || 11}pt •{" "}
              {tpl.analysis?.writing_style?.tone || "Ready for analysis"}
            </p>

            <div className="mt-5 flex items-center gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => onUseTemplate(tpl)}
                className="flex-1 rounded-xl bg-blue-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-blue-700"
              >
                Use Template
              </button>
              <button
                type="button"
                onClick={() => onInspectTemplate(tpl)}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                title="Inspect & Edit Structure"
              >
                <Eye className="h-3.5 w-3.5" /> Inspect
              </button>
              <button
                type="button"
                disabled={deletingId === tpl.id}
                onClick={() => handleDelete(tpl)}
                className="rounded-xl border border-slate-200 p-2 text-slate-500 hover:border-red-200 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                title="Delete template"
              >
                {deletingId === tpl.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </motion.div>
      ))}
    </div>
  );
}
