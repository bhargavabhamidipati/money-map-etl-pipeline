from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoadedTransaction(BaseModel):

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    line_number: int = Field(alias="Line number", gt=0)
    accounting_date: date = Field(alias="Accounting date")
    transaction_date: date = Field(alias="Transaction date")
    value_date: date = Field(alias="Value date")
    reference: str | None = Field(alias="Reference")
    description: str = Field(alias="Description", min_length=1)
    amount: Decimal = Field(alias="Amount", allow_inf_nan=False)
    booked_balance: Decimal = Field(alias="Booked balance", allow_inf_nan=False)

    @field_validator("reference", mode="before")
    @classmethod
    def blank_reference(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("accounting_date", "transaction_date", "value_date", mode="before")
    @classmethod
    def reject_numeric_dates(cls, value: object) -> object:
        if not isinstance(value, (str, date)):
            raise ValueError("Expected an ISO date or an Excel date value")  # noqa: TRY004
        return value

    @field_validator("line_number", mode="before")
    @classmethod
    def reject_boolean_line_number(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Line number must be a positive integer")  # noqa: TRY004
        return value

