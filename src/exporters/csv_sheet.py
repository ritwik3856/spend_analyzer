import csv
from pathlib import Path


class CSVSheetExporter:
    def __init__(self, output_path: Path):
        self._path = output_path

    def export(self, aggregated: dict, financial_assets: dict, loans: dict):
        """Generate CSV matching Google Sheets template layout."""
        income = aggregated.get("income", {})
        fixed = aggregated.get("fixed", {})
        fun = aggregated.get("fun", {})
        future_you = aggregated.get("future_you", {})
        big_spend = aggregated.get("big_spend", {})

        income_items = [(k, v) for k, v in income.items() if v != 0]

        fixed_items = [(k, v) for k, v in fixed.items() if v != 0]
        fun_items = [(k, v) for k, v in fun.items() if v != 0]
        future_items = [(k, v) for k, v in future_you.items() if v != 0]

        rows = []

        for i in range(max(2, (len(income_items) + 1) // 2)):
            row = [""] * 10
            idx1 = i * 2
            idx2 = i * 2 + 1
            if idx1 < len(income_items):
                row[0], row[1] = income_items[idx1][0], income_items[idx1][1]
            if idx2 < len(income_items):
                row[2], row[3] = income_items[idx2][0], income_items[idx2][1]
            rows.append(row)

        while len(rows) < 5:
            rows.append([""] * 10)

        row6 = ["Total Net income", ""] + [""] * 8
        rows.append(row6)

        row7 = ["Fixed", "", "Fun", "", "Future You", ""] + [""] * 4
        rows.append(row7)

        max_len = max(len(fixed_items), len(fun_items), len(future_items), 1)
        for i in range(max_len):
            row = [""] * 10
            if i < len(fixed_items):
                row[0], row[1] = fixed_items[i][0], fixed_items[i][1]
            if i < len(fun_items):
                row[2], row[3] = fun_items[i][0], fun_items[i][1]
            if i < len(future_items):
                row[4], row[5] = future_items[i][0], future_items[i][1]
            rows.append(row)

        big_items = [(k, v) for k, v in big_spend.items() if v != 0]
        family_spend = aggregated.get("family_spend", {})
        family_items = [(k, v) for k, v in family_spend.items() if v != 0]

        rows.append([""] * 10)
        rows.append([""] * 10)

        fa_header = [""] * 10
        fa_header[6], fa_header[7] = "Financial Assets", "Invested Amount"
        rows.append(fa_header)

        for name, value in financial_assets.items():
            fa_row = [""] * 10
            fa_row[6], fa_row[7] = name, value
            rows.append(fa_row)

        rows.append([""] * 10)

        loan_header = [""] * 10
        loan_header[6], loan_header[7] = "Loan", "Amount Left"
        rows.append(loan_header)

        for name, value in loans.items():
            loan_row = [""] * 10
            loan_row[6], loan_row[7] = name, value
            rows.append(loan_row)

        rows.append([""] * 10)

        if big_items:
            bs_header = [""] * 10
            bs_header[6], bs_header[7] = "Big Spends", "Amount spend"
            rows.append(bs_header)
            for name, value in big_items:
                bs_row = [""] * 10
                bs_row[6], bs_row[7] = name, value
                rows.append(bs_row)
            rows.append([""] * 10)

        if family_items:
            fs_header = [""] * 10
            fs_header[6], fs_header[7] = "Family Spend", "Amount spend"
            rows.append(fs_header)
            for name, value in family_items:
                fs_row = [""] * 10
                fs_row[6], fs_row[7] = name, value
                rows.append(fs_row)

        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
