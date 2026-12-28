from decimal import Decimal
import pytest
from apps.financial.calculator import compute_margin, compute_yoy_change, compare_fact_pair
from apps.financial.metrics import classify_metric
from apps.financial.normalizer import (
    detect_currency,
    detect_unit,
    normalize_amount,
    normalize_financial_year,
    parse_financial_number,
)


def test_lakhs_to_rupees():
    res = normalize_amount("15.05", unit_text="INR lakhs")
    assert not res.is_missing
    assert not res.ambiguous
    assert res.normalized_value_inr == Decimal("1505000.0000")
    assert res.original_value == "15.05"
    assert res.original_unit == "INR lakhs"
    assert res.currency == "INR"


def test_crores_to_rupees():
    res = normalize_amount("12.50", unit_text="INR crores")
    assert res.normalized_value_inr == Decimal("125000000.0000")
    assert res.currency == "INR"


def test_thousands_millions_billions():
    assert normalize_amount("42", unit_text="INR thousands").normalized_value_inr == Decimal("42000.0000")
    assert normalize_amount("3.5", unit_text="INR millions").normalized_value_inr == Decimal("3500000.0000")
    assert normalize_amount("1.2", unit_text="INR billions").normalized_value_inr == Decimal("1200000000.0000")


def test_negative_financial_values():
    val, missing, neg, _ = parse_financial_number("-1,234.50")
    assert not missing and neg
    assert val == Decimal("-1234.50")

    res = normalize_amount("-10.5", unit_text="INR crores")
    assert res.normalized_value_inr == Decimal("-105000000.0000")
    assert res.is_negative is True


def test_parentheses_negative_amounts():
    res = normalize_amount("(1,23,456.78)", unit_text="INR rupees")
    assert not res.is_missing
    assert res.is_negative is True
    assert res.numeric_value == Decimal("-123456.78")
    assert res.normalized_value_inr == Decimal("-123456.7800")


@pytest.mark.parametrize("raw", ["", "-", "--", "—", "N/A", "NA", "NIL", "null", "None"])
def test_missing_values(raw):
    res = normalize_amount(raw, unit_text="INR lakhs")
    assert res.is_missing is True
    assert res.normalized_value_inr is None


def test_ambiguous_and_conflicting_units():
    unit_label, is_amb = detect_unit("All amounts in lakhs and crores")
    assert is_amb is True
    assert "ambiguous" in unit_label

    res = normalize_amount("100", unit_text="ambiguous (crores, lakhs)")
    assert res.ambiguous is True
    assert res.normalized_value_inr is None

    bad_unit = normalize_amount("50", unit_text="widgets")
    assert bad_unit.ambiguous is True
    assert bad_unit.normalized_value_inr is None


def test_non_inr_currency_not_silently_converted():
    assert detect_currency("Amounts in USD millions") == "USD"
    res = normalize_amount("25", unit_text="USD millions", currency="USD")
    assert res.currency == "USD"
    assert res.normalized_value_inr is None


def test_yoy_calculations():
    inc = compute_yoy_change(Decimal("100000000"), Decimal("120000000"))
    assert inc["direction"] == "increase"
    assert inc["absolute_difference_inr"] == "20000000.0000"
    assert inc["percentage_change"] == "20.00"

    dec = compute_yoy_change(Decimal("100"), Decimal("75"))
    assert dec["direction"] == "decrease"
    assert dec["percentage_change"] == "-25.00"

    zero = compute_yoy_change(Decimal("0"), Decimal("50"))
    assert zero["direction"] == "indeterminate"
    assert zero["percentage_change"] is None
    assert "zero" in zero["warning"].lower()


def test_compare_fact_pair_compatibility_checks():
    class FakeFact:
        def __init__(self, **kw):
            self.id = "id"
            self.document_id = "doc"
            self.page_number = 1
            self.sheet_name = ""
            self.cell_reference = ""
            self.reporting_period = "annual"
            self.__dict__.update(kw)

    fa = FakeFact(
        metric_key="revenue", metric_label="Revenue", financial_year="FY2024",
        original_value="10", original_unit="INR crores", currency="INR",
        normalized_value_inr=Decimal("100000000"),
    )
    fb = FakeFact(
        metric_key="revenue", metric_label="Revenue", financial_year="FY2025",
        original_value="12", original_unit="INR crores", currency="INR",
        normalized_value_inr=Decimal("120000000"),
    )
    ok = compare_fact_pair(fa, fb)
    assert ok["compatible"] is True
    assert ok["change"]["percentage_change"] == "20.00"

    fc_usd = FakeFact(
        metric_key="revenue", metric_label="Revenue", financial_year="FY2025",
        original_value="12", original_unit="USD millions", currency="USD",
        normalized_value_inr=Decimal("12000000"),
    )
    mismatch = compare_fact_pair(fa, fc_usd)
    assert mismatch["compatible"] is False
    assert any("currency" in w.lower() for w in mismatch["warnings"])


def test_margin_calculation():
    m = compute_margin(Decimal("15"), Decimal("100"), "Net Profit Margin")
    assert m["percentage"] == "15.00"
    z = compute_margin(Decimal("15"), Decimal("0"))
    assert z["percentage"] is None


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("FY2025", "FY2025"),
        ("FY 2024-25", "FY2025"),
        ("2023-24", "FY2024"),
        ("As at 31st March, 2025", "FY2025"),
        ("31.03.24", "FY2024"),
    ],
)
def test_financial_year_normalization(raw, expected):
    assert normalize_financial_year(raw) == expected


def test_metric_classification():
    assert classify_metric("I. Revenue from operations")[0] == "revenue"
    assert classify_metric("Profit / (loss) for the year")[0] == "pat"
    assert classify_metric("Profit before tax")[0] == "pbt"
    assert classify_metric("Net cash generated from operating activities")[0] == "operating_cash_flow"
    assert classify_metric("Cash and cash equivalents")[0] == "cash_equivalents"
    assert classify_metric("Basic earnings per share")[2] is False
