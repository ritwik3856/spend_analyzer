# Architecture

## What This Project Does
Personal finance tracker. Parses Khatabook PDF + Splitwise CSV → categorizes transactions via code letters → generates CSV + Google Sheets tab → updates persistent portfolio YAML.

## Data Flow (one `generate` run)

```
input/ (PDFs + CSVs)
    │
    ├── KhatabookParser   → list[Transaction]
    └── SplitwiseParser   → list[Transaction]
                │
         Categorizer         (extracts code letters, assigns bucket/category/loan)
                │
    validate_transactions()  (errors block, warnings display)
                │
          Aggregator         (sums by category within buckets)
                │
       ┌────────┼────────────┐
       │        │            │
  print_report  CSVExporter  PortfolioManager
  (terminal)   (CSV file)   (updates portfolio.yaml)
                             │
                        GSheetExporter
                        (pushes to Google Sheets)
                             │
                      FolderManager.archive()
                      (moves input/ → FinancialRecords/MonthYY/)
```

## Buckets
Five spending buckets defined in `config/categories.yaml`:
- `income` — salary, freelance, borrowed money, family transfers
- `fixed` — rent, EMIs, utilities, groceries, subscriptions (target 60% of income)
- `fun` — dining, shopping, travel, entertainment (target 20%)
- `future_you` — investments: MF, stocks, EPF, NPS, emergency fund (target 20%)
- `skip` — ignored transactions (bank charges, internal transfers)

Two overlay flags (can appear alongside primary bucket):
- `big_spend` — large one-time expense, shown separately
- `family_spend` — expense split/shared with family, shown separately

## State
No database. Two persistent YAML files:
- `config/portfolio.yaml` — cumulative financial position (assets + loan balances). Updated each run. Guards against double-processing via `last_updated` field.
- `config/categories.yaml` — static config (code letters, budget ratios). Rarely changes.

## Google Sheets Layout
Single spreadsheet, one tab per month ("Apr 26", "Mar 26", etc.).
- **A1:D5** — income pairs (2 per row)
- **A8:B~28** — fixed expenses
- **C8:D~28** — fun expenses
- **E8:F~28** — future you investments
- **H14:I99** — right panel: Financial Assets → Loans → Big Spends → Family Spend
- Column widths/formulas/styles come from template tab (last tab in sheet is always template)

## Interest Calculation (Loans with `interest_rate_annual_pct`)
1. Find payment in transactions for that loan
2. Deduct full payment from balance → outstanding
3. `interest = outstanding × (rate/100) / 12`
4. `new_balance = outstanding + interest`
5. Store `interest_last_calculated` in `portfolio.yaml`

Loans without `interest_rate_annual_pct` (e.g. Credit Cards Bill, Taken From Ashutosh): balance just reduced by payment, no interest accrued.
