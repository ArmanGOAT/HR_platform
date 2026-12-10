// HR page: all resumes (GET /api/resumes) with filters by status and language and paging.
import { useState } from "react";
import { Link } from "react-router";

import { api } from "../api/client";
import { UploadIcon } from "../components/icons";
import { buttonClass, buttonLightClass, ErrorNote, PageTitle, Pill, Skeleton, StatusPill } from "../components/ui";
import { useLoad } from "../hooks/useLoad";

const PAGE_SIZE = 20;
const STATUSES = ["queued", "processing", "ready", "failed"];
const LANGUAGES = ["en", "ru", "uz", "unknown"];
const MAX_SKILLS = 4; // the rest is shown as "+N"

const pillSelect =
  "rounded-full border border-line bg-white px-3.5 py-1.5 text-sm text-ink/80 shadow-sm focus:border-sage-light focus:outline-none focus:ring-2 focus:ring-sage/20";

export default function ResumesPage() {
  const [status, setStatus] = useState("");
  const [language, setLanguage] = useState("");
  const [offset, setOffset] = useState(0);

  const { data, error, loading } = useLoad(
    () => api.listResumes({ status, language, limit: PAGE_SIZE, offset }),
    [status, language, offset],
  );

  // A new filter starts again from the first page.
  function setFilter(setter: (value: string) => void, value: string) {
    setter(value);
    setOffset(0);
  }

  return (
    <div>
      <PageTitle
        title="Resumes"
        subtitle="All uploaded resumes with their processing status."
        actions={<Link to="/upload" className={buttonClass}><UploadIcon className="size-4" />Upload</Link>}
      />

      <div className="mb-4 flex flex-wrap gap-2">
        <select className={pillSelect} value={status} onChange={(e) => setFilter(setStatus, e.target.value)}>
          <option value="">Any status</option>
          {STATUSES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className={pillSelect} value={language} onChange={(e) => setFilter(setLanguage, e.target.value)}>
          <option value="">Any language</option>
          {LANGUAGES.map((l) => <option key={l}>{l}</option>)}
        </select>
      </div>

      {error && <ErrorNote error={error} what="The resume list" />}
      {loading && (
        <div className="space-y-3 rounded-2xl border border-line bg-white p-5 shadow-sm">
          {[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-6 w-full" />)}
        </div>
      )}

      {data && (
        <>
          <div className="overflow-x-auto rounded-2xl border border-line bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-milk text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-3 font-medium">Title</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Language</th>
                  <th className="px-4 py-3 font-medium">Skills</th>
                  <th className="px-4 py-3 font-medium">Experience</th>
                  <th className="px-4 py-3 font-medium">Uploaded</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((r) => (
                  <tr key={r.id} className="transition-colors hover:bg-milk">
                    <td className="px-4 py-3">
                      <Link to={`/resumes/${r.id}`} className="font-medium text-ink hover:text-sage-dark">
                        {r.title ?? `Resume ${r.id.slice(0, 8)}`}
                      </Link>
                      <p className="text-xs text-muted/70">{r.source}</p>
                    </td>
                    <td className="px-4 py-3"><StatusPill status={r.status} /></td>
                    <td className="px-4 py-3">{r.language ? <Pill tone="blue">{r.language}</Pill> : <span className="text-muted/70">–</span>}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {r.skills.slice(0, MAX_SKILLS).map((s) => <Pill key={s}>{s}</Pill>)}
                        {r.skills.length > MAX_SKILLS && <Pill tone="outline">+{r.skills.length - MAX_SKILLS}</Pill>}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-ink/80">{r.experience_years != null ? `${r.experience_years} y` : "–"}</td>
                    <td className="px-4 py-3 text-muted">{r.uploaded_at.slice(0, 10)}</td>
                  </tr>
                ))}
                {data.items.length === 0 && (
                  <tr><td colSpan={6} className="px-4 py-10 text-center text-muted">No resumes found.</td></tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="mt-4 flex items-center justify-between text-sm text-muted">
            <span>
              {data.total === 0 ? 0 : offset + 1}–{Math.min(offset + PAGE_SIZE, data.total)} of {data.total}
            </span>
            <div className="flex gap-2">
              <button className={buttonLightClass} disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>Previous</button>
              <button className={buttonLightClass} disabled={offset + PAGE_SIZE >= data.total} onClick={() => setOffset(offset + PAGE_SIZE)}>Next</button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
