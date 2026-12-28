import { useEffect, useState } from "react";
import { FileSpreadsheet, FileText, X, Loader2, ExternalLink } from "lucide-react";
import { apiOrigin, extractErrorMessage, getDocumentPage, getDocumentSheets } from "../../services/api";
import type { DocumentPageDetail, EvidenceItem, WorkbookSheet } from "../../types/api";
import { StatusBadge } from "../common/StatusBadge";

interface EvidenceViewerProps {
  evidence: EvidenceItem | null;
  onClose: () => void;
}

function highlightExcerpt(text: string, snippet: string) {
  const cleanSnippet = (snippet || "").trim().slice(0, 80);
  if (!cleanSnippet || cleanSnippet.length < 3) return text;
  const idx = text.toLowerCase().indexOf(cleanSnippet.toLowerCase());
  if (idx === -1) return text;
  return (
    <>
      {text.slice(0, idx)}
      <mark>{text.slice(idx, idx + cleanSnippet.length)}</mark>
      {text.slice(idx + cleanSnippet.length)}
    </>
  );
}

export function EvidenceViewer({ evidence, onClose }: EvidenceViewerProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [pageDetail, setPageDetail] = useState<DocumentPageDetail | null>(null);
  const [sheetDetail, setSheetDetail] = useState<WorkbookSheet | null>(null);
  const [viewMode, setViewMode] = useState<"image" | "text">("image");

  useEffect(() => {
    if (!evidence) return;
    let active = true;
    setLoading(true);
    setError("");
    setPageDetail(null);
    setSheetDetail(null);

    const load = async () => {
      try {
        if (evidence.page_number) {
          const data = await getDocumentPage(evidence.document_id, evidence.page_number);
          if (!active) return;
          setPageDetail(data);
          setViewMode(data.image_url ? "image" : "text");
        } else if (evidence.sheet_name) {
          const data = await getDocumentSheets(evidence.document_id);
          if (!active) return;
          const match = data.sheets.find((s) => s.sheet_name === evidence.sheet_name) || data.sheets[0];
          setSheetDetail(match || null);
        }
      } catch (err) {
        if (active) setError(extractErrorMessage(err));
      } finally {
        if (active) setLoading(false);
      }
    };

    load();
    return () => {
      active = false;
    };
  }, [evidence]);

  if (!evidence) return null;

  const isSpreadsheet = Boolean(evidence.sheet_name && !evidence.page_number);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-[1px]">
      <div className="w-full sm:max-w-2xl bg-[#0b1220] h-full shadow-2xl border-l border-slate-800 flex flex-col">
        <div className="px-4 sm:px-5 py-3.5 sm:py-4 border-b border-slate-800 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-medium text-slate-400 uppercase tracking-wide">
              {isSpreadsheet ? (
                <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" />
              ) : (
                <FileText className="w-3.5 h-3.5 text-blue-400" />
              )}
              <span>Source Evidence</span>
              <StatusBadge status={evidence.verification_status} />
            </div>
            <h3 className="mt-1 text-base font-semibold text-white truncate">
              {evidence.document_name}
            </h3>
            <div className="mt-1 text-xs text-slate-400 flex flex-wrap gap-3">
              {evidence.page_number && <span>Page {evidence.page_number}</span>}
              {evidence.sheet_name && <span>Worksheet: {evidence.sheet_name}</span>}
              {evidence.cell_reference && (
                <span className="font-mono font-medium text-slate-200">
                  Cell: {evidence.cell_reference}
                </span>
              )}
              {evidence.extracted_value && (
                <span>
                  Original: <strong className="text-slate-200">{evidence.extracted_value}</strong>{" "}
                  {evidence.original_unit}
                </span>
              )}
              {evidence.normalized_value && (
                <span>
                  Normalized: <strong className="text-emerald-300">{evidence.normalized_value}</strong>
                </span>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            aria-label="Close evidence viewer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-4 sm:px-5 py-3 bg-[#0f172a] border-b border-slate-800">
          <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
            Cited Excerpt
          </div>
          <div className="text-xs text-slate-200 bg-[#080e1a] border border-amber-500/30 rounded-lg p-3 font-mono whitespace-pre-wrap break-words leading-relaxed max-h-36 overflow-y-auto">
            {evidence.excerpt || "No excerpt stored."}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4 sm:p-5">
          {loading && (
            <div className="flex items-center justify-center py-16 text-slate-400 gap-2 text-sm">
              <Loader2 className="w-4 h-4 animate-spin" />
              Loading original source...
            </div>
          )}

          {error && (
            <div className="p-4 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
              {error}
            </div>
          )}

          {!loading && !error && pageDetail && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-xs text-slate-400">
                  Extraction: <strong className="text-slate-200">{pageDetail.extraction_method}</strong>
                  {pageDetail.ocr_confidence !== null && (
                    <span className="ml-2">
                      OCR confidence: <strong className="text-slate-200">{pageDetail.ocr_confidence}%</strong>
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  {pageDetail.image_url && (
                    <>
                      <button
                        onClick={() => setViewMode("image")}
                        className={`px-2.5 py-1 text-xs rounded-md border ${
                          viewMode === "image"
                            ? "bg-blue-600/25 text-blue-300 border-blue-500/40"
                            : "bg-[#0f172a] text-slate-400 border-slate-700 hover:text-slate-200"
                        }`}
                      >
                        Page Image
                      </button>
                      <button
                        onClick={() => setViewMode("text")}
                        className={`px-2.5 py-1 text-xs rounded-md border ${
                          viewMode === "text"
                            ? "bg-blue-600/25 text-blue-300 border-blue-500/40"
                            : "bg-[#0f172a] text-slate-400 border-slate-700 hover:text-slate-200"
                        }`}
                      >
                        Extracted Text
                      </button>
                    </>
                  )}
                  <a
                    href={`${apiOrigin}/api/v1/documents/${evidence.document_id}/file#page=${evidence.page_number}`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded-md border border-slate-700 bg-[#0f172a] text-slate-300 hover:text-white"
                  >
                    <ExternalLink className="w-3 h-3" />
                    PDF
                  </a>
                </div>
              </div>

              {viewMode === "image" && pageDetail.image_url ? (
                <div className="space-y-2">
                  <div className="border border-slate-800 rounded-lg overflow-hidden bg-white">
                    <img
                      src={`${apiOrigin}${pageDetail.image_url}`}
                      alt={`Page ${pageDetail.page_number}`}
                      className="w-full h-auto"
                    />
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Switch to &ldquo;Extracted Text&rdquo; to inspect the highlighted passage directly.
                  </div>
                </div>
              ) : (
                <div className="p-4 border border-slate-800 rounded-lg bg-[#0f172a] text-xs text-slate-200 whitespace-pre-wrap font-mono leading-relaxed">
                  {pageDetail.text
                    ? highlightExcerpt(
                        pageDetail.text,
                        evidence.extracted_value || evidence.excerpt.slice(0, 60)
                      )
                    : "No extracted text on this page."}
                </div>
              )}
            </div>
          )}

          {!loading && !error && sheetDetail && (
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span>
                  Worksheet: <strong className="text-slate-200">{sheetDetail.sheet_name}</strong> ({sheetDetail.row_count} rows)
                </span>
                {sheetDetail.detected_unit && (
                  <span>
                    Unit: <strong className="text-slate-200">{sheetDetail.detected_unit}</strong>
                  </span>
                )}
              </div>
              <div className="border border-slate-800 rounded-lg overflow-auto max-h-[55vh] bg-[#0f172a]">
                <table className="min-w-full text-xs border-collapse">
                  <tbody>
                    {sheetDetail.preview_rows.map((row, rIdx) => (
                      <tr key={rIdx} className="border-b border-slate-800/80 last:border-0">
                        {row.map((cell) => {
                          const isHighlighted =
                            evidence.cell_reference &&
                            cell.ref.toUpperCase() === evidence.cell_reference.toUpperCase();
                          return (
                            <td
                              key={cell.ref}
                              title={`${cell.ref}${cell.formula ? ` · ${cell.formula}` : ""}`}
                              className={`px-2.5 py-1.5 border-r border-slate-800/60 whitespace-nowrap font-mono ${
                                isHighlighted
                                  ? "bg-amber-500/25 font-semibold text-amber-200 ring-2 ring-inset ring-amber-400"
                                  : "text-slate-300"
                              }`}
                            >
                              <span className="text-[10px] text-slate-500 mr-1.5">{cell.ref}</span>
                              {cell.value || <span className="text-slate-600">—</span>}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
