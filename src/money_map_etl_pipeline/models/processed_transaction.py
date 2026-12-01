from pydantic import BaseModel, ConfigDict, Field

from .category import Category
from .loaded_transaction import LoadedTransaction


class ProcessedTransaction(BaseModel):

    model_config = ConfigDict(frozen=True, extra="forbid")

    excel_row: int = Field(ge=9)
    transaction: LoadedTransaction
    classification: Category
