// One resume: language, skills, title, experience and the anonymized text by section. Can be deleted.
import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { api, ApiError } from "../api/client";
import type { ResumeDetail, Section } from "../api/types";
import { buttonLightClass, Card, ErrorNote, failReason, Loading, PageTitle, Pill, StatusPill } from "../components/ui";
import { usePolling } from "../hooks/usePolling";

const SECTION_ORDER: Section[] = ["summary", "experience", "project", "education", "skills", "other"];
const isFinished = (resume: ResumeDetail) => resume.status === "ready" || resume.status === "failed";

export default function ResumeDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const load = useCallback(() => api.getResume(id), [id]);
  // Polls only while the resume is still being processed.
  const { data: resume, error } = usePolling(load, 2000, isFinished);

  const [confirming, setConfirming] = useState(false);
  const [deleteError, setDeleteError] = useState<ApiError | null>(null);

  async function remove() {
    try {
      await api.deleteResume(id);
      navigate("/resumes");
    } catch (exc) {
      setDeleteError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
    }
  }

  if (error && !resume) {
    return (
      <div className="space-y-4">
        <ErrorNote error={error} what="This resume" />
        <Link to="/resumes" className="text-sm underline">Back to the list</Link>
      </div>
    );
  }
  if (!resume) return <Loading />;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link to="/resumes" className="mb-2 inline-block text-sm text-muted hover:text-sage-dark">← All resumes</Link>
      <PageTitle title={resume.title ?? `Resume ${resume.id.slice(0, 8)}`} subtitle="Anonymized resume card" />

      <Card className="space-y-3">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <StatusPill status={resume.status} />
          <span>Language: <b>{resume.language ?? "–"}</b></span>
          <span>Experience: <b>{resume.experience_years != null ? `${resume.experience_years} years` : "–"}</b></span>
          {resume.pages != null && <span>Pages: <b>{resume.pages}</b></span>}
          {resume.ocr_used && <Pill>text from OCR</Pill>}
          {resume.status === "ready" && !resume.supported && <Pill tone="amber">not searchable (English only for now)</Pill>}
        </div>
        {resume.status === "failed" && <p className="text-sm text-clay-dark">{failReason(resume.error)}</p>}
        {(resume.status === "queued" || resume.status === "processing") && (
          <p className="text-sm text-muted">Still processing, this page updates by itself.</p>
        )}
        {resume.skills.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {resume.skills.map((s) => <Pill key={s} tone="blue">{s}</Pill>)}
          </div>
        )}
      </Card>

      {SECTION_ORDER.map((section) => {
        const chunks = resume.chunks.filter((c) => c.section === section);
        if (chunks.length === 0) return null;
        return (
          <Card key={section}>
            <h2 className="mb-3 text-xs font-medium uppercase tracking-wide text-muted">{section}</h2>
            <div className="space-y-3">
              {chunks.map((c) => <p key={c.id} className="whitespace-pre-line text-sm">{c.text}</p>)}
            </div>
          </Card>
        );
      })}

      <Card>
        {!confirming ? (
          <button className={buttonLightClass} onClick={() => setConfirming(true)}>Delete this resume</button>
        ) : (
          <div className="space-y-3">
            <p className="text-sm">Delete this resume from the database, the file storage and the search index? This cannot be undone.</p>
            <div className="flex gap-2">
              <button className="rounded-md bg-clay-dark px-3 py-1.5 text-sm shadow-sm font-medium text-white hover:bg-clay" onClick={remove}>
                Yes, delete
              </button>
              <button className={buttonLightClass} onClick={() => setConfirming(false)}>Cancel</button>
            </div>
            {deleteError && <ErrorNote error={deleteError} what="Deleting" />}
          </div>
        )}
      </Card>
    </div>
  );
}
