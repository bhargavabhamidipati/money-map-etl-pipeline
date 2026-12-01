from datetime import date
from decimal import Decimal

import pandas as pd
import pytest
from pydantic import ValidationError

from money_map_etl_pipeline.models.loaded_transaction import LoadedTransaction
from money_map_etl_pipeline.validation.validation import validate_transactions


@pytest.fixture
def row() -> dict[str, object]:
    return {
        "Line number": "1",
        "Accounting date": "2026-11-13",
        "Transaction date": "2026-11-12",
        "Value date": "2026-11-13",
        "Reference": "00123",
        "Description": "Groceries",
        "Amount": -12.30,
        "Booked balance": "1000.25",
    }


def test_valid_transaction(row: dict[str, object]) -> None:
    result = validate_transactions(pd.DataFrame([row]), "Transactions")[0]
    assert result.line_number == 1
    assert result.accounting_date == date(2026, 11, 13)
    assert result.amount == Decimal("-12.30")
    assert result.booked_balance == Decimal("1000.25")
    assert result.reference == "00123"


def test_blank_reference(row: dict[str, object]) -> None:
    row["Reference"] = "  "
    assert LoadedTransaction.model_validate(row).reference is None


@pytest.mark.parametrize(("field", "value"), [
    ("Line number", 0), ("Line number", 1.5), ("Line number", True),
    ("Accounting date", "2026-02-30"), ("Transaction date", ""),
    ("Value date", 123456), ("Description", "  "),
    ("Amount", "invalid"), ("Amount", float("inf")),
    ("Booked balance", float("nan")),
])
def test_invalid_fields(row: dict[str, object], field: str, value: object) -> None:
    row[field] = value
    with pytest.raises(ValidationError):
        LoadedTransaction.model_validate(row)


def test_reports_original_excel_row(row: dict[str, object]) -> None:
    invalid = {**row, "Amount": "invalid"}
    with pytest.raises(ValueError, match="Worksheet 'Transactions'.*validation") as exc:
        validate_transactions(pd.DataFrame([row, invalid]), "Transactions")
    assert "Excel row 10, Amount" in str(exc.value)


def test_missing_heading_even_without_rows(row: dict[str, object]) -> None:
    del row["Reference"]
    with pytest.raises(ValueError, match="missing=\\['Reference'\\]"):
        validate_transactions(pd.DataFrame(columns=list(row)), "Transactions")


def test_unexpected_heading(row: dict[str, object]) -> None:
    row["Unknown"] = "value"
    with pytest.raises(ValueError, match="unexpected=\\['Unknown'\\]"):
        validate_transactions(pd.DataFrame([row]), "Transactions")
