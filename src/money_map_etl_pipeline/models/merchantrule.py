from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MerchantRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1)
    merchant: str = Field(min_length=1)
    category_id: str = Field(min_length=1)
    eligible_amount: Literal["amount < 0", "amount > 0"]
    exact: list[str] = Field(default_factory=list)
    prefixes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_patterns(self) -> "MerchantRule":
        patterns = self.exact + self.prefixes
        if not patterns or any(not pattern.strip() for pattern in patterns):
            raise ValueError("Rules require at least one nonblank matching pattern")
        return self
