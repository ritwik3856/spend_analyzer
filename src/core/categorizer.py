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
        unknown: list[str] = []
        for c in codes:
            if c == "BIG":
                transaction.is_big_spend = True
            elif c == "FAM":
                transaction.is_family_spend = True
            elif c == "REF":
                transaction.is_refund = True
            elif c in self._codes:
                if primary is None:
                    primary = c
            else:
                # Code-like token in brackets that is not defined in config.
                unknown.append(c)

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
                transaction.unknown_code = None
                return transaction

            # No valid code and no overlay. If the user wrote a bracketed code
            # that isn't in config, flag it so it isn't silently dropped.
            transaction.unknown_code = ", ".join(unknown) if unknown else None
            return transaction

        transaction.code = primary
        mapping = self._codes[primary]
        transaction.category = mapping.get("name")
        transaction.bucket = mapping.get("bucket")
        transaction.loan = mapping.get("loan")
        transaction.loan_replace = bool(mapping.get("loan_replace", False))
        transaction.unknown_code = None
        return transaction

    def get_all_codes(self) -> dict:
        return dict(self._codes)

    def expected_monthly_categories(self) -> list[str]:
        """future_you category names flagged `expect_monthly: true` in config.
        A contribution to each is expected every month; a zero-contribution month
        should be confirmed so a missed tag doesn't silently corrupt asset totals."""
        names: list[str] = []
        for _code, m in self._codes.items():
            if isinstance(m, dict) and m.get("bucket") == "future_you" and m.get("expect_monthly"):
                name = m.get("name")
                if name and name not in names:
                    names.append(name)
        return names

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

