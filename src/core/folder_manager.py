import shutil
from datetime import date
from pathlib import Path
from collections import Counter

from src.models.transaction import Transaction


class FolderManager:
    def __init__(self, project_root: Path | None = None):
        if project_root is None:
            path = Path(__file__).resolve().parent
            while path != path.parent:
                if (path / "config").is_dir():
                    break
                path = path.parent
            project_root = path
        self._root = project_root
        self._input_dir = project_root / "input"
        self._records_dir = project_root / "FinancialRecords"

    @property
    def input_dir(self) -> Path:
        return self._input_dir

    @property
    def records_dir(self) -> Path:
        return self._records_dir

    def scan_input(self) -> tuple[list[Path], list[Path], list[Path]]:
        """Scan input/ folder. Returns (pdf_files, csv_files, unknown_files)."""
        if not self._input_dir.exists():
            self._input_dir.mkdir(parents=True, exist_ok=True)
            return [], [], []

        pdfs, csvs, unknowns = [], [], []
        for f in sorted(self._input_dir.iterdir()):
            if f.name.startswith("."):
                continue
            ext = f.suffix.lower()
            if ext == ".pdf":
                pdfs.append(f)
            elif ext == ".csv":
                csvs.append(f)
            else:
                unknowns.append(f)
        return pdfs, csvs, unknowns

    @staticmethod
    def detect_month(transactions: list[Transaction]) -> str:
        """Detect the most common month from transaction dates. Returns like 'Mar26'."""
        if not transactions:
            today = date.today()
            return f"{today.strftime('%b')}{today.strftime('%y')}"

        month_counts = Counter()
        for txn in transactions:
            key = f"{txn.date.strftime('%b')}{txn.date.strftime('%y')}"
            month_counts[key] += 1

        return month_counts.most_common(1)[0][0]

    def get_month_dir(self, month_label: str) -> Path:
        """Get or create the FinancialRecords/MonthYY/ directory."""
        month_dir = self._records_dir / month_label
        month_dir.mkdir(parents=True, exist_ok=True)
        return month_dir

    def archive_files(self, files: list[Path], month_label: str):
        """Move input files to the month's archive folder."""
        month_dir = self.get_month_dir(month_label)
        for f in files:
            dest = month_dir / f.name
            if dest.exists():
                dest = month_dir / f"{f.stem}_copy{f.suffix}"
            shutil.move(str(f), str(dest))

    def get_output_path(self, month_label: str) -> Path:
        """Get the output CSV path: FinancialRecords/MonthYY/MonthYY.csv"""
        month_dir = self.get_month_dir(month_label)
        return month_dir / f"{month_label}.csv"

    def list_months(self) -> list[str]:
        """List all processed months in FinancialRecords/."""
        if not self._records_dir.exists():
            return []
        months = []
        for d in sorted(self._records_dir.iterdir()):
            if d.is_dir() and not d.name.startswith("."):
                csv_file = d / f"{d.name}.csv"
                if csv_file.exists():
                    months.append(d.name)
        return months
