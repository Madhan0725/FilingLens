import re
from collections import defaultdict
from apps.documents.models import FinancialFact, WorkbookSheet
from apps.financial.calculator import compare_fact_pair, compute_margin, sum_normalized_facts
from apps.financial.metrics import EXPENSE_BREAKDOWN_KEYS
from apps.financial.normalizer import format_inr, normalize_financial_year

METRIC_QUERY_KEYWORDS = {
    "revenue": ["revenue", "sales", "turnover", "top line", "topline"],
    "total_income": ["total income"],
    "other_income": ["other income"],
    "expenses": ["total expense", "expenses", "expenditure", "operating expense"],
    "employee_expenses": ["employee", "salary", "salaries", "wages"],
    "finance_costs": ["finance cost", "interest expense", "borrowing cost"],
    "depreciation": ["depreciation", "amortisation", "amortization"],
    "cost_of_materials": ["material", "materials", "cost of goods"],
    "other_expenses": ["other expense"],
    "pbt": ["profit before tax", "pbt"],
    "pat": ["net profit", "profit after tax", "pat", "profit for the year", "bottom line"],
    "tax_expense": ["tax expense", "provision for tax"],
    "total_assets": ["total assets", "assets"],
    "current_assets": ["current assets"],
    "non_current_assets": ["non-current assets", "non current assets"],
    "total_liabilities": ["total liabilities", "liabilities"],
    "current_liabilities": ["current liabilities"],
    "non_current_liabilities": ["non-current liabilities", "non current liabilities"],
    "total_equity": ["equity", "net worth", "shareholders fund"],
    "cash_equivalents": ["cash and cash equivalent", "cash balance", "cash"],
    "operating_cash_flow": ["operating cash flow", "cash flow from operating", "cash flow"],
    "investing_cash_flow": ["investing cash flow"],
    "financing_cash_flow": ["financing cash flow"],
    "eps": ["eps", "earnings per share"],
}

COMPARE_RE = re.compile(r"\b(compare|comparison|increase|increased|decrease|decreased|change|growth|difference|yoy|year[- ]over[- ]year|vs\.?|versus|between)\b", re.I)
HIGHEST_EXP_RE = re.compile(r"\b(highest|largest|biggest|major|top)\s+(?:operating\s+)?expense", re.I)
TOTAL_EXP_RE = re.compile(r"\b(total|sum)\s+(?:of\s+)?(?:all\s+)?(?:operating\s+)?expense", re.I)
MARGIN_RE = re.compile(r"\b(net\s+profit\s+margin|profit\s+margin|margin)\b", re.I)
YEAR_FIND_RE = re.compile(r"\b(?:FY\s*20\d{2}(?:\s*[-/]\s*\d{2,4})?|20\d{2}\s*[-/]\s*\d{2}|20\d{2})\b", re.I)


def detect_query_metrics(question: str) -> list[str]:
    q_lower = question.lower()
    matched = []
    # Check multi-word phrases first by length
    for metric_key, keywords in METRIC_QUERY_KEYWORDS.items():
        for kw in sorted(keywords, key=len, reverse=True):
            if kw in q_lower:
                matched.append(metric_key)
                break
    return matched


def detect_query_years(question: str) -> list[str]:
    years = []
    for match in YEAR_FIND_RE.findall(question):
        fy = normalize_financial_year(match)
        if fy and fy not in years:
            years.append(fy)
    return sorted(years)


