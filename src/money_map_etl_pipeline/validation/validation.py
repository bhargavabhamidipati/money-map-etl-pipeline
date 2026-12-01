import pandas as pd
from pydantic import ValidationError

from ..models.loaded_transaction import LoadedTransaction


def validate_transactions(sheet: pd.DataFrame, sheet_name: str) -> list[LoadedTransaction]:
    expected = {field.alias or name for name, field in LoadedTransaction.model_fields.items()}
    actual = set(sheet.columns)
    missing = expected - actual
    unexpected = actual - expected
    if missing or unexpected or sheet.columns.has_duplicates:
        raise ValueError(
            f"Worksheet {sheet_name!r}: invalid headings; missing={sorted(missing)}, "
            f"unexpected={sorted(unexpected, key=str)}, "
            f"duplicate headings={sheet.columns.has_duplicates}"
        )

    transactions: list[LoadedTransaction] = []
    errors: list[str] = []
    for excel_row, values in enumerate(sheet.itertuples(index=False, name=None), start=9):
        try:
            transactions.append(LoadedTransaction.model_validate(dict(zip(sheet.columns, values))))
        except ValidationError as exc:
            for error in exc.errors(include_input=False, include_url=False):
                field = ".".join(str(part) for part in error["loc"])
                errors.append(f"Excel row {excel_row}, {field}: {error['msg']}")
    if errors:
        raise ValueError(f"Worksheet {sheet_name!r} failed validation:\n" + "\n".join(errors))
    return transactions
