// Entry point: mounts the React app into <div id="root"> of index.html.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";

import App from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {/* BrowserRouter reads the address bar, so every page has its own URL (/search, /upload, ...). */}
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
