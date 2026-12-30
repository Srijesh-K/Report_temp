"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut, FileText } from "lucide-react";
import { authUrl } from "@/lib/api";

interface DocumentPagePreviewProps {
  previewUrls: string[];
  title?: string;
  emptyMessage?: string;
  maxHeightClass?: string;
  cacheBuster?: string | number;
}

export default function DocumentPagePreview({
  previewUrls,
  title = "Document Preview",
  emptyMessage = "No rendered pages available yet.",
  maxHeightClass = "h-[560px]",
  cacheBuster = "",
}: DocumentPagePreviewProps) {
  const [pageIdx, setPageIdx] = useState(0);
  const [zoom, setZoom] = useState(100);

  if (!previewUrls || previewUrls.length === 0) {
    return (
      <div className="flex h-72 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/70 p-6 text-center">
        <FileText className="h-9 w-9 text-slate-300" />
        <p className="mt-2 text-sm text-slate-500">{emptyMessage}</p>
      </div>
    );
  }

  const safeIdx = Math.min(pageIdx, previewUrls.length - 1);
  const rawUrl = previewUrls[safeIdx];
  const imgSrc = authUrl(cacheBuster ? `${rawUrl}?v=${cacheBuster}` : rawUrl);

  return (
    <div className="flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-slate-100/80 shadow-inner">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2.5">
        <span className="text-xs font-semibold text-slate-700">{title}</span>
        <div className="flex items-center gap-2">
          <div className="flex items-center rounded-lg border border-slate-200 bg-slate-50 px-1 py-0.5">
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(60, z - 15))}
              className="rounded p-1 text-slate-600 hover:bg-white hover:text-slate-900"
              title="Zoom out"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="min-w-[44px] text-center text-xs font-medium text-slate-700">{zoom}%</span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(160, z + 15))}
              className="rounded p-1 text-slate-600 hover:bg-white hover:text-slate-900"
              title="Zoom in"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-1.5 py-0.5">
            <button
              type="button"
              disabled={safeIdx === 0}
              onClick={() => setPageIdx((p) => Math.max(0, p - 1))}
              className="rounded p-1 text-slate-600 hover:bg-white disabled:opacity-40"
              title="Previous page"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>
            <span className="px-1.5 text-xs font-medium text-slate-700">
              Page {safeIdx + 1} / {previewUrls.length}
            </span>
            <button
              type="button"
              disabled={safeIdx >= previewUrls.length - 1}
              onClick={() => setPageIdx((p) => Math.min(previewUrls.length - 1, p + 1))}
              className="rounded p-1 text-slate-600 hover:bg-white disabled:opacity-40"
              title="Next page"
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Main page canvas */}
      <div className={`overflow-auto p-5 ${maxHeightClass}`}>
        <div className="mx-auto flex justify-center">
          <img
            src={imgSrc}
            alt={`Page ${safeIdx + 1}`}
            style={{ width: `${zoom}%`, maxWidth: `${zoom * 7}px` }}
            className="rounded-lg border border-slate-300/80 bg-white shadow-md transition-all"
          />
        </div>
      </div>

      {/* Thumbnail strip for multi-page docs */}
      {previewUrls.length > 1 && (
        <div className="flex gap-2 overflow-x-auto border-t border-slate-200 bg-white/90 px-3 py-2">
          {previewUrls.map((url, idx) => {
            const thumbSrc = authUrl(cacheBuster ? `${url}?v=${cacheBuster}` : url);
            return (
              <button
                key={url + idx}
                type="button"
                onClick={() => setPageIdx(idx)}
                className={`relative shrink-0 overflow-hidden rounded-lg border-2 transition ${
                  idx === safeIdx ? "border-blue-600 ring-2 ring-blue-500/20" : "border-slate-200 opacity-75 hover:opacity-100"
                }`}
              >
                <img src={thumbSrc} alt={`Thumb ${idx + 1}`} className="h-16 w-12 object-cover bg-white" />
                <span className="absolute bottom-0 right-0 rounded-tl bg-slate-900/75 px-1 text-[10px] font-medium text-white">
                  {idx + 1}
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
