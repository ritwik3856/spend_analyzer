import re
from datetime import date
from pathlib import Path
from typing import Optional

import yaml

from src.models.transaction import Transaction


def _find_project_root() -> Path:
    path = Path(__file__).resolve().parent
    while path != path.parent:
        if (path / "config").is_dir():
            return path
        path = path.parent
    raise FileNotFoundError("Could not find project root (no config/ directory found)")


class Categorizer:
    def __init__(self, config_path: Path | None = None):
        if config_path is None:
            config_path = _find_project_root() / "config" / "categories.yaml"
        with open(config_path) as f:
            self._config = yaml.safe_load(f)
        self._codes: dict = self._config.get("codes", {})

    _CODE_RE = re.compile(r"\(([A-Z0-9]+)\)")

    def extract_codes(self, description: str) -> list[str]:
        return self._CODE_RE.findall(description)

    def categorize(self, transaction: Transaction) -> Transaction:
        codes = self.extract_codes(transaction.description)
        if not codes:
            return transaction

        primary = None
        for c in codes:
            if c == "BIG":
                transaction.is_big_spend = True
            elif c == "FAM":
                transaction.is_family_spend = True
            elif c == "REF":
                transaction.is_refund = True
            elif primary is None:
                primary = c

        if primary is None:
            overlay = None
            if transaction.is_big_spend:
                overlay = "BIG"
            elif transaction.is_family_spend:
                overlay = "FAM"
            if overlay:
                transaction.code = overlay
                mapping = self._codes.get(overlay)
                if mapping:
                    transaction.category = mapping.get("name")
                    transaction.bucket = mapping.get("bucket")
                return transaction

        transaction.code = primary
        mapping = self._codes.get(primary)
        if mapping is None:
            return transaction

        transaction.category = mapping.get("name")
        transaction.bucket = mapping.get("bucket")
        transaction.loan = mapping.get("loan")
        return transaction

    def get_all_codes(self) -> dict:
        return dict(self._codes)

    @property
    def budget_ratios(self) -> dict:
        return dict(self._config.get("budget_ratios", {}))

    @property
    def date_filter(self) -> tuple[date | None, date | None]:
        """Returns (start, end) from config date_filter, or (None, None) if not set."""
        df = self._config.get("date_filter")
        if not df:
            return None, None
        start = date.fromisoformat(str(df["start"])) if df.get("start") else None
        end = date.fromisoformat(str(df["end"])) if df.get("end") else None
        return start, end

