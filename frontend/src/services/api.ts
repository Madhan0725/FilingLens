import axios from "axios";
import type {
  CompanyDataSource,
  CompanySearchResult,
  DashboardSummary,
  DocumentItem,
  DocumentPageDetail,
  FinancialsResponse,
  HealthResponse,
  QuestionAnswer,
  WorkbookSheet,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

export const apiOrigin = API_BASE.startsWith("http")
  ? API_BASE.replace(/\/api\/v1$/, "")
  : "";

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 60000,
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { error?: string; detail?: string } | undefined;
    if (data?.error) return data.error;
    if (data?.detail) return data.detail;
    return err.message || "Request failed.";
  }
  return err instanceof Error ? err.message : "An unexpected error occurred.";
}

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get("/health");
  return data;
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await apiClient.get("/documents/summary");
  return data;
}

export async function listDocuments(params?: {
  q?: string;
  status?: string;
  file_type?: string;
  year?: string;
}): Promise<{ documents: DocumentItem[]; count: number }> {
  const { data } = await apiClient.get("/documents", { params });
  return data;
}

export async function getDocument(id: string): Promise<DocumentItem> {
  const { data } = await apiClient.get(`/documents/${id}`);
  return data;
}

export async function uploadDocument(
  file: File,
  metadata: { company_name?: string; financial_year?: string; auto_process?: boolean },
  onProgress?: (pct: number) => void
): Promise<DocumentItem> {
  const formData = new FormData();
  formData.append("file", file);
  if (metadata.company_name) formData.append("company_name", metadata.company_name);
  if (metadata.financial_year) formData.append("financial_year", metadata.financial_year);
  formData.append("auto_process", metadata.auto_process === false ? "false" : "true");

  const { data } = await apiClient.post("/documents/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (evt) => {
      if (evt.total && onProgress) {
        onProgress(Math.round((evt.loaded * 100) / evt.total));
      }
    },
  });
  return data;
}

export async function processDocument(id: string): Promise<void> {
  await apiClient.post(`/documents/${id}/process`);
}

export async function getDocumentStatus(id: string) {
  const { data } = await apiClient.get(`/documents/${id}/status`);
  return data;
}

export async function deleteDocument(id: string): Promise<void> {
  await apiClient.delete(`/documents/${id}`);
}

export async function getDocumentFinancials(id: string): Promise<FinancialsResponse> {
  const { data } = await apiClient.get(`/documents/${id}/financials`);
  return data;
}

export async function getDocumentPage(
  docId: string,
  pageNumber: number
): Promise<DocumentPageDetail> {
  const { data } = await apiClient.get(`/documents/${docId}/pages/${pageNumber}`);
  return data;
}

export async function getDocumentSheets(docId: string): Promise<{
  document_id: string;
  document_name: string;
  sheets: WorkbookSheet[];
  count: number;
}> {
  const { data } = await apiClient.get(`/documents/${docId}/sheets`);
  return data;
}

export async function askQuestion(
  question: string,
  documentIds?: string[]
): Promise<QuestionAnswer> {
  const { data } = await apiClient.post("/questions/ask", {
    question,
    document_ids: documentIds && documentIds.length > 0 ? documentIds : [],
  });
  return data;
}

export async function getQuestionHistory(): Promise<{ items: QuestionAnswer[]; count: number }> {
  const { data } = await apiClient.get("/questions/history");
  return data;
}

export async function searchCompanies(query: string): Promise<{
  query: string;
  results: CompanySearchResult[];
  count: number;
  data_sources: CompanyDataSource[];
  note: string;
}> {
  const { data } = await apiClient.get("/companies/search", { params: { q: query } });
  return data;
}
