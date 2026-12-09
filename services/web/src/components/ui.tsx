// Small shared pieces: page title, card, status pill, and the message shown when a request fails.
import type { ReactNode } from "react";

import { ApiError, isUnavailable } from "../api/client";
import type { ResumeStatus } from "../api/types";

export function PageTitle({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      {subtitle && <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p>}
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 ${className}`}>
      {children}
    </div>
  );
}

const TONES = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300",
  red: "bg-red-50 text-red-700 ring-red-600/20 dark:bg-red-500/10 dark:text-red-300",
  blue: "bg-indigo-50 text-indigo-700 ring-indigo-600/20 dark:bg-indigo-500/10 dark:text-indigo-300",
  gray: "bg-slate-100 text-slate-600 ring-slate-500/20 dark:bg-slate-800 dark:text-slate-300",
};

export function Pill({ tone = "gray", children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}>
      {children}
    </span>
  );
}

const STATUS_TONE: Record<ResumeStatus, keyof typeof TONES> = {
  queued: "gray",
  processing: "blue",
  ready: "green",
  failed: "red",
};

export function StatusPill({ status }: { status: ResumeStatus }) {
  return <Pill tone={STATUS_TONE[status]}>{status}</Pill>;
}

/** Human-readable reason of a failed resume (Resume.error holds a short code like "needs_ocr"). */
export function failReason(error: string | null): string {
  const known: Record<string, string> = {
    needs_ocr: "The file looks like a scan and the text could not be read. Try a clearer photo or a PDF with selectable text.",
    duplicate: "This resume was already uploaded.",
    empty_text: "No text was found in the file.",
    unsupported_language: "The language of this resume is not supported yet.",
  };
  if (!error) return "Processing failed for an unknown reason.";
  return known[error] ?? `Processing failed: ${error}`;
}

/** Error box. If the endpoint is simply not built yet, says so in a friendly way instead of a scary error. */
export function ErrorNote({ error, what }: { error: ApiError; what: string }) {
  const unavailable = isUnavailable(error);
  return (
    <div
      className={`rounded-lg px-4 py-3 text-sm ${
        unavailable
          ? "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
          : "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300"
      }`}
    >
      {unavailable ? `${what} is not available yet. Please try again later.` : error.message}
    </div>
  );
}

export function Loading() {
  return <p className="text-sm text-slate-500 dark:text-slate-400">Loading…</p>;
}

export const inputClass =
  "rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900";

export const buttonClass =
  "rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50";

export const buttonLightClass =
  "rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium transition-colors hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:hover:bg-slate-800";
