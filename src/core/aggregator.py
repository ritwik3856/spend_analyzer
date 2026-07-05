import re

from src.models.transaction import Transaction


def _strip_code(description: str) -> str:
    return re.sub(r"\s*\([A-Z0-9]+\)\s*", " ", description).strip()


class Aggregator:
    def aggregate(self, transactions: list[Transaction]) -> dict:
        result: dict = {
            "income": {},
            "fixed": {},
            "fun": {},
            "future_you": {},
            "big_spend": {},
            "family_spend": {},
            "skip": {},
            "untagged": [],
            "totals": {
                "income": 0.0,
                "fixed": 0.0,
                "fun": 0.0,
                "future_you": 0.0,
            },
        }

        for txn in transactions:
            if txn.code is None:
                result["untagged"].append(txn)
                continue

            bucket = txn.bucket
            category = txn.category or txn.code

            if bucket == "ignore":
                continue

            if bucket == "skip":
                result["skip"][category] = result["skip"].get(category, 0.0) + txn.amount
                continue

            if txn.is_big_spend and bucket != "income":
                key = _strip_code(txn.description)
                result["big_spend"][key] = result["big_spend"].get(key, 0.0) + txn.amount

            if txn.is_family_spend and bucket != "income":
                key = _strip_code(txn.description)
                result["family_spend"][key] = result["family_spend"].get(key, 0.0) + txn.amount

            # FAM/BIG with NO primary code (bucket is the overlay itself) are
            # tracked ONLY in their panel. When a primary code is also present,
            # the txn keeps its primary bucket AND mirrors into the panel above.
            if bucket in ("big_spend", "family_spend"):
                continue

            effective_bucket = bucket

            if effective_bucket in result["totals"]:
                value = abs(txn.amount) if effective_bucket == "income" else txn.amount
                if txn.is_refund:
                    value = -abs(txn.amount)
                result[effective_bucket][category] = result[effective_bucket].get(category, 0.0) + value
                result["totals"][effective_bucket] += value
            elif effective_bucket:
                result.setdefault(effective_bucket, {})
                result[effective_bucket][category] = result[effective_bucket].get(category, 0.0) + txn.amount

        return result
