// Which page is shown at which address. <Layout> wraps every page: top bar + the page itself.
import { Route, Routes } from "react-router";

import Layout from "./components/Layout";
import NotFoundPage from "./pages/NotFoundPage";
import MarketPage from "./pages/MarketPage";
import OverviewPage from "./pages/OverviewPage";
import ResumeDetailPage from "./pages/ResumeDetailPage";
import ResumesPage from "./pages/ResumesPage";
import SearchPage from "./pages/SearchPage";
import UploadPage from "./pages/UploadPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<OverviewPage />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="resumes" element={<ResumesPage />} />
        <Route path="resumes/:id" element={<ResumeDetailPage />} />
        <Route path="upload" element={<UploadPage />} />
        <Route path="market" element={<MarketPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
