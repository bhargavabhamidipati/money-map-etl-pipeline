# money-map-etl-pipeline

Reads the configured Excel workbook (exactly one worksheet, with any name),
validates transactions, and classifies
recognizable merchants using editable rules. Run with
`uv run money-map-etl-pipeline` after configuring `.env`.

## Classification

Active rules live in `src/money_map_etl_pipeline/config/merchant_rulesv2.json`.
The original `merchant_rules.json` is retained as a legacy file and is not loaded.
The file contains only category definitions and rules. Each rule has a unique ID,
merchant, category, amount direction, and reference-only `exact` aliases and
`prefixes`. Transaction descriptions are preserved but are not used for matching.

Matching ignores case, repeated whitespace, and spaces around asterisks.
Prefixes require a complete name or a non-alphanumeric boundary. Exact matches
beat prefixes; longer prefixes beat shorter ones. Equally specific competing
rules leave the transaction unclassified with a null category.

Categories: `electricity`, `rent`, `internet_mobile_bill`,
`sek_to_inr_transfer`, `savings_transfer`, `nordnet`, `emi`,
`home_insurance`, `lon`, `swish_payments`, and `other`.

Expense and transfer rules apply only to negative amounts. Positive payments
labeled LÖN match salary (`lon`). Unmatched outgoing payments are deliberately
classified as `other`, including remaining transfers. Incoming and outgoing full +46 phone
references use `swish_payments` when no specific merchant rule matches. This
phone-pattern rule is implemented in the classifier; manual decisions take priority.
Other unmatched credits and zero amounts retain a null category and unclassified status.
Original transaction fields are preserved. Full +46 phone references also
identify the payment method as `swish`.

The classifier accepts a `manual_category_id` per transaction, which takes
precedence over automatic rules. API endpoints, stable transaction IDs, saved
overrides, and Firebase persistence are not implemented yet. A future persistence
layer must retrieve and supply manual decisions on every rerun.

## Local output

After successful validation, the pipeline writes the following to
`LOCAL_OUTPUT_DIR` (default `data/processed`), replacing previous exports:

- `classified_transactions.json`: original transactions with Excel row locations
  and classification metadata, including the matched rule ID.
- `classified_transactions.xlsx` (when `APP_ENV=local`): the same records in a
  single `Transactions` worksheet, with nested fields flattened into columns
  such as `transaction.reference` and `classification.category_id`.

Filter `classification.classification_status == "unclassified"` for review.
Excel row locations identify records in this export, not stable IDs across imports.
Dates and decimal amounts are exported as strings to preserve their representation.

Checks: `uv run pytest`, `uv run ruff check .`, and `uv run mypy src`.
