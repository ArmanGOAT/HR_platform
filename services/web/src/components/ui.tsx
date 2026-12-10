// Small shared pieces of the design system: page header, card, badges, buttons, skeleton, error note.
import type { CSSProperties, ReactNode } from "react";

import { ApiError, isUnavailable } from "../api/client";
import type { ResumeStatus } from "../api/types";

/** Page header: title, one-line subtitle and optional actions on the right. */
export function PageTitle({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-2xl font-medium tracking-tight text-ink">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

/** Section title inside a page. */
export function SectionTitle({ children }: { children: ReactNode }) {
  return <h2 className="mb-3 text-base font-medium text-ink">{children}</h2>;
}

export function Card({ children, className = "", style }: { children: ReactNode; className?: string; style?: CSSProperties }) {
  return <div style={style} className={`rounded-2xl border border-line bg-white p-6 shadow-sm shadow-ink/5 transition duration-200 hover:-translate-y-0.5 hover:shadow-md hover:shadow-ink/10 ${className}`}>{children}</div>;
}

const TONES = {
  green: "bg-sage-tint text-sage-dark ring-sage/30",
  amber: "bg-amber-soft/15 text-amber-800 ring-amber-soft/40",
  red: "bg-clay/10 text-clay-dark ring-clay/30",
  blue: "bg-sage-tint text-sage-dark ring-sage/30",
  gray: "bg-sand/40 text-ink/80 ring-muted/30",
  outline: "bg-white text-muted ring-line",
};

export type Tone = keyof typeof TONES;

/** Small rounded badge / chip. */
export function Pill({ tone = "gray", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}>
      {children}
    </span>
  );
}

const STATUS_TONE: Record<ResumeStatus, Tone> = {
  queued: "amber",
  processing: "amber",
  ready: "green",
  failed: "red",
};

const DOT: Record<ResumeStatus, string> = {
  queued: "bg-amber-soft",
  processing: "bg-amber-soft animate-pulse",
  ready: "bg-sage",
  failed: "bg-clay",
};

export function StatusPill({ status }: { status: ResumeStatus }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[STATUS_TONE[status]]}`}>
      <span className={`size-1.5 rounded-full ${DOT[status]}`} />
      {status}
    </span>
  );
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
    <div className={`rounded-lg border px-4 py-3 text-sm ${unavailable ? "border-line bg-sand/40 text-ink/80" : "border-clay/30 bg-clay/10 text-clay-dark"}`}>
      {unavailable ? `${what} is not available yet. Please try again later.` : error.message}
    </div>
  );
}

/** Grey pulsing block shown while data is loading. */
export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`shimmer rounded-md ${className}`} />;
}

export function Loading() {
  return (
    <div className="space-y-3">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-24 w-full" />
    </div>
  );
}

export const inputClass =
  "rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink shadow-sm placeholder:text-muted/70 focus:border-sage-light focus:outline-none focus:ring-2 focus:ring-sage/20";

export const buttonClass =
  "inline-flex items-center justify-center gap-2 rounded-lg bg-sage px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-sage-dark disabled:cursor-not-allowed disabled:opacity-50";

export const buttonLightClass =
  "inline-flex items-center justify-center gap-2 rounded-lg border border-line bg-white px-3 py-1.5 text-sm font-medium text-ink/80 shadow-sm transition-colors hover:bg-milk disabled:cursor-not-allowed disabled:opacity-50";
