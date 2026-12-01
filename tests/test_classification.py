import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from money_map_etl_pipeline.models.loaded_transaction import LoadedTransaction
from money_map_etl_pipeline.models.merchantrule import MerchantRule
from money_map_etl_pipeline.transform.classification import (
    classify_transaction,
    load_rules,
)


def make_rule(
    *, id: str, merchant: str, category_id: str,
    exact: list[str] | None = None, prefixes: list[str] | None = None,
) -> MerchantRule:
    return MerchantRule(
        id=id, merchant=merchant, category_id=category_id,
        eligible_amount="amount < 0",
        exact=exact or [], prefixes=prefixes or [],
    )


def transaction(reference: str | None, amount: str = "-12.30", description: str = "Payment") -> LoadedTransaction:
    return LoadedTransaction.model_validate({
        "Line number": 1,
        "Accounting date": "2026-11-13",
        "Transaction date": "2026-11-13",
        "Value date": "2026-11-13",
        "Reference": reference,
        "Description": description,
        "Amount": amount,
        "Booked balance": "1000.25",
    })


@pytest.mark.parametrize(("reference", "merchant", "category"), [
    ("  espresso   HOUSE 2  ", "Espresso House", "other"),
    ("GOOGLE*CLOUD ZMC", "Google Cloud", "other"),
    ("K*ICA Soder", "ICA", "other"),
    ("UBER   * EATS PE", "Uber Eats", "other"),
    ("K*Uber Eats", "Uber Eats", "other"),
    ("UBER   *ONE MEMB", "Uber One", "other"),
    ("K*Uber", "Uber", "other"),
    ("Filmstaden.se", "Filmstaden", "other"),
])
def test_merchant_aliases(reference: str, merchant: str, category: str) -> None:
    result = classify_transaction(transaction(reference), load_rules())
    assert result.merchant == merchant
    assert result.category_id == category
    assert result.classification_source == "rule"
    assert result.matched_rule_id
    assert not result.needs_review


@pytest.mark.parametrize("reference", [
    None, "", "Adyen", "K*Klarna", "Unknown", "UBR* PENDING.UBE",
    "ICARUS", "GOOGLE*CLOUDOTHER", "UBER*ONETIME",
])
def test_unknown_debits_are_other(reference: str | None) -> None:
    result = classify_transaction(transaction(reference), load_rules())
    assert result.category_id == "other"
    assert result.classification_status == "classified"
    assert result.classification_source == "fallback"
    assert result.matched_rule_id is None
    assert not result.needs_review


@pytest.mark.parametrize("amount", ["-12.30", "12.30"])
def test_swish_payments_are_classified_and_original_is_preserved(amount: str) -> None:
    original = transaction("+46700000000", amount)
    result = classify_transaction(original, load_rules())
    assert result.payment_method == "swish"
    assert not result.needs_review
    assert result.category_id == "swish_payments"
    assert result.classification_source == "rule"
    assert original.reference == "+46700000000"


@pytest.mark.parametrize("reference", ["+46", "+46700000000 extra", "46700000000"])
def test_only_full_phone_references_identify_swish(reference: str) -> None:
    assert classify_transaction(transaction(reference), []).payment_method is None


def test_intentional_others_is_classified() -> None:
    rules = [make_rule(id="known_other", merchant="Known", category_id="other", exact=["Known"])]
    result = classify_transaction(transaction("Known"), rules)
    assert result.category_id == "other"
    assert result.classification_status == "classified"
    assert result.classification_source == "rule"
    assert not result.needs_review


@pytest.mark.parametrize("category", ["other", "custom_food"])
def test_manual_swish_category(category: str) -> None:
    result = classify_transaction(transaction("+46700000000"), load_rules(), manual_category_id=category)
    assert result.category_id == category
    assert result.classification_source == "manual"
    assert result.payment_method == "swish"
    assert not result.needs_review


def test_manual_category_wins_over_rule() -> None:
    result = classify_transaction(transaction("Coop"), load_rules(), manual_category_id="party")
    assert result.category_id == "party"
    assert result.merchant == "Coop"
    assert result.matched_rule_id is None
    assert result.classification_source == "manual"


