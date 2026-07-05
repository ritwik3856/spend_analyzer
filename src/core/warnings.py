from dataclasses import dataclass, field

from src.models.transaction import Transaction


@dataclass
class Warning:
    level: str  # "error" or "warn"
    message: str
    transaction: Transaction


def deduplicate_transactions(transactions: list[Transaction]) -> tuple[list[Transaction], int]:
    """Drop cross-source duplicates (same date + amount + similar description). Keep first seen."""
    kept: list[Transaction] = []
    dropped = 0
    for txn in transactions:
        key = (txn.date, txn.amount, txn.description.lower().strip())
        is_dup = any(
            prev.date == txn.date
            and prev.amount == txn.amount
            and prev.source != txn.source
            and _similar(prev.description.lower().strip(), key[2])
            for prev in kept
        )
        if is_dup:
            dropped += 1
        else:
            kept.append(txn)
    return kept, dropped


def validate_transactions(transactions: list[Transaction]) -> list[Warning]:
    warnings: list[Warning] = []

    for txn in transactions:
        # User wrote a bracketed code that isn't defined in config/categories.yaml.
        # Block the run so the amount isn't silently dropped from every bucket.
        if txn.unknown_code:
            warnings.append(Warning(
                level="error",
                message=(
                    f"Unrecognized code ({txn.unknown_code}) — not in config/categories.yaml. "
                    f"₹{txn.amount:,.0f} would be dropped. Add the code under 'codes:' or fix the tag."
                ),
                transaction=txn,
            ))
            continue
        if txn.code is None:
            continue
        if txn.bucket == "ignore":
            continue

        # Loan/loan-interest code on a credit (negative amount = you received money)
        # Likely should be (BOR) or (FAM) income instead
        if txn.loan and txn.amount < 0:
            warnings.append(Warning(
                level="error",
                message=(
                    f"Loan code ({txn.code}) on a CREDIT (₹{txn.amount:,.0f}). "
                    f"Receiving money should use (BOR) or (FAM), not a loan repayment code."
                ),
                transaction=txn,
            ))

        # Expense code (fixed/fun/future_you) on a credit
        # e.g. tagged (G) but amount is negative -- possible wrong code
        if txn.bucket in ("fixed", "fun", "future_you") and txn.amount < 0 and not txn.loan and not txn.is_refund:
            warnings.append(Warning(
                level="warn",
                message=(
                    f"Expense code ({txn.code}) on a CREDIT (₹{txn.amount:,.0f}). "
                    f"Is this a refund? If so, amount looks correct. Otherwise check the code."
                ),
                transaction=txn,
            ))

        # Income code on a debit (positive amount = money going out)
        if txn.bucket == "income" and txn.amount > 0:
            warnings.append(Warning(
                level="error",
                message=(
                    f"Income code ({txn.code}) on a DEBIT (₹{txn.amount:,.0f}). "
                    f"Income should be credits. Did you mean an expense code?"
                ),
                transaction=txn,
            ))

        # Category total goes negative after aggregation is hard to check per-txn,
        # but a single large negative in a spend bucket is suspicious
        if txn.bucket in ("fixed", "fun", "future_you") and txn.amount < -10000:
            warnings.append(Warning(
                level="warn",
                message=(
                    f"Large credit ₹{txn.amount:,.0f} in {txn.bucket} bucket. "
                    f"This will reduce the bucket total significantly. Verify the code."
                ),
                transaction=txn,
            ))

    return warnings


def _similar(a: str, b: str) -> bool:
    a_words = set(a.split())
    b_words = set(b.split())
    if not a_words or not b_words:
        return False
    overlap = len(a_words & b_words)
    return overlap >= min(len(a_words), len(b_words)) * 0.6
