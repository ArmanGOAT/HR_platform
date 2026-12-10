// The frame shared by all pages: sidebar with navigation (top bar on narrow screens) + the current page (<Outlet />).
import type { ReactElement } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { ChartIcon, FileIcon, HomeIcon, SearchIcon, UploadIcon } from "./icons";

const LINKS: { to: string; label: string; icon: ReactElement; end: boolean }[] = [
  { to: "/", label: "Overview", icon: <HomeIcon />, end: true }, // end: "/" is active only on "/"
  { to: "/search", label: "Search candidates", icon: <SearchIcon />, end: false },
  { to: "/resumes", label: "Resumes", icon: <FileIcon />, end: false },
  { to: "/upload", label: "Upload resume", icon: <UploadIcon />, end: false },
  { to: "/market", label: "Market radar", icon: <ChartIcon />, end: false },
];

function navLinkClass({ isActive }: { isActive: boolean }): string {
  const base = "flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors";
  return isActive ? `${base} bg-sage-tint text-sage-dark` : `${base} text-ink/80 hover:bg-milk hover:text-ink`;
}

function Logo() {
  return (
    <NavLink to="/" className="flex shrink-0 items-center gap-2.5 font-medium text-ink">
      <span className="grid size-8 place-items-center rounded-lg bg-sage text-xs font-bold text-white">HR</span>
      HR Platform
    </NavLink>
  );
}

export default function Layout() {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen lg:pl-60">
      {/* Wide screens: fixed sidebar. Narrow screens: the same block becomes a top bar with scrolling links. */}
      <aside className="border-b border-line bg-white lg:fixed lg:inset-y-0 lg:left-0 lg:z-10 lg:w-60 lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-4 px-4 py-3 lg:flex-col lg:items-stretch lg:gap-6 lg:px-4 lg:py-5">
          <Logo />
          <nav className="flex min-w-0 flex-1 gap-1 overflow-x-auto lg:flex-none lg:flex-col lg:overflow-visible">
            {LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.end} className={navLinkClass}>
                {link.icon}
                <span className="whitespace-nowrap">{link.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </aside>

      {/* key = address: a new page element on every route change, so the fade-in plays again */}
      <main key={pathname} className="page-enter mx-auto max-w-6xl px-4 py-8 sm:px-8 lg:py-12">
        <Outlet />
      </main>
    </div>
  );
}
