# File Map

## Entry Point
| File | Purpose |
|------|---------|
| `cli.py` | Typer CLI. Three commands: `generate`, `codes`, `history`. Run via `python cli.py <cmd>`. |

## src/models/
| File | Key Class/Function | Notes |
|------|--------------------|-------|
| `transaction.py` | `Transaction` (Pydantic) | Fields: `date, description, amount, code, category, bucket, source, loan, is_big_spend, is_family_spend` |

## src/parsers/
| File | Key Class | Notes |
|------|-----------|-------|
| `base.py` | `BaseParser` (ABC) | Abstract `parse() → list[Transaction]` |
| `khatabook.py` | `KhatabookParser` | pdfplumber → table rows → Transaction. Handles multi-month PDFs, Indian number format |
| `splitwise.py` | `SplitwiseParser` | pandas CSV → Transaction. Splits cost 50/50, skips settlements, negates refunds |

## src/core/
| File | Key Class/Function | Notes |
|------|--------------------|-------|
| `categorizer.py` | `categorize_transactions()` | Regex `\(([A-Z0-9]+)\)` extracts code from description. BIG/FAM are overlays, first non-flag = primary code. Looks up code in `categories.yaml` |
| `aggregator.py` | `aggregate()` | Returns dict of dicts: `{bucket: {category: total}}`. Big/family tracked separately too |
| `portfolio.py` | `PortfolioManager` | Loads/saves `portfolio.yaml`. `update_from_transactions()` handles assets + loan interest. `_monthly_interest()` computes interest post-payment |
| `folder_manager.py` | `FolderManager` | `scan_input()`, `detect_month()`, `archive_files()`, `list_months()` |
| `terminal_report.py` | `print_report()` | Rich tables. Color-codes budget % performance |
| `warnings.py` | `validate_transactions()` | Returns `(errors, warnings)`. Errors block generate; warnings display only |

## src/exporters/
| File | Key Class | Notes |
|------|-----------|-------|
| `csv_sheet.py` | `CSVSheetExporter` | Writes CSV matching Sheets layout. Output: `FinancialRecords/MonthYY/MonthYY.csv` |
| `gsheet.py` | `GSheetExporter` | gspread API. Spreadsheet ID hardcoded. Duplicates last tab as template, unmerges H-J panel, writes values, applies formatting. Column J cleared to prevent stale template colors |

## config/
| File | Purpose |
|------|---------|
| `categories.yaml` | All code letters + budget ratios. Source of truth for categorization |
| `portfolio.yaml` | Live financial state. Updated every `generate` run. DO NOT edit `last_updated` manually unless re-processing |
| `gsheet_credentials.json` | Google service account key. Git-ignored. Required for Sheets export |

## FinancialRecords/
Auto-created. Structure: `FinancialRecords/MonthYY/` containing original input files + `MonthYY.csv`.

## input/
Drop zone for Khatabook PDFs and Splitwise CSVs before running `generate`.

## Key Constants / Hardcoded Values
| Location | Value | Meaning |
|----------|-------|---------|
| `gsheet.py:16` | `SPREADSHEET_ID` | Google Sheet ID |
| `splitwise.py` | cost ÷ 2 | Assumes 2-person split |
| `warnings.py` | 10000 | Large credit threshold |
| `categories.yaml` | 60/20/20 | Budget ratio targets (fixed/fun/future_you) |