def test_blank_manual_category_is_rejected() -> None:
    with pytest.raises(ValidationError):
        classify_transaction(transaction("Coop"), [], manual_category_id=" ")


def test_specificity_and_ambiguity_are_independent_of_rule_order() -> None:
    broad = make_rule(id="broad", merchant="Shop", category_id="shopping", prefixes=["Shop"])
    specific = make_rule(id="specific", merchant="Shop Cafe", category_id="other", prefixes=["Shop Cafe"])
    exact = make_rule(id="exact", merchant="Shop Cafe", category_id="other", exact=["Shop Cafe"])
    for rules in ([broad, specific, exact], [exact, specific, broad]):
        assert classify_transaction(transaction("Shop Cafe"), rules).category_id == "other"
        assert classify_transaction(transaction("Shop Cafe 2"), rules).category_id == "other"
    conflict = make_rule(id="conflict", merchant="Other", category_id="restaurants", exact=["Shop Cafe"])
    assert classify_transaction(transaction("Shop Cafe"), [exact, conflict]).needs_review


@pytest.mark.parametrize("patterns", [[], [" "]])
def test_empty_patterns_are_rejected(patterns: list[str]) -> None:
    with pytest.raises(ValidationError):
        make_rule(id="bad", merchant="Bad", category_id="other", prefixes=patterns)


def test_duplicate_rule_ids_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    config = json.loads(
        (Path(__file__).parents[1] / "src/money_map_etl_pipeline/config/merchant_rulesv2.json").read_text()
    )
    config["rules"].append(config["rules"][0])
    payload = json.dumps(config)
    monkeypatch.setattr(Path, "read_text", lambda self, encoding: payload)
    with pytest.raises(ValueError, match="unique"):
        load_rules()


@pytest.mark.parametrize(("reference", "category"), [
    ("Öresundskraft AB", "electricity"),
    ("RIKSHEM AB", "rent"),
    ("Tele2 Faktura", "internet_mobile_bill"),
    ("hallon", "internet_mobile_bill"),
    ("Skrill.com 7518", "sek_to_inr_transfer"),
    ("REMITLY", "sek_to_inr_transfer"),
    ("Wise transfer", "sek_to_inr_transfer"),
    ("821497643544047", "savings_transfer"),
    ("4165841912 Nordn", "nordnet"),
    ("K*Samsung El", "emi"),
    ("LF Skåne", "home_insurance"),
])
def test_v2_categories(reference: str, category: str) -> None:
    result = classify_transaction(transaction(reference), load_rules())
    assert result.category_id == category
    assert not result.needs_review


def test_description_is_ignored_and_salary_direction() -> None:
    rules = load_rules()
    assert classify_transaction(transaction(None, description="Öresundskraft AB"), rules).category_id == "other"
    assert classify_transaction(transaction(" lön ", "500"), rules).category_id == "lon"
    assert classify_transaction(transaction("LÖN"), rules).category_id == "other"


@pytest.mark.parametrize("reference", ["Coop", "821497643544047", "Unknown", "skrill.com"])
@pytest.mark.parametrize("amount", ["10", "0"])
def test_credits_and_zero_are_not_expenses(reference: str, amount: str) -> None:
    result = classify_transaction(transaction(reference, amount), load_rules())
    assert result.category_id is None
    assert result.needs_review


def test_reference_classification_ignores_conflicting_description() -> None:
    result = classify_transaction(
        transaction("Tele2", description="RIKSHEM AB"), load_rules(),
    )
    assert result.category_id == "internet_mobile_bill"
    assert not result.needs_review


def test_salary_description_alone_does_not_classify_income() -> None:
    result = classify_transaction(transaction(None, "500", "LÖN"), load_rules())
    assert result.category_id is None
    assert result.needs_review


def test_zero_swish_amount_remains_unclassified() -> None:
    result = classify_transaction(transaction("+46700000000", "0"), load_rules())
    assert result.payment_method == "swish"
    assert result.category_id is None
    assert result.needs_review
