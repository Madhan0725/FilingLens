import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  Files,
  Loader2,
  MessageSquareText,
  Upload,
} from "lucide-react";
import { extractErrorMessage, getDashboardSummary, getHealth } from "../../services/api";
import type { DashboardSummary, HealthResponse } from "../../types/api";
import { formatBytes, formatDate } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([getDashboardSummary(), getHealth()])
      .then(([s, h]) => {
        if (!active) return;
        setSummary(s);
        setHealth(h);
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-400 gap-2 text-sm">
        <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
        Loading workspace...
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[270px_1fr] gap-5 items-start">
      {/* Left control rail (Reference 1 style) */}
      <aside className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 space-y-4">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
            Research Workspace
          </span>
          <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-300 border border-blue-500/25">
            INDIA
          </span>
        </div>

        <div className="space-y-2">
          <Link
            to="/upload"
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium transition-colors"
          >
            <Upload className="w-4 h-4" />
            Upload Filing
          </Link>
          <Link
            to="/ask"
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-[#0f172a] hover:bg-slate-800 border border-slate-700 text-slate-200 text-sm font-medium transition-colors"
          >
            <MessageSquareText className="w-4 h-4 text-blue-400" />
            Ask AI Chat
          </Link>
        </div>

        {health && (
          <div className="bg-[#0f172a] border border-slate-800 rounded-lg p-3.5 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
                System Pipeline
              </span>
              <span
                className={`text-[10px] font-semibold uppercase ${
                  health.database.connected ? "text-emerald-400" : "text-amber-400"
                }`}
              >
                {health.database.connected ? "Ready" : "Degraded"}
              </span>
            </div>
            <div className="space-y-2 text-xs">
              <PipelineRow ok={health.database.connected} label="Database" detail={health.database.connected ? "Connected" : "Offline"} />
              <PipelineRow ok={health.ocr.available} label="Tesseract OCR" detail={health.ocr.available ? `v${health.ocr.version}` : "Unavailable"} />
              <PipelineRow ok={health.ai.configured} label="Groq AI" detail={health.ai.configured ? "Ready" : "Not configured"} />
              <PipelineRow ok={health.retrieval.available} label="Hybrid RAG" detail={health.retrieval.backend} />
            </div>
          </div>
        )}

        <Link
          to="/upload"
          className="block border border-dashed border-slate-700 hover:border-blue-500/60 bg-[#0f172a]/50 rounded-lg p-4 text-center transition-colors"
        >
          <Upload className="w-4 h-4 text-slate-400 mx-auto mb-1.5" />
          <div className="text-xs font-medium text-slate-300">Drop PDF, XLSX, XLS, CSV</div>
          <div className="text-[10px] text-slate-500 mt-0.5">Up to 50 MB · OCR supported</div>
        </Link>
      </aside>

      {/* Main dashboard panel */}
      <div className="space-y-5 min-w-0">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">
            Financial Intelligence Overview
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-slate-400">
            Track uploaded Indian company filings, extracted financial facts, and processing status.
          </p>
        </div>

        {error && (
          <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
            {error}
          </div>
        )}

        {summary && (
          <>
            <div className="grid grid-cols-2 xl:grid-cols-4 gap-3 sm:gap-4">
              <StatCard
                label="Total Uploaded"
                value={summary.total_documents}
                sub={`${summary.pdf_count} PDF · ${summary.spreadsheet_count} Excel/CSV`}
                icon={Files}
                accent="text-blue-400"
              />
              <StatCard
                label="Processed"
                value={summary.processed_documents}
                sub={
                  summary.processing_documents > 0
                    ? `${summary.processing_documents} in progress`
                    : "Ready for Q&A"
                }
                icon={CheckCircle2}
                accent="text-emerald-400"
              />
              <StatCard
                label="Failures"
                value={summary.failed_documents}
                sub={summary.failed_documents > 0 ? "Review uploads" : "No errors"}
                icon={AlertCircle}
                accent={summary.failed_documents > 0 ? "text-rose-400" : "text-slate-400"}
              />
              <StatCard
                label="Financial Reports"
                value={summary.available_financial_reports}
                sub={`${summary.total_extracted_facts} extracted facts`}
                icon={FileText}
                accent="text-sky-400"
              />
            </div>

            <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 sm:px-5 py-3.5 border-b border-slate-800 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-white">Recent Filing Activity</h2>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    Click any filing to open the Financial Metrics cockpit
                  </p>
                </div>
                {summary.total_documents > 0 && (
                  <Link
                    to="/documents"
                    className="text-xs font-medium text-blue-400 hover:text-blue-300 inline-flex items-center gap-1"
                  >
                    All files <ArrowRight className="w-3 h-3" />
                  </Link>
                )}
              </div>

              {summary.recent_activity.length === 0 ? (
                <div className="py-16 px-6 text-center">
                  <div className="w-12 h-12 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400 flex items-center justify-center mx-auto mb-3">
                    <Upload className="w-5 h-5" />
                  </div>
                  <h3 className="text-sm font-semibold text-white">
                    No financial filings uploaded yet
                  </h3>
                  <p className="mt-1 text-xs text-slate-400 max-w-md mx-auto">
                    Upload a digital or scanned PDF or an Excel/CSV workbook to extract metrics, compare financial years, and ask verified questions.
                  </p>
                  <Link
                    to="/upload"
                    className="mt-4 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium"
                  >
                    <Upload className="w-3.5 h-3.5" />
                    Upload your first filing
                  </Link>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-800/80 text-sm">
                    <thead className="bg-[#0f172a] text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
                      <tr>
                        <th className="px-4 sm:px-5 py-3 text-left">Document</th>
                        <th className="px-4 py-3 text-left">Company</th>
                        <th className="px-4 py-3 text-left">Year</th>
                        <th className="px-4 py-3 text-right">Facts</th>
                        <th className="px-4 py-3 text-left">Uploaded</th>
                        <th className="px-4 py-3 text-left">Status</th>
                        <th className="px-4 sm:px-5 py-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {summary.recent_activity.map((doc) => (
                        <tr key={doc.id} className="hover:bg-[#0f172a]/80 transition-colors">
                          <td className="px-4 sm:px-5 py-3">
                            <div className="flex items-center gap-2.5">
                              {doc.file_type === "pdf" ? (
                                <FileText className="w-4 h-4 text-rose-400 shrink-0" />
                              ) : (
                                <FileSpreadsheet className="w-4 h-4 text-emerald-400 shrink-0" />
                              )}
                              <div className="min-w-0">
                                <Link
                                  to={`/documents/${doc.id}`}
                                  className="font-medium text-slate-100 hover:text-blue-400 truncate block max-w-[220px]"
                                >
                                  {doc.original_filename}
                                </Link>
                                <div className="text-[11px] text-slate-500">
                                  {doc.file_type.toUpperCase()} · {formatBytes(doc.file_size)}
                                </div>
                              </div>
                            </div>
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-300">
                            {doc.company_name || <span className="text-slate-600">—</span>}
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-300 font-mono tabular-nums">
                            {doc.financial_year || <span className="text-slate-600">—</span>}
                          </td>
                          <td className="px-4 py-3 text-xs text-right text-slate-200 font-mono tabular-nums">
                            {doc.fact_count}
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-500">
                            {formatDate(doc.created_at)}
                          </td>
                          <td className="px-4 py-3">
                            <StatusBadge status={doc.status} />
                          </td>
                          <td className="px-4 sm:px-5 py-3 text-right">
                            <Link
                              to={`/documents/${doc.id}`}
                              className="text-xs font-medium text-blue-400 hover:text-blue-300"
                            >
                              Analyze →
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function PipelineRow({ ok, label, detail }: { ok: boolean; label: string; detail: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-2 min-w-0">
        <CheckCircle2 className={`w-3.5 h-3.5 shrink-0 ${ok ? "text-emerald-400" : "text-amber-400"}`} />
        <span className="text-slate-300 truncate">{label}</span>
      </div>
      <span className="text-[11px] text-slate-500 font-mono truncate max-w-[110px]">{detail}</span>
    </div>
  );
}

function StatCard({
  label,
  value,
  sub,
  icon: Icon,
  accent,
}: {
  label: string;
  value: number;
  sub: string;
  icon: React.ComponentType<{ className?: string }>;
  accent: string;
}) {
  return (
    <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 flex items-start justify-between gap-2">
      <div className="min-w-0">
        <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
          {label}
        </div>
        <div className="mt-2 text-2xl font-semibold text-white font-mono tabular-nums">
          {value}
        </div>
        <div className="mt-1 text-[11px] text-slate-500 truncate">{sub}</div>
      </div>
      <div className="w-8 h-8 rounded-lg bg-[#0f172a] border border-slate-800 flex items-center justify-center shrink-0">
        <Icon className={`w-4 h-4 ${accent}`} />
      </div>
    </div>
  );
}
