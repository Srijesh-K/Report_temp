"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Loader2, Save, Shield, Trash2, Zap } from "lucide-react";
import { api } from "@/lib/api";
import type { SettingsData, User } from "@/lib/types";

interface SettingsTabProps {
  user: User | null;
  onUpdated?: () => void;
}

export default function SettingsTab({ user, onUpdated }: SettingsTabProps) {
  const [settings, setSettings] = useState<SettingsData | null>(null);
  const [provider, setProvider] = useState<"gemini" | "openai">("gemini");
  const [geminiModel, setGeminiModel] = useState("gemini-3.5-flash");
  const [openaiModel, setOpenaiModel] = useState("gpt-4o-mini");
  const [geminiKeyInput, setGeminiKeyInput] = useState("");
  const [openaiKeyInput, setOpenaiKeyInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const load = async () => {
    try {
      const data = await api.getSettings();
      setSettings(data);
      setProvider(data.ai_provider);
      setGeminiModel(data.gemini_model);
      setOpenaiModel(data.openai_model);
    } catch (e) {
      setStatusMsg({ type: "err", text: e instanceof Error ? e.message : "Failed to load settings" });
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      const updated = await api.updateSettings({
        ai_provider: provider,
        gemini_model: geminiModel,
        openai_model: openaiModel,
        gemini_api_key: geminiKeyInput.trim() || undefined,
        openai_api_key: openaiKeyInput.trim() || undefined,
      });
      setSettings(updated);
      setGeminiKeyInput("");
      setOpenaiKeyInput("");
      setStatusMsg({ type: "ok", text: "Settings saved securely on backend." });
      onUpdated?.();
    } catch (err) {
      setStatusMsg({ type: "err", text: err instanceof Error ? err.message : "Failed to save settings" });
    } finally {
      setSaving(false);
    }
  };

  const handleClearKey = async (which: "gemini" | "openai") => {
    setSaving(true);
    setStatusMsg(null);
    try {
      const updated = await api.updateSettings(
        which === "gemini" ? { clear_gemini_key: true } : { clear_openai_key: true }
      );
      setSettings(updated);
      setStatusMsg({ type: "ok", text: `Cleared saved ${which.toUpperCase()} API key.` });
      onUpdated?.();
    } catch (err) {
      setStatusMsg({ type: "err", text: err instanceof Error ? err.message : "Failed to clear key" });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setStatusMsg(null);
    try {
      const res = await api.testSettings();
      setStatusMsg({ type: "ok", text: `${res.provider.toUpperCase()} (${res.model}): ${res.message}` });
    } catch (err) {
      setStatusMsg({ type: "err", text: err instanceof Error ? err.message : "Connection test failed" });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
        <h2 className="text-base font-bold text-slate-900">Account Profile</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl bg-slate-50 p-3.5">
            <p className="text-xs font-medium text-slate-500">Full Name</p>
            <p className="mt-1 text-sm font-semibold text-slate-900">{user?.full_name || "—"}</p>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <p className="text-xs font-medium text-slate-500">Email</p>
            <p className="mt-1 truncate text-sm font-semibold text-slate-900">{user?.email || "—"}</p>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <p className="text-xs font-medium text-slate-500">Organization</p>
            <p className="mt-1 text-sm font-semibold text-slate-900">{user?.organization || "Not specified"}</p>
          </div>
        </div>
      </div>

      <form onSubmit={handleSave} className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">AI Model & Backend API Keys</h2>
            <p className="mt-1 text-xs text-slate-500">
              API keys are encrypted and stored strictly on the backend. Never exposed to client scripts.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
            <Shield className="h-3.5 w-3.5" /> Encrypted Storage
          </span>
        </div>

        {statusMsg && (
          <div
            className={`rounded-xl border px-4 py-3 text-sm ${
              statusMsg.type === "ok"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-red-200 bg-red-50 text-red-700"
            }`}
          >
            {statusMsg.text}
          </div>
        )}

        <div>
          <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-600">
            Active AI Provider
          </label>
          <div className="grid grid-cols-2 gap-3">
            {(["gemini", "openai"] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setProvider(p)}
                className={`flex items-center justify-between rounded-xl border p-4 text-left transition ${
                  provider === p
                    ? "border-blue-600 bg-blue-50/70 ring-2 ring-blue-500/20"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div>
                  <p className="text-sm font-bold text-slate-900">
                    {p === "gemini" ? "Google Gemini API" : "OpenAI API"}
                  </p>
                  <p className="text-xs text-slate-500">
                    {p === "gemini" ? "Recommended for long structured reports" : "GPT-4o & GPT-4o-mini models"}
                  </p>
                </div>
                {provider === p && <CheckCircle2 className="h-5 w-5 text-blue-600" />}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Gemini Model
            </label>
            <input
              type="text"
              value={geminiModel}
              onChange={(e) => setGeminiModel(e.target.value)}
              placeholder="gemini-3.5-flash"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
            />
            <p className="mt-1 text-[11px] text-slate-400">e.g. gemini-3.5-flash, gemini-3.5-flash-lite, gemini-flash-latest</p>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              OpenAI Model
            </label>
            <input
              type="text"
              value={openaiModel}
              onChange={(e) => setOpenaiModel(e.target.value)}
              placeholder="gpt-4o-mini"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:bg-white"
            />
            <p className="mt-1 text-[11px] text-slate-400">e.g. gpt-4o-mini, gpt-4o</p>
          </div>
        </div>

        <div className="space-y-4 border-t border-slate-100 pt-4">
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Gemini API Key
              </label>
              {settings?.has_gemini_key && (
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-emerald-700">{settings.gemini_key_masked}</span>
                  {!settings.using_env_gemini_fallback && (
                    <button
                      type="button"
                      onClick={() => handleClearKey("gemini")}
                      className="text-xs text-red-600 hover:underline inline-flex items-center gap-1"
                    >
                      <Trash2 className="h-3 w-3" /> Clear
                    </button>
                  )}
                </div>
              )}
            </div>
            <div className="relative">
              <KeyRound className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <input
                type="password"
                value={geminiKeyInput}
                onChange={(e) => setGeminiKeyInput(e.target.value)}
                placeholder={settings?.has_gemini_key ? "Enter new key to replace saved key" : "AIza..."}
                className="w-full rounded-xl border border-slate-200 bg-slate-50/60 py-2.5 pl-10 pr-4 text-sm outline-none focus:border-blue-500 focus:bg-white"
              />
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                OpenAI API Key
              </label>
              {settings?.has_openai_key && (
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-emerald-700">{settings.openai_key_masked}</span>
                  {!settings.using_env_openai_fallback && (
                    <button
                      type="button"
                      onClick={() => handleClearKey("openai")}
                      className="text-xs text-red-600 hover:underline inline-flex items-center gap-1"
                    >
                      <Trash2 className="h-3 w-3" /> Clear
                    </button>
                  )}
                </div>
              )}
            </div>
            <div className="relative">
              <KeyRound className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <input
                type="password"
                value={openaiKeyInput}
                onChange={(e) => setOpenaiKeyInput(e.target.value)}
                placeholder={settings?.has_openai_key ? "Enter new key to replace saved key" : "sk-..."}
                className="w-full rounded-xl border border-slate-200 bg-slate-50/60 py-2.5 pl-10 pr-4 text-sm outline-none focus:border-blue-500 focus:bg-white"
              />
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <button
            type="button"
            onClick={handleTest}
            disabled={testing}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
          >
            {testing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Zap className="h-4 w-4 text-blue-600" />}
            Test Connection
          </button>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-60"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Settings
          </button>
        </div>
      </form>
    </div>
  );
}
