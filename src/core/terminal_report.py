from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from src.models.transaction import Transaction
from src.core.warnings import Warning


console = Console()


def print_report(aggregated: dict, budget_ratios: dict, month_label: str):
    """Print a rich terminal summary of the monthly budget."""
    totals = aggregated["totals"]
    income_total = totals["income"]

    console.print()
    console.print(Panel(f"[bold]Spend Analyzer — {month_label}[/bold]", style="blue"))

    income = aggregated.get("income", {})
    if income:
        table = Table(title="Income", show_header=True, header_style="bold green")
        table.add_column("Source", style="cyan")
        table.add_column("Amount", justify="right", style="green")
        for name, amount in income.items():
            table.add_row(name, f"₹{amount:,.0f}")
        table.add_row("[bold]Total Net Income[/bold]", f"[bold]₹{income_total:,.0f}[/bold]", style="bold")
        console.print(table)
        console.print()

    table = Table(title="Budget Breakdown", show_header=True, header_style="bold")
    table.add_column("Bucket", style="cyan")
    table.add_column("Goal %", justify="right")
    table.add_column("Actual %", justify="right")
    table.add_column("Total", justify="right", style="yellow")

    for bucket_key, display_name in [("fixed", "Fixed"), ("fun", "Fun"), ("future_you", "Future You")]:
        goal = budget_ratios.get(bucket_key, 0)
        total = totals.get(bucket_key, 0)
        actual_pct = (total / income_total * 100) if income_total > 0 else 0

        if actual_pct <= goal + 5:
            pct_style = "green"
        elif actual_pct <= goal + 15:
            pct_style = "yellow"
        else:
            pct_style = "red"

        table.add_row(
            display_name,
            f"{goal}%",
            f"[{pct_style}]{actual_pct:.1f}%[/{pct_style}]",
            f"₹{total:,.0f}",
        )

    spend_total = totals["fixed"] + totals["fun"] + totals["future_you"]
    table.add_row("[bold]Total Spend[/bold]", "", "", f"[bold]₹{spend_total:,.0f}[/bold]", style="bold")

    remaining = income_total - spend_total
    if abs(remaining) < 1:
        table.add_row("", "", "", "[green]✓ Fully allocated[/green]")
    else:
        table.add_row("Remaining", "", "", f"₹{remaining:,.0f}")

    console.print(table)
    console.print()

    for bucket_key, display_name in [("fixed", "Fixed"), ("fun", "Fun"), ("future_you", "Future You")]:
        items = aggregated.get(bucket_key, {})
        if not items:
            continue
        table = Table(title=display_name, show_header=True, header_style="bold")
        table.add_column("Category", style="cyan")
        table.add_column("Amount", justify="right", style="yellow")
        for name, amount in sorted(items.items(), key=lambda x: -abs(x[1])):
            table.add_row(name, f"₹{amount:,.0f}")
        console.print(table)

    console.print()

    big_spends = aggregated.get("big_spend", {})
    if big_spends:
        table = Table(title="Big Spends (≥ threshold or tagged BIG)", show_header=True, header_style="bold red")
        table.add_column("Item", style="cyan")
        table.add_column("Amount", justify="right", style="red")
        for name, amount in big_spends.items():
            table.add_row(name, f"₹{amount:,.0f}")
        console.print(table)
        console.print()

    warnings = aggregated.get("warnings", [])
    if warnings:
        errors = [w for w in warnings if w.level == "error"]
        warns = [w for w in warnings if w.level == "warn"]

        if errors:
            console.print(Panel("[bold red]Tagging Errors — fix these before generating[/bold red]", style="red"))
            for w in errors:
                t = w.transaction
                console.print(f"  [red]✗[/red] [bold]{w.message}[/bold]")
                console.print(f"    [dim]{t.date} | {t.description} | {t.source}[/dim]")
            console.print()

        if warns:
            console.print(Panel("[bold yellow]Warnings — review these[/bold yellow]", style="yellow"))
            for w in warns:
                t = w.transaction
                console.print(f"  [yellow]?[/yellow] {w.message}")
                console.print(f"    [dim]{t.date} | {t.description} | {t.source}[/dim]")
            console.print()

    untagged = aggregated.get("untagged", [])
    if untagged:
        console.print(f"[bold red]⚠ {len(untagged)} untagged transaction(s):[/bold red]")
        for txn in untagged:
            console.print(f"  [yellow]{txn.date}[/yellow] | {txn.description} | ₹{txn.amount:,.0f} | [dim]{txn.source}[/dim]")
        console.print()
        console.print("[dim]Fix: add a code like (G), (R), (OF) to the description in Khatabook/Splitwise and re-run.[/dim]")
        console.print()


def print_codes(codes: dict):
    """Print all available code letters grouped by bucket."""
    buckets: dict[str, list] = {}
    for code, mapping in codes.items():
        bucket = mapping.get("bucket", "other")
        buckets.setdefault(bucket, []).append((code, mapping))

    bucket_names = {
        "income": "Income",
        "fixed": "Fixed (60%)",
        "fun": "Fun (20%)",
        "future_you": "Future You (20%)",
        "skip": "Special",
        "ignore": "Special",
        "refund": "Special",
        "big_spend": "Special",
    }

    for bucket_key in ["income", "fixed", "fun", "future_you", "skip", "ignore", "refund", "big_spend"]:
        items = buckets.get(bucket_key, [])
        if not items:
            continue
        display = bucket_names.get(bucket_key, bucket_key)
        table = Table(title=display, show_header=True, header_style="bold")
        table.add_column("Code", style="cyan bold")
        table.add_column("Category", style="yellow")
        table.add_column("Extra", style="dim")
        for code, mapping in items:
            extra = ""
            if mapping.get("loan"):
                extra = f"loan: {mapping['loan']}"
            elif mapping.get("loan_interest"):
                extra = f"interest: {mapping['loan_interest']}"
            table.add_row(f"({code})", mapping.get("name", ""), extra)
        console.print(table)
        console.print()


def print_history(months: list[str], records_dir):
    """Print summary of all processed months."""
    if not months:
        console.print("[yellow]No months processed yet. Run 'spend-analyzer generate' first.[/yellow]")
        return

    table = Table(title="Processing History", show_header=True, header_style="bold")
    table.add_column("Month", style="cyan")
    table.add_column("CSV", style="green")
    for m in months:
        csv_path = records_dir / m / f"{m}.csv"
        status = "✓" if csv_path.exists() else "✗"
        table.add_row(m, status)
    console.print(table)
