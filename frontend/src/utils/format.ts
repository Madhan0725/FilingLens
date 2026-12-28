export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / Math.pow(1024, idx)).toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

export function formatCompactInr(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  const sign = val < 0 ? "-" : "";
  const abs = Math.abs(val);
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} Cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} L`;
  return `${sign}₹${abs.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}

export function formatChartInr(val: number): string {
  const abs = Math.abs(val);
  if (abs >= 1e7) return `${(val / 1e7).toFixed(1)} Cr`;
  if (abs >= 1e5) return `${(val / 1e5).toFixed(1)} L`;
  if (abs >= 1e3) return `${(val / 1e3).toFixed(0)} K`;
  return String(val);
}

export function formatLocation(item: {
  page_number?: number | null;
  sheet_name?: string;
  cell_reference?: string;
}): string {
  if (item.page_number) return `Page ${item.page_number}`;
  if (item.sheet_name && item.cell_reference) return `${item.sheet_name} · ${item.cell_reference}`;
  if (item.sheet_name) return `Sheet: ${item.sheet_name}`;
  return "Source Document";
}
