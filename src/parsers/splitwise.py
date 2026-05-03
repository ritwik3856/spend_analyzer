from datetime import date

import pandas as pd

from src.models.transaction import Transaction
from src.parsers.base import BaseParser


class SplitwiseParser(BaseParser):
    def __init__(self, csv_path: str):
        self._csv_path = csv_path

    def _is_settlement(self, row: pd.Series) -> bool:
        cost = abs(row["Cost"])
        ritwik = abs(row["Ritwik Rudra"])
        return cost > 0 and ritwik == cost

    def parse(self) -> list[Transaction]:
        df = pd.read_csv(self._csv_path, skiprows=1, skip_blank_lines=True)
        df = df.dropna(subset=["Date"])
        df = df[df["Description"].str.strip() != "Total balance"]

        df["Cost"] = pd.to_numeric(df["Cost"], errors="coerce")
        df["Ritwik Rudra"] = pd.to_numeric(df["Ritwik Rudra"], errors="coerce")
        df = df.dropna(subset=["Cost"])

        transactions: list[Transaction] = []
        for _, row in df.iterrows():
            desc = row["Description"].strip()
            cost = row["Cost"]
            is_refund = "refund" in desc.lower()

            if is_refund:
                amount = -(cost / 2)
            elif self._is_settlement(row):
                continue
            else:
                amount = cost / 2

            transactions.append(
                Transaction(
                    date=date.fromisoformat(str(row["Date"]).strip()),
                    description=desc,
                    amount=round(amount, 2),
                    source="splitwise",
                )
            )

        return transactions
