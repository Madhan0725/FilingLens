interface StatusBadgeProps {
  status: string;
}

const STYLE_MAP: Record<string, string> = {
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  verified: "bg-emerald-50 text-emerald-700 border-emerald-200",
  calculated: "bg-blue-50 text-blue-700 border-blue-200",
  extracted: "bg-sky-50 text-sky-700 border-sky-200",
  processing: "bg-amber-50 text-amber-700 border-amber-200",
  queued: "bg-slate-100 text-slate-700 border-slate-200",
  uploaded: "bg-slate-100 text-slate-700 border-slate-200",
  partially_verified: "bg-amber-50 text-amber-700 border-amber-200",
  needs_review: "bg-amber-50 text-amber-700 border-amber-200",
  ambiguous: "bg-orange-50 text-orange-700 border-orange-200",
  failed: "bg-red-50 text-red-700 border-red-200",
  unsupported: "bg-red-50 text-red-700 border-red-200",
  unavailable: "bg-slate-100 text-slate-600 border-slate-200",
};

const LABEL_MAP: Record<string, string> = {
  partially_verified: "Partially Verified",
  needs_review: "Needs Review",
  insufficient_evidence: "Insufficient Evidence",
  not_applicable: "Spreadsheet",
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const key = (status || "").toLowerCase();
  const classes = STYLE_MAP[key] || "bg-slate-100 text-slate-600 border-slate-200";
  const label = LABEL_MAP[key] || key.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${classes}`}
    >
      {label}
    </span>
  );
}
