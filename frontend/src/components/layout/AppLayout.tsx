import { NavLink, Outlet } from "react-router-dom";
import {
  Building2,
  FileSearch,
  FolderOpen,
  LayoutDashboard,
  MessageSquareText,
  Upload,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/upload", label: "Upload Filing", icon: Upload, end: false },
  { to: "/documents", label: "Document Library", icon: FolderOpen, end: false },
  { to: "/ask", label: "Ask AI", icon: MessageSquareText, end: false },
  { to: "/companies", label: "Company Search", icon: Building2, end: false },
];

export function AppLayout() {
  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <aside className="w-60 shrink-0 bg-white border-r border-slate-200 flex flex-col">
        <div className="h-16 px-5 flex items-center gap-2.5 border-b border-slate-200">
          <div className="w-8 h-8 rounded-lg bg-slate-900 flex items-center justify-center text-white">
            <FileSearch className="w-4.5 h-4.5" />
          </div>
          <div className="leading-tight">
            <div className="text-sm font-semibold tracking-tight text-slate-900">
              FilingLens AI
            </div>
            <div className="text-[11px] text-slate-500">Financial Intelligence</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-200 text-[11px] text-slate-500 leading-relaxed">
          Deterministic Python calculations with page &amp; cell-level source verification.
        </div>
      </aside>

      <main className="flex-1 min-w-0 flex flex-col">
        <div className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
