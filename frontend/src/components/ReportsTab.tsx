"use client";

import { useState } from "react";
import { Download, Edit3, FilePlus2, FileText, Loader2, Trash2 } from "lucide-react";
import { api, authUrl } from "@/lib/api";
import type { Report } from "@/lib/types";

interface ReportsTabProps {
  reports: Report[];
  onRefresh: () => void;
  onOpenReport: (report: Report) => void;
  onNewReportClick: () => void;
}

export default function ReportsTab({
  reports,
  onRefresh,
  onOpenReport,
  onNewReportClick,
}: ReportsTabProps) {
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const handleDelete = async (rep: Report) => {
    if (!confirm(`Delete generated report "${rep.title}"?`)) return;
    setDeletingId(rep.id);
    try {
      await api.deleteReport(rep.id);
      onRefresh();
    } finally {
      setDeletingId(null);
    }
  };

  if (reports.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white py-16 px-6 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
          <FileText className="h-7 w-7" />
        </div>
        <h3 className="mt-4 text-lg font-bold text-slate-900">No Generated Reports Yet</h3>
        <p className="mt-2 max-w-md text-sm text-slate-500">
          Select a reference template, provide your new topic and supporting notes, and generate your first formatted report.
        </p>
        <button
          type="button"
          onClick={onNewReportClick}
          className="mt-6 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
        >
          <FilePlus2 className="h-4 w-4" /> Create New Report
        </button>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-xs">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-5 py-3.5">Report Title</th>
              <th className="px-5 py-3.5">Template Used</th>
              <th className="px-5 py-3.5">Status</th>
              <th className="px-5 py-3.5">Pages</th>
              <th className="px-5 py-3.5">Created</th>
              <th className="px-5 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {reports.map((rep) => (
              <tr key={rep.id} className="transition hover:bg-slate-50/70">
                <td className="px-5 py-4">
                  <p className="font-semibold text-slate-900">{rep.title}</p>
                  {rep.topic && <p className="max-w-xs truncate text-xs text-slate-500">{rep.topic}</p>}
                </td>
                <td className="px-5 py-4 text-xs font-medium text-slate-600">{rep.template_name || "—"}</td>
                <td className="px-5 py-4">
                  <span
                    className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold ${
                      rep.status === "ready"
                        ? "bg-emerald-50 text-emerald-700"
                        : rep.status === "failed"
                        ? "bg-red-50 text-red-700"
                        : "bg-blue-50 text-blue-700"
                    }`}
                  >
                    {rep.status === "generating" ? `Generating ${rep.progress}%` : rep.status}
                  </span>
                </td>
                <td className="px-5 py-4 text-xs text-slate-600">{rep.page_count || "—"}</td>
                <td className="px-5 py-4 text-xs text-slate-500">
                  {new Date(rep.created_at).toLocaleDateString()}
                </td>
                <td className="px-5 py-4">
                  <div className="flex items-center justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => onOpenReport(rep)}
                      className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                        rep.status === "failed"
                          ? "bg-amber-50 text-amber-700 hover:bg-amber-100"
                          : "bg-blue-50 text-blue-700 hover:bg-blue-100"
                      }`}
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      {rep.status === "failed" ? "View Error & Retry" : "Preview & Edit"}
                    </button>
                    {rep.has_docx && (
                      <a
                        href={authUrl(`/api/reports/${rep.id}/download/docx`)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3.5 w-3.5" /> DOCX
                      </a>
                    )}
                    {rep.has_pdf && (
                      <a
                        href={authUrl(`/api/reports/${rep.id}/download/pdf`)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3.5 w-3.5" /> PDF
                      </a>
                    )}
                    <button
                      type="button"
                      disabled={deletingId === rep.id}
                      onClick={() => handleDelete(rep)}
                      className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:border-red-200 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                      title="Delete report"
                    >
                      {deletingId === rep.id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Trash2 className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
