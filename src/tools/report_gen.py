"""Report generation - produces human-readable analysis reports."""

import json
from pathlib import Path
from datetime import datetime
from typing import Any


def generate_markdown_report(
    findings: list[dict],
    plan: dict,
    token_summary: dict,
    target_dir: str = ".",
    output_path: Path | None = None,
) -> str:
    """Generate a comprehensive Markdown report."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    severity_emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}

    lines = [
        f"# DevGuard Analysis Report",
        f"",
        f"**Generated**: {timestamp}",
        f"**Target**: `{target_dir}`",
        f"**Total Findings**: {len(findings)}",
        f"**Token Budget Used**: {token_summary.get('budget_used_pct', 0)}%",
        f"",
        f"---",
        f"",
        f"## 📊 Executive Summary",
        f"",
    ]

    # Summary stats
    by_severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    by_category: dict[str, int] = {}
    for f in findings:
        by_severity[f.get("severity", "low")] = by_severity.get(f.get("severity", "low"), 0) + 1
        cat = f.get("category", "unknown")
        by_category[cat] = by_category.get(cat, 0) + 1

    lines.append(f"| Severity | Count |")
    lines.append(f"|----------|-------|")
    for sev in ("critical", "high", "medium", "low"):
        if by_severity[sev] > 0:
            lines.append(f"| {severity_emoji.get(sev, '⚪')} {sev.title()} | {by_severity[sev]} |")

    lines.append(f"")
    lines.append(f"### Categories")
    for cat, count in sorted(by_category.items(), key=lambda x: -x[1]):
        lines.append(f"- **{cat}**: {count}")

    lines.extend([
        f"",
        f"---",
        f"",
        f"## 🔍 Detailed Findings",
        f"",
    ])

    for i, finding in enumerate(findings[:50], 1):
        sev = finding.get("severity", "low")
        emoji = severity_emoji.get(sev, "⚪")
        lines.extend([
            f"### {i}. {emoji} [{sev.upper()}] {finding.get('description', 'No description')}",
            f"",
            f"- **File**: `{finding.get('file', 'N/A')}`",
            f"- **Line**: {finding.get('line', 'N/A')}",
            f"- **Category**: {finding.get('category', 'N/A')}",
            f"- **Suggestion**: {finding.get('suggestion', 'N/A')}",
            f"",
        ])

    # Plan section
    phases = plan.get("phases", [])
    if phases:
        lines.extend([
            f"---",
            f"",
            f"## 📋 Refactoring Plan",
            f"",
            f"**Estimated Effort**: {plan.get('estimated_effort_days', 'N/A')} days",
            f"**Total Tasks**: {plan.get('total_tasks', 0)}",
            f"",
        ])
        for phase in phases:
            lines.extend([
                f"### {phase.get('name', 'Phase')}",
                f"- Priority: {phase.get('priority', 'N/A')}",
                f"- Risk Level: {phase.get('risk_level', 'N/A')}",
                f"- Tasks: {len(phase.get('tasks', []))}",
                f"",
            ])

    # Token usage
    lines.extend([
        f"---",
        f"",
        f"## 💰 Token Usage",
        f"",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total Tokens | {token_summary.get('total_tokens', 0):,} |",
        f"| Input Tokens | {token_summary.get('total_input', 0):,} |",
        f"| Output Tokens | {token_summary.get('total_output', 0):,} |",
        f"| Budget Used | {token_summary.get('budget_used_pct', 0)}% |",
        f"| Duration | {token_summary.get('elapsed_seconds', 0)}s |",
        f"",
    ])

    report = "\n".join(lines)

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")

    return report


def generate_json_report(
    findings: list[dict],
    plan: dict,
    token_summary: dict,
    target_dir: str = ".",
    output_path: Path | None = None,
) -> dict:
    """Generate a machine-readable JSON report."""
    report = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "target": str(target_dir),
            "version": "1.0.0",
        },
        "summary": {
            "total_findings": len(findings),
            "by_severity": {},
            "by_category": {},
        },
        "findings": findings,
        "plan": plan,
        "token_usage": token_summary,
    }

    for f in findings:
        sev = f.get("severity", "low")
        cat = f.get("category", "unknown")
        report["summary"]["by_severity"][sev] = report["summary"]["by_severity"].get(sev, 0) + 1
        report["summary"]["by_category"][cat] = report["summary"]["by_category"].get(cat, 0) + 1

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    return report
