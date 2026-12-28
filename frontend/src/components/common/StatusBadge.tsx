interface StatusBadgeProps {
  status: string;
}

const STYLE_MAP: Record<string, string> = {
  completed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  verified: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  calculated: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  extracted: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  processing: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  queued: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  uploaded: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  partially_verified: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  needs_review: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  ambiguous: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  failed: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  unsupported: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  unavailable: "bg-slate-500/15 text-slate-400 border-slate-500/30",
};

const LABEL_MAP: Record<string, string> = {
  partially_verified: "Partially Verified",
  needs_review: "Needs Review",
  insufficient_evidence: "Insufficient Evidence",
  not_applicable: "Spreadsheet",
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const key = (status || "").toLowerCase();
  const classes = STYLE_MAP[key] || "bg-slate-500/15 text-slate-300 border-slate-500/30";
  const label = LABEL_MAP[key] || key.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border whitespace-nowrap ${classes}`}
    >
      {label}
    </span>
  );
}
