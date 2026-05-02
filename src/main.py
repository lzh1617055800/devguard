"""DevGuard CLI - AI-powered code review and technical debt management."""

import sys
from pathlib import Path
import click
from rich.console import Console
from rich.table import Table

console = Console()


@click.group()
@click.version_option(version="1.0.0", prog_name="DevGuard")
def cli():
    """DevGuard - AI-Powered Code Review & Technical Debt Management System.

    A multi-agent system that scans, analyzes, plans, fixes, and validates
    code quality issues using LLM-powered specialized agents.
    """


@cli.command()
@click.argument("target", type=click.Path(exists=True), default=".")
@click.option("--mode", "-m", type=click.Choice(["full", "scan", "analyze", "fix"]),
              default="full", help="Pipeline depth (default: full)")
@click.option("--output", "-o", type=click.Path(), help="Output directory for reports")
def analyze(target: str, mode: str, output: str | None):
    """Run the DevGuard analysis pipeline on TARGET directory.

    TARGET: Path to the codebase to analyze (default: current directory).
    """
    from src.orchestrator import DevGuardOrchestrator
    from src.utils.config import config

    if output:
        config.log_dir = Path(output)

    console.print(f"[bold]Starting DevGuard analysis[/bold] (mode: {mode})")
    console.print(f"Target: [cyan]{Path(target).resolve()}[/cyan]")

    orchestrator = DevGuardOrchestrator(target_dir=target)
    result = orchestrator.run(mode=mode)

    console.print("\n[bold green]Analysis complete![/bold green]")
    return result


@cli.command()
@click.argument("target", type=click.Path(exists=True), default=".")
def scan(target: str):
    """Quick scan - only runs the Scanner agent."""
    from src.orchestrator import DevGuardOrchestrator

    orchestrator = DevGuardOrchestrator(target_dir=target)
    result = orchestrator.run(mode="scan")

    findings = orchestrator.pipeline_state.get("scan")
    if findings:
        _print_findings_table(findings.findings)


@cli.command()
@click.argument("target", type=click.Path(exists=True), default=".")
def stats(target: str):
    """Show codebase statistics without AI analysis."""
    from src.tools.code_parser import find_files, parse_file, build_code_map

    target_path = Path(target).resolve()
    files = find_files(str(target_path))

    total_lines = 0
    total_funcs = 0
    total_classes = 0
    total_complexity = 0

    for f in files[:500]:
        metrics = parse_file(f)
        if metrics:
            total_lines += metrics.lines
            total_funcs += metrics.functions
            total_classes += metrics.classes
            total_complexity += metrics.complexity

    table = Table(title=f"📊 Codebase Stats: {target_path.name}")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Files", str(len(files)))
    table.add_row("Total Lines", f"{total_lines:,}")
    table.add_row("Functions", str(total_funcs))
    table.add_row("Classes", str(total_classes))
    table.add_row("Avg Complexity", f"{total_complexity / max(1, total_funcs):.1f}")
    table.add_row("Lines/Function", f"{total_lines / max(1, total_funcs):.1f}")

    console.print(table)


@cli.command()
def version():
    """Show version and system info."""
    import platform
    from src.utils.config import config

    table = Table(title="DevGuard System Info")
    table.add_column("Item", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Version", "1.0.0")
    table.add_row("Python", platform.python_version())
    table.add_row("Platform", platform.platform())
    table.add_row("Default Model", config.llm.model)
    table.add_row("Analyzer Model", config.llm.analyzer_model)
    table.add_row("Max Tokens/Session", f"{config.project.max_tokens_per_session:,}")

    console.print(table)


def _print_findings_table(findings: list[dict]):
    if not findings:
        console.print("[yellow]No findings.[/yellow]")
        return

    severity_colors = {"critical": "red", "high": "yellow", "medium": "cyan", "low": "dim"}
    table = Table(title=f"Findings ({len(findings)} issues)")
    table.add_column("Severity")
    table.add_column("Category")
    table.add_column("File")
    table.add_column("Line")
    table.add_column("Description")

    for f in findings[:50]:
        sev = f.get("severity", "low")
        color = severity_colors.get(sev, "white")
        table.add_row(
            f"[{color}]{sev}[/{color}]",
            f.get("category", "")[:20],
            Path(f.get("file", "")).name,
            str(f.get("line", "")),
            f.get("description", "")[:80],
        )

    console.print(table)


if __name__ == "__main__":
    cli()
