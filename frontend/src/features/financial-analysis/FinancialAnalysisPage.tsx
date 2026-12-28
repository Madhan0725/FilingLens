import { useEffect, useMemo, useState } from "react";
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
  Line,
  LineChart,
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
import type { EvidenceItem, FinancialFact, FinancialsResponse, WorkbookSheet } from "../../types/api";
import { formatChartInr, formatCompactInr, formatLocation } from "../../utils/format";
import { StatusBadge } from "../../components/common/StatusBadge";
import { EvidenceViewer } from "../../components/evidence/EvidenceViewer";

type TabKey = "overview" | "facts" | "comparison" | "workbook" | "tables";
type MatrixFilter = "all" | "profitability" | "expenses" | "balance_sheet" | "cash_flow";

const METRIC_DOT_COLORS: Record<string, string> = {
  revenue: "#38bdf8",
  total_income: "#0ea5e9",
  other_income: "#818cf8",
  pbt: "#f59e0b",
  pat: "#10b981",
  eps: "#34d399",
  expenses: "#f43f5e",
  cost_of_materials: "#fb7185",
  employee_expenses: "#a78bfa",
  finance_costs: "#fb923c",
  depreciation: "#94a3b8",
  other_expenses: "#cbd5e1",
  tax_expense: "#e879f9",
  total_assets: "#38bdf8",
  current_assets: "#7dd3fc",
  non_current_assets: "#0284c7",
  total_equity: "#10b981",
  total_liabilities: "#f43f5e",
  current_liabilities: "#fb7185",
  non_current_liabilities: "#e11d48",
  cash_equivalents: "#2dd4bf",
  operating_cash_flow: "#10b981",
  investing_cash_flow: "#f59e0b",
  financing_cash_flow: "#818cf8",
};

const METRIC_CATEGORY: Record<string, MatrixFilter> = {
  revenue: "profitability",
  total_income: "profitability",
  other_income: "profitability",
  pbt: "profitability",
  pat: "profitability",
  eps: "profitability",
  tax_expense: "profitability",
  expenses: "expenses",
  cost_of_materials: "expenses",
  employee_expenses: "expenses",
  finance_costs: "expenses",
  depreciation: "expenses",
  other_expenses: "expenses",
  total_assets: "balance_sheet",
  current_assets: "balance_sheet",
  non_current_assets: "balance_sheet",
  total_equity: "balance_sheet",
  total_liabilities: "balance_sheet",
  current_liabilities: "balance_sheet",
  non_current_liabilities: "balance_sheet",
  cash_equivalents: "balance_sheet",
  operating_cash_flow: "cash_flow",
  investing_cash_flow: "cash_flow",
  financing_cash_flow: "cash_flow",
};

const DARK_TOOLTIP_STYLE = {
  backgroundColor: "#0b1220",
  border: "1px solid #1e293b",
  borderRadius: "8px",
  fontSize: "12px",
  color: "#e2e8f0",
};

