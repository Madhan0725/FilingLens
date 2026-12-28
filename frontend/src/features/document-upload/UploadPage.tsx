import { useCallback, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  Loader2,
  Upload,
  X,
} from "lucide-react";
import { extractErrorMessage, getDocumentStatus, uploadDocument } from "../../services/api";
import type { DocumentItem } from "../../types/api";
import { formatBytes } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";

const ALLOWED_EXT = [".pdf", ".xlsx", ".xls", ".csv"];
const MAX_SIZE_BYTES = 50 * 1024 * 1024;

const PIPELINE_STEPS = [
  { key: "classification", label: "Classifying document structure" },
  { key: "extraction", label: "Extracting text & worksheet cells" },
  { key: "ocr", label: "Running OCR for scanned pages" },
  { key: "normalization", label: "Normalizing Indian financial units" },
  { key: "indexing", label: "Indexing passages for hybrid RAG" },
  { key: "completed", label: "Ready for analysis & cited Q&A" },
];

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
        if (st.status === "completed" || st.status === "failed") break;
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
    <div className="max-w-3xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">
          Upload Financial Filing
        </h1>
        <p className="mt-1 text-xs sm:text-sm text-slate-400">
          Upload Indian company reports (<span className="font-mono text-slate-300">.pdf</span>) or workbooks (<span className="font-mono text-slate-300">.xlsx</span>, <span className="font-mono text-slate-300">.xls</span>, <span className="font-mono text-slate-300">.csv</span>). Digital PDFs, scanned OCR PDFs, and multi-sheet workbooks are supported.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 sm:p-6 space-y-5"
      >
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
              ? "border-blue-500 bg-blue-500/10"
              : file
              ? "border-emerald-500/50 bg-emerald-500/5"
              : "border-slate-700 hover:border-slate-500 bg-[#0f172a]/60"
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
              <div className="w-11 h-11 rounded-xl bg-[#0b1220] border border-slate-700 flex items-center justify-center mx-auto text-blue-400 mb-3">
                <Upload className="w-5 h-5" />
              </div>
              <div className="text-sm font-medium text-white">
                Drop files here or click to browse
              </div>
              <div className="mt-1 text-xs text-slate-500">
                PDF, XLSX, XLS, CSV · Max size 50 MB
              </div>
            </>
          ) : (
            <div className="flex items-center justify-center gap-3">
              {isSpreadsheet ? (
                <FileSpreadsheet className="w-8 h-8 text-emerald-400 shrink-0" />
              ) : (
                <FileText className="w-8 h-8 text-rose-400 shrink-0" />
              )}
              <div className="text-left min-w-0">
                <div className="text-sm font-medium text-white truncate max-w-[220px] sm:max-w-sm">
                  {file.name}
                </div>
                <div className="text-xs text-slate-400">{formatBytes(file.size)}</div>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setFile(null);
                  setError("");
                }}
                className="ml-2 p-1.5 rounded-md hover:bg-slate-800 text-slate-400"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-[11px] font-medium text-slate-400 uppercase tracking-wider mb-1.5">
              Company Name (optional)
            </label>
            <input
              type="text"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="Auto-detected if omitted"
              className="w-full px-3 py-2 text-sm bg-[#0f172a] border border-slate-700 text-slate-100 placeholder:text-slate-500 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-400 uppercase tracking-wider mb-1.5">
              Financial Year (optional)
            </label>
            <input
              type="text"
              value={financialYear}
              onChange={(e) => setFinancialYear(e.target.value)}
              placeholder="e.g. FY2025"
              className="w-full px-3 py-2 text-sm bg-[#0f172a] border border-slate-700 text-slate-100 placeholder:text-slate-500 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500"
            />
          </div>
        </div>

        {error && (
          <div className="flex items-start gap-2 p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {uploading && (
          <div className="space-y-2">
            <div className="flex justify-between text-xs text-slate-400">
              <span>Uploading file...</span>
              <span className="font-mono font-medium text-blue-300">{uploadProgress}%</span>
            </div>
            <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-blue-500 transition-all duration-200"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!file || uploading}
            className="w-full sm:w-auto justify-center inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {uploading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Upload className="w-4 h-4" />
            )}
            Analyze Filing
          </button>
        </div>
      </form>

      {uploadedDoc && (
        <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 sm:p-5 space-y-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3 min-w-0">
              {uploadedDoc.status === "completed" ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-400 mt-0.5 shrink-0" />
              ) : uploadedDoc.status === "failed" ? (
                <AlertCircle className="w-5 h-5 text-rose-400 mt-0.5 shrink-0" />
              ) : (
                <Loader2 className="w-5 h-5 text-blue-400 animate-spin mt-0.5 shrink-0" />
              )}
              <div className="min-w-0">
                <div className="text-sm font-semibold text-white truncate">
                  {uploadedDoc.original_filename}
                </div>
                <div className="text-xs text-slate-400 mt-0.5">
                  Stage: <span className="font-mono text-slate-200">{jobStage.replace(/_/g, " ")}</span>
                </div>
              </div>
            </div>
            <StatusBadge status={uploadedDoc.status} />
          </div>

          <div className="bg-[#0f172a] border border-slate-800 rounded-lg p-3.5 space-y-2">
            {PIPELINE_STEPS.map((step, idx) => {
              const thresholds = [10, 25, 45, 65, 85, 100];
              const done =
                uploadedDoc.status === "completed" ||
                (uploadedDoc.status !== "failed" && jobProgress >= thresholds[idx]);
              return (
                <div key={step.key} className="flex items-center gap-2 text-xs">
                  <CheckCircle2
                    className={`w-3.5 h-3.5 shrink-0 ${
                      done ? "text-emerald-400" : "text-slate-600"
                    }`}
                  />
                  <span className={done ? "text-slate-200" : "text-slate-500"}>
                    {step.label}
                  </span>
                </div>
              );
            })}
          </div>

          {uploadedDoc.status === "failed" && uploadedDoc.error_message && (
            <div className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg p-3">
              {uploadedDoc.error_message}
            </div>
          )}

          {uploadedDoc.status === "completed" && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-[#0f172a] border border-slate-800">
                  <div className="text-slate-500 uppercase text-[10px] font-semibold">
                    {uploadedDoc.file_type === "pdf" ? "Pages" : "Worksheets"}
                  </div>
                  <div className="mt-1 text-base font-semibold text-white font-mono tabular-nums">
                    {uploadedDoc.file_type === "pdf"
                      ? uploadedDoc.page_count
                      : uploadedDoc.sheet_count}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#0f172a] border border-slate-800">
                  <div className="text-slate-500 uppercase text-[10px] font-semibold">Tables</div>
                  <div className="mt-1 text-base font-semibold text-white font-mono tabular-nums">
                    {uploadedDoc.table_count}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#0f172a] border border-slate-800">
                  <div className="text-slate-500 uppercase text-[10px] font-semibold">Facts</div>
                  <div className="mt-1 text-base font-semibold text-emerald-400 font-mono tabular-nums">
                    {uploadedDoc.fact_count}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#0f172a] border border-slate-800">
                  <div className="text-slate-500 uppercase text-[10px] font-semibold">Chunks</div>
                  <div className="mt-1 text-base font-semibold text-blue-400 font-mono tabular-nums">
                    {uploadedDoc.chunk_count}
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <Link
                  to={`/documents/${uploadedDoc.id}`}
                  className="flex-1 sm:flex-none text-center px-4 py-2.5 sm:py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium"
                >
                  Open Financial Metrics
                </Link>
                <Link
                  to={`/ask?doc=${uploadedDoc.id}`}
                  className="flex-1 sm:flex-none text-center px-4 py-2.5 sm:py-2 rounded-lg border border-slate-700 bg-[#0f172a] hover:bg-slate-800 text-slate-200 text-xs font-medium"
                >
                  Ask AI Questions
                </Link>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
