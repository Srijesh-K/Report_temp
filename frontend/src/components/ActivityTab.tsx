"use client";

import { Activity, Clock } from "lucide-react";
import type { ActivityItem } from "@/lib/types";

interface ActivityTabProps {
  items: ActivityItem[];
}

export default function ActivityTab({ items }: ActivityTabProps) {
  if (items.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white py-16 text-center">
        <Activity className="mx-auto h-9 w-9 text-slate-300" />
        <p className="mt-3 text-sm text-slate-500">No workspace activity yet.</p>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
      <h2 className="mb-5 text-base font-bold text-slate-900">Workspace Activity History</h2>
      <div className="space-y-4">
        {items.map((item) => (
          <div
            key={item.id}
            className="flex flex-col justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3 sm:flex-row sm:items-center"
          >
            <div>
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-blue-100 px-2 py-0.5 text-[10px] font-bold uppercase text-blue-700">
                  {item.entity_type}
                </span>
                <p className="text-sm font-semibold text-slate-900">{item.title}</p>
              </div>
              {item.details && <p className="mt-1 text-xs text-slate-600">{item.details}</p>}
            </div>
            <span className="inline-flex shrink-0 items-center gap-1.5 text-xs text-slate-400">
              <Clock className="h-3.5 w-3.5" />
              {new Date(item.created_at).toLocaleString()}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
