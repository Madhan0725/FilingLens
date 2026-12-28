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
    <div className="space-y-5">
      <div>
        <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">
          Company Search &amp; Data Sources
        </h1>
        <p className="mt-1 text-xs sm:text-sm text-slate-400">
          Discover companies from uploaded documents and view external registry provider status.
        </p>
      </div>

      <form
        onSubmit={handleSearch}
        className="bg-[#0b1220] border border-slate-800 rounded-xl p-3 sm:p-4 flex flex-col sm:flex-row gap-2.5 sm:gap-3"
      >
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by company name or CIN..."
            className="w-full pl-9 pr-3 py-2 text-sm bg-[#0f172a] border border-slate-700 text-slate-100 placeholder:text-slate-500 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="w-full sm:w-auto px-5 py-2.5 sm:py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin mx-auto" /> : "Search"}
        </button>
      </form>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      {results.length > 0 && (
        <div className="bg-[#0b1220] border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-800 text-sm font-semibold text-white">
            Search Results ({results.length})
          </div>
          <div className="divide-y divide-slate-800/70">
            {results.map((item, idx) => (
              <div
                key={idx}
                className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Building2 className="w-4 h-4 text-blue-400" />
                    <span className="font-semibold text-white text-sm">{item.name}</span>
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded border font-medium ${
                        item.is_live_data
                          ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                          : "bg-slate-500/15 text-slate-300 border-slate-600/40"
                      }`}
                    >
                      {item.is_live_data ? "Live External" : item.source_label}
                    </span>
                  </div>
                  <div className="text-xs text-slate-400 flex flex-wrap gap-3">
                    {item.cin && <span className="font-mono text-slate-300">CIN: {item.cin}</span>}
                    {item.available_years.length > 0 && (
                      <span>Years: {item.available_years.join(", ")}</span>
                    )}
                    <span>Retrieved: {formatDate(item.retrieved_at)}</span>
                  </div>
                </div>
                {item.document_ids[0] && (
                  <Link
                    to={`/documents/${item.document_ids[0]}`}
                    className="text-xs font-medium text-blue-400 hover:text-blue-300 shrink-0"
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
        <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
          Configured Data Sources
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sources.map((src) => (
            <div
              key={src.provider_id}
              className="bg-[#0b1220] border border-slate-800 rounded-xl p-5 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white">{src.name}</span>
                <span
                  className={`text-[10px] px-2 py-0.5 rounded font-medium border whitespace-nowrap ${
                    src.configured
                      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                      : "bg-amber-500/15 text-amber-300 border-amber-500/30"
                  }`}
                >
                  {src.configured ? "Active" : "Requires API Key"}
                </span>
              </div>
              <div className="text-xs text-slate-400 leading-relaxed">
                {src.description || src.access_notes}
              </div>
              {src.terms && <div className="text-[11px] text-slate-500">Terms: {src.terms}</div>}
              <div className="text-[11px] text-slate-500">
                Source type: {src.source_type.replace(/_/g, " ")} · Live data:{" "}
                {src.live_data ? "Yes" : "No"}
              </div>
            </div>
          ))}
        </div>
      </div>

      {note && (
        <div className="flex items-start gap-2 p-3.5 rounded-lg bg-[#0f172a] border border-slate-800 text-xs text-slate-400">
          <Info className="w-4 h-4 shrink-0 mt-0.5 text-slate-500" />
          <span>{note}</span>
        </div>
      )}
    </div>
  );
}
