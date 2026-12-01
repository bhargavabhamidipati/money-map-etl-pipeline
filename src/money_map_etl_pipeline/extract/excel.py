import logging
from pathlib import Path

import pandas as pd

from ..config.settings import Settings

type ExcelSheet = tuple[str, pd.DataFrame]

logger = logging.getLogger(__name__)


def load_excel_file(settings: Settings) -> ExcelSheet:
    if settings.app_env != "local":
        raise NotImplementedError("Loading an Excel file from GCS is not implemented yet")
    if settings.input_source != "local":
        raise ValueError("Local Excel loading requires INPUT_SOURCE=local")
    path = get_local_excel_path(settings)
    return read_workbook(path)


def get_local_excel_path(settings: Settings) -> Path:
    filename = settings.local_input_file
    if not filename or Path(filename).name != filename:
        raise ValueError("LOCAL_INPUT_FILE must be a filename without directory components")
    directory = settings.local_input_dir
    if not directory.is_dir():
        raise NotADirectoryError(f"Local input directory does not exist: {directory}")
    path = directory / filename
    if path.suffix.lower() not in {".xlsx", ".xlsm"}:
        raise ValueError("LOCAL_INPUT_FILE must be an .xlsx or .xlsm file")
    if not path.is_file():
        raise FileNotFoundError(f"Configured Excel file does not exist: {path}")
    return path


def read_workbook(path: Path) -> ExcelSheet:
    logger.debug("Reading Excel workbook: %s", path)
    with pd.ExcelFile(path, engine="openpyxl") as workbook:
        if len(workbook.sheet_names) != 1:
            raise ValueError("Expected exactly one worksheet in the input workbook")
        sheet_name = str(workbook.sheet_names[0])
        return sheet_name, pd.read_excel(
            workbook, sheet_name=0, skiprows=7, header=0, dtype=object,
            keep_default_na=False,
        )
