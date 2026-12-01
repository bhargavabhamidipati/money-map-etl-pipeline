import json
import logging

from .config.logging import configure_logging
from .config.settings import get_settings
from .extract.excel import load_excel_file
from .models.processed_transaction import ProcessedTransaction
from .transform.classification import classify_transaction, load_rules
from .validation.validation import validate_transactions

logger = logging.getLogger(__name__)


def main() -> None:
    try:
        settings = get_settings()
        configure_logging(settings.log_level)
        sheet_name, sheet = load_excel_file(settings)
        transactions = validate_transactions(sheet, sheet_name)
        rules = load_rules()
        classified_rows = [
            ProcessedTransaction(
                excel_row=excel_row,
                transaction=transaction,
                classification=classify_transaction(transaction, rules),
            ).model_dump(mode="json")
            for excel_row, transaction in enumerate(transactions, start=9)
        ]

        settings.local_output_dir.mkdir(parents=True, exist_ok=True)
        classification_path = settings.local_output_dir / "classified_transactions.json"
        classification_path.write_text(
            json.dumps(classified_rows, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except Exception:
        logger.exception("Pipeline failed")
        raise SystemExit(1) from None
