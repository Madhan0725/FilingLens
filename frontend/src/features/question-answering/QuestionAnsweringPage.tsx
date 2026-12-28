import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Calculator,
  FileSpreadsheet,
  FileText,
  Loader2,
  Send,
} from "lucide-react";
import {
  askQuestion,
  extractErrorMessage,
  getQuestionHistory,
  listDocuments,
} from "../../services/api";
import type { DocumentItem, EvidenceItem, QuestionAnswer } from "../../types/api";
import { formatLocation } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";
import { EvidenceViewer } from "../../components/evidence/EvidenceViewer";

const STARTER_QUESTIONS = [
  "What was the company's revenue in FY2025?",
  "What was its net profit?",
  "Compare revenue between FY2024 and FY2025.",
  "What were the major operating expenses?",
  "Which worksheet contains the balance sheet?",
  "Which page contains the reported cash flow?",
];

export function QuestionAnsweringPage() {
  const [searchParams] = useSearchParams();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<QuestionAnswer[]>([]);
  const [loading, setLoading] = useState(true);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [activeEvidence, setActiveEvidence] = useState<EvidenceItem | null>(null);

  useEffect(() => {
    const initialDoc = searchParams.get("doc");
    Promise.all([listDocuments({ status: "completed" }), getQuestionHistory()])
      .then(([docRes, histRes]) => {
        setDocs(docRes.documents);
        if (initialDoc && docRes.documents.some((d) => d.id === initialDoc)) {
          setSelectedDocIds([initialDoc]);
        }
        setMessages(histRes.items.reverse());
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [searchParams]);

  const toggleDoc = (id: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const submitQuestion = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned || asking) return;
    setError("");
    setAsking(true);
    try {
      const answer = await askQuestion(cleaned, selectedDocIds);
      setMessages((prev) => [...prev, answer]);
      setQuestion("");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAsking(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-slate-900">Ask AI</h1>
        <p className="mt-1 text-sm text-slate-600">
          Ask natural-language questions across one, multiple, or all processed PDF and Excel filings. Answers use hybrid RAG, deterministic Python calculations, and traceable citations.
        </p>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700 uppercase tracking-wide">
            Document Scope
          </span>
          <button
            onClick={() => setSelectedDocIds([])}
            className="text-xs text-blue-700 hover:underline font-medium"
          >
            {selectedDocIds.length === 0 ? "Searching all processed documents" : "Reset to all documents"}
          </button>
        </div>
        {loading ? (
          <div className="text-xs text-slate-500">Loading documents...</div>
        ) : docs.length === 0 ? (
          <div className="text-xs text-amber-700">
            No processed documents available yet. Upload and process a PDF or Excel file first.
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            {docs.map((doc) => {
              const active = selectedDocIds.includes(doc.id);
              return (
                <button
                  key={doc.id}
                  onClick={() => toggleDoc(doc.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border transition-colors ${
                    active
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
                  }`}
                >
                  {doc.file_type === "pdf" ? (
                    <FileText className="w-3.5 h-3.5" />
                  ) : (
                    <FileSpreadsheet className="w-3.5 h-3.5" />
                  )}
                  <span className="truncate max-w-[200px]">{doc.original_filename}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="space-y-4">
        {messages.length === 0 && (
          <div className="bg-white border border-slate-200 rounded-xl p-8 space-y-4">
            <div className="text-sm font-medium text-slate-900">Try asking:</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {STARTER_QUESTIONS.map((q) => (
                <button
                  key={q}
                  onClick={() => submitQuestion(q)}
                  disabled={asking || docs.length === 0}
                  className="text-left px-3.5 py-2.5 rounded-lg border border-slate-200 text-xs text-slate-700 hover:border-slate-400 hover:bg-slate-50 disabled:opacity-40 transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((item) => (
          <div
            key={item.answer_id}
            className="bg-white border border-slate-200 rounded-xl overflow-hidden"
          >
            <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 flex items-start justify-between gap-3">
              <div className="text-sm font-semibold text-slate-900">{item.question}</div>
              <StatusBadge status={item.verification_status} />
            </div>
            <div className="p-5 space-y-4">
              <p className="text-sm text-slate-800 whitespace-pre-wrap leading-relaxed">
                {item.answer}
              </p>

              {item.uncertainty_note && (
                <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{item.uncertainty_note}</span>
                </div>
              )}

              {item.calculations && item.calculations.length > 0 && (
                <div className="p-3.5 rounded-lg bg-blue-50/60 border border-blue-200 space-y-2">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold text-blue-800 uppercase tracking-wide">
                    <Calculator className="w-3.5 h-3.5" />
                    Deterministic Python Calculations
                  </div>
                  <div className="space-y-1.5 text-xs text-slate-800 font-mono">
                    {item.calculations.map((calc, idx) => (
                      <div key={idx} className="bg-white/80 rounded p-2 border border-blue-100 break-words overflow-x-auto">
                        {formatCalculation(calc)}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {item.evidence.length > 0 && (
                <div className="space-y-2">
                  <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wide">
                    Supporting Evidence (click to inspect source)
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {item.evidence.map((ev, idx) => (
                      <button
                        key={ev.id || idx}
                        onClick={() => setActiveEvidence(ev)}
                        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-blue-50 hover:border-blue-300 text-left text-xs transition-colors"
                      >
                        {ev.file_type === "pdf" || ev.page_number ? (
                          <FileText className="w-3.5 h-3.5 text-blue-600 shrink-0" />
                        ) : (
                          <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                        )}
                        <span className="font-medium text-slate-900 truncate max-w-[160px]">
                          {ev.document_name}
                        </span>
                        <span className="text-slate-500">{formatLocation(ev)}</span>
                        {ev.extracted_value && (
                          <span className="font-mono text-slate-700">
                            {ev.extracted_value} {ev.original_unit}
                          </span>
                        )}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="text-[11px] text-slate-400 flex flex-wrap gap-3 pt-1">
                <span>Type: {item.answer_type.replace(/_/g, " ")}</span>
                {item.provider && item.provider !== "none" && (
                  <span>
                    Provider: {item.provider}
                    {item.model ? ` (${item.model})` : ""}
                  </span>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      {error && (
        <div className="flex items-start gap-2 p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion(question);
        }}
        className="sticky bottom-16 lg:bottom-4 bg-white border border-slate-300 rounded-xl shadow-md p-2 flex items-center gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about your uploaded filings..."
          className="flex-1 min-w-0 px-3 py-2 text-sm focus:outline-none"
          disabled={asking}
        />
        <button
          type="submit"
          disabled={!question.trim() || asking}
          className="shrink-0 inline-flex items-center gap-1.5 px-3.5 sm:px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
        >
          {asking ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          <span className="hidden sm:inline">Ask</span>
        </button>
      </form>

      <EvidenceViewer evidence={activeEvidence} onClose={() => setActiveEvidence(null)} />
    </div>
  );
}

function formatCalculation(calc: Record<string, unknown>): string {
  const type = String(calc.type || "");
  if (type === "yoy_comparison") {
    const ch = calc.change as Record<string, string | null> | null;
    if (!calc.compatible || !ch) {
      return `${calc.metric_label}: Incompatible comparison (${calc.from_year} vs ${calc.to_year})`;
    }
    return `${calc.metric_label} (${calc.from_year} → ${calc.to_year}): ${calc.from_value_formatted} → ${calc.to_value_formatted} | Diff: ${ch.absolute_difference_formatted} (${ch.percentage_change ?? "N/A"}%, ${ch.direction})`;
  }
  if (type === "expense_sum") {
    return `Total Operating Expenses (${calc.financial_year || "latest"}): ${calc.formatted} across ${calc.count} categories`;
  }
  if (type === "highest_expense") {
    return `Highest Expense (${calc.financial_year || "latest"}): ${calc.metric_label} = ${calc.formatted}`;
  }
  if (type === "margin") {
    return `${calc.label}: ${calc.percentage !== null ? `${calc.percentage}%` : "Unavailable"}`;
  }
  if (type === "worksheet_inventory") {
    const sheets = (calc.sheets as { sheet_name: string }[]) || [];
    return `Worksheets found: ${sheets.map((s) => s.sheet_name).join(", ")}`;
  }
  return JSON.stringify(calc);
}
