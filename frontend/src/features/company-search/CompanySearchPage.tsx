import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Building2, Info, Loader2, Search } from "lucide-react";
import { extractErrorMessage, searchCompanies } from "../../services/api";
import type { CompanyDataSource, CompanySearchResult } from "../../types/api";
import { formatDate } from "../../utils/format";

export function CompanySearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<CompanySearchResult[]>([]);
  const [sources, setSources] = useState<CompanyDataSource[]>([]);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    searchCompanies("")
      .then((res) => {
        setSources(res.data_sources);
        setNote(res.note);
      })
      .catch((err) => setError(extractErrorMessage(err)));
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await searchCompanies(query.trim());
      setResults(res.results);
      setSources(res.data_sources);
      setNote(res.note);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Company Search &amp; Data Sources
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Discover companies from uploaded documents and view verified external registry integration status.
        </p>
      </div>

      <form onSubmit={handleSearch} className="bg-white border border-slate-200 rounded-xl p-3 sm:p-4 flex flex-col sm:flex-row gap-2.5 sm:gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by company name or CIN..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/10"
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="w-full sm:w-auto px-5 py-2.5 sm:py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin mx-auto" /> : "Search"}
        </button>
      </form>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {results.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 text-sm font-semibold text-slate-900">
            Search Results ({results.length})
          </div>
          <div className="divide-y divide-slate-100">
            {results.map((item, idx) => (
              <div key={idx} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-slate-500" />
                    <span className="font-semibold text-slate-900 text-sm">{item.name}</span>
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded border font-medium ${
                        item.is_live_data
                          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                          : "bg-slate-100 text-slate-600 border-slate-200"
                      }`}
                    >
                      {item.is_live_data ? "Live External" : item.source_label}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 flex flex-wrap gap-3">
                    {item.cin && <span className="font-mono">CIN: {item.cin}</span>}
                    {item.available_years.length > 0 && (
                      <span>Years: {item.available_years.join(", ")}</span>
                    )}
                    <span>Retrieved: {formatDate(item.retrieved_at)}</span>
                  </div>
                </div>
                {item.document_ids[0] && (
                  <Link
                    to={`/documents/${item.document_ids[0]}`}
                    className="text-xs font-medium text-blue-700 hover:underline shrink-0"
                  >
                    Open Filing →
                  </Link>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-900">Configured Data Sources</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sources.map((src) => (
            <div key={src.provider_id} className="bg-white border border-slate-200 rounded-xl p-5 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-slate-900">{src.name}</span>
                <span
                  className={`text-[11px] px-2 py-0.5 rounded font-medium border ${
                    src.configured
                      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                      : "bg-amber-50 text-amber-700 border-amber-200"
                  }`}
                >
                  {src.configured ? "Active" : "Requires Authorized API"}
                </span>
              </div>
              <div className="text-xs text-slate-600 leading-relaxed">
                {src.description || src.access_notes}
              </div>
              {src.terms && <div className="text-[11px] text-slate-500">Terms: {src.terms}</div>}
              <div className="text-[11px] text-slate-400">
                Source type: {src.source_type.replace(/_/g, " ")} · Live data:{" "}
                {src.live_data ? "Yes" : "No"}
              </div>
            </div>
          ))}
        </div>
      </div>

      {note && (
        <div className="flex items-start gap-2 p-3.5 rounded-lg bg-slate-100 border border-slate-200 text-xs text-slate-600">
          <Info className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{note}</span>
        </div>
      )}
    </div>
  );
}
