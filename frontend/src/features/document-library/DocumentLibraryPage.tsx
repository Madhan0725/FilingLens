import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  FileSpreadsheet,
  FileText,
  Loader2,
  RefreshCw,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import {
  deleteDocument,
  extractErrorMessage,
  listDocuments,
  processDocument,
} from "../../services/api";
import type { DocumentItem } from "../../types/api";
import { formatBytes, formatDate } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";

export function DocumentLibraryPage() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await listDocuments({
        q: query.trim() || undefined,
        status: statusFilter || undefined,
        file_type: typeFilter || undefined,
      });
      setDocs(res.documents);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [query, statusFilter, typeFilter]);

  useEffect(() => {
    const timer = setTimeout(loadDocs, 180);
    return () => clearTimeout(timer);
  }, [loadDocs]);

  const handleDelete = async (doc: DocumentItem) => {
    if (!window.confirm(`Delete "${doc.original_filename}" and all extracted data?`)) return;
    setBusyId(doc.id);
    try {
      await deleteDocument(doc.id);
      setDocs((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleReprocess = async (doc: DocumentItem) => {
    setBusyId(doc.id);
    try {
      await processDocument(doc.id);
      await loadDocs();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">
            Filing Repository
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-slate-400">
            Manage uploaded PDFs, Excel workbooks, and CSV datasets.
          </p>
        </div>
        <Link
          to="/upload"
          className="w-full sm:w-auto justify-center inline-flex items-center gap-2 px-4 py-2.5 sm:py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium"
        >
          <Upload className="w-4 h-4" />
          Upload Filing
        </Link>
      </div>

      <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-3 sm:p-4 grid grid-cols-2 sm:flex sm:flex-wrap items-center gap-2.5 sm:gap-3">
        <div className="relative col-span-2 sm:flex-1 sm:min-w-[220px]">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by document name, company, CIN, or year..."
            className="w-full pl-9 pr-3 py-2 text-sm bg-[#0f172a] border border-slate-700 text-slate-100 placeholder:text-slate-500 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-[#0f172a] border border-slate-700 rounded-lg text-slate-200"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="queued">Queued</option>
          <option value="uploaded">Uploaded</option>
          <option value="failed">Failed</option>
        </select>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-[#0f172a] border border-slate-700 rounded-lg text-slate-200"
        >
          <option value="">All Formats</option>
          <option value="pdf">PDF</option>
          <option value="xlsx">XLSX</option>
          <option value="xls">XLS</option>
          <option value="csv">CSV</option>
        </select>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
        {loading ? (
          <div className="py-16 flex items-center justify-center text-slate-400 gap-2 text-sm">
            <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
            Loading filings...
          </div>
        ) : docs.length === 0 ? (
          <div className="py-16 px-6 text-center text-sm text-slate-400">
            No matching documents found. Upload a PDF, Excel, or CSV file to begin.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-800/80 text-sm">
              <thead className="bg-[#0f172a] text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3 text-left">Document</th>
                  <th className="px-4 py-3 text-left">Company</th>
                  <th className="px-4 py-3 text-left">Year(s)</th>
                  <th className="px-4 py-3 text-left">Structure</th>
                  <th className="px-4 py-3 text-left">Uploaded</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {docs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-[#0f172a]/80 transition-colors">
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-2.5">
                        {doc.file_type === "pdf" ? (
                          <FileText className="w-4 h-4 text-rose-400 shrink-0" />
                        ) : (
                          <FileSpreadsheet className="w-4 h-4 text-emerald-400 shrink-0" />
                        )}
                        <div className="min-w-0">
                          <Link
                            to={`/documents/${doc.id}`}
                            className="font-medium text-slate-100 hover:text-blue-400 truncate block max-w-xs"
                          >
                            {doc.original_filename}
                          </Link>
                          <div className="text-[11px] text-slate-500">
                            {doc.file_type.toUpperCase()} · {formatBytes(doc.file_size)}
                            {doc.file_type === "pdf" && doc.pdf_classification !== "not_applicable"
                              ? ` · ${doc.pdf_classification}`
                              : ""}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      {doc.company_name || <span className="text-slate-600">—</span>}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300 font-mono tabular-nums">
                      {doc.available_years?.length
                        ? doc.available_years.join(", ")
                        : doc.financial_year || "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400 font-mono tabular-nums">
                      {doc.file_type === "pdf"
                        ? `${doc.page_count}p · ${doc.fact_count} facts`
                        : `${doc.sheet_count} sheets · ${doc.fact_count} facts`}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {formatDate(doc.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={doc.status} />
                    </td>
                    <td className="px-5 py-3 text-right">
                      <div className="inline-flex items-center gap-2.5">
                        <Link
                          to={`/documents/${doc.id}`}
                          className="text-xs font-medium text-blue-400 hover:text-blue-300"
                        >
                          Metrics
                        </Link>
                        <Link
                          to={`/ask?doc=${doc.id}`}
                          className="text-xs font-medium text-slate-400 hover:text-slate-200"
                        >
                          Chat
                        </Link>
                        <button
                          onClick={() => handleReprocess(doc)}
                          disabled={busyId === doc.id}
                          title="Reprocess document"
                          className="p-1 text-slate-500 hover:text-slate-200 disabled:opacity-40"
                        >
                          <RefreshCw className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => handleDelete(doc)}
                          disabled={busyId === doc.id}
                          title="Delete document"
                          className="p-1 text-slate-500 hover:text-rose-400 disabled:opacity-40"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
