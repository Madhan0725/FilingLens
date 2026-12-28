import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Calculator,
  ChevronDown,
  ChevronUp,
  Copy,
  Check,
  ExternalLink,
  FileSpreadsheet,
  FileText,
  Loader2,
  MessageSquarePlus,
  Search,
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
  const [historySearch, setHistorySearch] = useState("");
  const [messages, setMessages] = useState<QuestionAnswer[]>([]);
  const [expandedSources, setExpandedSources] = useState<Record<string, boolean>>({});
  const [expandedCards, setExpandedCards] = useState<Record<string, boolean>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [activeEvidence, setActiveEvidence] = useState<EvidenceItem | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const initialDoc = searchParams.get("doc");
    Promise.all([listDocuments({ status: "completed" }), getQuestionHistory()])
      .then(([docRes, histRes]) => {
        setDocs(docRes.documents);
        if (initialDoc && docRes.documents.some((d) => d.id === initialDoc)) {
          setSelectedDocIds([initialDoc]);
        }
        const ordered = [...histRes.items].reverse();
        setMessages(ordered);
        const openDefaults: Record<string, boolean> = {};
        if (ordered.length > 0) {
          openDefaults[ordered[ordered.length - 1].answer_id] = true;
        }
        setExpandedSources(openDefaults);
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [searchParams]);

  const filteredHistory = useMemo(() => {
    const q = historySearch.trim().toLowerCase();
    return [...messages]
      .reverse()
      .filter((m) => !q || m.question.toLowerCase().includes(q));
  }, [messages, historySearch]);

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
      setExpandedSources((prev) => ({ ...prev, [answer.answer_id]: true }));
      if (answer.evidence[0]?.id) {
        setExpandedCards((prev) => ({ ...prev, [answer.evidence[0].id!]: true }));
      }
      setQuestion("");
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 120);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAsking(false);
    }
  };

  const copyExcerpt = (id: string, text: string) => {
    navigator.clipboard?.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[270px_1fr] min-h-[calc(100vh-3.5rem)]">
      {/* Left Conversation / Scope Sidebar (Reference 2 style) */}
      <aside className="hidden lg:flex flex-col bg-[#0b1220] border-r border-slate-800 h-[calc(100vh-3.5rem)] sticky top-14">
        <div className="p-3.5 border-b border-slate-800 space-y-2.5">
          <button
            onClick={() => document.getElementById("qa-input")?.focus()}
            className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 border border-blue-500/35 text-blue-300 text-xs font-medium transition-colors"
          >
            <MessageSquarePlus className="w-3.5 h-3.5" />
            New Question
          </button>
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={historySearch}
              onChange={(e) => setHistorySearch(e.target.value)}
              placeholder="Search questions..."
              className="w-full pl-8 pr-2.5 py-1.5 text-xs bg-[#0f172a] border border-slate-800 rounded-md text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-blue-500/50"
            />
          </div>
        </div>

        <div className="p-3 border-b border-slate-800 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
              Document Scope
            </span>
            {selectedDocIds.length > 0 && (
              <button
                onClick={() => setSelectedDocIds([])}
                className="text-[10px] text-blue-400 hover:underline"
              >
                All
              </button>
            )}
          </div>
          {loading ? (
            <div className="text-xs text-slate-500">Loading...</div>
          ) : docs.length === 0 ? (
            <div className="text-[11px] text-amber-400">No processed filings yet.</div>
          ) : (
            <div className="space-y-1 max-h-40 overflow-y-auto pr-1">
              {docs.map((doc) => {
                const active = selectedDocIds.includes(doc.id);
                return (
                  <button
                    key={doc.id}
                    onClick={() => toggleDoc(doc.id)}
                    className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-left text-[11px] border transition-colors ${
                      active
                        ? "bg-blue-600/20 text-blue-200 border-blue-500/40"
                        : "bg-transparent text-slate-400 border-transparent hover:bg-slate-800/70 hover:text-slate-200"
                    }`}
                  >
                    {doc.file_type === "pdf" ? (
                      <FileText className="w-3.5 h-3.5 shrink-0 text-rose-400" />
                    ) : (
                      <FileSpreadsheet className="w-3.5 h-3.5 shrink-0 text-emerald-400" />
                    )}
                    <span className="truncate">{doc.original_filename}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-1">
          <div className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider px-1 mb-1.5">
            History ({filteredHistory.length})
          </div>
          {filteredHistory.length === 0 ? (
            <div className="text-[11px] text-slate-600 px-1">No past questions yet.</div>
          ) : (
            filteredHistory.map((item) => (
              <a
                key={item.answer_id}
                href={`#msg-${item.answer_id}`}
                className="block px-2.5 py-2 rounded-md text-xs text-slate-400 hover:text-slate-100 hover:bg-slate-800/70 truncate"
              >
                {item.question}
              </a>
            ))
          )}
        </div>
      </aside>

      {/* Main Chat Column */}
      <div className="flex flex-col min-w-0 bg-[#080e1a]">
        {/* Mobile document scope strip */}
        <div className="lg:hidden px-4 py-3 bg-[#0b1220] border-b border-slate-800 flex items-center gap-2 overflow-x-auto">
          <span className="text-[10px] font-semibold text-slate-500 uppercase shrink-0">
            Scope:
          </span>
          <button
            onClick={() => setSelectedDocIds([])}
            className={`px-2.5 py-1 rounded-md text-xs border shrink-0 ${
              selectedDocIds.length === 0
                ? "bg-blue-600/20 text-blue-300 border-blue-500/40"
                : "bg-[#0f172a] text-slate-400 border-slate-800"
            }`}
          >
            All ({docs.length})
          </button>
          {docs.map((doc) => {
            const active = selectedDocIds.includes(doc.id);
            return (
              <button
                key={doc.id}
                onClick={() => toggleDoc(doc.id)}
                className={`px-2.5 py-1 rounded-md text-xs border shrink-0 max-w-[160px] truncate ${
                  active
                    ? "bg-blue-600/20 text-blue-300 border-blue-500/40"
                    : "bg-[#0f172a] text-slate-400 border-slate-800"
                }`}
              >
                {doc.original_filename}
              </button>
            );
          })}
        </div>

        {/* Thread messages */}
        <div className="flex-1 p-4 sm:p-6 max-w-4xl w-full mx-auto space-y-6">
          {messages.length === 0 && (
            <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-6 sm:p-8 space-y-4 mt-4">
              <div>
                <h1 className="text-lg font-semibold text-white">Ask FilingLens AI</h1>
                <p className="mt-1 text-xs sm:text-sm text-slate-400">
                  Ask questions across your uploaded PDFs and Excel workbooks. Every answer cites verifiable source pages or cells and uses deterministic Python calculations.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {STARTER_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    onClick={() => submitQuestion(q)}
                    disabled={asking || docs.length === 0}
                    className="text-left px-3.5 py-2.5 rounded-lg bg-[#0f172a] border border-slate-800 text-xs text-slate-300 hover:border-blue-500/40 hover:text-white disabled:opacity-40 transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((item) => {
            const sourcesOpen = expandedSources[item.answer_id] ?? false;
            return (
              <div key={item.answer_id} id={`msg-${item.answer_id}`} className="space-y-3">
                {/* User bubble */}
                <div className="flex justify-end">
                  <div className="max-w-[85%] sm:max-w-[75%] px-4 py-2.5 rounded-xl bg-[#1e293b] border border-slate-700 text-sm text-slate-100">
                    {item.question}
                  </div>
                </div>

                {/* AI Assistant response card (Reference 2 style) */}
                <div className="bg-[#0f172a] border border-slate-800 rounded-xl p-4 sm:p-5 space-y-4">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2.5">
                      <span className="w-7 h-7 rounded-lg bg-blue-600 flex items-center justify-center text-[11px] font-bold text-white">
                        AI
                      </span>
                      <span className="text-xs font-semibold text-white">FilingLens Assistant</span>
                      {item.model && (
                        <span className="hidden sm:inline text-[11px] font-mono text-slate-500">
                          {item.model}
                        </span>
                      )}
                    </div>
                    <StatusBadge status={item.verification_status} />
                  </div>

                  <p className="text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
                    {item.answer}
                    {item.evidence.length > 0 && (
                      <span className="ml-1.5 inline-flex flex-wrap gap-1 align-middle">
                        {item.evidence.map((ev, idx) => (
                          <button
                            key={ev.id || idx}
                            onClick={() => setActiveEvidence(ev)}
                            className="text-[11px] font-medium text-blue-400 hover:text-blue-300 hover:underline"
                          >
                            [Doc {idx + 1}]
                          </button>
                        ))}
                      </span>
                    )}
                  </p>

                  {item.uncertainty_note && (
                    <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs">
                      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{item.uncertainty_note}</span>
                    </div>
                  )}

                  {item.calculations && item.calculations.length > 0 && (
                    <div className="p-3.5 rounded-lg bg-[#080e1a] border border-sky-500/25 space-y-2">
                      <div className="flex items-center gap-1.5 text-[10px] font-semibold text-sky-400 uppercase tracking-wider">
                        <Calculator className="w-3.5 h-3.5" />
                        Deterministic Python Calculations
                      </div>
                      <div className="space-y-1.5 text-xs text-slate-200 font-mono">
                        {item.calculations.map((calc, idx) => (
                          <div
                            key={idx}
                            className="bg-[#0b1220] rounded p-2 border border-slate-800 break-words overflow-x-auto"
                          >
                            {formatCalculation(calc)}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Collapsible Sources (N) accordion (Reference 2 style) */}
                  {item.evidence.length > 0 && (
                    <div className="pt-2 border-t border-slate-800/90 space-y-2.5">
                      <div className="flex items-center justify-between">
                        <button
                          onClick={() =>
                            setExpandedSources((prev) => ({
                              ...prev,
                              [item.answer_id]: !sourcesOpen,
                            }))
                          }
                          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300 hover:text-white"
                        >
                          <FileText className="w-3.5 h-3.5 text-slate-400" />
                          <span>Sources ({item.evidence.length})</span>
                          {sourcesOpen ? (
                            <ChevronUp className="w-3.5 h-3.5" />
                          ) : (
                            <ChevronDown className="w-3.5 h-3.5" />
                          )}
                        </button>
                      </div>

                      {sourcesOpen && (
                        <div className="space-y-2">
                          {item.evidence.map((ev, idx) => {
                            const cardKey = ev.id || `${item.answer_id}-${idx}`;
                            const isOpen = expandedCards[cardKey] ?? idx === 0;
                            const pct =
                              ev.relevance_score && ev.relevance_score > 0
                                ? Math.min(99, Math.round(ev.relevance_score * 100))
                                : null;
                            const scoreTone =
                              pct === null
                                ? "bg-slate-700/40 text-slate-300 border-slate-600/40"
                                : pct >= 60
                                ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                                : pct >= 35
                                ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
                                : "bg-rose-500/15 text-rose-300 border-rose-500/30";
                            return (
                              <div
                                key={cardKey}
                                className="rounded-lg bg-[#0b1220] border border-slate-800 overflow-hidden"
                              >
                                <button
                                  onClick={() =>
                                    setExpandedCards((prev) => ({
                                      ...prev,
                                      [cardKey]: !isOpen,
                                    }))
                                  }
                                  className="w-full px-3.5 py-2.5 flex items-center justify-between gap-2 text-left hover:bg-[#131d31] transition-colors"
                                >
                                  <div className="flex items-center gap-2 min-w-0">
                                    <span className="w-5 h-5 rounded bg-blue-600/20 border border-blue-500/30 text-blue-300 text-[10px] font-mono font-semibold flex items-center justify-center shrink-0">
                                      {idx + 1}
                                    </span>
                                    {ev.file_type === "pdf" || ev.page_number ? (
                                      <FileText className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                                    ) : (
                                      <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                                    )}
                                    <span className="text-xs font-medium text-slate-200 truncate">
                                      {ev.document_name}
                                    </span>
                                    <span className="hidden sm:inline text-[11px] text-slate-500 shrink-0">
                                      {formatLocation(ev)}
                                    </span>
                                  </div>
                                  <div className="flex items-center gap-2 shrink-0">
                                    {pct !== null && (
                                      <span
                                        className={`px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold border ${scoreTone}`}
                                      >
                                        {pct}%
                                      </span>
                                    )}
                                    {isOpen ? (
                                      <ChevronUp className="w-3.5 h-3.5 text-slate-500" />
                                    ) : (
                                      <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
                                    )}
                                  </div>
                                </button>
                                {isOpen && (
                                  <div className="px-3.5 pb-3 pt-1 space-y-2.5 border-t border-slate-800/70">
                                    <blockquote className="text-xs text-slate-300 bg-[#080e1a] border border-slate-800 rounded-md p-3 font-mono whitespace-pre-wrap break-words leading-relaxed">
                                      &ldquo;{ev.excerpt}&rdquo;
                                    </blockquote>
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                      <div className="flex items-center gap-2 text-[11px] text-slate-400">
                                        <span>{formatLocation(ev)}</span>
                                        {ev.extracted_value && (
                                          <span className="font-mono text-slate-200">
                                            {ev.extracted_value} {ev.original_unit}
                                          </span>
                                        )}
                                        <StatusBadge status={ev.verification_status} />
                                      </div>
                                      <div className="flex items-center gap-1.5">
                                        <button
                                          onClick={() => setActiveEvidence(ev)}
                                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-[11px] font-medium text-slate-200"
                                        >
                                          <ExternalLink className="w-3 h-3" />
                                          View Document
                                        </button>
                                        <button
                                          onClick={() => copyExcerpt(cardKey, ev.excerpt)}
                                          className="p-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300"
                                          title="Copy excerpt"
                                        >
                                          {copiedId === cardKey ? (
                                            <Check className="w-3 h-3 text-emerald-400" />
                                          ) : (
                                            <Copy className="w-3 h-3" />
                                          )}
                                        </button>
                                      </div>
                                    </div>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          <div ref={bottomRef} />
        </div>

        {error && (
          <div className="max-w-4xl w-full mx-auto px-4 sm:px-6 pb-2">
            <div className="flex items-start gap-2 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          </div>
        )}

        {/* Bottom pinned dark composer */}
        <div className="sticky bottom-14 lg:bottom-0 bg-[#080e1a]/95 backdrop-blur border-t border-slate-800/80 p-3 sm:p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitQuestion(question);
            }}
            className="max-w-4xl mx-auto bg-[#0f172a] border border-slate-700 focus-within:border-blue-500/60 rounded-xl p-1.5 flex items-center gap-2"
          >
            <input
              id="qa-input"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask FilingLens AI..."
              className="flex-1 min-w-0 px-3 py-2 text-sm bg-transparent text-slate-100 placeholder:text-slate-500 focus:outline-none"
              disabled={asking}
            />
            <button
              type="submit"
              disabled={!question.trim() || asking}
              className="shrink-0 inline-flex items-center gap-1.5 px-3.5 sm:px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-40 transition-colors"
            >
              {asking ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </div>
      </div>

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