def build_deterministic_calculations(
    question: str,
    facts: list[FinancialFact],
    sheets: list[WorkbookSheet],
) -> tuple[list[dict], list[FinancialFact]]:
    """Returns (calculations_list, input_facts_used)."""
    calculations: list[dict] = []
    used_facts: list[FinancialFact] = []
    q_metrics = detect_query_metrics(question)
    q_years = detect_query_years(question)

    by_metric_year: dict[str, dict[str, FinancialFact]] = defaultdict(dict)
    for f in facts:
        yr = f.financial_year or "unspecified"
        prev = by_metric_year[f.metric_key].get(yr)
        if prev is None or (f.normalized_value_inr is not None and prev.normalized_value_inr is None) or f.confidence > prev.confidence:
            by_metric_year[f.metric_key][yr] = f

    # Year-over-year comparison calculations
    if COMPARE_RE.search(question):
        target_metrics = q_metrics or ["revenue", "pat", "total_liabilities", "total_assets"]
        for m_key in target_metrics:
            yr_map = by_metric_year.get(m_key, {})
            real_years = sorted([y for y in yr_map if y != "unspecified"])
            if len(q_years) >= 2 and all(y in yr_map for y in q_years[:2]):
                f_a, f_b = yr_map[q_years[0]], yr_map[q_years[1]]
            elif len(real_years) >= 2:
                f_a, f_b = yr_map[real_years[-2]], yr_map[real_years[-1]]
            else:
                continue
            comp = compare_fact_pair(f_a, f_b)
            calculations.append({"type": "yoy_comparison", **comp})
            used_facts.extend([f_a, f_b])

    # Total operating expenses calculation
    if TOTAL_EXP_RE.search(question):
        exp_candidates = [
            f for f in facts
            if f.metric_key in EXPENSE_BREAKDOWN_KEYS and f.normalized_value_inr is not None
        ]
        if q_years:
            exp_candidates = [f for f in exp_candidates if f.financial_year == q_years[-1]]
        elif exp_candidates:
            latest_yr = sorted([f.financial_year for f in exp_candidates if f.financial_year])[-1:]
            if latest_yr:
                exp_candidates = [f for f in exp_candidates if f.financial_year == latest_yr[0]]
        # Deduplicate by metric_key choosing highest confidence
        dedup = {}
        for f in exp_candidates:
            if f.metric_key not in dedup or f.confidence > dedup[f.metric_key].confidence:
                dedup[f.metric_key] = f
        if dedup:
            chosen = list(dedup.values())
            total = sum_normalized_facts(chosen)
            calculations.append(
                {
                    "type": "expense_sum",
                    "financial_year": chosen[0].financial_year,
                    "categories": [
                        {
                            "label": f.metric_label,
                            "value_inr": str(f.normalized_value_inr),
                            "formatted": format_inr(f.normalized_value_inr),
                            "page_number": f.page_number,
                            "sheet_name": f.sheet_name,
                            "cell_reference": f.cell_reference,
                        }
                        for f in chosen
                    ],
                    **total,
                }
            )
            used_facts.extend(chosen)

    # Highest expense category
    if HIGHEST_EXP_RE.search(question):
        exp_candidates = [
            f for f in facts
            if f.metric_key in EXPENSE_BREAKDOWN_KEYS and f.normalized_value_inr is not None
        ]
        if q_years:
            exp_candidates = [f for f in exp_candidates if f.financial_year == q_years[-1]]
        elif exp_candidates:
            years_avail = sorted([f.financial_year for f in exp_candidates if f.financial_year])
            if years_avail:
                exp_candidates = [f for f in exp_candidates if f.financial_year == years_avail[-1]]
        if exp_candidates:
            top_fact = max(exp_candidates, key=lambda x: abs(x.normalized_value_inr))
            calculations.append(
                {
                    "type": "highest_expense",
                    "metric_label": top_fact.metric_label,
                    "financial_year": top_fact.financial_year,
                    "value_inr": str(top_fact.normalized_value_inr),
                    "formatted": format_inr(top_fact.normalized_value_inr),
                    "document_id": str(top_fact.document_id),
                    "page_number": top_fact.page_number,
                    "sheet_name": top_fact.sheet_name,
                    "cell_reference": top_fact.cell_reference,
                    "method": "deterministic_python_max",
                }
            )
            used_facts.append(top_fact)

    # Net profit margin calculation
    if MARGIN_RE.search(question):
        rev_map = by_metric_year.get("revenue", {})
        pat_map = by_metric_year.get("pat", {})
        common_years = sorted(set(rev_map.keys()) & set(pat_map.keys()))
        if common_years:
            target_yr = q_years[-1] if q_years and q_years[-1] in common_years else common_years[-1]
            r_fact, p_fact = rev_map[target_yr], pat_map[target_yr]
            if r_fact.normalized_value_inr is not None and p_fact.normalized_value_inr is not None and r_fact.currency == p_fact.currency:
                m = compute_margin(p_fact.normalized_value_inr, r_fact.normalized_value_inr, f"Net Profit Margin ({target_yr})")
                calculations.append({"type": "margin", "financial_year": target_yr, **m})
                used_facts.extend([r_fact, p_fact])

    # Workbook sheet directory hint for sheet-location questions
    if re.search(r"\b(which|what)\s+(worksheet|sheet|tab)\b", question, re.I) and sheets:
        calculations.append(
            {
                "type": "worksheet_inventory",
                "sheets": [
                    {
                        "document": s.document.original_filename,
                        "sheet_name": s.sheet_name,
                        "row_count": s.row_count,
                        "detected_unit": s.detected_unit,
                    }
                    for s in sheets
                ],
            }
        )

    return calculations, used_facts


def verify_and_classify_answer(
    llm_answer,
    evidence_map: dict[str, dict],
    calculations: list[dict],
) -> tuple[list[dict], str, str]:
    """Validates LLM-cited evidence IDs strictly against retrieved evidence.
    Returns (verified_citations, verification_status, extra_uncertainty_note).
    """
    if llm_answer.insufficient_evidence:
        return [], "unsupported", llm_answer.uncertainty_note

    valid_citations: list[dict] = []
    invalid_ids: list[str] = []
    seen_ids: set[str] = set()

    for cited in llm_answer.cited_evidence:
        eid = cited.evidence_id.strip()
        if eid in evidence_map and eid not in seen_ids:
            seen_ids.add(eid)
            valid_citations.append({**evidence_map[eid], "reason": cited.reason})
        elif eid not in evidence_map:
            invalid_ids.append(eid)

    notes = []
    if llm_answer.uncertainty_note:
        notes.append(llm_answer.uncertainty_note.strip())
    if invalid_ids:
        notes.append(
            f"Removed {len(invalid_ids)} unverifiable citation reference(s) that could not be traced to retrieved sources."
        )

    has_ambiguous = any(
        c.get("fact_status") == "ambiguous" or c.get("fact_status") == "needs_review"
        for c in valid_citations
    )
    if has_ambiguous:
        notes.append("One or more cited figures have ambiguous or unverified units and require review.")

    if not valid_citations and not calculations:
        return [], "unsupported", " ".join(notes or ["Answer could not be verified against retrieved document evidence."])

    if has_ambiguous:
        status = "ambiguous"
    elif invalid_ids:
        status = "partially_verified"
    elif calculations and llm_answer.answer_type == "calculated":
        status = "calculated"
    elif all(c.get("fact_status") == "verified" for c in valid_citations) and valid_citations:
        status = "verified"
    elif valid_citations:
        status = "extracted"
    else:
        status = "calculated" if calculations else "partially_verified"

    return valid_citations, status, " ".join(notes)
