# Spend Analyzer

A Python CLI tool that parses **Khatabook PDFs** and **Splitwise CSVs**, categorizes transactions using short code letters, and generates a CSV matching your Google Sheets monthly budget template. Optionally pushes directly to Google Sheets.

No database. Just files in, CSV + Google Sheet out.

---

## Setup

Requires **Python 3.11+**. On macOS (Homebrew) and many Linux installs, the system Python is [PEP 668](https://peps.python.org/pep-0668/) “externally managed,” so install dependencies **inside a virtual environment**, not with a bare global `pip install`.

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

**Each new terminal session:** run `source .venv/bin/activate` again (same path as above), then use `python cli.py …` as shown below.

**Without activating** (one-off commands), call the venv interpreter explicitly:

- macOS / Linux: `.venv/bin/python cli.py …`
- Windows: `.venv\Scripts\python.exe cli.py …`

---

## How It Works

### 1. Tag your expenses with code letters

When entering expenses in Khatabook or Splitwise, add a short code in parentheses to the description:

```
Banana (G)          -> Groceries (Fixed)
Rent (R)            -> Rent (Fixed)
Dosa (OF)           -> Outside Food (Fun)
SIP (MF)            -> Mutual Fund (Future You)
Salary credited (SAL) -> Day job (Income)
```

All transactions with the same code get summed into one line:

- `Banana (G)` 50 + `Eggs (G)` 90 + `Dmart grocery (G)` 500 = **Groceries: 640**

Run `python cli.py codes` (with the venv activated) to see the full list of available codes.

### 2. Export and drop files into `input/`

At month end:

1. Export your Khatabook PDF and Splitwise CSV
2. Drop both into the `input/` folder at the **project root** (the tool only reads that folder, not `FinancialRecords/…`).

### 3. Run the tool

Activate the venv (see [Setup](#setup)), then:

```bash
python cli.py generate
```

This will:

- Parse all PDFs and CSVs from `input/`
- Extract codes and categorize into Fixed / Fun / Future You buckets
- Auto-detect the month from transaction dates
- Print a rich terminal report with budget breakdown
- Generate a CSV at `FinancialRecords/MonthYY/MonthYY.csv`
- Update `config/portfolio.yaml` (Financial Assets + Loan balances)
- Push data to Google Sheets (auto-duplicates last tab, renames, fills values)
- Move input files to `FinancialRecords/MonthYY/` as archive

Template formulas (totals, percentages, allocation check) are preserved automatically.

---

## CLI Commands

### `generate` -- Main command

```bash
# Auto-detect month from file contents
python cli.py generate

# Override month detection
python cli.py generate --month "Apr 26"

# Preview report without writing files or moving anything
python cli.py generate --dry-run

# Skip Google Sheets push (CSV only)
python cli.py generate --no-sheet

# Force overwrite if tab already exists or portfolio already updated
python cli.py generate --force
```

### `codes` -- Quick reference

```bash
python cli.py codes
```

Prints all available code letters grouped by bucket (Income, Fixed, Fun, Future You, Special).

### `history` -- Past months

```bash
python cli.py history
```

Shows a table of all processed months in `FinancialRecords/`.

---

## Code Letters

Codes are defined in `config/categories.yaml`. Add a new code by adding one line:

```yaml
BI: { name: "Bike Insurance", bucket: "fixed" }
```

Then use `(BI)` in your Khatabook/Splitwise descriptions. No code changes needed.

### Income

| Code    | Category    |
|---------|-------------|
| `(SAL)` | Day job     |
| `(BOR)` | Borrowed    |
| `(FAM)` | Family      |
| `(FRL)` | Freelancing |

### Fixed (60% target)

| Code      | Category        | Notes                         |
|-----------|-----------------|-------------------------------|
| `(R)`     | Rent            |                               |
| `(G)`     | Groceries       |                               |
| `(PHR)`   | Phone Recharges |                               |
| `(L)`     | Loan            | Generic, no auto-update       |
| `(LEDU)`  | Loan            | Education (interest from yaml) |
| `(LCC)`   | Loan            | Credit Card (interest from yaml)|
| `(LASH)`  | Loan            | Ashutosh (no interest)         |
| `(PF)`    | Protein Food    |                               |
| `(PT)`    | Petrol          |                               |
| `(HG)`    | Home Given      |                               |
| `(AV)`    | Avi             |                               |
| `(BS)`    | Bike Servicing  |                               |
| `(CK)`    | Cook            |                               |
| `(M)`     | Misc            |                               |
| `(SM)`    | Sunday Meal     |                               |
| `(HH)`    | Household       |                               |
| `(MED)`   | Medicine        |                               |
| `(HI)`    | Health Insurance| Employer / premium deductions |
| `(TDS)`   | TDS             | Tax deducted at source        |
| `(PTAX)`  | Prof Tax        | Professional tax (not Petrol) |
| `(MOM)`   | Mom             |                               |
| `(GYM)`   | Gym             | Membership, fees, gear        |

### Fun (20% target)

| Code    | Category       |
|---------|----------------|
| `(OF)`  | Outside Food   |
| `(W)`   | Wants Buyed    |
| `(PAR)` | Party          |
| `(SPO)` | Sports         |
| `(ACC)` | Accessories    |
| `(CHO)` | Chocolate      |
| `(CLO)` | Clothes        |
| `(TRP)` | Trip           |
| `(MOV)` | Movies         |
| `(TRN)` | Transportation |

### Future You (20% target)

| Code    | Category       |
|---------|----------------|
| `(EF)`  | Emergency Fund |
| `(MF)`  | Mutual Fund    |
| `(ST)`  | Stocks         |
| `(EPF)` | EPF            |
| `(GE)`  | Gold ETF       |
| `(VF)`  | Vacation Fund  |
| `(MC)`  | Medical Cover  |
| `(NPS)` | NPS            |
| `(PUJ)` | Puja           |

### Special

| Code    | Effect                                                      |
|---------|-------------------------------------------------------------|
| `(SK)`  | Skip -- excluded from all totals                            |
| `(BIG)` | Big Spend -- appears in the Big Spends section of the CSV   |

---

## Loan Tracking

Specify monthly interest amounts directly in `config/portfolio.yaml`:

```yaml
loans:
  Education:
    balance: 152000
    interest: 5000        # monthly interest portion
  Credit Cards Bill:
    balance: 41694
    interest: 1073
  Taken From Ashutosh:
    balance: 100000       # no interest key = full payment is principal
```

Then just tag the full EMI in Khatabook:

```
Education EMI (LEDU)  30000
```

The tool auto-calculates: principal = 30000 - 5000 = 25,000. Only the principal (25,000) reduces the loan balance. The full 30,000 still counts as a Fixed/Loan expense.

For loans with no interest (like Ashutosh), omit the `interest` key -- the full payment reduces the balance.

---

## Portfolio Tracking

`config/portfolio.yaml` is a running ledger that auto-updates each month:

- **Financial Assets** increase when you invest (Future You codes like `(MF)`, `(EPF)`, `(GE)`)
- **Loan balances** decrease when you make principal payments (`(LEDU)`, `(LCC)`, `(LASH)`)

You can also manually edit this file for market value adjustments.

---

## Big Spends

A transaction qualifies as a Big Spend if:

Tag with `(BIG)` alongside another code. The category code determines the bucket, `(BIG)` flags it for the Big Spends section.

```
Dmart grocery (G)(BIG)    -> Groceries (Fixed) + flagged as Big Spend
Home setup (W)(BIG)       -> Wants Buyed (Fun) + flagged as Big Spend
Big grocery (BIG)(G)      -> Order doesn't matter, same result
Misc large (BIG)          -> If used alone, treated as a standalone Big Spend
```

Big Spends appear in a separate section of the output CSV, **in addition** to their normal bucket total.

---

## Google Sheets Integration (Optional)

Automatically creates a new tab in your Google Sheet each month, duplicating the template and filling in all values.

### One-time setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project (or use existing), enable the **Google Sheets API**
3. Create a **Service Account** (no special roles needed)
4. Generate a JSON key and save it as `config/gsheet_credentials.json`
5. Open your Google Sheet, click **Share**, add the service account email (from the JSON file's `client_email` field) with **Editor** access

That's it. The tool will auto-detect credentials and push to the sheet. If no credentials file is found, it gracefully falls back to CSV-only mode.

### How it works

- Duplicates the last tab in the spreadsheet as a template
- Renames the new tab to the current month (e.g. "Apr 26")
- Clears data cells and writes fresh values
- Preserves all formulas (totals, percentages, allocation message)
- Use `--no-sheet` to skip, `--force` to overwrite an existing tab

---

## Folder Structure

```
spend_analyzer/
  .venv/                        <- Virtual env (create locally; git-ignored)
  input/                        <- Drop files here each month
  FinancialRecords/             <- Auto-created archive + output
    Mar26/
      khatabook-xxx.pdf            (archived input)
      Splitwise expenses.csv       (archived input)
      Mar26.csv                    (generated output)
    Apr26/
      ...
  config/
    categories.yaml             <- Code letters + budget ratios
    portfolio.yaml              <- Financial Assets + Loans (auto-updated)
    gsheet_credentials.json     <- Google service account key (git-ignored)
  src/                          <- Source code
  cli.py                        <- CLI entry point
  requirements.txt
```

---

## Splitwise Handling

- Regular shared expenses: Ritwik's share = Cost / 2
- Settlements (e.g. "Given", "Till Date pending"): auto-skipped
- Refunds (description contains "refund"): treated as negative amounts
- Only the "Ritwik Rudra" column is used for balance detection

---

## Untagged Transactions

Any transaction without a code in its description is flagged in the terminal output. Fix it by:

1. Adding the code to the description in Khatabook/Splitwise, or
2. Adding a new code to `config/categories.yaml`

Then re-run `python cli.py generate`.

---

## Warnings & Errors

The tool validates transactions before generating output:

- **Errors** (block generation): Loan code on a credit, Income code on a debit
- **Warnings** (non-blocking): Expense code on a credit, large credits in spend buckets, possible duplicate transactions

Use `--dry-run` to preview warnings without writing any files.
