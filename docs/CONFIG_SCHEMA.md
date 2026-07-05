# Config Schema

## config/categories.yaml

```yaml
budget_ratios:
  fixed: 60          # % of income target
  fun: 20
  future_you: 20

codes:
  SAL:               # code letter used in transaction description as (SAL)
    name: Salary     # display name
    bucket: income   # one of: income | fixed | fun | future_you | skip | big_spend | family_spend
  LEDU:
    name: Education Loan
    bucket: fixed
    loan: Education  # optional — must match a key in portfolio.yaml > loans
  BIG:
    name: Big Spend
    bucket: big_spend  # overlay: combined with another code
  FAM:
    name: Family
    bucket: family_spend  # overlay: combined with another code
  HI:
    name: Health Insurance
    bucket: future_you
    asset: false       # optional — future_you code that must NOT accumulate
                       # into portfolio.yaml > financial_assets (e.g. a premium/
                       # expense). Still counts toward the Future You budget %.
```

**`asset: false`** — only meaningful on `future_you` codes. By default every
`future_you` category total is added to `financial_assets` each run. Set
`asset: false` to keep it out of the assets panel (premiums, recurring
expenses). `PortfolioManager._non_asset_names()` reads this flag.

**`loan_replace: true`** — only meaningful on codes with a `loan`. Normal loan
codes (LCC, LASH, LDAD) treat the transaction amount as a payment that reduces
the balance (and may accrue interest). A `loan_replace` code instead **overwrites**
the loan balance with the transaction amount — used for revolving statement
balances like the credit-card bill, where the purchases were already expensed and
you only want to record the new outstanding. Pair with `bucket: "skip"` so it is
not counted as spend. Example: `CCB` sets `Credit Cards Bill` balance directly.
`Categorizer` sets `Transaction.loan_replace`; `PortfolioManager.update_from_transactions()`
applies replacements before payment reductions.

**`expect_monthly: true`** — only meaningful on `future_you` codes. Marks a
recurring investment that should receive a contribution every month (e.g. MF,
Stocks, EPF, NPS). During `generate`, if the month has zero contribution to such
a category, the CLI asks whether a contribution was actually made; answer `y` and
enter the amount and it is injected into that month's `future_you` total (flows
into the report, portfolio and Sheet). Guards against a missed tag silently
corrupting asset totals for future months. `Categorizer.expected_monthly_categories()`
reads this flag; `_prompt_expected_contributions()` in `cli.py` drives the prompt.

**All current codes by bucket:**

| Bucket | Codes |
|--------|-------|
| income | SAL, BOR, FAMI, FRL |
| fixed | R, G, PHR, L, LEDU, LCC, LASH, PF, PT, HG, AV, BS, CK, FR, M, SM, GID, HH, MED, ACH, CCF, TDS, PTAX, MOM, GYM |
| fun | OF, W, S, PAR, SPO, ACC, CHO, CLO, TRP, MOV, TRN, HD |
| future_you | EF, MF, ST, EPF, VF, MC, NPS, PUJ, HI |
| skip | SK |
| overlay | BIG, FAM |

**Loan codes** (have `loan:` key): `LEDU` → Education, `LCC` → Credit Cards Bill, `LASH` → Taken From Ashutosh

---

## config/portfolio.yaml

```yaml
financial_assets:
  Mutual Fund: 210000.0      # updated when future_you transactions processed
  Emergency Fund: 40000
  Stocks: 38641.0
  EPF: 83908.0
  Vacation Fund: 0
  Dadi Given: 20000
  Savings: 7000
  NPS: 88208.0
  Health Insurance: 522.0

loans:
  Education:
    balance: 123013.83                  # current outstanding balance
    interest_rate_annual_pct: 8.15      # annual % — monthly interest = balance × rate/100/12
    interest_last_calculated: 829.83    # auto-set each run — informational only, not used in calc
  Credit Cards Bill:
    balance: 41694                      # no interest rate = no accrual
  Taken From Ashutosh:
    balance: 100000

last_updated: Apr26    # prevents double-processing; matches month_label format "MonYY"
```

**Rules:**
- `financial_assets` keys must match `name` values of `future_you` bucket codes in `categories.yaml`
- `loans` keys must match `loan:` values in code definitions in `categories.yaml`
- `last_updated` is auto-set by `generate`. To re-process a month: delete or change this field
- `interest_last_calculated` is write-only output — the system writes it but never reads it back
- Flat loan value (just a number) gets auto-promoted to dict `{balance: N}` on first run that processes it

---

## Google Sheets Structure

Spreadsheet ID: `1sF2Q0b6RytYY4JcDeQFHPdRueCXLZD1bap3EWmipIKM`

| Range | Content |
|-------|---------|
| A1:D5 | Income (2 items per row: name in A/C, amount in B/D) |
| B6 | Formula: `=SUM(B1:B5)+SUM(D1:D5)` — total income |
| A8:B~28 | Fixed expenses (name, amount) |
| C8:D~28 | Fun expenses |
| E8:F~28 | Future You investments |
| H14:I99 | Right panel (Financial Assets → Loans → Big Spends → Family Spend) |

Right panel row layout (dynamic, depends on data count):
- Row 14-15: Financial Assets header (merged, GRAY)
- Row 16+: FA items (rainbow colored)
- blank row
- Loan header (merged, GRAY)
- Loan items (rainbow colored)
- blank row
- Big Spends header (single row, ORANGE) — only if big_items exist
- Big Spend items
- Family Spend header (single row, LIGHT_BLUE) — only if family_items exist
- Family Spend items
