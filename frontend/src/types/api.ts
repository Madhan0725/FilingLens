export type FileType = "pdf" | "xlsx" | "xls" | "csv";
export type DocumentStatus = "uploaded" | "queued" | "processing" | "completed" | "failed";
export type VerificationStatus =
  | "verified"
  | "extracted"
  | "calculated"
  | "partially_verified"
  | "unsupported"
  | "ambiguous"
  | "needs_review"
  | "unavailable"
  | "unverified"
  | "missing";

export interface ProcessingJob {
  id: string;
  status: string;
  stage: string;
  progress: number;
  error_message: string;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  original_filename: string;
  file_type: FileType;
  file_size: number;
  source_type: string;
  retrieved_at: string | null;
  company_name: string;
  cin: string;
  financial_year: string;
  available_years: string[];
  pdf_classification: string;
  status: DocumentStatus;
  error_message: string;
  page_count: number;
  sheet_count: number;
  table_count: number;
  fact_count: number;
  chunk_count: number;
  created_at: string;
  updated_at: string;
  processed_at: string | null;
  latest_job?: ProcessingJob | null;
}

export interface DashboardSummary {
  total_documents: number;
  processed_documents: number;
  processing_documents: number;
  failed_documents: number;
  available_financial_reports: number;
  total_extracted_facts: number;
  pdf_count: number;
  spreadsheet_count: number;
  recent_activity: DocumentItem[];
}

export interface HealthResponse {
  status: string;
  database: { connected: boolean };
  ocr: { available: boolean; version: string | null };
  ai: { provider: string; configured: boolean; model_configured: boolean };
  retrieval: { backend: string; available: boolean };
  supported_formats: string[];
}

export interface YoYComparison {
  metric_key: string;
  metric_label: string;
  from_year: string;
  to_year: string;
  from_value_inr?: string;
  from_value_formatted?: string;
  from_original?: string;
  from_value?: string;
  from_unit?: string;
  to_value_inr?: string;
  to_value_formatted?: string;
  to_original?: string;
  to_value?: string;
  to_unit?: string;
  compatible: boolean;
  warnings: string[];
  change: {
    absolute_difference_inr: string;
    absolute_difference_formatted: string;
    percentage_change: string | null;
    direction: "increase" | "decrease" | "unchanged" | "indeterminate";
    warning: string;
  } | null;
  formula?: string;
  method?: string;
}

export interface FinancialSummaryCard {
  metric_key: string;
  metric_label: string;
  financial_year: string;
  original_value: string;
  original_unit: string;
  currency: string;
  normalized_value_inr: string | null;
  formatted_value: string;
  verification_status: VerificationStatus;
  page_number: number | null;
  sheet_name: string;
  cell_reference: string;
  source_excerpt: string;
  yoy: YoYComparison | null;
}

export interface FinancialFact {
  id: string;
  metric_key: string;
  metric_label: string;
  financial_year: string;
  reporting_period: string;
  original_value: string;
  numeric_value: string | null;
  original_unit: string;
  currency: string;
  normalized_value_inr: string | null;
  normalized_unit: string;
  page_number: number | null;
  sheet_name: string;
  cell_reference: string;
  source_excerpt: string;
  extraction_method: string;
  verification_status: VerificationStatus;
  confidence: number;
  notes: string;
}

export interface ExtractedTable {
  id: string;
  page_number: number | null;
  sheet_name: string;
  table_index: number;
  title: string;
  headers: string[];
  rows: string[][];
  detected_years: string[];
  detected_unit: string;
  detected_currency: string;
  extraction_method: string;
  needs_review: boolean;
  review_reason: string;
}

export interface FinancialsResponse {
  document_id: string;
  document: DocumentItem;
  available_years: string[];
  summary_cards: FinancialSummaryCard[];
  yearly_series: {
    financial_year: string;
    revenue_inr: number | null;
    expenses_inr: number | null;
    pbt_inr: number | null;
    pat_inr: number | null;
  }[];
  expense_breakdown: {
    metric_key: string;
    label: string;
    financial_year: string;
    value_inr: number;
    formatted: string;
    page_number: number | null;
    sheet_name: string;
    cell_reference: string;
  }[];
  operating_expense_sum: {
    total_inr: string | null;
    formatted: string;
    count: number;
    warnings: string[];
  } | null;
  comparisons: YoYComparison[];
  margins: {
    label: string;
    percentage: string | null;
    formula: string;
    financial_year: string;
    warning: string;
  }[];
  facts: FinancialFact[];
  tables: ExtractedTable[];
  facts_count: number;
  tables_needing_review: number;
}

export interface DocumentPageDetail {
  id: string;
  document_name?: string;
  page_number: number;
  text: string;
  extraction_method: string;
  is_scanned: boolean;
  ocr_confidence: number | null;
  image_url: string | null;
  char_count: number;
  status: string;
  error_message: string;
  tables?: ExtractedTable[];
  facts?: FinancialFact[];
}

export interface SheetCell {
  ref: string;
  value: string;
  formula: string;
}

export interface WorkbookSheet {
  id: string;
  sheet_index: number;
  sheet_name: string;
  row_count: number;
  column_count: number;
  headers: string[];
  merged_cells: string[];
  detected_unit: string;
  detected_currency: string;
  preview_rows: SheetCell[][];
  formulas: { cell: string; formula: string; cached_value: string | null }[];
}

export interface EvidenceItem {
  id?: string;
  document_id: string;
  document_name: string;
  file_type?: FileType;
  page_number: number | null;
  sheet_name: string;
  cell_reference: string;
  excerpt: string;
  extracted_value?: string;
  original_unit?: string;
  normalized_value?: string;
  evidence_kind?: string;
  verification_status: VerificationStatus;
  relevance_score?: number;
}

export interface QuestionAnswer {
  question_id: string;
  question: string;
  document_ids: string[];
  answer_id: string;
  answer: string;
  answer_type: string;
  verification_status: VerificationStatus;
  uncertainty_note: string;
  calculations: Record<string, unknown>[];
  provider: string;
  model: string;
  created_at: string;
  evidence: EvidenceItem[];
}

export interface CompanySearchResult {
  name: string;
  cin: string;
  source_type: string;
  source_label: string;
  retrieved_at: string;
  document_ids: string[];
  available_years: string[];
  status: string;
  is_live_data: boolean;
}

export interface CompanyDataSource {
  provider_id: string;
  name: string;
  source_type: string;
  live_data: boolean;
  configured: boolean;
  description?: string;
  access_notes?: string;
  terms?: string;
  rate_limits?: string;
}
