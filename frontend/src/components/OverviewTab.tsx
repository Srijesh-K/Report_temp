"use client";

import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  FilePlus2,
  FileText,
  FolderKanban,
  Layers,
  Settings,
  Sparkles,
} from "lucide-react";
import type { DashboardOverview } from "@/lib/types";
import type { DashboardTab } from "./Sidebar";

interface OverviewTabProps {
  overview: DashboardOverview | null;
  onNavigate: (tab: DashboardTab) => void;
  onOpenReport: (reportId: string) => void;
  onUseTemplate: (templateId: string) => void;
}

export default function OverviewTab({
  overview,
  onNavigate,
  onOpenReport,
  onUseTemplate,
}: OverviewTabProps) {
  const stats = overview?.stats || {
    total_templates: 0,
    confirmed_templates: 0,
    total_reports: 0,
    ready_reports: 0,
    total_pages_generated: 0,
  };

  const statCards = [
    {
      label: "Saved Templates",
      value: stats.total_templates,
      sub: `${stats.confirmed_templates} confirmed`,
      icon: FolderKanban,
      color: "text-blue-600 bg-blue-50",
    },
    {
      label: "Generated Reports",
      value: stats.total_reports,
      sub: `${stats.ready_reports} ready to export`,
      icon: FileText,
      color: "text-indigo-600 bg-indigo-50",
    },
    {
      label: "Pages Rendered",
      value: stats.total_pages_generated,
      sub: "Preserved layouts",
      icon: Layers,
      color: "text-emerald-600 bg-emerald-50",
    },
  ];

  return (
    <div className="space-y-6">
      {!overview?.ai_configured && (
        <div className="flex flex-col justify-between gap-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            <div>
              <p className="text-sm font-semibold text-amber-900">AI Provider API Key Required for Report Generation</p>
              <p className="text-xs text-amber-800">
                Add your Gemini or OpenAI API key in Settings so ReportForge AI can enrich template analysis and generate new report content.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("settings")}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-amber-700"
          >
            <Settings className="h-3.5 w-3.5" /> Configure AI Key
          </button>
        </div>
      )}

      {/* Hero action */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col justify-between gap-6 rounded-2xl bg-slate-900 p-6 text-white shadow-sm sm:flex-row sm:items-center sm:p-8"
      >
        <div className="max-w-xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-600/20 px-3 py-1 text-xs font-semibold text-blue-300">
            <Sparkles className="h-3.5 w-3.5" /> 6-Step Template-Preserving Workflow
          </span>
          <h2 className="mt-3 text-2xl font-bold tracking-tight">
            Forge a New Report From Any Reference Document
          </h2>
          <p className="mt-2 text-sm text-slate-300">
            Upload a reference PDF, DOCX, or DOC report—or reuse a saved template—and generate a brand-new report that matches its structure, fonts, headers, footers, and tables.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-3">
          <button
            type="button"
            onClick={() => onNavigate("create")}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-md shadow-blue-600/25 transition hover:bg-blue-500"
          >
            <FilePlus2 className="h-4 w-4" /> Create New Report
          </button>
        </div>
      </motion.div>

      {/* Metrics */}
      <div className="grid gap-4 sm:grid-cols-3">
        {statCards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">{c.label}</span>
                <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${c.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-3xl font-bold text-slate-900">{c.value}</p>
              <p className="mt-1 text-xs text-slate-500">{c.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Recent templates & reports */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Recent Templates</h3>
            <button
              type="button"
              onClick={() => onNavigate("templates")}
              className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          {overview?.recent_templates?.length ? (
            <div className="space-y-2.5">
              {overview.recent_templates.map((t) => (
                <div
                  key={t.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/60 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-800">{t.name}</p>
                    <p className="text-xs text-slate-500">
                      {t.file_format.toUpperCase()} • {t.page_count} page(s) •{" "}
                      {t.is_confirmed ? "Confirmed" : t.analysis_status}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => onUseTemplate(t.id)}
                    className="ml-3 shrink-0 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-blue-600 shadow-2xs ring-1 ring-slate-200 hover:bg-blue-50"
                  >
                    Use
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-slate-400">
              No templates uploaded yet. Start by creating a report!
            </p>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Recent Generated Reports</h3>
            <button
              type="button"
              onClick={() => onNavigate("reports")}
              className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          {overview?.recent_reports?.length ? (
            <div className="space-y-2.5">
              {overview.recent_reports.map((r) => (
                <div
                  key={r.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/60 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-800">{r.title}</p>
                    <p className="text-xs text-slate-500">
                      Template: {r.template_name} • {r.page_count} page(s)
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenReport(r.id)}
                    className="ml-3 shrink-0 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-2xs ring-1 ring-slate-200 hover:bg-slate-100"
                  >
                    Open
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-slate-400">No reports generated yet.</p>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900">Recent Activity</h3>
          <button
            type="button"
            onClick={() => onNavigate("activity")}
            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
          >
            Full log <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
        {overview?.recent_activity?.length ? (
          <div className="divide-y divide-slate-100">
            {overview.recent_activity.slice(0, 5).map((act) => (
              <div key={act.id} className="flex items-center justify-between gap-3 py-2.5">
                <div className="flex items-center gap-3 min-w-0">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-blue-600" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-800">{act.title}</p>
                    {act.details && <p className="truncate text-xs text-slate-500">{act.details}</p>}
                  </div>
                </div>
                <span className="inline-flex shrink-0 items-center gap-1 text-xs text-slate-400">
                  <Clock className="h-3 w-3" />
                  {new Date(act.created_at).toLocaleDateString()}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="py-4 text-center text-sm text-slate-400">No activity recorded yet.</p>
        )}
      </div>
    </div>
  );
}
