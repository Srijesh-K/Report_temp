"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { FilePlus2, Loader2, Menu } from "lucide-react";
import { api, clearToken, getToken } from "@/lib/api";
import type { ActivityItem, DashboardOverview, Report, Template, User } from "@/lib/types";
import Sidebar, { type DashboardTab } from "@/components/Sidebar";
import OverviewTab from "@/components/OverviewTab";
import CreateReportWizard from "@/components/CreateReportWizard";
import TemplatesTab from "@/components/TemplatesTab";
import ReportsTab from "@/components/ReportsTab";
import ActivityTab from "@/components/ActivityTab";
import SettingsTab from "@/components/SettingsTab";

const TAB_TITLES: Record<DashboardTab, { title: string; subtitle: string }> = {
  overview: {
    title: "Dashboard Overview",
    subtitle: "Monitor your saved templates, generated reports, and AI pipeline status.",
  },
  create: {
    title: "Create New Report",
    subtitle: "Upload or pick a template, confirm its structure, and forge a new report.",
  },
  templates: {
    title: "My Templates",
    subtitle: "Reusable reference blueprints with preserved fonts, margins, headers, and styles.",
  },
  reports: {
    title: "Generated Reports",
    subtitle: "Preview, edit, regenerate sections, or export your completed reports.",
  },
  activity: {
    title: "Recent Activity",
    subtitle: "Audit log of template analyses, report generations, edits, and exports.",
  },
  settings: {
    title: "Settings",
    subtitle: "Configure your Gemini or OpenAI API keys securely on the backend.",
  },
};

export default function DashboardPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<User | null>(null);
  const [activeTab, setActiveTab] = useState<DashboardTab>("overview");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [activity, setActivity] = useState<ActivityItem[]>([]);

  // Wizard context when launched from Overview / Templates / Reports
  const [wizardKey, setWizardKey] = useState(1);
  const [wizardTemplate, setWizardTemplate] = useState<Template | null>(null);
  const [wizardReport, setWizardReport] = useState<Report | null>(null);
  const [wizardStep, setWizardStep] = useState<number>(1);

  const refreshData = useCallback(async () => {
    try {
      const [ov, tpls, reps, acts] = await Promise.all([
        api.overview(),
        api.listTemplates(),
        api.listReports(),
        api.activity(),
      ]);
      setOverview(ov);
      setTemplates(tpls);
      setReports(reps);
      setActivity(acts);
    } catch {
      // handled by api client on 401
    }
  }, []);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    (async () => {
      try {
        const me = await api.me();
        setUser(me);
        await refreshData();
      } catch {
        router.replace("/login");
      } finally {
        setLoading(false);
      }
    })();
  }, [router, refreshData]);

  const handleLogout = () => {
    clearToken();
    router.push("/login");
  };

  const launchNewWizard = () => {
    setWizardTemplate(null);
    setWizardReport(null);
    setWizardStep(1);
    setWizardKey((k) => k + 1);
    setActiveTab("create");
  };

  const handleUseTemplate = (tpl: Template) => {
    setWizardTemplate(tpl);
    setWizardReport(null);
    setWizardStep(tpl.analysis_status === "analyzed" || tpl.is_confirmed ? 3 : 2);
    setWizardKey((k) => k + 1);
    setActiveTab("create");
  };

  const handleInspectTemplate = (tpl: Template) => {
    setWizardTemplate(tpl);
    setWizardReport(null);
    setWizardStep(tpl.analysis_status === "pending" ? 1 : 2);
    setWizardKey((k) => k + 1);
    setActiveTab("create");
  };

  const handleOpenReport = (rep: Report) => {
    const matchedTpl = templates.find((t) => t.id === rep.template_id) || null;
    setWizardTemplate(matchedTpl);
    setWizardReport(rep);
    setWizardStep(rep.status === "generating" || rep.status === "failed" ? 4 : 5);
    setWizardKey((k) => k + 1);
    setActiveTab("create");
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-6 py-4 shadow-xs">
          <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
          <span className="text-sm font-semibold text-slate-700">Loading ReportForge AI Workspace...</span>
        </div>
      </div>
    );
  }

  const headerInfo = TAB_TITLES[activeTab];

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={(tab) => {
          if (tab === "create" && activeTab !== "create") {
            launchNewWizard();
            return;
          }
          setActiveTab(tab);
        }}
        user={user}
        onLogout={handleLogout}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-20 flex items-center justify-between gap-4 border-b border-slate-200/80 bg-white/90 px-4 py-4 backdrop-blur sm:px-8">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-lg font-bold tracking-tight text-slate-900 sm:text-xl">
                {headerInfo.title}
              </h1>
              <p className="hidden truncate text-xs text-slate-500 sm:block">{headerInfo.subtitle}</p>
            </div>
          </div>

          {activeTab !== "create" && (
            <button
              type="button"
              onClick={launchNewWizard}
              className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-xs font-semibold text-white shadow-xs transition hover:bg-blue-700 sm:text-sm"
            >
              <FilePlus2 className="h-4 w-4" />
              <span className="hidden sm:inline">New Report</span>
            </button>
          )}
        </header>

        <main className="flex-1 p-4 sm:p-8">
          <div className="mx-auto max-w-7xl">
            {activeTab === "overview" && (
              <OverviewTab
                overview={overview}
                onNavigate={(tab) => {
                  if (tab === "create") launchNewWizard();
                  else setActiveTab(tab);
                }}
                onUseTemplate={(tplId) => {
                  const found = templates.find((t) => t.id === tplId);
                  if (found) handleUseTemplate(found);
                }}
                onOpenReport={(repId) => {
                  const found = reports.find((r) => r.id === repId);
                  if (found) handleOpenReport(found);
                }}
              />
            )}

            {activeTab === "create" && (
              <CreateReportWizard
                key={wizardKey}
                savedTemplates={templates}
                initialTemplate={wizardTemplate}
                initialReport={wizardReport}
                initialStep={wizardStep}
                onDataChanged={refreshData}
                onGoToSettings={() => setActiveTab("settings")}
              />
            )}

            {activeTab === "templates" && (
              <TemplatesTab
                templates={templates}
                onRefresh={refreshData}
                onUseTemplate={handleUseTemplate}
                onInspectTemplate={handleInspectTemplate}
                onNewTemplateClick={launchNewWizard}
              />
            )}

            {activeTab === "reports" && (
              <ReportsTab
                reports={reports}
                onRefresh={refreshData}
                onOpenReport={handleOpenReport}
                onNewReportClick={launchNewWizard}
              />
            )}

            {activeTab === "activity" && <ActivityTab items={activity} />}

            {activeTab === "settings" && <SettingsTab user={user} onUpdated={refreshData} />}
          </div>
        </main>
      </div>
    </div>
  );
}
