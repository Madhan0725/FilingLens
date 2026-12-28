from dataclasses import dataclass, field


@dataclass
class ChunkRecord:
    chunk_index: int
    content: str
    page_number: int | None
    sheet_name: str
    cell_range: str
    source_type: str
    metadata: dict = field(default_factory=dict)


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 160) -> list[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        if end < len(cleaned):
            # Prefer breaking on paragraph or newline boundaries near the end
            nl = cleaned.rfind("\n", start + chunk_size // 2, end)
            if nl != -1:
                end = nl
            else:
                sp = cleaned.rfind(" ", start + chunk_size // 2, end)
                if sp != -1:
                    end = sp
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def build_pdf_chunks(pages, tables) -> list[ChunkRecord]:
    chunks: list[ChunkRecord] = []
    idx = 0
    for page in pages:
        if not page.text or not page.text.strip():
            continue
        source_type = "ocr_text" if page.is_scanned else "page_text"
        for piece in chunk_text(page.text):
            chunks.append(
                ChunkRecord(
                    chunk_index=idx,
                    content=piece,
                    page_number=page.page_number,
                    sheet_name="",
                    cell_range="",
                    source_type=source_type,
                    metadata={
                        "page_number": page.page_number,
                        "extraction_method": page.extraction_method,
                        "is_scanned": page.is_scanned,
                    },
                )
            )
            idx += 1

    for table in tables:
        lines = []
        if table.title:
            lines.append(f"Table: {table.title} (Page {table.page_number})")
        if table.detected_unit:
            lines.append(f"Unit: {table.detected_unit} | Currency: {table.detected_currency}")
        if table.headers:
            lines.append(" | ".join(h for h in table.headers if h))
        for row in table.rows[:80]:
            line = " | ".join(c for c in row if c)
            if line:
                lines.append(line)
        content = "\n".join(lines).strip()
        if content:
            for piece in chunk_text(content, chunk_size=1100, overlap=150):
                chunks.append(
                    ChunkRecord(
                        chunk_index=idx,
                        content=piece,
                        page_number=table.page_number,
                        sheet_name="",
                        cell_range="",
                        source_type="table",
                        metadata={
                            "page_number": table.page_number,
                            "table_index": table.table_index,
                            "detected_unit": table.detected_unit,
                            "detected_years": table.detected_years,
                        },
                    )
                )
                idx += 1

    return chunks


def build_spreadsheet_chunks(sheets, rows_per_chunk: int = 20) -> list[ChunkRecord]:
    chunks: list[ChunkRecord] = []
    idx = 0
    for sheet in sheets:
        if not sheet.structured_rows:
            continue
        header_line = " | ".join(h for h in sheet.headers if h)
        meta_header = f"Worksheet: {sheet.sheet_name}"
        if sheet.detected_unit:
            meta_header += f" | Unit: {sheet.detected_unit}"
        if sheet.detected_currency:
            meta_header += f" | Currency: {sheet.detected_currency}"
        if header_line:
            meta_header += f"\nHeaders: {header_line}"

        rows = sheet.structured_rows
        for start in range(0, len(rows), rows_per_chunk):
            batch = rows[start : start + rows_per_chunk]
            first_ref = next((c.ref for c in batch[0] if c.value), "")
            last_ref = next((c.ref for c in reversed(batch[-1]) if c.value), "")
            cell_range = f"{first_ref}:{last_ref}" if first_ref and last_ref else ""

            row_lines = []
            for r in batch:
                cells = [f"{c.ref}={c.value}" for c in r if c.value]
                if cells:
                    row_lines.append(" | ".join(cells))
            if not row_lines:
                continue

            content = f"{meta_header}\n" + "\n".join(row_lines)
            chunks.append(
                ChunkRecord(
                    chunk_index=idx,
                    content=content,
                    page_number=None,
                    sheet_name=sheet.sheet_name,
                    cell_range=cell_range,
                    source_type="sheet_rows",
                    metadata={
                        "sheet_name": sheet.sheet_name,
                        "cell_range": cell_range,
                        "detected_unit": sheet.detected_unit,
                        "detected_years": sheet.detected_years,
                    },
                )
            )
            idx += 1
    return chunks
