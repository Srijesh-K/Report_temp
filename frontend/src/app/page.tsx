"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  FileText,
  Layers,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { getToken } from "@/lib/api";

export default function HomePage() {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setSignedIn(Boolean(getToken()));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
              <Sparkles className="h-5 w-5 text-blue-400" />
            </div>
            <span className="text-lg font-bold tracking-tight text-slate-900">
              ReportForge <span className="text-blue-600">AI</span>
            </span>
          </div>
          <div className="flex items-center gap-3">
            {signedIn ? (
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
              >
                Open Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100"
                >
                  Sign In
                </Link>
                <Link
                  href="/login?mode=register"
                  className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800"
                >
                  Get Started <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-16 lg:py-24">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="mx-auto max-w-3xl text-center"
        >
          <span className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3.5 py-1 text-xs font-semibold text-blue-700">
            <Layers className="h-3.5 w-3.5" /> Template-Preserving AI Document Engine
          </span>
          <h1 className="mt-6 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
            Generate New Reports That Match Your{" "}
            <span className="text-blue-600">Exact Reference Template</span>
          </h1>
          <p className="mt-5 text-lg leading-relaxed text-slate-600">
            Upload any reference report in PDF, DOCX, or DOC. ReportForge AI extracts its typography,
            margins, cover page, headers, footers, tables, and section hierarchy—then authors an
            entirely new, fact-grounded report inside that same visual identity.
          </p>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
            <Link
              href={signedIn ? "/dashboard" : "/login?mode=register"}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-3.5 text-sm font-semibold text-white shadow-md shadow-blue-600/20 transition hover:bg-blue-700"
            >
              Start Forging Reports <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/login"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-6 py-3.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"
            >
              Sign In to Workspace
            </Link>
          </div>
        </motion.div>

        <div className="mt-20 grid gap-6 md:grid-cols-3">
          {[
            {
              icon: UploadCloud,
              title: "1. Deep Template Extraction",
              desc: "Parses DOCX XML and PDF layout geometry—fonts, colors, margins, headers, footers, page numbers, cover pages, and table schemas.",
            },
            {
              icon: ShieldCheck,
              title: "2. Zero-Hallucination Grounding",
              desc: "Generates fresh prose and tables strictly from your notes and supporting documents. Missing metrics are flagged for review, never fabricated.",
            },
            {
              icon: FileCheck2,
              title: "3. Edit, Preview & Export",
              desc: "Edit sections inline, regenerate individual paragraphs with AI, inspect every rendered page, and export to DOCX, PDF, or Print.",
            },
          ].map((card, idx) => (
            <motion.div
              key={card.title}
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.1 * (idx + 1) }}
              className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                <card.icon className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-lg font-semibold text-slate-900">{card.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{card.desc}</p>
            </motion.div>
          ))}
        </div>

        <div className="mt-14 rounded-2xl border border-slate-200/80 bg-slate-900 p-8 text-white shadow-lg sm:p-10">
          <div className="grid items-center gap-8 lg:grid-cols-2">
            <div>
              <h2 className="text-2xl font-bold tracking-tight">Built for Visual Fidelity</h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-300">
                Unlike generic AI text generators, ReportForge AI reuses original DOCX base styles,
                cover layouts, headers, footers, and tables—or reconstructs PDF layout blueprints into
                clean, editable Word and PDF documents.
              </p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {[
                "Preserves DOCX styles & sections",
                "Extracts PDF fonts, margins & tables",
                "Reusable saved template library",
                "Page-by-page live preview & print",
              ].map((item) => (
                <div
                  key={item}
                  className="flex items-center gap-2.5 rounded-xl bg-slate-800/80 px-4 py-3 text-sm text-slate-100"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-blue-400" />
                  <span>{item}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
