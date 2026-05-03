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
```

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
