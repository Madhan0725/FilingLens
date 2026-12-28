import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowLeft,
  ArrowUpRight,
  FileSpreadsheet,
  FileText,
  Loader2,
  MessageSquareText,
  Minus,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  extractErrorMessage,
  getDocumentFinancials,
  getDocumentSheets,
} from "../../services/api";
import type { EvidenceItem, FinancialsResponse, WorkbookSheet } from "../../types/api";
import { formatChartInr, formatCompactInr, formatLocation } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";
import { EvidenceViewer } from "../../components/evidence/EvidenceViewer";

type TabKey = "overview" | "facts" | "comparison" | "workbook" | "tables";

export function FinancialAnalysisPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<FinancialsResponse | null>(null);
  const [sheets, setSheets] = useState<WorkbookSheet[]>([]);
  const [selectedSheetIdx, setSelectedSheetIdx] = useState(0);
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceItem | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setLoading(true);
    setError("");
    getDocumentFinancials(id)
      .then(async (res) => {
        if (!active) return;
        setData(res);
        if (res.document.file_type !== "pdf") {
          const sheetRes = await getDocumentSheets(id);
          if (active) setSheets(sheetRes.sheets);
        }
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
  }, [id]);

  if (loading) {
    return (
      <div className="py-24 flex items-center justify-center text-slate-500 gap-2 text-sm">
        <Loader2 className="w-4 h-4 animate-spin" />
        Loading financial analysis...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="space-y-4">
        <Link to="/documents" className="text-xs text-slate-600 hover:underline inline-flex items-center gap-1">
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Library
        </Link>
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error || "Document not found."}
        </div>
      </div>
    );
  }

  const doc = data.document;
  const isSpreadsheet = doc.file_type !== "pdf";
  const currentSheet = sheets[selectedSheetIdx] || null;

  const openFactEvidence = (fact: {
    metric_label: string;
    original_value: string;
    original_unit: string;
    normalized_value_inr: string | null;
    page_number: number | null;
    sheet_name: string;
    cell_reference: string;
    source_excerpt: string;
    verification_status: EvidenceItem["verification_status"];
  }) => {
    setSelectedEvidence({
      document_id: doc.id,
      document_name: doc.original_filename,
      file_type: doc.file_type,
      page_number: fact.page_number,
      sheet_name: fact.sheet_name,
      cell_reference: fact.cell_reference,
      excerpt: fact.source_excerpt || `${fact.metric_label}: ${fact.original_value} ${fact.original_unit}`,
      extracted_value: fact.original_value,
      original_unit: fact.original_unit,
      normalized_value: fact.normalized_value_inr
        ? formatCompactInr(Number(fact.normalized_value_inr))
        : "",
      verification_status: fact.verification_status,
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div>
          <Link
            to="/documents"
            className="text-xs font-medium text-slate-500 hover:text-slate-800 inline-flex items-center gap-1 mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Document Library
          </Link>
          <div className="flex items-center gap-2.5 flex-wrap">
            {isSpreadsheet ? (
              <FileSpreadsheet className="w-5 h-5 text-emerald-600" />
            ) : (
              <FileText className="w-5 h-5 text-blue-600" />
            )}
            <h1 className="text-lg sm:text-xl font-semibold tracking-tight text-slate-900 break-words min-w-0">
              {doc.original_filename}
            </h1>
            <StatusBadge status={doc.status} />
          </div>
          <div className="mt-1 text-xs text-slate-500 flex flex-wrap gap-3">
            {doc.company_name && <span>Company: <strong className="text-slate-700">{doc.company_name}</strong></span>}
            {doc.cin && <span>CIN: <strong className="font-mono text-slate-700">{doc.cin}</strong></span>}
            {data.available_years.length > 0 && (
              <span>Years: <strong className="text-slate-700">{data.available_years.join(", ")}</strong></span>
            )}
            <span>
              Source: <strong className="text-slate-700">{doc.source_type.replace(/_/g, " ")}</strong>
            </span>
          </div>
        </div>
        <Link
          to={`/ask?doc=${doc.id}`}
          className="w-full sm:w-auto justify-center inline-flex items-center gap-2 px-4 py-2.5 sm:py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 shrink-0"
        >
          <MessageSquareText className="w-4 h-4" />
          Ask AI about this filing
        </Link>
      </div>

      {data.tables_needing_review > 0 && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            {data.tables_needing_review} extracted table(s) were flagged for manual review due to ambiguous units or irregular structure. Verify flagged entries in the Tables tab.
          </span>
        </div>
      )}

      <div className="border-b border-slate-200 flex gap-1 overflow-x-auto">
        {(
          [
            ["overview", "Overview"],
            ["facts", `Extracted Facts (${data.facts_count})`],
            ["comparison", `Year Comparison (${data.comparisons.length})`],
            ...(isSpreadsheet ? [["workbook", `Workbook Preview (${sheets.length})`] as [TabKey, string]] : []),
            ["tables", `Tables (${data.tables.length})`],
          ] as [TabKey, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setActiveTab(key)}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
              activeTab === key
                ? "border-slate-900 text-slate-900"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
        <div className="space-y-6">
          {data.summary_cards.length === 0 ? (
            <div className="bg-white border border-slate-200 rounded-xl py-16 px-6 text-center text-sm text-slate-500">
              No canonical financial summary metrics could be reliably extracted from this document.
              Inspect the Extracted Facts, Tables, or Workbook Preview tabs, or ask a question directly.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {data.summary_cards.map((card) => (
                <button
                  key={`${card.metric_key}-${card.financial_year}`}
                  onClick={() => openFactEvidence(card)}
                  className="text-left bg-white border border-slate-200 rounded-xl p-4 hover:border-blue-400 hover:shadow-sm transition-all"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-medium text-slate-500">{card.metric_label}</span>
                    {card.financial_year && (
                      <span className="text-[11px] font-medium px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 tabular-nums">
                        {card.financial_year}
                      </span>
                    )}
                  </div>
                  <div className="mt-2 text-xl font-semibold text-slate-900 tabular-nums">
                    {card.formatted_value}
                  </div>
                  <div className="mt-1 text-[11px] text-slate-500">
                    Orig: {card.original_value} {card.original_unit}
                  </div>
                  {card.yoy?.compatible && card.yoy.change && (
                    <div className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium">
                      {card.yoy.change.direction === "increase" ? (
                        <ArrowUpRight className="w-3.5 h-3.5 text-emerald-600" />
                      ) : card.yoy.change.direction === "decrease" ? (
                        <ArrowDownRight className="w-3.5 h-3.5 text-red-600" />
                      ) : (
                        <Minus className="w-3.5 h-3.5 text-slate-400" />
                      )}
                      <span
                        className={
                          card.yoy.change.direction === "increase"
                            ? "text-emerald-700"
                            : card.yoy.change.direction === "decrease"
                            ? "text-red-700"
                            : "text-slate-500"
                        }
                      >
                        {card.yoy.change.percentage_change
                          ? `${card.yoy.change.percentage_change}%`
                          : card.yoy.change.absolute_difference_formatted}{" "}
                        vs {card.yoy.from_year}
                      </span>
                    </div>
                  )}
                  <div className="mt-3 pt-2 border-t border-slate-100 flex items-center justify-between">
                    <span className="text-[11px] text-blue-700 font-medium">
                      {formatLocation(card)}
                    </span>
                    <StatusBadge status={card.verification_status} />
                  </div>
                </button>
              ))}
            </div>
          )}

          {data.margins.length > 0 && (
            <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap gap-6 text-sm">
              {data.margins.map((m) => (
                <div key={m.label}>
                  <div className="text-xs text-slate-500">{m.label} (Calculated)</div>
                  <div className="mt-0.5 text-lg font-semibold text-slate-900 tabular-nums">
                    {m.percentage !== null ? `${m.percentage}%` : "Unavailable"}
                  </div>
                  <div className="text-[11px] text-slate-400 font-mono">PAT ÷ Revenue × 100</div>
                </div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {data.yearly_series.length > 0 && (
              <div className="bg-white border border-slate-200 rounded-xl p-5">
                <h3 className="text-sm font-semibold text-slate-900 mb-4">
                  Revenue, Expenses &amp; Profit Trend (INR)
                </h3>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.yearly_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="financial_year" tick={{ fontSize: 12 }} />
                      <YAxis tickFormatter={formatChartInr} tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val: number) => formatCompactInr(val)} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="revenue_inr" name="Revenue" fill="#1e40af" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="expenses_inr" name="Expenses" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="pat_inr" name="Profit After Tax" fill="#059669" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {data.expense_breakdown.length > 0 && (
              <div className="bg-white border border-slate-200 rounded-xl p-5">
                <h3 className="text-sm font-semibold text-slate-900 mb-4">
                  Expense Breakdown (INR)
                </h3>
                <div className="h-64 sm:h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.expense_breakdown} layout="vertical" margin={{ left: 8, right: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis type="number" tickFormatter={formatChartInr} tick={{ fontSize: 10 }} />
                      <YAxis dataKey="label" type="category" width={100} tick={{ fontSize: 10 }} />
                      <Tooltip formatter={(val: number) => formatCompactInr(val)} />
                      <Bar dataKey="value_inr" name="Amount" fill="#334155" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "facts" && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          {data.facts.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-500">
              No financial facts extracted from this document.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 font-medium text-slate-500 uppercase tracking-wider">
                  <tr>
                    <th className="px-4 py-3 text-left">Metric</th>
                    <th className="px-3 py-3 text-left">Year</th>
                    <th className="px-3 py-3 text-right">Original Value</th>
                    <th className="px-3 py-3 text-left">Original Unit</th>
                    <th className="px-3 py-3 text-right">Normalized (INR)</th>
                    <th className="px-3 py-3 text-left">Source</th>
                    <th className="px-3 py-3 text-left">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.facts.map((fact) => (
                    <tr
                      key={fact.id}
                      onClick={() => openFactEvidence(fact)}
                      className="hover:bg-blue-50/40 cursor-pointer"
                    >
                      <td className="px-4 py-2.5 font-medium text-slate-900">
                        {fact.metric_label}
                      </td>
                      <td className="px-3 py-2.5 text-slate-600 tabular-nums">
                        {fact.financial_year || "—"}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-900">
                        {fact.original_value}
                      </td>
                      <td className="px-3 py-2.5 text-slate-600">{fact.original_unit || "—"}</td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-900">
                        {fact.normalized_value_inr
                          ? Number(fact.normalized_value_inr).toLocaleString("en-IN", {
                              maximumFractionDigits: 2,
                            })
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-blue-700 font-medium">
                        {formatLocation(fact)}
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge status={fact.verification_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === "comparison" && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          {data.comparisons.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-500">
              At least two financial years with compatible extracted facts are required for YoY comparison.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 font-medium text-slate-500 uppercase tracking-wider">
                  <tr>
                    <th className="px-4 py-3 text-left">Metric</th>
                    <th className="px-3 py-3 text-left">Period</th>
                    <th className="px-3 py-3 text-right">Base Year</th>
                    <th className="px-3 py-3 text-right">Latest Year</th>
                    <th className="px-3 py-3 text-right">Difference (INR)</th>
                    <th className="px-3 py-3 text-right">% Change</th>
                    <th className="px-4 py-3 text-left">Direction / Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.comparisons.map((comp) => (
                    <tr key={`${comp.metric_key}-${comp.from_year}-${comp.to_year}`}>
                      <td className="px-4 py-3 font-medium text-slate-900">{comp.metric_label}</td>
                      <td className="px-3 py-3 text-slate-600 tabular-nums">
                        {comp.from_year} → {comp.to_year}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-700">
                        {comp.from_value_formatted || `${comp.from_value} ${comp.from_unit}`}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-900 font-medium">
                        {comp.to_value_formatted || `${comp.to_value} ${comp.to_unit}`}
                      </td>
                      <td className="px-3 py-3 text-right font-mono">
                        {comp.change?.absolute_difference_formatted || "—"}
                      </td>
                      <td className="px-3 py-3 text-right font-mono font-semibold">
                        {comp.change?.percentage_change !== null && comp.change?.percentage_change !== undefined
                          ? `${comp.change.percentage_change}%`
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {comp.compatible && comp.change ? (
                          <span
                            className={`font-medium capitalize ${
                              comp.change.direction === "increase"
                                ? "text-emerald-700"
                                : comp.change.direction === "decrease"
                                ? "text-red-700"
                                : "text-slate-600"
                            }`}
                          >
                            {comp.change.direction}
                          </span>
                        ) : (
                          <span className="text-amber-700">
                            {comp.warnings.join(" ") || "Incompatible"}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === "workbook" && isSpreadsheet && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {sheets.map((s, idx) => (
              <button
                key={s.id}
                onClick={() => setSelectedSheetIdx(idx)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  idx === selectedSheetIdx
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
                }`}
              >
                {s.sheet_name} ({s.row_count}r)
              </button>
            ))}
          </div>

          {currentSheet && (
            <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex flex-wrap gap-4 text-xs text-slate-600">
                <span>
                  Sheet: <strong className="text-slate-900">{currentSheet.sheet_name}</strong>
                </span>
                <span>
                  Unit: <strong className="text-slate-900">{currentSheet.detected_unit || "Not detected"}</strong>
                </span>
                <span>
                  Formulas: <strong className="text-slate-900">{currentSheet.formulas.length}</strong>
                </span>
                {currentSheet.merged_cells.length > 0 && (
                  <span>
                    Merged ranges: <strong className="text-slate-900">{currentSheet.merged_cells.length}</strong>
                  </span>
                )}
              </div>
              <div className="overflow-auto max-h-[60vh]">
                <table className="min-w-full text-xs border-collapse">
                  <tbody>
                    {currentSheet.preview_rows.map((row, rIdx) => (
                      <tr key={rIdx} className="border-b border-slate-100 last:border-0 hover:bg-slate-50">
                        {row.map((cell) => (
                          <td
                            key={cell.ref}
                            onClick={() => {
                              if (cell.value) {
                                setSelectedEvidence({
                                  document_id: doc.id,
                                  document_name: doc.original_filename,
                                  file_type: doc.file_type,
                                  page_number: null,
                                  sheet_name: currentSheet.sheet_name,
                                  cell_reference: cell.ref,
                                  excerpt: `${cell.ref}=${cell.value}${cell.formula ? ` (Formula: ${cell.formula})` : ""}`,
                                  extracted_value: cell.value,
                                  original_unit: currentSheet.detected_unit,
                                  verification_status: "extracted",
                                });
                              }
                            }}
                            title={cell.formula ? `${cell.ref}: ${cell.formula}` : cell.ref}
                            className={`px-2.5 py-1.5 border-r border-slate-100 whitespace-nowrap font-mono cursor-pointer ${
                              cell.formula ? "bg-blue-50/40" : ""
                            }`}
                          >
                            <span className="text-[10px] text-slate-400 mr-1.5">{cell.ref}</span>
                            <span className="text-slate-800">
                              {cell.value || <span className="text-slate-300">—</span>}
                            </span>
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === "tables" && (
        <div className="space-y-4">
          {data.tables.length === 0 ? (
            <div className="bg-white border border-slate-200 rounded-xl py-12 text-center text-sm text-slate-500">
              No structured tables extracted.
            </div>
          ) : (
            data.tables.map((table) => (
              <div
                key={table.id}
                className="bg-white border border-slate-200 rounded-xl overflow-hidden"
              >
                <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-medium text-slate-900">{table.title}</div>
                    <div className="text-[11px] text-slate-500">
                      {formatLocation(table)} · Method: {table.extraction_method}
                      {table.detected_unit ? ` · Unit: ${table.detected_unit}` : ""}
                    </div>
                  </div>
                  {table.needs_review && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 text-[11px] font-medium">
                      <AlertTriangle className="w-3 h-3" />
                      Needs Review: {table.review_reason}
                    </span>
                  )}
                </div>
                <div className="overflow-x-auto max-h-80">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50/70">
                      <tr>
                        {table.headers.map((h, i) => (
                          <th
                            key={i}
                            className="px-3 py-2 text-left font-medium text-slate-600 whitespace-nowrap"
                          >
                            {h || `Col ${i + 1}`}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {table.rows.slice(0, 50).map((row, rIdx) => (
                        <tr key={rIdx}>
                          {row.map((cell, cIdx) => (
                            <td
                              key={cIdx}
                              className="px-3 py-1.5 text-slate-700 whitespace-nowrap font-mono"
                            >
                              {cell}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      <EvidenceViewer
        evidence={selectedEvidence}
        onClose={() => setSelectedEvidence(null)}
      />
    </div>
  );
}
