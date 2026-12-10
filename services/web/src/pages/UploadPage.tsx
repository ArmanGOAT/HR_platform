// Candidate page: pick files, agree to processing, upload (POST /api/resumes), then watch the status
// of every file (GET /api/resumes/{id} every 2 s) until it is ready or failed.
import { useCallback, useRef, useState } from "react";

import { api, ApiError } from "../api/client";
import type { ResumeDetail, UploadItem } from "../api/types";
import { FileIcon, UploadIcon } from "../components/icons";
import { buttonClass, Card, ErrorNote, failReason, PageTitle, Pill, StatusPill } from "../components/ui";
import { usePolling } from "../hooks/usePolling";

const MAX_FILES = 20;
const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED = /\.(pdf|docx|png|jpe?g)$/i;

/** Quick check in the browser; the gateway checks again by file content. */
function checkFile(file: File): string | null {
  if (!ALLOWED.test(file.name)) return "Only PDF, DOCX, PNG and JPG files are accepted.";
  if (file.size > MAX_BYTES) return "The file is larger than 10 MB.";
  return null;
}

const isFinished = (resume: ResumeDetail) => resume.status === "ready" || resume.status === "failed";

// One uploaded file: shows its processing status and keeps polling until it is finished.
function UploadedFile({ id, duplicate, label }: { id: string; duplicate: boolean; label: string }) {
  const load = useCallback(() => api.getResume(id), [id]);
  const { data: resume, error } = usePolling(load, 2000, isFinished);

  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-3">
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium">{label}</p>
        <ProgressBar status={resume?.status ?? "queued"} />
        {duplicate && <p className="text-xs text-muted">Already uploaded before.</p>}
        {resume?.status === "failed" && (
          <p className="text-xs text-clay-dark">{failReason(resume.error)}</p>
        )}
        {resume?.status === "ready" && resume.language && resume.language !== "en" && (
          <p className="text-xs text-amber-800">
            Saved, but only English resumes are searchable for now.
          </p>
        )}
        {error && <p className="text-xs text-clay-dark">{error.message}</p>}
      </div>
      <StatusPill status={resume?.status ?? "queued"} />
    </li>
  );
}

// Thin bar under the file name: full when finished, pulsing while the file is being processed.
function ProgressBar({ status }: { status: string }) {
  const style = { queued: "w-1/4 bg-amber-soft", processing: "w-2/3 animate-pulse bg-amber-soft", ready: "w-full bg-sage", failed: "w-full bg-clay" }[status];
  return (
    <div className="my-1.5 h-1 max-w-xs rounded-full bg-sand/40">
      <div className={`h-full rounded-full transition-all ${style}`} />
    </div>
  );
}

export default function UploadPage() {
  const [files, setFiles] = useState<File[]>([]);
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [dragging, setDragging] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<{ file: string; item: UploadItem }[]>([]);

  const problem = files.length > MAX_FILES ? `At most ${MAX_FILES} files at once.` : files.map(checkFile).find(Boolean);
  const canSend = files.length > 0 && consent && !problem && !sending;

  async function submit() {
    setSending(true);
    setError(null);
    try {
      const response = await api.uploadResumes(files);
      // Answers come in the same order as the files. The name is shown only here, in the candidate's own browser.
      setItems(response.items.map((item, i) => ({ file: files[i]?.name ?? `File ${i + 1}`, item })));
      setFiles([]);
      setConsent(false);
    } catch (exc) {
      setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageTitle
        title="Upload your resume"
        subtitle="PDF, DOCX or a photo (PNG, JPG), up to 10 MB each. Names, phones and e-mails are removed before HR sees it."
      />

      <Card className="space-y-4">
        <input ref={picker} type="file" multiple hidden accept=".pdf,.docx,.png,.jpg,.jpeg" onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
        {/* Drop zone: click to choose files or drag them here. */}
        <div
          role="button"
          tabIndex={0}
          onClick={() => picker.current?.click()}
          onKeyDown={(e) => e.key === "Enter" && picker.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); setFiles(Array.from(e.dataTransfer.files)); }}
          className={`flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed px-6 py-14 text-center transition-colors ${dragging ? "border-sage-light bg-sage-tint" : "border-line bg-milk hover:border-sage-light hover:bg-sage-tint/50"}`}
        >
          <span className="grid size-12 place-items-center rounded-full bg-sage-tint text-sage-dark"><UploadIcon className="size-6" /></span>
          <p className="mt-4 font-medium text-ink">Drop your resume here, or <span className="text-sage-dark">choose files</span></p>
          <div className="mt-3 flex flex-wrap justify-center gap-1.5">
            {["PDF", "DOCX", "PNG", "JPG"].map((t) => <Pill key={t}>{t}</Pill>)}
            <Pill tone="outline">up to 10 MB each</Pill>
          </div>
        </div>
        {files.length > 0 && (
          <ul className="space-y-1.5">
            {files.map((f, i) => (
              <li key={f.name + i} className="flex items-center gap-2 rounded-lg bg-milk px-3 py-2 text-sm">
                <FileIcon className="size-4 text-muted/70" />
                <span className="min-w-0 flex-1 truncate">{f.name}</span>
                <span className="text-xs text-muted/70">{(f.size / 1024).toFixed(0)} KB</span>
              </li>
            ))}
          </ul>
        )}
        {problem && <p className="text-sm text-clay-dark">{problem}</p>}

        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 size-4 accent-sage" />
          <span>I agree that my resume is processed and shown to HR in anonymized form (without name and contacts).</span>
        </label>

        <button className={buttonClass} disabled={!canSend} onClick={submit}>
          {sending ? "Uploading…" : "Upload"}
        </button>
        {error && <ErrorNote error={error} what="Upload" />}
      </Card>

      {items.length > 0 && (
        <Card className="mt-6">
          <h2 className="font-medium">Processing</h2>
          <ul className="mt-2 divide-y divide-line">
            {items.map(({ file, item }, i) =>
              item.id ? (
                <UploadedFile key={item.id + i} id={item.id} duplicate={!!item.duplicate} label={file} />
              ) : (
                <li key={i} className="flex items-center justify-between gap-2 py-3">
                  <div>
                    <p className="text-sm font-medium">{file}</p>
                    <p className="text-xs text-clay-dark">{item.error?.message ?? "Rejected."}</p>
                  </div>
                  <Pill tone="red">rejected</Pill>
                </li>
              ),
            )}
          </ul>
        </Card>
      )}
    </div>
  );
}
