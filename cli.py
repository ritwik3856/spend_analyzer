import sys
from datetime import datetime
from pathlib import Path

import typer
from rich.console import Console

from src.parsers.khatabook import KhatabookParser
from src.parsers.splitwise import SplitwiseParser
from src.core.categorizer import Categorizer
from src.core.aggregator import Aggregator
from src.core.portfolio import PortfolioManager
from src.core.folder_manager import FolderManager
from src.core.warnings import validate_transactions, deduplicate_transactions
from src.core.terminal_report import print_report, print_codes, print_history, console
from src.exporters.csv_sheet import CSVSheetExporter
from src.exporters.gsheet import GSheetExporter, has_credentials

app = typer.Typer(
    name="spend-analyzer",
    help="Parse Khatabook PDFs & Splitwise CSVs, categorize expenses, generate monthly CSV for Google Sheets.",
)


def _parse_month_override(month_str: str) -> str:
    """Convert 'Apr 26' or 'Apr26' into 'Apr26'."""
    month_str = month_str.strip().replace(" ", "")
    if len(month_str) >= 4:
        return month_str[0].upper() + month_str[1:3].lower() + month_str[3:]
    return month_str


def _prompt_untagged(categorized: list, categorizer: Categorizer) -> None:
    """Interactively tag untagged transactions during a run. Mutates txns in place.
    Enter blank to skip (leave untagged), 'codes' to list available codes."""
    untagged = [t for t in categorized if t.code is None]
    if not untagged:
        return
    if not sys.stdin.isatty():
        unknown_n = sum(1 for t in untagged if t.unknown_code)
        console.print(f"[yellow]⚠ {len(untagged)} untagged transaction(s) — non-interactive, leaving untagged.[/yellow]")
        if unknown_n:
            console.print(f"[red]⚠ {unknown_n} have an UNRECOGNIZED code not in config — these will error on generate.[/red]")
        return

    valid = set(categorizer.get_all_codes().keys()) | {"BIG", "FAM", "REF"}
    console.print(
        f"\n[bold yellow]{len(untagged)} untagged transaction(s).[/bold yellow] "
        "[dim]Type code(s) e.g. 'G' or 'M FAM'. Enter to skip, 'codes' to list.[/dim]"
    )
    for t in untagged:
        console.print(f"  [cyan]{t.date}[/cyan] | {t.description} | ₹{t.amount:,.0f} | [dim]{t.source}[/dim]")
        if t.unknown_code:
            console.print(f"    [red]↳ unrecognized code ({t.unknown_code}) — not in config. Retag or add it under 'codes:'.[/red]")
        while True:
            ans = typer.prompt("    code(s)", default="", show_default=False).strip()
            if not ans:
                break
            if ans.lower() == "codes":
                print_codes(categorizer.get_all_codes())
                continue
            tokens = ans.upper().split()
            unknown = [c for c in tokens if c not in valid]
            if unknown:
                console.print(f"    [red]Unknown code(s): {', '.join(unknown)} — try again or Enter to skip.[/red]")
                continue
            for c in tokens:
                t.description += f" ({c})"
            categorizer.categorize(t)
            console.print(f"    [green]✓ {t.category or t.code} → {t.bucket}[/green]")
            break


def _prompt_expected_contributions(aggregated: dict, categorizer: Categorizer) -> None:
    """For future_you categories flagged expect_monthly, confirm zero-contribution
    months. If the user says a contribution WAS made, take the amount and inject it
    into aggregated['future_you'] so report, portfolio and Sheet stay consistent.
    Prevents a missed tag (e.g. Gold ETF) from silently corrupting asset totals."""
    expected = categorizer.expected_monthly_categories()
    if not expected:
        return
    fy = aggregated.setdefault("future_you", {})
    missing = [name for name in expected if fy.get(name, 0) <= 0]
    if not missing:
        return
    if not sys.stdin.isatty():
        console.print(
            f"[yellow]⚠ No contribution this month for expected asset(s): "
            f"{', '.join(missing)} — non-interactive, left as-is. Verify a tag wasn't missed.[/yellow]"
        )
        return

    console.print(
        f"\n[bold yellow]{len(missing)} expected monthly asset(s) have no contribution this month.[/bold yellow] "
        "[dim]Confirm each so a missed tag doesn't corrupt your totals.[/dim]"
    )
    for name in missing:
        ans = typer.prompt(
            f"  Did you contribute to {name} this month? (y/N)", default="n", show_default=False
        ).strip().lower()
        if ans not in ("y", "yes"):
            continue
        while True:
            raw = typer.prompt(f"    Amount contributed to {name} (₹)", default="", show_default=False).strip()
            if raw == "":
                console.print("    [dim]Skipped.[/dim]")
                break
            try:
                val = float(raw.replace(",", ""))
            except ValueError:
                console.print("    [red]Enter a number, or Enter to skip.[/red]")
                continue
            if val <= 0:
                console.print("    [red]Amount must be positive, or Enter to skip.[/red]")
                continue
            fy[name] = fy.get(name, 0) + val
            # Keep the bucket total in sync so the budget breakdown / Total Spend
            # reflect the injected contribution (report reads totals, not the dict).
            totals = aggregated.setdefault("totals", {})
            totals["future_you"] = totals.get("future_you", 0) + val
            console.print(f"    [green]✓ {name} += ₹{val:,.0f} (add the tag next month to automate)[/green]")
            break


