import json
import re
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter

from ..models.category import Category
from ..models.loaded_transaction import LoadedTransaction
from ..models.merchantrule import MerchantRule


def normalize_reference(value: str) -> str:
    value = " ".join(value.casefold().split())
    return re.sub(r"\s*\*\s*", "*", value)


def load_rules() -> list[MerchantRule]:
    path = Path(__file__).resolve().parents[1] / "config" / "merchant_rulesv2.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    rules = TypeAdapter(list[MerchantRule]).validate_python(config["rules"])
    if len({rule.id for rule in rules}) != len(rules):
        raise ValueError("Merchant rule IDs must be unique")
    categories = {category["id"] for category in config["categories"]}
    if any(rule.category_id not in categories for rule in rules):
        raise ValueError("Merchant rules must use a declared category")
    return rules


def _detect_payment_method(reference: str) -> Literal["swish"] | None:
    return "swish" if re.fullmatch(r"\+46[0-9]{9}", reference) else None


def _matches_prefix(reference: str, prefix: str) -> bool:
    return reference.startswith(prefix) and (
        len(reference) == len(prefix) or not reference[len(prefix)].isalnum()
    )


def _rule_match_score(
    transaction: LoadedTransaction, rule: MerchantRule,
) -> tuple[int, int] | None:
    if rule.eligible_amount == "amount < 0" and transaction.amount >= 0:
        return None
    if rule.eligible_amount == "amount > 0" and transaction.amount <= 0:
        return None
    reference = normalize_reference(transaction.reference or "")
    if any(reference == normalize_reference(alias) for alias in rule.exact):
        return (2, 0)
    matching_lengths = [
        len(normalized)
        for prefix in rule.prefixes
        if _matches_prefix(reference, normalized := normalize_reference(prefix))
    ]
    return (1, max(matching_lengths)) if matching_lengths else None


def _find_matching_rule(
    transaction: LoadedTransaction, rules: list[MerchantRule],
) -> tuple[MerchantRule | None, bool]:
    matches = [
        (score, rule)
        for rule in rules
        if (score := _rule_match_score(transaction, rule)) is not None
    ]
    if not matches:
        return None, False
    best_score = max(score for score, _ in matches)
    winners = {rule.id: rule for score, rule in matches if score == best_score}
    if len(winners) != 1:
        return None, True
    return next(iter(winners.values())), False


def classify_transaction(
    transaction: LoadedTransaction,
    rules: list[MerchantRule],
    *,
    manual_category_id: str | None = None,
) -> Category:
    reference = normalize_reference(transaction.reference or "")
    payment_method = _detect_payment_method(reference)
    matched, ambiguous = _find_matching_rule(transaction, rules)

    if manual_category_id is not None:
        return Category(
            category_id=manual_category_id,
            classification_status="classified",
            classification_source="manual",
            merchant=matched.merchant if matched else None,
            payment_method=payment_method,
        )
    if matched is not None:
        return Category(
            category_id=matched.category_id,
            classification_status="classified",
            classification_source="rule",
            merchant=matched.merchant,
            payment_method=payment_method,
            matched_rule_id=matched.id,
        )
    if payment_method == "swish" and transaction.amount != 0 and not ambiguous:
        return Category(
            category_id="swish_payments",
            classification_status="classified",
            classification_source="rule",
            payment_method=payment_method,
        )
    is_other = transaction.amount < 0 and not ambiguous
    return Category(
        category_id="other" if is_other else None,
        classification_status="classified" if is_other else "unclassified",
        classification_source="fallback",
        payment_method=payment_method,
    )
