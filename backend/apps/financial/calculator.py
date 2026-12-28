from decimal import Decimal
from typing import Optional
from apps.financial.normalizer import format_inr


def compute_yoy_change(old_value: Decimal, new_value: Decimal) -> dict:
    diff = (new_value - old_value).quantize(Decimal("0.0001"))
    if diff > 0:
        direction = "increase"
    elif diff < 0:
        direction = "decrease"
    else:
        direction = "unchanged"

    pct_change: Optional[Decimal] = None
    warning = ""
    if old_value == 0:
        direction = "indeterminate" if diff != 0 else "unchanged"
        warning = "Base year value is zero; percentage change is undefined."
    else:
        pct_change = ((diff / abs(old_value)) * Decimal("100")).quantize(Decimal("0.01"))

    return {
        "absolute_difference_inr": str(diff),
        "absolute_difference_formatted": format_inr(diff),
        "percentage_change": str(pct_change) if pct_change is not None else None,
        "direction": direction,
        "warning": warning,
    }


def compare_fact_pair(fact_a, fact_b) -> dict:
    warnings: list[str] = []

    if fact_a.metric_key != fact_b.metric_key:
        warnings.append(
            f"Incompatible metrics compared: '{fact_a.metric_label}' vs '{fact_b.metric_label}'."
        )
    if fact_a.currency != fact_b.currency:
        warnings.append(
            f"Currency mismatch: {fact_a.currency} ({fact_a.financial_year}) vs {fact_b.currency} ({fact_b.financial_year})."
        )
    if fact_a.reporting_period and fact_b.reporting_period and fact_a.reporting_period != fact_b.reporting_period:
        warnings.append(
            f"Reporting period mismatch: '{fact_a.reporting_period}' vs '{fact_b.reporting_period}'."
        )
    if fact_a.normalized_value_inr is None or fact_b.normalized_value_inr is None:
        warnings.append("One or both facts lack normalized INR values due to missing or ambiguous units.")
        return {
            "metric_key": fact_a.metric_key,
            "metric_label": fact_a.metric_label,
            "from_year": fact_a.financial_year,
            "to_year": fact_b.financial_year,
            "from_value": fact_a.original_value,
            "from_unit": fact_a.original_unit,
            "to_value": fact_b.original_value,
            "to_unit": fact_b.original_unit,
            "compatible": False,
            "warnings": warnings,
            "change": None,
        }

    if warnings:
        return {
            "metric_key": fact_a.metric_key,
            "metric_label": fact_a.metric_label,
            "from_year": fact_a.financial_year,
            "to_year": fact_b.financial_year,
            "from_value_inr": str(fact_a.normalized_value_inr),
            "to_value_inr": str(fact_b.normalized_value_inr),
            "compatible": False,
            "warnings": warnings,
            "change": None,
        }

    change = compute_yoy_change(fact_a.normalized_value_inr, fact_b.normalized_value_inr)
    if change["warning"]:
        warnings.append(change["warning"])

    return {
        "metric_key": fact_a.metric_key,
        "metric_label": fact_a.metric_label,
        "from_year": fact_a.financial_year,
        "to_year": fact_b.financial_year,
        "from_value_inr": str(fact_a.normalized_value_inr),
        "from_value_formatted": format_inr(fact_a.normalized_value_inr),
        "from_original": f"{fact_a.original_value} {fact_a.original_unit}".strip(),
        "to_value_inr": str(fact_b.normalized_value_inr),
        "to_value_formatted": format_inr(fact_b.normalized_value_inr),
        "to_original": f"{fact_b.original_value} {fact_b.original_unit}".strip(),
        "compatible": True,
        "warnings": warnings,
        "change": change,
        "inputs": [
            {
                "fact_id": str(fact_a.id),
                "document_id": str(fact_a.document_id),
                "year": fact_a.financial_year,
                "page_number": fact_a.page_number,
                "sheet_name": fact_a.sheet_name,
                "cell_reference": fact_a.cell_reference,
                "original_value": fact_a.original_value,
                "original_unit": fact_a.original_unit,
                "normalized_value_inr": str(fact_a.normalized_value_inr),
            },
            {
                "fact_id": str(fact_b.id),
                "document_id": str(fact_b.document_id),
                "year": fact_b.financial_year,
                "page_number": fact_b.page_number,
                "sheet_name": fact_b.sheet_name,
                "cell_reference": fact_b.cell_reference,
                "original_value": fact_b.original_value,
                "original_unit": fact_b.original_unit,
                "normalized_value_inr": str(fact_b.normalized_value_inr),
            },
        ],
        "method": "deterministic_python_decimal",
        "formula": "difference = to_value_inr - from_value_inr; pct_change = (difference / abs(from_value_inr)) * 100",
    }


def compute_margin(numerator: Decimal, denominator: Decimal, label: str = "Margin") -> dict:
    if denominator == 0:
        return {
            "label": label,
            "percentage": None,
            "formula": "numerator / denominator * 100",
            "warning": "Denominator is zero; margin cannot be computed.",
        }
    pct = ((numerator / denominator) * Decimal("100")).quantize(Decimal("0.01"))
    return {
        "label": label,
        "percentage": str(pct),
        "formula": f"({numerator} / {denominator}) * 100",
        "warning": "",
    }


def sum_normalized_facts(facts: list) -> dict:
    if not facts:
        return {"total_inr": None, "formatted": "Unavailable", "count": 0, "warnings": ["No facts provided."]}
    currencies = {f.currency for f in facts}
    warnings: list[str] = []
    if len(currencies) > 1:
        return {
            "total_inr": None,
            "formatted": "Unavailable",
            "count": len(facts),
            "warnings": [f"Currency mismatch across facts: {sorted(currencies)}"],
        }
    valid = [f for f in facts if f.normalized_value_inr is not None]
    skipped = len(facts) - len(valid)
    if skipped:
        warnings.append(f"Excluded {skipped} fact(s) without valid normalized INR values.")
    if not valid:
        return {"total_inr": None, "formatted": "Unavailable", "count": 0, "warnings": warnings}
    total = sum((f.normalized_value_inr for f in valid), Decimal("0"))
    return {
        "total_inr": str(total.quantize(Decimal("0.0001"))),
        "formatted": format_inr(total),
        "count": len(valid),
        "warnings": warnings,
        "method": "deterministic_python_decimal_sum",
    }
