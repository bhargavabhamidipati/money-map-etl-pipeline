from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Category(BaseModel):

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    category_id: str | None = Field(default=None, min_length=1)
    classification_status: Literal["classified", "unclassified"]
    classification_source: Literal["rule", "manual", "fallback"]
    merchant: str | None = None
    payment_method: Literal["swish"] | None = None
    matched_rule_id: str | None = None

    @property
    def needs_review(self) -> bool:
        return self.classification_status == "unclassified"