@app.command()
def generate(
    month: str = typer.Option(None, "--month", "-m", help="Override month detection (e.g. 'Apr 26')"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show report without generating CSV or moving files"),
    force: bool = typer.Option(False, "--force", "-f", help="Force portfolio update even if already updated for this month"),
    no_sheet: bool = typer.Option(False, "--no-sheet", help="Skip Google Sheets push (CSV only)"),
):
    """Parse input files, categorize, and generate monthly CSV."""
    fm = FolderManager()
    categorizer = Categorizer()

    pdfs, csvs, unknowns = fm.scan_input()

    if not pdfs and not csvs:
        console.print("[yellow]No files found in input/. Drop your Khatabook PDF and Splitwise CSV there.[/yellow]")
        raise typer.Exit(1)

    for f in unknowns:
        console.print(f"[yellow]⚠ Unknown file type: {f.name} — skipping[/yellow]")

    all_transactions = []
    input_files = []

    for pdf in pdfs:
        console.print(f"[blue]Parsing Khatabook PDF:[/blue] {pdf.name}")
        parser = KhatabookParser(str(pdf))
        txns = parser.parse()
        console.print(f"  → {len(txns)} transactions found")
        all_transactions.extend(txns)
        input_files.append(pdf)

    for csv_file in csvs:
        console.print(f"[blue]Parsing Splitwise CSV:[/blue] {csv_file.name}")
        parser = SplitwiseParser(str(csv_file))
        txns = parser.parse()
        console.print(f"  → {len(txns)} transactions found")
        all_transactions.extend(txns)
        input_files.append(csv_file)

    console.print()

    all_transactions, dup_count = deduplicate_transactions(all_transactions)
    if dup_count:
        console.print(f"[dim]Duplicates removed: {dup_count} cross-source duplicate(s) dropped[/dim]")
        console.print()

    start_date, end_date = categorizer.date_filter
    if start_date or end_date:
        before = len(all_transactions)
        all_transactions = [
            t for t in all_transactions
            if (start_date is None or t.date >= start_date)
            and (end_date is None or t.date <= end_date)
        ]
        dropped = before - len(all_transactions)
        label_parts = []
        if start_date:
            label_parts.append(f"from {start_date}")
        if end_date:
            label_parts.append(f"to {end_date}")
        console.print(f"[dim]Date filter ({' '.join(label_parts)}): {len(all_transactions)} kept, {dropped} dropped[/dim]")
        console.print()

    categorized = [categorizer.categorize(txn) for txn in all_transactions]

    _prompt_untagged(categorized, categorizer)

    if month:
        month_label = _parse_month_override(month)
    else:
        month_label = FolderManager.detect_month(categorized)

    warnings = validate_transactions(categorized)

    aggregator = Aggregator()
    aggregated = aggregator.aggregate(categorized)
    aggregated["warnings"] = warnings

    _prompt_expected_contributions(aggregated, categorizer)

    print_report(aggregated, categorizer.budget_ratios, month_label)

    if dry_run:
        console.print("[dim]Dry run — no files written or moved.[/dim]")
        raise typer.Exit(0)

    has_errors = any(w.level == "error" for w in warnings)
    if has_errors:
        console.print("[bold red]Fix the tagging errors above before generating. Use --dry-run to preview.[/bold red]")
        raise typer.Exit(1)

    portfolio = PortfolioManager()
    if portfolio.already_updated_for(month_label) and not force:
        console.print(f"[yellow]⚠ Portfolio already updated for {month_label} — skipping. Use --force to re-apply.[/yellow]")
    else:
        portfolio.update_from_transactions(aggregated, categorized, month_label)
        portfolio.save()
        console.print("[green]✓ Portfolio updated (config/portfolio.yaml)[/green]")

    output_path = fm.get_output_path(month_label)
    exporter = CSVSheetExporter(output_path)
    exporter.export(aggregated, portfolio.financial_assets, portfolio.loans)
    console.print(f"[green]✓ CSV generated: {output_path}[/green]")

    # Push to Google Sheets
    if not no_sheet and has_credentials():
        try:
            gsheet = GSheetExporter()
            gsheet.export(month_label, aggregated, portfolio.financial_assets, portfolio.loans, overwrite=force)
            console.print(f"[green]✓ Google Sheet updated (new tab created)[/green]")
        except ValueError as e:
            console.print(f"[yellow]⚠ {e}[/yellow]")
        except Exception as e:
            console.print(f"[yellow]⚠ Google Sheets push failed: {e}[/yellow]")
            console.print("[dim]CSV was still generated successfully.[/dim]")
    elif not no_sheet and not has_credentials():
        console.print("[dim]Google Sheets: no credentials found at config/gsheet_credentials.json — skipping. See README for setup.[/dim]")

    fm.archive_files(input_files, month_label)
    console.print(f"[green]✓ Input files moved to FinancialRecords/{month_label}/[/green]")
    console.print()
    console.print(f"[bold green]Done![/bold green]")


@app.command()
def codes():
    """List all available code letters for quick reference."""
    categorizer = Categorizer()
    print_codes(categorizer.get_all_codes())


@app.command()
def history():
    """Show summary of all processed months."""
    fm = FolderManager()
    months = fm.list_months()
    print_history(months, fm.records_dir)


if __name__ == "__main__":
    app()