export function FinancialAnalysisPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<FinancialsResponse | null>(null);
  const [sheets, setSheets] = useState<WorkbookSheet[]>([]);
  const [selectedSheetIdx, setSelectedSheetIdx] = useState(0);
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [matrixFilter, setMatrixFilter] = useState<MatrixFilter>("all");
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

  // Build Reference-1 style multi-year matrix rows purely from extracted facts
  const matrixRows = useMemo(() => {
    if (!data) return [];
    const grouped = new Map<
      string,
      { metric_key: string; label: string; category: MatrixFilter; byYear: Map<string, FinancialFact> }
    >();
    for (const f of data.facts) {
      if (!f.financial_year) continue;
      if (!grouped.has(f.metric_key)) {
        grouped.set(f.metric_key, {
          metric_key: f.metric_key,
          label: f.metric_label,
          category: METRIC_CATEGORY[f.metric_key] || "all",
          byYear: new Map(),
        });
      }
      const entry = grouped.get(f.metric_key)!;
      const existing = entry.byYear.get(f.financial_year);
      if (
        !existing ||
        (f.normalized_value_inr !== null && existing.normalized_value_inr === null) ||
        f.confidence > existing.confidence
      ) {
        entry.byYear.set(f.financial_year, f);
      }
    }
    const compMap = new Map(data.comparisons.map((c) => [c.metric_key, c]));
    return Array.from(grouped.values())
      .filter((r) => matrixFilter === "all" || r.category === matrixFilter)
      .map((r) => ({ ...r, comp: compMap.get(r.metric_key) || null }))
      .sort((a, b) => a.label.localeCompare(b.label));
  }, [data, matrixFilter]);

  if (loading) {
    return (
      <div className="py-24 flex items-center justify-center text-slate-400 gap-2 text-sm">
        <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
        Loading financial metrics...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="space-y-4">
        <Link
          to="/documents"
          className="text-xs text-slate-400 hover:text-slate-200 inline-flex items-center gap-1"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Files
        </Link>
        <div className="p-4 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
          {error || "Document not found."}
        </div>
      </div>
    );
  }

  const doc = data.document;
  const isSpreadsheet = doc.file_type !== "pdf";
  const currentSheet = sheets[selectedSheetIdx] || null;
  const years = data.available_years;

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
      excerpt:
        fact.source_excerpt ||
        `${fact.metric_label}: ${fact.original_value} ${fact.original_unit}`,
      extracted_value: fact.original_value,
      original_unit: fact.original_unit,
      normalized_value: fact.normalized_value_inr
        ? formatCompactInr(Number(fact.normalized_value_inr))
        : "",
      verification_status: fact.verification_status,
    });
  };

  return (
    <div className="space-y-5">
      {/* Header bar */}
      <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="min-w-0 space-y-1.5">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Link to="/documents" className="hover:text-slate-200 inline-flex items-center gap-1">
              <ArrowLeft className="w-3.5 h-3.5" /> Files
            </Link>
            <span>/</span>
            <span className="text-slate-500 uppercase text-[10px] font-semibold tracking-wider">
              Financial Metrics
            </span>
          </div>
          <div className="flex items-center gap-2.5 flex-wrap">
            {isSpreadsheet ? (
              <FileSpreadsheet className="w-5 h-5 text-emerald-400 shrink-0" />
            ) : (
              <FileText className="w-5 h-5 text-rose-400 shrink-0" />
            )}
            <h1 className="text-base sm:text-lg font-semibold tracking-tight text-white break-words min-w-0">
              {doc.company_name || doc.original_filename}
            </h1>
            <StatusBadge status={doc.status} />
            <span className="text-[10px] font-medium px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/25 text-emerald-300">
              Source: {doc.file_type.toUpperCase()}
            </span>
          </div>
          <div className="text-xs text-slate-400 flex flex-wrap gap-x-4 gap-y-1">
            {doc.company_name && <span className="truncate max-w-xs">{doc.original_filename}</span>}
            {doc.cin && <span className="font-mono text-slate-300">CIN: {doc.cin}</span>}
            {years.length > 0 && (
              <span className="font-mono text-slate-300">{years.join(" · ")}</span>
            )}
          </div>
        </div>
        <Link
          to={`/ask?doc=${doc.id}`}
          className="w-full sm:w-auto justify-center inline-flex items-center gap-2 px-4 py-2.5 sm:py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium shrink-0 transition-colors"
        >
          <MessageSquareText className="w-4 h-4" />
          Chat with Filing
        </Link>
      </div>

      {data.tables_needing_review > 0 && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            {data.tables_needing_review} extracted table(s) were flagged for manual review due to ambiguous units or irregular structure. Inspect the Tables tab before relying on those rows.
          </span>
        </div>
      )}

      {/* Navigation tabs */}
      <div className="flex gap-1.5 border-b border-slate-800 overflow-x-auto pb-px">
        {(
          [
            ["overview", "Metrics Cockpit"],
            ["facts", `All Facts (${data.facts_count})`],
            ["comparison", `YoY Comparison (${data.comparisons.length})`],
            ...(isSpreadsheet
              ? ([["workbook", `Workbook (${sheets.length})`]] as [TabKey, string][])
              : []),
            ["tables", `Tables (${data.tables.length})`],
          ] as [TabKey, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setActiveTab(key)}
            className={`px-3.5 py-2.5 text-xs sm:text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
              activeTab === key
                ? "border-blue-500 text-blue-300"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
        <div className="space-y-5">
          {/* KPI Tiles (Reference 1 style) */}
          {data.summary_cards.length === 0 ? (
            <div className="bg-[#0b1220] border border-slate-800 rounded-xl py-16 px-6 text-center text-sm text-slate-400">
              No canonical financial metrics could be reliably extracted. Inspect All Facts, Tables, or ask AI directly.
            </div>
          ) : (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
              {data.summary_cards.map((card) => {
                const isNeg = card.normalized_value_inr
                  ? Number(card.normalized_value_inr) < 0
                  : false;
                const yoyDir = card.yoy?.change?.direction;
                return (
                  <button
                    key={`${card.metric_key}-${card.financial_year}`}
                    onClick={() => openFactEvidence(card)}
                    className="text-left bg-[#0b1220] border border-slate-800 hover:border-blue-500/50 rounded-xl p-4 transition-colors group"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 leading-tight">
                        {card.metric_label}
                      </span>
                      {card.financial_year && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#0f172a] border border-slate-800 text-slate-400 shrink-0">
                          {card.financial_year}
                        </span>
                      )}
                    </div>
                    <div
                      className={`mt-2 text-lg sm:text-xl font-semibold font-mono tabular-nums ${
                        isNeg ? "text-rose-400" : card.metric_key === "pat" || card.metric_key === "operating_cash_flow" ? "text-emerald-400" : "text-sky-300"
                      }`}
                    >
                      {card.formatted_value}
                    </div>
                    <div className="mt-1.5 flex items-center justify-between gap-2">
                      {card.yoy?.compatible && card.yoy.change ? (
                        <span
                          className={`inline-flex items-center gap-0.5 text-[11px] font-mono font-medium ${
                            yoyDir === "increase"
                              ? "text-emerald-400"
                              : yoyDir === "decrease"
                              ? "text-rose-400"
                              : "text-slate-400"
                          }`}
                        >
                          {yoyDir === "increase" ? (
                            <ArrowUpRight className="w-3 h-3" />
                          ) : yoyDir === "decrease" ? (
                            <ArrowDownRight className="w-3 h-3" />
                          ) : (
                            <Minus className="w-3 h-3" />
                          )}
                          {card.yoy.change.percentage_change
                            ? `${card.yoy.change.percentage_change}% YoY`
                            : card.yoy.change.absolute_difference_formatted}
                        </span>
                      ) : (
                        <span className="text-[11px] text-slate-500 font-mono truncate">
                          {card.original_value} {card.original_unit}
                        </span>
                      )}
                      <span className="text-[10px] text-blue-400/80 group-hover:text-blue-300 font-medium shrink-0">
                        {formatLocation(card)}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {/* Dual Charts row (Reference 1 style) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {data.yearly_series.length > 0 && (
              <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 sm:p-5">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-xs font-semibold text-slate-200 uppercase tracking-wider">
                    Revenue, Expenses &amp; Profit (INR)
                  </h3>
                  {data.margins.length > 0 && (
                    <span className="text-[11px] font-mono text-emerald-400">
                      Net Margin: {data.margins[0].percentage ?? "—"}%
                    </span>
                  )}
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.yearly_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                      <XAxis dataKey="financial_year" tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={{ stroke: "#334155" }} />
                      <YAxis tickFormatter={formatChartInr} tick={{ fontSize: 10, fill: "#64748b" }} axisLine={false} tickLine={false} width={58} />
                      <Tooltip contentStyle={DARK_TOOLTIP_STYLE} formatter={(val: number) => formatCompactInr(val)} />
                      <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
                      <Bar dataKey="revenue_inr" name="Revenue" fill="#38bdf8" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="expenses_inr" name="Expenses" fill="#64748b" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="pat_inr" name="PAT" fill="#10b981" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {data.yearly_series.length >= 2 ? (
              <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 sm:p-5">
                <h3 className="text-xs font-semibold text-slate-200 uppercase tracking-wider mb-4">
                  Earnings Trajectory (INR)
                </h3>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.yearly_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                      <XAxis dataKey="financial_year" tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={{ stroke: "#334155" }} />
                      <YAxis tickFormatter={formatChartInr} tick={{ fontSize: 10, fill: "#64748b" }} axisLine={false} tickLine={false} width={58} />
                      <Tooltip contentStyle={DARK_TOOLTIP_STYLE} formatter={(val: number) => formatCompactInr(val)} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Line type="monotone" dataKey="pbt_inr" name="PBT" stroke="#f59e0b" strokeWidth={2.5} dot={{ r: 4 }} />
                      <Line type="monotone" dataKey="pat_inr" name="PAT" stroke="#10b981" strokeWidth={2.5} dot={{ r: 4 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ) : data.expense_breakdown.length > 0 ? (
              <div className="bg-[#0b1220] border border-slate-800 rounded-xl p-4 sm:p-5">
                <h3 className="text-xs font-semibold text-slate-200 uppercase tracking-wider mb-4">
                  Expense Breakdown (INR)
                </h3>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.expense_breakdown} layout="vertical" margin={{ left: 8, right: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                      <XAxis type="number" tickFormatter={formatChartInr} tick={{ fontSize: 10, fill: "#64748b" }} axisLine={{ stroke: "#334155" }} />
                      <YAxis dataKey="label" type="category" width={105} tick={{ fontSize: 10, fill: "#cbd5e1" }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={DARK_TOOLTIP_STYLE} formatter={(val: number) => formatCompactInr(val)} />
                      <Bar dataKey="value_inr" name="Amount" fill="#f59e0b" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ) : null}
          </div>

          {/* Reference-1 Dense Financial Matrix Table */}
          {matrixRows.length > 0 && (
            <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center gap-1.5">
                {(
                  [
                    ["all", "All"],
                    ["profitability", "Profitability"],
                    ["expenses", "Costs"],
                    ["balance_sheet", "Balance Sheet"],
                    ["cash_flow", "Cash Flow"],
                  ] as [MatrixFilter, string][]
                ).map(([key, label]) => (
                  <button
                    key={key}
                    onClick={() => setMatrixFilter(key)}
                    className={`px-3 py-1 rounded-md text-xs font-medium transition-colors ${
                      matrixFilter === key
                        ? "bg-blue-600/25 text-blue-300 border border-blue-500/40"
                        : "text-slate-400 hover:text-slate-200 border border-transparent hover:bg-slate-800"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-800/80 text-xs">
                  <thead className="bg-[#0f172a] text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
                    <tr>
                      <th className="px-4 py-3 text-left">Metric</th>
                      {years.map((yr) => (
                        <th key={yr} className="px-4 py-3 text-right font-mono">
                          {yr}
                        </th>
                      ))}
                      <th className="px-4 py-3 text-right">YoY</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {matrixRows.map((row) => {
                      const pctStr = row.comp?.change?.percentage_change;
                      const pctNum = pctStr !== null && pctStr !== undefined ? Number(pctStr) : null;
                      const dotColor = METRIC_DOT_COLORS[row.metric_key] || "#64748b";
                      return (
                        <tr key={row.metric_key} className="hover:bg-[#0f172a]/70 transition-colors">
                          <td className="px-4 py-2.5 font-medium text-slate-200 whitespace-nowrap">
                            <span className="inline-flex items-center gap-2">
                              <span
                                className="w-2 h-2 rounded-full shrink-0"
                                style={{ backgroundColor: dotColor }}
                              />
                              {row.label}
                            </span>
                          </td>
                          {years.map((yr) => {
                            const f = row.byYear.get(yr);
                            return (
                              <td
                                key={yr}
                                onClick={() => f && openFactEvidence(f)}
                                className={`px-4 py-2.5 text-right font-mono tabular-nums whitespace-nowrap ${
                                  f ? "cursor-pointer hover:text-blue-300" : "text-slate-600"
                                }`}
                              >
                                {f ? (
                                  <div>
                                    <div
                                      className={
                                        f.normalized_value_inr && Number(f.normalized_value_inr) < 0
                                          ? "text-rose-400"
                                          : "text-slate-200"
                                      }
                                    >
                                      {f.normalized_value_inr
                                        ? formatCompactInr(Number(f.normalized_value_inr))
                                        : f.original_value}
                                    </div>
                                    <div className="text-[10px] text-slate-500">
                                      {f.original_value} {f.original_unit}
                                    </div>
                                  </div>
                                ) : (
                                  "—"
                                )}
                              </td>
                            );
                          })}
                          <td className="px-4 py-2.5 text-right whitespace-nowrap">
                            {pctNum !== null ? (
                              <div className="inline-flex items-center gap-2">
                                <div className="hidden sm:block w-14 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                                  <div
                                    className={`h-full rounded-full ${
                                      pctNum >= 0 ? "bg-emerald-500" : "bg-rose-500"
                                    }`}
                                    style={{ width: `${Math.min(100, Math.abs(pctNum))}%` }}
                                  />
                                </div>
                                <span
                                  className={`px-1.5 py-0.5 rounded text-[11px] font-mono font-semibold ${
                                    pctNum >= 0
                                      ? "bg-emerald-500/15 text-emerald-300"
                                      : "bg-rose-500/15 text-rose-300"
                                  }`}
                                >
                                  {pctNum > 0 ? `+${pctStr}%` : `${pctStr}%`}
                                </span>
                              </div>
                            ) : (
                              <span className="text-slate-600">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === "facts" && (
        <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
          {data.facts.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-400">
              No financial facts extracted from this document.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-800/80 text-xs">
                <thead className="bg-[#0f172a] font-semibold text-[10px] text-slate-400 uppercase tracking-wider">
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
                <tbody className="divide-y divide-slate-800/60">
                  {data.facts.map((fact) => (
                    <tr
                      key={fact.id}
                      onClick={() => openFactEvidence(fact)}
                      className="hover:bg-[#0f172a]/80 cursor-pointer"
                    >
                      <td className="px-4 py-2.5 font-medium text-slate-200">{fact.metric_label}</td>
                      <td className="px-3 py-2.5 text-slate-400 font-mono">{fact.financial_year || "—"}</td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-100">{fact.original_value}</td>
                      <td className="px-3 py-2.5 text-slate-400">{fact.original_unit || "—"}</td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-200">
                        {fact.normalized_value_inr
                          ? Number(fact.normalized_value_inr).toLocaleString("en-IN", {
                              maximumFractionDigits: 2,
                            })
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-blue-400 font-medium">{formatLocation(fact)}</td>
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
        <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
          {data.comparisons.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-400">
              At least two financial years with compatible extracted facts are required for YoY comparison.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-800/80 text-xs">
                <thead className="bg-[#0f172a] font-semibold text-[10px] text-slate-400 uppercase tracking-wider">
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
                <tbody className="divide-y divide-slate-800/60">
                  {data.comparisons.map((comp) => (
                    <tr key={`${comp.metric_key}-${comp.from_year}-${comp.to_year}`}>
                      <td className="px-4 py-3 font-medium text-slate-200">{comp.metric_label}</td>
                      <td className="px-3 py-3 text-slate-400 font-mono">
                        {comp.from_year} → {comp.to_year}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-300">
                        {comp.from_value_formatted || `${comp.from_value} ${comp.from_unit}`}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-white font-medium">
                        {comp.to_value_formatted || `${comp.to_value} ${comp.to_unit}`}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-200">
                        {comp.change?.absolute_difference_formatted || "—"}
                      </td>
                      <td className="px-3 py-3 text-right font-mono font-semibold text-white">
                        {comp.change?.percentage_change !== null &&
                        comp.change?.percentage_change !== undefined
                          ? `${comp.change.percentage_change}%`
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {comp.compatible && comp.change ? (
                          <span
                            className={`font-medium capitalize ${
                              comp.change.direction === "increase"
                                ? "text-emerald-400"
                                : comp.change.direction === "decrease"
                                ? "text-rose-400"
                                : "text-slate-400"
                            }`}
                          >
                            {comp.change.direction}
                          </span>
                        ) : (
                          <span className="text-amber-300">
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
                    ? "bg-blue-600/20 text-blue-300 border-blue-500/40"
                    : "bg-[#0b1220] text-slate-400 border-slate-800 hover:text-slate-200"
                }`}
              >
                {s.sheet_name} ({s.row_count}r)
              </button>
            ))}
          </div>

          {currentSheet && (
            <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-800 bg-[#0f172a] flex flex-wrap gap-4 text-xs text-slate-400">
                <span>
                  Sheet: <strong className="text-white">{currentSheet.sheet_name}</strong>
                </span>
                <span>
                  Unit: <strong className="text-slate-200">{currentSheet.detected_unit || "Not detected"}</strong>
                </span>
                <span>
                  Formulas: <strong className="text-slate-200">{currentSheet.formulas.length}</strong>
                </span>
                {currentSheet.merged_cells.length > 0 && (
                  <span>
                    Merged: <strong className="text-slate-200">{currentSheet.merged_cells.length}</strong>
                  </span>
                )}
              </div>
              <div className="overflow-auto max-h-[60vh]">
                <table className="min-w-full text-xs border-collapse">
                  <tbody>
                    {currentSheet.preview_rows.map((row, rIdx) => (
                      <tr key={rIdx} className="border-b border-slate-800/70 last:border-0 hover:bg-[#0f172a]">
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
                            className={`px-2.5 py-1.5 border-r border-slate-800/60 whitespace-nowrap font-mono cursor-pointer ${
                              cell.formula ? "bg-blue-500/10" : ""
                            }`}
                          >
                            <span className="text-[10px] text-slate-600 mr-1.5">{cell.ref}</span>
                            <span className="text-slate-200">
                              {cell.value || <span className="text-slate-700">—</span>}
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
            <div className="bg-[#0b1220] border border-slate-800 rounded-xl py-12 text-center text-sm text-slate-400">
              No structured tables extracted.
            </div>
          ) : (
            data.tables.map((table) => (
              <div
                key={table.id}
                className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden"
              >
                <div className="px-4 py-3 bg-[#0f172a] border-b border-slate-800 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-medium text-white">{table.title}</div>
                    <div className="text-[11px] text-slate-400">
                      {formatLocation(table)} · Method: {table.extraction_method}
                      {table.detected_unit ? ` · Unit: ${table.detected_unit}` : ""}
                    </div>
                  </div>
                  {table.needs_review && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[11px] font-medium">
                      <AlertTriangle className="w-3 h-3" />
                      Needs Review: {table.review_reason}
                    </span>
                  )}
                </div>
                <div className="overflow-x-auto max-h-80">
                  <table className="min-w-full divide-y divide-slate-800/80 text-xs">
                    <thead className="bg-[#0f172a]/50">
                      <tr>
                        {table.headers.map((h, i) => (
                          <th
                            key={i}
                            className="px-3 py-2 text-left font-medium text-slate-300 whitespace-nowrap"
                          >
                            {h || `Col ${i + 1}`}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {table.rows.slice(0, 50).map((row, rIdx) => (
                        <tr key={rIdx}>
                          {row.map((cell, cIdx) => (
                            <td
                              key={cIdx}
                              className="px-3 py-1.5 text-slate-300 whitespace-nowrap font-mono"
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
