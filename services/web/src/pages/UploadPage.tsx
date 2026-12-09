// Candidate page: pick files, agree to processing, upload (POST /api/resumes), then watch the status
// of every file (GET /api/resumes/{id} every 2 s) until it is ready or failed.
import { useCallback, useState } from "react";

import { api, ApiError } from "../api/client";
import type { ResumeDetail, UploadItem } from "../api/types";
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
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{label}</p>
        {duplicate && <p className="text-xs text-slate-500">Already uploaded before.</p>}
        {resume?.status === "failed" && (
          <p className="text-xs text-red-600 dark:text-red-400">{failReason(resume.error)}</p>
        )}
        {resume?.status === "ready" && resume.language && resume.language !== "en" && (
          <p className="text-xs text-amber-700 dark:text-amber-400">
            Saved, but only English resumes are searchable for now.
          </p>
        )}
        {error && <p className="text-xs text-red-600">{error.message}</p>}
      </div>
      <StatusPill status={resume?.status ?? "queued"} />
    </li>
  );
}

export default function UploadPage() {
  const [files, setFiles] = useState<File[]>([]);
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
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
    <div className="mx-auto max-w-2xl">
      <PageTitle
        title="Upload your resume"
        subtitle="PDF, DOCX or a photo (PNG, JPG), up to 10 MB each. Names, phones and e-mails are removed before HR sees it."
      />

      <Card className="space-y-4">
        <input
          type="file"
          multiple
          accept=".pdf,.docx,.png,.jpg,.jpeg"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
          className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-sm file:font-medium dark:file:bg-slate-800"
        />
        {files.length > 0 && (
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Selected: {files.length} file{files.length > 1 ? "s" : ""}
          </p>
        )}
        {problem && <p className="text-sm text-red-600 dark:text-red-400">{problem}</p>}

        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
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
          <ul className="mt-2 divide-y divide-slate-200 dark:divide-slate-800">
            {items.map(({ file, item }, i) =>
              item.id ? (
                <UploadedFile key={item.id + i} id={item.id} duplicate={!!item.duplicate} label={file} />
              ) : (
                <li key={i} className="flex items-center justify-between gap-2 py-3">
                  <div>
                    <p className="text-sm font-medium">{file}</p>
                    <p className="text-xs text-red-600 dark:text-red-400">{item.error?.message ?? "Rejected."}</p>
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
