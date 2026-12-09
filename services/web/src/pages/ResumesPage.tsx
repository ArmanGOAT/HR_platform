// HR page: all resumes (GET /api/resumes) with filters by status and language and paging.
import { useState } from "react";
import { Link } from "react-router";

import { api } from "../api/client";
import { ErrorNote, inputClass, Loading, PageTitle, Pill, StatusPill, buttonLightClass } from "../components/ui";
import { useLoad } from "../hooks/useLoad";

const PAGE_SIZE = 20;
const STATUSES = ["queued", "processing", "ready", "failed"];
const LANGUAGES = ["en", "ru", "uz", "unknown"];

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
      <PageTitle title="Resumes" subtitle="All uploaded resumes with their processing status." />

      <div className="mb-4 flex flex-wrap gap-3">
        <select className={inputClass} value={status} onChange={(e) => setFilter(setStatus, e.target.value)}>
          <option value="">Any status</option>
          {STATUSES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className={inputClass} value={language} onChange={(e) => setFilter(setLanguage, e.target.value)}>
          <option value="">Any language</option>
          {LANGUAGES.map((l) => <option key={l}>{l}</option>)}
        </select>
      </div>

      {error && <ErrorNote error={error} what="The resume list" />}
      {loading && <Loading />}

      {data && (
        <>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-2">Title</th>
                  <th className="px-4 py-2">Status</th>
                  <th className="px-4 py-2">Language</th>
                  <th className="px-4 py-2">Experience</th>
                  <th className="px-4 py-2">Source</th>
                  <th className="px-4 py-2">Uploaded</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {data.items.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                    <td className="px-4 py-2">
                      <Link to={`/resumes/${r.id}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-400">
                        {r.title ?? `Resume ${r.id.slice(0, 8)}`}
                      </Link>
                    </td>
                    <td className="px-4 py-2"><StatusPill status={r.status} /></td>
                    <td className="px-4 py-2">{r.language ?? "–"}</td>
                    <td className="px-4 py-2">{r.experience_years != null ? `${r.experience_years} y` : "–"}</td>
                    <td className="px-4 py-2"><Pill>{r.source}</Pill></td>
                    <td className="px-4 py-2 text-slate-500">{r.uploaded_at.slice(0, 10)}</td>
                  </tr>
                ))}
                {data.items.length === 0 && (
                  <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No resumes found.</td></tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="mt-4 flex items-center justify-between text-sm text-slate-500">
            <span>
              {data.total === 0 ? 0 : offset + 1}–{Math.min(offset + PAGE_SIZE, data.total)} of {data.total}
            </span>
            <div className="flex gap-2">
              <button className={buttonLightClass} disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>
                Previous
              </button>
              <button className={buttonLightClass} disabled={offset + PAGE_SIZE >= data.total} onClick={() => setOffset(offset + PAGE_SIZE)}>
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
