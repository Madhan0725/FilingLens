import re
from typing import Optional

# Ordered from most specific to most general so narrower labels win.
METRIC_PATTERNS: list[tuple[str, str, bool, list[re.Pattern]]] = [
    (
        "operating_cash_flow",
        "Operating Cash Flow",
        True,
        [
            re.compile(r"net\s+cash\s+(?:flow\s+)?(?:generated\s+from|from|used\s+in)\s+operating\s+activit", re.I),
            re.compile(r"cash\s+flow\s+from\s+operating\s+activit", re.I),
            re.compile(r"\boperating\s+cash\s+flow\b", re.I),
        ],
    ),
    (
        "investing_cash_flow",
        "Investing Cash Flow",
        True,
        [
            re.compile(r"net\s+cash\s+(?:flow\s+)?(?:generated\s+from|from|used\s+in)\s+investing\s+activit", re.I),
            re.compile(r"cash\s+flow\s+from\s+investing\s+activit", re.I),
            re.compile(r"\binvesting\s+cash\s+flow\b", re.I),
        ],
    ),
    (
        "financing_cash_flow",
        "Financing Cash Flow",
        True,
        [
            re.compile(r"net\s+cash\s+(?:flow\s+)?(?:generated\s+from|from|used\s+in)\s+financing\s+activit", re.I),
            re.compile(r"cash\s+flow\s+from\s+financing\s+activit", re.I),
            re.compile(r"\bfinancing\s+cash\s+flow\b", re.I),
        ],
    ),
    (
        "cash_equivalents",
        "Cash and Cash Equivalents",
        True,
        [
            re.compile(r"\bcash\s+and\s+cash\s+equivalents?\b", re.I),
            re.compile(r"\bcash\s*&\s*cash\s+equivalents?\b", re.I),
            re.compile(r"^cash\s+and\s+bank\s+balances?$", re.I),
        ],
    ),
    (
        "pbt",
        "Profit Before Tax",
        True,
        [
            re.compile(r"\bprofit\s*/?\s*\(?loss\)?\s+before\s+tax\b", re.I),
            re.compile(r"\bprofit\s+before\s+tax\b", re.I),
            re.compile(r"\bpbt\b", re.I),
        ],
    ),
    (
        "pat",
        "Profit After Tax",
        True,
        [
            re.compile(r"\bprofit\s*/?\s*\(?loss\)?\s+(?:after\s+tax|for\s+the\s+(?:year|period))\b", re.I),
            re.compile(r"\bprofit\s+after\s+tax\b", re.I),
            re.compile(r"\bnet\s+profit(?:\s+after\s+tax)?\b", re.I),
            re.compile(r"\bpat\b", re.I),
        ],
    ),
    (
        "tax_expense",
        "Tax Expense",
        True,
        [
            re.compile(r"^total\s+tax\s+expense", re.I),
            re.compile(r"^tax\s+expense$", re.I),
            re.compile(r"\bprovision\s+for\s+tax", re.I),
        ],
    ),
    (
        "revenue",
        "Revenue from Operations",
        True,
        [
            re.compile(r"\brevenue\s+from\s+operations\b", re.I),
            re.compile(r"\bnet\s+sales\b", re.I),
            re.compile(r"\btotal\s+revenue\b", re.I),
            re.compile(r"^revenue\b", re.I),
            re.compile(r"^turnover\b", re.I),
            re.compile(r"^sales\b", re.I),
        ],
    ),
    (
        "other_income",
        "Other Income",
        True,
        [
            re.compile(r"^other\s+income$", re.I),
        ],
    ),
    (
        "total_income",
        "Total Income",
        True,
        [
            re.compile(r"^total\s+income\b", re.I),
        ],
    ),
    (
        "employee_expenses",
        "Employee Benefits Expense",
        True,
        [
            re.compile(r"\bemployee\s+benefits?\s+expense", re.I),
            re.compile(r"\bemployee\s+cost", re.I),
            re.compile(r"\bsalaries?\s+and\s+wages?\b", re.I),
        ],
    ),
    (
        "finance_costs",
        "Finance Costs",
        True,
        [
            re.compile(r"\bfinance\s+costs?\b", re.I),
            re.compile(r"\binterest\s+expense", re.I),
        ],
    ),
    (
        "depreciation",
        "Depreciation and Amortisation",
        True,
        [
            re.compile(r"\bdepreciation\s+and\s+amorti[sz]ation", re.I),
            re.compile(r"^depreciation\b", re.I),
        ],
    ),
    (
        "cost_of_materials",
        "Cost of Materials Consumed",
        True,
        [
            re.compile(r"\bcost\s+of\s+materials?\s+consumed\b", re.I),
            re.compile(r"\bpurchases?\s+of\s+stock[- ]in[- ]trade\b", re.I),
        ],
    ),
    (
        "other_expenses",
        "Other Expenses",
        True,
        [
            re.compile(r"^other\s+expenses?$", re.I),
            re.compile(r"\bother\s+operating\s+expenses?\b", re.I),
        ],
    ),
    (
        "expenses",
        "Total Expenses",
        True,
        [
            re.compile(r"^total\s+expenses?\b", re.I),
            re.compile(r"^total\s+expenditure\b", re.I),
            re.compile(r"^total\s+operating\s+expenses?\b", re.I),
            re.compile(r"^operating\s+expenses?\b", re.I),
            re.compile(r"^expenses?$", re.I),
        ],
    ),
    (
        "current_assets",
        "Total Current Assets",
        True,
        [
            re.compile(r"\btotal\s+current\s+assets\b", re.I),
        ],
    ),
    (
        "non_current_assets",
        "Total Non-Current Assets",
        True,
        [
            re.compile(r"\btotal\s+non[- ]current\s+assets\b", re.I),
        ],
    ),
    (
        "total_assets",
        "Total Assets",
        True,
        [
            re.compile(r"^total\s+assets\b", re.I),
        ],
    ),
    (
        "current_liabilities",
        "Total Current Liabilities",
        True,
        [
            re.compile(r"\btotal\s+current\s+liabilities\b", re.I),
        ],
    ),
    (
        "non_current_liabilities",
        "Total Non-Current Liabilities",
        True,
        [
            re.compile(r"\btotal\s+non[- ]current\s+liabilities\b", re.I),
        ],
    ),
    (
        "total_liabilities",
        "Total Liabilities",
        True,
        [
            re.compile(r"^total\s+liabilities\b", re.I),
        ],
    ),
    (
        "total_equity",
        "Total Equity",
        True,
        [
            re.compile(r"^total\s+equity\b", re.I),
            re.compile(r"\bshareholders['’]?\s+funds\b", re.I),
            re.compile(r"\bnet\s+worth\b", re.I),
        ],
    ),
    (
        "eps",
        "Earnings Per Share (Basic)",
        False,
        [
            re.compile(r"\bbasic\s+(?:eps|earnings?\s+per\s+share)\b", re.I),
            re.compile(r"\bearnings?\s+per\s+share\b", re.I),
        ],
    ),
]

CORE_SUMMARY_METRICS = [
    "revenue",
    "expenses",
    "pbt",
    "pat",
    "total_assets",
    "total_liabilities",
    "cash_equivalents",
    "operating_cash_flow",
]

EXPENSE_BREAKDOWN_KEYS = [
    "cost_of_materials",
    "employee_expenses",
    "finance_costs",
    "depreciation",
    "other_expenses",
]


def classify_metric(label: str) -> Optional[tuple[str, str, bool]]:
    """Returns (metric_key, display_name, scale_allowed) or None."""
    if not label:
        return None
    cleaned = re.sub(r"^[ivxIVX\d]+[.)]\s*", "", label.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" :-")
    if len(cleaned) < 2 or len(cleaned) > 120:
        return None
    for key, display_name, scale_allowed, patterns in METRIC_PATTERNS:
        for pat in patterns:
            if pat.search(cleaned):
                return key, display_name, scale_allowed
    return None
