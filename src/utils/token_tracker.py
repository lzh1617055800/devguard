import json
import time
from pathlib import Path
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_create_tokens: int = 0
    cache_read_tokens: int = 0
    model: str = ""


class TokenTracker:
    """Tracks token consumption across all agents and sessions."""

    def __init__(self, max_tokens: int = 5_000_000, log_dir: Path | None = None):
        self.max_tokens = max_tokens
        self.log_dir = log_dir
        self.usage_by_agent: dict[str, list[TokenUsage]] = defaultdict(list)
        self.usage_by_step: list[dict] = []
        self.session_start = time.time()
        self._total_input = 0
        self._total_output = 0

    def record(self, agent_name: str, usage: TokenUsage) -> None:
        self.usage_by_agent[agent_name].append(usage)
        self._total_input += usage.input_tokens
        self._total_output += usage.output_tokens
        self.usage_by_step.append({
            "agent": agent_name,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cache_create": usage.cache_create_tokens,
            "cache_read": usage.cache_read_tokens,
            "model": usage.model,
            "timestamp": time.time(),
        })

    @property
    def total_input(self) -> int:
        return self._total_input

    @property
    def total_output(self) -> int:
        return self._total_output

    @property
    def total_tokens(self) -> int:
        return self._total_input + self._total_output

    @property
    def elapsed_seconds(self) -> float:
        return time.time() - self.session_start

    @property
    def tokens_per_second(self) -> float:
        if self.elapsed_seconds > 0:
            return self.total_tokens / self.elapsed_seconds
        return 0.0

    @property
    def budget_remaining(self) -> int:
        return self.max_tokens - self.total_tokens

    @property
    def budget_used_pct(self) -> float:
        if self.max_tokens > 0:
            return (self.total_tokens / self.max_tokens) * 100
        return 0.0

    def summary(self) -> dict:
        agent_summaries = {}
        for agent, usages in self.usage_by_agent.items():
            agent_summaries[agent] = {
                "calls": len(usages),
                "total_input": sum(u.input_tokens for u in usages),
                "total_output": sum(u.output_tokens for u in usages),
                "models_used": list(set(u.model for u in usages)),
            }
        return {
            "total_tokens": self.total_tokens,
            "total_input": self.total_input,
            "total_output": self.total_output,
            "budget_used_pct": round(self.budget_used_pct, 2),
            "budget_remaining": self.budget_remaining,
            "elapsed_seconds": round(self.elapsed_seconds, 1),
            "tokens_per_second": round(self.tokens_per_second, 1),
            "agents": agent_summaries,
        }

    def save_report(self, filepath: Path) -> None:
        report = {
            "summary": self.summary(),
            "timeline": self.usage_by_step,
        }
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    def print_summary(self) -> None:
        s = self.summary()
        from rich.console import Console
        from rich.table import Table
        console = Console()
        table = Table(title="📊 Token Usage Summary")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("Total Tokens", f"{s['total_tokens']:,}")
        table.add_row("Input Tokens", f"{s['total_input']:,}")
        table.add_row("Output Tokens", f"{s['total_output']:,}")
        table.add_row("Budget Used", f"{s['budget_used_pct']}%")
        table.add_row("Budget Remaining", f"{s['budget_remaining']:,}")
        table.add_row("Duration", f"{s['elapsed_seconds']:.1f}s")
        table.add_row("Tokens/sec", f"{s['tokens_per_second']:.1f}")

        agent_table = Table(title="🤖 Per-Agent Breakdown")
        agent_table.add_column("Agent", style="cyan")
        agent_table.add_column("Calls", style="yellow")
        agent_table.add_column("Input Tokens", style="green")
        agent_table.add_column("Output Tokens", style="green")
        for agent, stats in s["agents"].items():
            agent_table.add_row(
                agent, str(stats["calls"]),
                f"{stats['total_input']:,}", f"{stats['total_output']:,}"
            )
        console.print(table)
        console.print(agent_table)
