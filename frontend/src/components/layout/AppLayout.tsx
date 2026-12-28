import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Building2,
  FileSearch,
  FolderOpen,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  Upload,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", shortLabel: "Home", icon: LayoutDashboard, end: true },
  { to: "/documents", label: "Files", shortLabel: "Files", icon: FolderOpen, end: false },
  { to: "/upload", label: "Upload", shortLabel: "Upload", icon: Upload, end: false },
  { to: "/ask", label: "Ask AI", shortLabel: "Ask AI", icon: MessageSquareText, end: false },
  { to: "/companies", label: "Companies", shortLabel: "Search", icon: Building2, end: false },
];

export function AppLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const location = useLocation();
  const isAskPage = location.pathname.startsWith("/ask");

  return (
    <div className="min-h-screen flex flex-col bg-[#080e1a] text-slate-100 overflow-x-hidden">
      {/* Top command bar */}
      <header className="sticky top-0 z-30 h-14 px-4 lg:px-5 bg-[#0b1220]/95 backdrop-blur border-b border-slate-800/90 flex items-center justify-between gap-4">
        <NavLink to="/" className="flex items-center gap-2.5 shrink-0">
          <div className="w-8 h-8 rounded-lg bg-blue-600/20 border border-blue-500/40 flex items-center justify-center text-blue-400">
            <FileSearch className="w-4 h-4" />
          </div>
          <div className="leading-tight flex items-center gap-2">
            <span className="text-sm font-semibold tracking-tight text-white">
              FilingLens AI
            </span>
            <span className="hidden sm:inline text-xs text-slate-400 font-normal">
              Financial Intelligence
            </span>
          </div>
        </NavLink>

        {/* Desktop top pill navigation */}
        <nav className="hidden lg:flex items-center gap-1 bg-[#0f172a] border border-slate-800 rounded-lg p-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                  isActive
                    ? "bg-blue-600/20 text-blue-300 border border-blue-500/35"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/70 border border-transparent"
                }`
              }
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/25 text-[11px] font-medium text-emerald-300">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            Verified RAG
          </span>
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="lg:hidden p-2 -mr-1 rounded-lg text-slate-300 hover:bg-slate-800"
            aria-label="Open navigation menu"
          >
            <Menu className="w-5 h-5" />
          </button>
        </div>
      </header>

      {/* Mobile slide-over drawer */}
      {drawerOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/65"
            onClick={() => setDrawerOpen(false)}
          />
          <aside className="relative w-72 max-w-[82vw] bg-[#0b1220] border-r border-slate-800 h-full shadow-2xl flex flex-col">
            <div className="h-14 px-4 flex items-center justify-between border-b border-slate-800">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-blue-600/20 border border-blue-500/40 flex items-center justify-center text-blue-400">
                  <FileSearch className="w-4 h-4" />
                </div>
                <span className="text-sm font-semibold text-white">FilingLens AI</span>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="p-2 rounded-lg text-slate-400 hover:bg-slate-800 hover:text-white"
                aria-label="Close navigation menu"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1">
              {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={() => setDrawerOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3.5 py-3 rounded-lg text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-blue-600/20 text-blue-300 border border-blue-500/35"
                        : "text-slate-300 hover:bg-slate-800/70"
                    }`
                  }
                >
                  <Icon className="w-4.5 h-4.5 shrink-0" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
            <div className="p-4 border-t border-slate-800 text-xs text-slate-500 leading-relaxed">
              Deterministic Python calculations with page &amp; cell-level source verification.
            </div>
          </aside>
        </div>
      )}

      <main className="flex-1 min-w-0 flex flex-col">
        <div
          className={
            isAskPage
              ? "flex-1 w-full pb-16 lg:pb-0"
              : "flex-1 p-4 sm:p-5 lg:p-6 pb-24 lg:pb-8 max-w-[1600px] w-full mx-auto"
          }
        >
          <Outlet />
        </div>
      </main>

      {/* Mobile bottom tab bar */}
      <nav
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-[#0b1220]/95 backdrop-blur border-t border-slate-800 grid grid-cols-5"
        style={{ paddingBottom: "env(safe-area-inset-bottom, 0px)" }}
        aria-label="Mobile navigation"
      >
        {NAV_ITEMS.map(({ to, shortLabel, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-2.5 gap-0.5 text-[10px] font-medium transition-colors ${
                isActive ? "text-blue-400" : "text-slate-500 hover:text-slate-300"
              }`
            }
          >
            <Icon className="w-4.5 h-4.5" />
            <span>{shortLabel}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
