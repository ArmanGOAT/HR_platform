// Which page is shown at which address. <Layout> wraps every page: top bar + the page itself.
import { Route, Routes } from "react-router";

import Layout from "./components/Layout";
import ComingSoonPage from "./pages/ComingSoonPage";
import NotFoundPage from "./pages/NotFoundPage";
import OverviewPage from "./pages/OverviewPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<OverviewPage />} />
        {/* Placeholders: each one is replaced by the real page in its own step. */}
        <Route
          path="search"
          element={
            <ComingSoonPage
              title="Search candidates"
              description="Paste a job description and get the 50 most relevant candidates, with what matched and what is missing."
            />
          }
        />
        <Route
          path="resumes"
          element={
            <ComingSoonPage title="Resumes" description="All uploaded resumes with their processing status." />
          }
        />
        <Route
          path="resumes/:id"
          element={
            <ComingSoonPage title="Resume" description="One anonymized resume, split into its sections." />
          }
        />
        <Route
          path="upload"
          element={
            <ComingSoonPage
              title="Upload your resume"
              description="PDF, DOCX or a photo. Personal data is removed before HR sees it."
            />
          }
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
