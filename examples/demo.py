"""Demonstration script for DevGuard multi-agent pipeline.

This script demonstrates the full 5-agent pipeline with long-chain reasoning
on a sample codebase (or scans devguard's own source as a self-check).
"""

import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()


def demo_self_analysis():
    """Run DevGuard on its own source code - meta analysis!"""
    from src.orchestrator import DevGuardOrchestrator

    console.print(Panel.fit(
        "[bold cyan]DevGuard Self-Analysis Demo[/bold cyan]\n"
        "DevGuard analyzes its own codebase to demonstrate the full pipeline.",
        border_style="cyan"
    ))

    project_root = Path(__file__).parent.parent
    orchestrator = DevGuardOrchestrator(target_dir=project_root / "src")

    result = orchestrator.run(mode="full")

    console.print(Panel.fit(
        f"""
[bold]Pipeline Complete![/bold]

📊 **Findings**: {result['findings_count']} issues detected
📋 **Plan Phases**: {result['plan_phases']} phases created
💰 **Tokens Used**: {result['token_summary']['total_tokens']:,}
⚡ **Duration**: {result['token_summary']['elapsed_seconds']}s

[dim]Check logs/reports/ for detailed reports.[/dim]
        """,
        border_style="green",
        title="Demo Results"
    ))

    return result


def demo_with_sample_code():
    """Create sample code with known issues and analyze it."""
    import tempfile
    import os

    sample_code = '''
import os
import json

PASSWORD = "admin123!"
API_KEY = "sk-abc123def456ghi789jkl"

class DataProcessor:
    def __init__(self):
        self.data = []
        self.config = {}
        self.cache = {}
        self.logger = None

    def process_all(self, input_path, output_path, format_type, compress, validate, encrypt):
        data = open(input_path).read()
        parsed = json.loads(data)

        for item in parsed:
            if item.get("type") == "user":
                self.data.append(item)
            elif item.get("type") == "admin":
                self.data.append(item)
            elif item.get("type") == "guest":
                self.data.append(item)
            elif item.get("type") == "service":
                self.data.append(item)
            elif item.get("type") == "bot":
                self.data.append(item)
            elif item.get("type") == "system":
                self.data.append(item)
            else:
                self.data.append(item)

        with open(output_path, "w") as f:
            json.dump(self.data, f)

        return True

    def validate_user_password(self, username, password):
        query = "SELECT * FROM users WHERE username=\'" + username + "\' AND password=\'" + password + "\'"
        result = self._execute_query(query)
        return result is not None

    def _execute_query(self, query):
        try:
            pass
        except:
            pass
        return None

    def get_user_data_fast(self, user_id):
        return self.data[user_id]
'''
    # Write sample code to temp directory
    tmp = tempfile.mkdtemp(prefix="devguard_demo_")
    src_dir = Path(tmp) / "src"
    src_dir.mkdir()
    sample_file = src_dir / "data_processor.py"
    sample_file.write_text(sample_code)

    console.print(f"\n[yellow]Sample code with intentional issues written to: {tmp}[/yellow]")
    console.print(f"Issues planted:\n")
    console.print("  🔴 Hardcoded password and API key")
    console.print("  🟠 SQL injection in validate_user_password")
    console.print("  🟡 God class (DataProcessor) with too many methods")
    console.print("  🟡 Long method (process_all with 6 parameters)")
    console.print("  🟠 Bare except clause")
    console.print("  🟡 Duplicate logic blocks in if/elif chain\n")

    from src.orchestrator import DevGuardOrchestrator
    orchestrator = DevGuardOrchestrator(target_dir=tmp)
    result = orchestrator.run(mode="full")

    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="DevGuard Demo")
    parser.add_argument("--mode", choices=["self", "sample"], default="sample",
                        help="Demo mode: self-analysis or sample code analysis")
    args = parser.parse_args()

    if args.mode == "self":
        demo_self_analysis()
    else:
        demo_with_sample_code()
