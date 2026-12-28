import { useCallback, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  Loader2,
  Upload,
  AlertCircle,
  X,
} from "lucide-react";
import { extractErrorMessage, getDocumentStatus, uploadDocument } from "../../services/api";
import type { DocumentItem } from "../../types/api";
import { formatBytes } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";

const ALLOWED_EXT = [".pdf", ".xlsx", ".xls", ".csv"];
const MAX_SIZE_BYTES = 50 * 1024 * 1024;

export function UploadPage() {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [companyName, setCompanyName] = useState("");
  const [financialYear, setFinancialYear] = useState("");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadedDoc, setUploadedDoc] = useState<DocumentItem | null>(null);
  const [jobStage, setJobStage] = useState("");
  const [jobProgress, setJobProgress] = useState(0);

  const validateAndSelect = useCallback((candidate: File | null) => {
    setError("");
    setUploadedDoc(null);
    if (!candidate) return;
    const ext = "." + (candidate.name.split(".").pop() || "").toLowerCase();
    if (!ALLOWED_EXT.includes(ext)) {
      setError(`Unsupported file type "${ext}". Allowed formats: PDF, XLSX, XLS, CSV.`);
      return;
    }
    if (candidate.size === 0) {
      setError("Selected file is empty.");
      return;
    }
    if (candidate.size > MAX_SIZE_BYTES) {
      setError("File exceeds maximum allowed size of 50 MB.");
      return;
    }
    setFile(candidate);
  }, []);

  const pollStatus = async (docId: string) => {
    for (let i = 0; i < 120; i++) {
      await new Promise((r) => setTimeout(r, 1500));
      try {
        const st = await getDocumentStatus(docId);
        setJobStage(st.job?.stage || st.status);
        setJobProgress(st.job?.progress ?? (st.status === "completed" ? 100 : 10));
        setUploadedDoc((prev) =>
          prev
            ? {
                ...prev,
                status: st.status,
                error_message: st.error_message,
                pdf_classification: st.pdf_classification,
                page_count: st.page_count,
                sheet_count: st.sheet_count,
                table_count: st.table_count,
                fact_count: st.fact_count,
                chunk_count: st.chunk_count,
              }
            : prev
        );
        if (st.status === "completed" || st.status === "failed") {
          break;
        }
      } catch {
        break;
      }
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a PDF, Excel, or CSV file first.");
      return;
    }
    setError("");
    setUploading(true);
    setUploadProgress(0);
    setJobStage("uploading");
    setJobProgress(0);

    try {
      const doc = await uploadDocument(
        file,
        {
          company_name: companyName.trim() || undefined,
          financial_year: financialYear.trim() || undefined,
          auto_process: true,
        },
        (pct) => setUploadProgress(pct)
      );
      setUploadedDoc(doc);
      setUploading(false);
      setJobStage(doc.latest_job?.stage || "queued");
      setJobProgress(doc.latest_job?.progress || 5);
      if (doc.status === "queued" || doc.status === "processing") {
        await pollStatus(doc.id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
      setUploading(false);
    }
  };

  const isSpreadsheet = file ? /\.(xlsx|xls|csv)$/i.test(file.name) : false;

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Upload Filing</h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload Indian company annual reports, financial statements (`.pdf`), or workbooks (`.xlsx`, `.xls`, `.csv`). Digital PDFs, scanned PDFs (OCR), and multi-sheet workbooks are supported.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="bg-white border border-slate-200 rounded-xl p-4 sm:p-6 space-y-5">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            validateAndSelect(e.dataTransfer.files?.[0] || null);
          }}
          onClick={() => inputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-6 sm:p-10 text-center cursor-pointer transition-colors ${
            dragging
              ? "border-blue-500 bg-blue-50/50"
              : file
              ? "border-emerald-300 bg-emerald-50/30"
              : "border-slate-300 hover:border-slate-400 bg-slate-50/60"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.xlsx,.xls,.csv"
            className="hidden"
            onChange={(e) => validateAndSelect(e.target.files?.[0] || null)}
          />
          {!file ? (
            <>
              <div className="w-11 h-11 rounded-xl bg-white border border-slate-200 flex items-center justify-center mx-auto text-slate-500 mb-3">
                <Upload className="w-5 h-5" />
              </div>
              <div className="text-sm font-medium text-slate-900">
                Drag and drop a file here, or click to browse
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Supported: PDF, XLSX, XLS, CSV · Max size: 50 MB
              </div>
            </>
          ) : (
            <div className="flex items-center justify-center gap-3">
              {isSpreadsheet ? (
                <FileSpreadsheet className="w-8 h-8 text-emerald-600" />
              ) : (
                <FileText className="w-8 h-8 text-blue-600" />
              )}
              <div className="text-left">
                <div className="text-sm font-medium text-slate-900">{file.name}</div>
                <div className="text-xs text-slate-500">{formatBytes(file.size)}</div>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setFile(null);
                  setError("");
                }}
                className="ml-3 p-1 rounded-md hover:bg-slate-200 text-slate-500"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Company Name (optional)
            </label>
            <input
              type="text"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="Auto-detected if omitted"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/10 focus:border-slate-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Financial Year (optional)
            </label>
            <input
              type="text"
              value={financialYear}
              onChange={(e) => setFinancialYear(e.target.value)}
              placeholder="e.g. FY2025 (auto-detected if omitted)"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/10 focus:border-slate-500"
            />
          </div>
        </div>

        {error && (
          <div className="flex items-start gap-2 p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {uploading && (
          <div className="space-y-2">
            <div className="flex justify-between text-xs text-slate-600">
              <span>Uploading file...</span>
              <span className="tabular-nums font-medium">{uploadProgress}%</span>
            </div>
            <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
              <div
                className="h-full bg-slate-900 transition-all duration-200"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!file || uploading}
            className="w-full sm:w-auto justify-center inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {uploading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Upload className="w-4 h-4" />
            )}
            Upload &amp; Process
          </button>
        </div>
      </form>

      {uploadedDoc && (
        <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              {uploadedDoc.status === "completed" ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600 mt-0.5" />
              ) : uploadedDoc.status === "failed" ? (
                <AlertCircle className="w-5 h-5 text-red-600 mt-0.5" />
              ) : (
                <Loader2 className="w-5 h-5 text-amber-600 animate-spin mt-0.5" />
              )}
              <div>
                <div className="text-sm font-semibold text-slate-900">
                  {uploadedDoc.original_filename}
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  Stage: <strong className="text-slate-700">{jobStage.replace(/_/g, " ")}</strong>
                </div>
              </div>
            </div>
            <StatusBadge status={uploadedDoc.status} />
          </div>

          {(uploadedDoc.status === "queued" || uploadedDoc.status === "processing") && (
            <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
              <div
                className="h-full bg-blue-600 transition-all duration-300"
                style={{ width: `${Math.max(5, jobProgress)}%` }}
              />
            </div>
          )}

          {uploadedDoc.status === "failed" && uploadedDoc.error_message && (
            <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg p-3">
              {uploadedDoc.error_message}
            </div>
          )}

          {uploadedDoc.status === "completed" && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-500">
                    {uploadedDoc.file_type === "pdf" ? "Pages" : "Worksheets"}
                  </div>
                  <div className="mt-1 font-semibold text-slate-900 tabular-nums">
                    {uploadedDoc.file_type === "pdf"
                      ? uploadedDoc.page_count
                      : uploadedDoc.sheet_count}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-500">Tables</div>
                  <div className="mt-1 font-semibold text-slate-900 tabular-nums">
                    {uploadedDoc.table_count}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-500">Extracted Facts</div>
                  <div className="mt-1 font-semibold text-slate-900 tabular-nums">
                    {uploadedDoc.fact_count}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-500">Indexed Chunks</div>
                  <div className="mt-1 font-semibold text-slate-900 tabular-nums">
                    {uploadedDoc.chunk_count}
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <Link
                  to={`/documents/${uploadedDoc.id}`}
                  className="flex-1 sm:flex-none text-center px-4 py-2.5 sm:py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
                >
                  Open Financial Analysis
                </Link>
                <Link
                  to={`/ask?doc=${uploadedDoc.id}`}
                  className="flex-1 sm:flex-none text-center px-4 py-2.5 sm:py-2 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-medium hover:bg-slate-50"
                >
                  Ask Questions
                </Link>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
