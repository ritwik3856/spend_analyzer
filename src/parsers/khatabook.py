import re
from datetime import date, datetime

import pdfplumber

from src.models.transaction import Transaction
from src.parsers.base import BaseParser

NOISE_PATTERNS = [
    r"Khatabook Use Karna",
    r"Install",
    r"Page \d+ of \d+",
    r"T&C Apply",
    r"^Dhn$",
    r"Report Generated",
    r"Grand Total",
]

MONTH_HEADER_RE = re.compile(
    r"^(January|February|Februrary|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})$"
)
MONTHLY_TOTAL_RE = re.compile(
    r"^(January|February|Februrary|March|April|May|June|July|August|September|October|November|December)\s+Total$"
)
DATE_RE = re.compile(r"^(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)$")
HEADER_DATE_RANGE_RE = re.compile(
    r"\((\d{2}\s+\w+\s+\d{4})\s*-\s*(\d{2}\s+\w+\s+\d{4})\)"
)


def _parse_indian_number(s: str) -> float:
    return float(s.replace(",", ""))


class KhatabookParser(BaseParser):
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def parse(self) -> list[Transaction]:
        with pdfplumber.open(self.pdf_path) as pdf:
            full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            year_start, year_end = self._detect_years(full_text)

            transactions: list[Transaction] = []
            current_year = year_start
            prev_month: int | None = None

            for page in pdf.pages:
                tables = page.extract_tables()
                if not tables:
                    continue

                for table in tables:
                    for row in table:
                        cells = [c.strip() if c else "" for c in row]
                        line = " ".join(cells)

                        if self._is_noise(line):
                            continue

                        if self._is_header_row(cells):
                            continue

                        month_match = MONTH_HEADER_RE.match(line.strip())
                        if month_match:
                            current_year = int(month_match.group(2))
                            continue

                        if MONTHLY_TOTAL_RE.match(cells[0].strip() if cells else ""):
                            continue

                        if "Opening Balance" in line:
                            continue

                        txn = self._parse_row(cells, current_year, prev_month)
                        if txn:
                            prev_month = txn.date.month
                            if prev_month == 1 and current_year == year_start and year_end > year_start:
                                current_year = year_end
                            transactions.append(txn)

        return transactions

    def _detect_years(self, text: str) -> tuple[int, int]:
        match = HEADER_DATE_RANGE_RE.search(text)
        if match:
            start_dt = datetime.strptime(match.group(1), "%d %b %Y")
            end_dt = datetime.strptime(match.group(2), "%d %b %Y")
            return start_dt.year, end_dt.year
        return date.today().year, date.today().year

    def _is_noise(self, line: str) -> bool:
        return any(re.search(p, line) for p in NOISE_PATTERNS)

    def _is_header_row(self, cells: list[str]) -> bool:
        joined = " ".join(cells).lower()
        return "date" in joined and "details" in joined and "balance" in joined

    def _parse_row(
        self, cells: list[str], current_year: int, prev_month: int | None
    ) -> Transaction | None:
        if len(cells) < 4:
            return None

        date_match = DATE_RE.match(cells[0].strip())
        if not date_match:
            return None

        day = int(date_match.group(1))
        month_abbr = date_match.group(2)
        try:
            parsed_date = datetime.strptime(f"{day} {month_abbr} {current_year}", "%d %b %Y").date()
        except ValueError:
            return None

        description = cells[1].strip()
        if not description:
            return None

        debit_str = cells[2].strip() if len(cells) > 2 else ""
        credit_str = cells[3].strip() if len(cells) > 3 else ""

        if debit_str:
            amount = _parse_indian_number(debit_str)
        elif credit_str:
            amount = -_parse_indian_number(credit_str)
        else:
            return None

        return Transaction(
            date=parsed_date,
            description=description,
            amount=amount,
            source="khatabook",
        )
