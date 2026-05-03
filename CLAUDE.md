# Claude Instructions — Spend Analyzer

## Before making any changes

Read these docs first (in order):
1. `docs/ARCHITECTURE.md` — system overview, data flow, bucket definitions, interest logic
2. `docs/FILE_MAP.md` — every file's purpose, key classes/functions, hardcoded values
3. `docs/CONFIG_SCHEMA.md` — YAML schemas, all code letters, Google Sheets layout

This is a personal finance tracker. No database — all state is YAML files.

## Key rules

- `config/portfolio.yaml` is live state. Changes to loan/asset logic must keep it backward-compatible or migrate the file
- `config/categories.yaml` is source of truth for all code letters. Any new spending category = new code here first
- `last_updated` in `portfolio.yaml` guards against double-processing. Don't clear it unless re-processing is intentional
- Google Sheets: right panel is H14:I99 only. Column J must be cleared to white (already done in `_apply_formatting`) — do not regress this
- Interest logic: payment deducted first → interest on outstanding → balance increases by interest. Order matters
- `GSheetExporter` duplicates the LAST tab as template. Never hardcode row numbers for the right panel — use `self._layout` dict

## Running the tool

```bash
python cli.py generate              # process input/ files
python cli.py generate --dry-run    # no writes
python cli.py codes                 # list all code letters
python cli.py history               # list processed months
```
