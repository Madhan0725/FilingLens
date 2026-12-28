import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  Files,
  MessageSquareText,
  Upload,
  ArrowRight,
  Loader2,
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
      <div className="flex items-center justify-center py-24 text-slate-500 gap-2 text-sm">
        <Loader2 className="w-4 h-4 animate-spin" />
        Loading dashboard...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-slate-900">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Overview of uploaded financial filings, extraction status, and system readiness.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/upload"
            className="flex-1 sm:flex-none justify-center inline-flex items-center gap-2 px-4 py-2.5 sm:py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 transition-colors"
          >
            <Upload className="w-4 h-4" />
            Upload Filing
          </Link>
          <Link
            to="/ask"
            className="flex-1 sm:flex-none justify-center inline-flex items-center gap-2 px-4 py-2.5 sm:py-2 rounded-lg bg-white border border-slate-200 text-slate-700 text-sm font-medium hover:bg-slate-50 transition-colors"
          >
            <MessageSquareText className="w-4 h-4" />
            Ask AI
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {summary && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <StatCard
              label="Total Uploaded"
              value={summary.total_documents}
              sub={`${summary.pdf_count} PDF · ${summary.spreadsheet_count} Excel/CSV`}
              icon={Files}
              tone="slate"
            />
            <StatCard
              label="Processed Documents"
              value={summary.processed_documents}
              sub={
                summary.processing_documents > 0
                  ? `${summary.processing_documents} currently processing`
                  : "Ready for Q&A & analysis"
              }
              icon={CheckCircle2}
              tone="emerald"
            />
            <StatCard
              label="Processing Failures"
              value={summary.failed_documents}
              sub={summary.failed_documents > 0 ? "Review failed uploads" : "No failures"}
              icon={AlertCircle}
              tone={summary.failed_documents > 0 ? "red" : "slate"}
            />
            <StatCard
              label="Available Financial Reports"
              value={summary.available_financial_reports}
              sub={`${summary.total_extracted_facts} extracted financial facts`}
              icon={FileText}
              tone="blue"
            />
          </div>

          {health && (
            <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-600">
              <span className="font-semibold text-slate-800 uppercase tracking-wide text-[11px]">
                System Status
              </span>
              <span className="flex items-center gap-1.5">
                <Dot ok={health.database.connected} />
                Database {health.database.connected ? "Connected" : "Offline"}
              </span>
              <span className="flex items-center gap-1.5">
                <Dot ok={health.ocr.available} />
                Tesseract OCR {health.ocr.available ? `v${health.ocr.version}` : "Unavailable"}
              </span>
              <span className="flex items-center gap-1.5">
                <Dot ok={health.ai.configured} />
                Groq AI {health.ai.configured ? "Configured" : "Not Configured"}
              </span>
              <span className="flex items-center gap-1.5">
                <Dot ok={health.retrieval.available} />
                Retrieval: {health.retrieval.backend}
              </span>
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">Recent Document Activity</h2>
              {summary.total_documents > 0 && (
                <Link
                  to="/documents"
                  className="text-xs font-medium text-blue-700 hover:underline inline-flex items-center gap-1"
                >
                  View all <ArrowRight className="w-3 h-3" />
                </Link>
              )}
            </div>

            {summary.recent_activity.length === 0 ? (
              <div className="py-16 px-6 text-center">
                <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
                  <Upload className="w-6 h-6" />
                </div>
                <h3 className="text-sm font-semibold text-slate-900">
                  No financial documents uploaded yet
                </h3>
                <p className="mt-1 text-xs text-slate-500 max-w-md mx-auto">
                  Upload an Indian financial filing PDF (digital or scanned) or an Excel/CSV workbook to extract metrics, compare financial years, and ask evidence-backed questions.
                </p>
                <Link
                  to="/upload"
                  className="mt-4 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
                >
                  <Upload className="w-3.5 h-3.5" />
                  Upload your first filing
                </Link>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-xs font-medium text-slate-500 uppercase tracking-wider">
                    <tr>
                      <th className="px-5 py-3 text-left">Document</th>
                      <th className="px-4 py-3 text-left">Company</th>
                      <th className="px-4 py-3 text-left">Year</th>
                      <th className="px-4 py-3 text-left">Facts</th>
                      <th className="px-4 py-3 text-left">Uploaded</th>
                      <th className="px-4 py-3 text-left">Status</th>
                      <th className="px-5 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {summary.recent_activity.map((doc) => (
                      <tr key={doc.id} className="hover:bg-slate-50/70">
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2.5">
                            {doc.file_type === "pdf" ? (
                              <FileText className="w-4 h-4 text-blue-600 shrink-0" />
                            ) : (
                              <FileSpreadsheet className="w-4 h-4 text-emerald-600 shrink-0" />
                            )}
                            <div className="min-w-0">
                              <div className="font-medium text-slate-900 truncate max-w-xs">
                                {doc.original_filename}
                              </div>
                              <div className="text-[11px] text-slate-500">
                                {doc.file_type.toUpperCase()} · {formatBytes(doc.file_size)}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-700">
                          {doc.company_name || <span className="text-slate-400">Not detected</span>}
                        </td>
                        <td className="px-4 py-3 text-slate-700 tabular-nums">
                          {doc.financial_year || <span className="text-slate-400">—</span>}
                        </td>
                        <td className="px-4 py-3 text-slate-700 tabular-nums">
                          {doc.fact_count}
                        </td>
                        <td className="px-4 py-3 text-slate-500 text-xs">
                          {formatDate(doc.created_at)}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={doc.status} />
                        </td>
                        <td className="px-5 py-3 text-right">
                          <Link
                            to={`/documents/${doc.id}`}
                            className="text-xs font-medium text-blue-700 hover:underline"
                          >
                            Analyze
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
  );
}

function StatCard({
  label,
  value,
  sub,
  icon: Icon,
  tone,
}: {
  label: string;
  value: number;
  sub: string;
  icon: React.ComponentType<{ className?: string }>;
  tone: "slate" | "emerald" | "red" | "blue";
}) {
  const iconStyles = {
    slate: "bg-slate-100 text-slate-700",
    emerald: "bg-emerald-50 text-emerald-700",
    red: "bg-red-50 text-red-700",
    blue: "bg-blue-50 text-blue-700",
  }[tone];

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-5 flex items-start justify-between gap-2">
      <div className="min-w-0">
        <div className="text-[11px] sm:text-xs font-medium text-slate-500">{label}</div>
        <div className="mt-1.5 sm:mt-2 text-xl sm:text-2xl font-semibold text-slate-900 tabular-nums">{value}</div>
        <div className="mt-1 text-[11px] sm:text-xs text-slate-500 truncate">{sub}</div>
      </div>
      <div className={`w-8 h-8 sm:w-9 sm:h-9 shrink-0 rounded-lg flex items-center justify-center ${iconStyles}`}>
        <Icon className="w-4 h-4 sm:w-4.5 sm:h-4.5" />
      </div>
    </div>
  );
}

function Dot({ ok }: { ok: boolean }) {
  return (
    <span className={`w-2 h-2 rounded-full ${ok ? "bg-emerald-500" : "bg-amber-500"}`} />
  );
}
