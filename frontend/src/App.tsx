import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { UploadPage } from "./features/document-upload/UploadPage";
import { DocumentLibraryPage } from "./features/document-library/DocumentLibraryPage";
import { FinancialAnalysisPage } from "./features/financial-analysis/FinancialAnalysisPage";
import { QuestionAnsweringPage } from "./features/question-answering/QuestionAnsweringPage";
import { CompanySearchPage } from "./features/company-search/CompanySearchPage";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/documents" element={<DocumentLibraryPage />} />
          <Route path="/documents/:id" element={<FinancialAnalysisPage />} />
          <Route path="/ask" element={<QuestionAnsweringPage />} />
          <Route path="/companies" element={<CompanySearchPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
