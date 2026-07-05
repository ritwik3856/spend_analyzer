from pathlib import Path
import yaml


class PortfolioManager:
    def __init__(self, portfolio_path: Path | None = None):
        if portfolio_path is None:
            path = Path(__file__).resolve().parent
            while path != path.parent:
                if (path / "config").is_dir():
                    break
                path = path.parent
            portfolio_path = path / "config" / "portfolio.yaml"
        self._path = portfolio_path
        self._data = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            with open(self._path) as f:
                return yaml.safe_load(f) or {}
        return {"financial_assets": {}, "loans": {}}

    def save(self):
        with open(self._path, "w") as f:
            yaml.dump(self._data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    @property
    def financial_assets(self) -> dict:
        return self._data.get("financial_assets", {})

    @property
    def loans(self) -> dict:
        """Return {name: balance} dict for display/export."""
        raw = self._data.get("loans", {})
        result = {}
        for name, value in raw.items():
            if isinstance(value, dict):
                result[name] = value.get("balance", 0)
            else:
                result[name] = value
        return result

    def _monthly_interest(self, loan_name: str, outstanding: float) -> float:
        """Interest to accrue on outstanding balance after payment deduction."""
        raw = self._data.get("loans", {}).get(loan_name, {})
        if not isinstance(raw, dict):
            return 0.0
        rate = raw.get("interest_rate_annual_pct")
        if rate is not None:
            return max(0.0, float(outstanding)) * (float(rate) / 100.0) / 12.0
        fixed = raw.get("interest")
        if fixed is not None:
            return float(fixed)
        return 0.0

    @property
    def last_updated(self) -> str | None:
        return self._data.get("last_updated")

    def already_updated_for(self, month_label: str) -> bool:
        return self.last_updated == month_label

    def _non_asset_names(self) -> set[str]:
        """future_you category names flagged `asset: false` in categories.yaml.
        These (e.g. insurance premiums) count toward budget % but must NOT
        accumulate into financial_assets."""
        cfg_path = self._path.parent / "categories.yaml"
        if not cfg_path.exists():
            return set()
        with open(cfg_path) as f:
            cfg = yaml.safe_load(f) or {}
        names = set()
        for _code, m in (cfg.get("codes") or {}).items():
            if isinstance(m, dict) and m.get("bucket") == "future_you" and m.get("asset") is False:
                names.add(m.get("name"))
        return names

    def update_from_transactions(self, aggregated: dict, categorized_transactions: list, month_label: str):
        future_you = aggregated.get("future_you", {})
        non_asset = self._non_asset_names()
        for category_name, total in future_you.items():
            if category_name in non_asset:
                continue
            if total > 0:
                current = self._data.setdefault("financial_assets", {}).get(category_name, 0)
                self._data["financial_assets"][category_name] = current + total

        loan_payments: dict[str, float] = {}
        loan_replacements: dict[str, float] = {}
        for txn in categorized_transactions:
            if not txn.loan or txn.amount <= 0:
                continue
            if txn.loan_replace:
                # CCB-style: overwrite the balance with the stated amount (last wins).
                # No payment deduction, no interest — this is a statement balance.
                loan_replacements[txn.loan] = txn.amount
            else:
                loan_payments[txn.loan] = loan_payments.get(txn.loan, 0) + txn.amount

        loans = self._data.setdefault("loans", {})

        for loan_name, new_balance in loan_replacements.items():
            if isinstance(loans.get(loan_name), dict):
                loans[loan_name]["balance"] = round(float(new_balance), 2)
            else:
                loans[loan_name] = {"balance": round(float(new_balance), 2)}

        for loan_name, total_paid in loan_payments.items():
            if isinstance(loans.get(loan_name), dict):
                current = float(loans[loan_name].get("balance", 0))
            elif loan_name in loans:
                # promote flat value to dict so we can store interest
                current = float(loans[loan_name])
                loans[loan_name] = {"balance": current}
            else:
                continue

            # 1. deduct full payment → outstanding
            outstanding = max(0.0, current - float(total_paid))

            # 2. accrue interest on outstanding balance
            interest = self._monthly_interest(loan_name, outstanding)

            # 3. new balance = outstanding + interest
            new_balance = outstanding + interest

            loans[loan_name]["balance"] = round(new_balance, 2)
            if interest > 0:
                loans[loan_name]["interest_last_calculated"] = round(interest, 2)

        self._data["last_updated"] = month_label

    @property
    def exists(self) -> bool:
        return self._path.exists()
