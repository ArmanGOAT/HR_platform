// The frame shared by all pages: top bar with navigation, then the current page (<Outlet />).
import { NavLink, Outlet } from "react-router";

// Pages for HR. The candidate's page (upload) is the separate button on the right.
const HR_LINKS = [
  { to: "/", label: "Overview", end: true }, // end: "/" is active only on "/", not on every page
  { to: "/search", label: "Search", end: false },
  { to: "/resumes", label: "Resumes", end: false },
  { to: "/market", label: "Market radar", end: false },
];

function navLinkClass({ isActive }: { isActive: boolean }): string {
  const base = "shrink-0 rounded-md px-3 py-1.5 text-sm font-medium transition-colors";
  return isActive
    ? `${base} bg-slate-900 text-white dark:bg-white dark:text-slate-900`
    : `${base} text-slate-600 hover:bg-slate-200/70 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white`;
}

export default function Layout() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-950/80">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 sm:gap-6">
          <NavLink to="/" className="flex shrink-0 items-center gap-2 font-semibold">
            <span className="grid size-7 place-items-center rounded-md bg-indigo-600 text-xs font-bold text-white">
              HR
            </span>
            <span className="hidden sm:inline">HR Platform</span>
          </NavLink>

          {/* On a narrow screen the links scroll sideways instead of breaking the layout. */}
          <nav className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto">
            {HR_LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.end} className={navLinkClass}>
                {link.label}
              </NavLink>
            ))}
          </nav>

          <NavLink
            to="/upload"
            className="shrink-0 rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-indigo-500"
          >
            Upload resume
          </NavLink>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  );
}
