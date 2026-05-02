"""Scanner Agent - Scans codebase for code smells, anti-patterns, and security issues."""

import ast
from pathlib import Path
from typing import Any
from src.agents.base import BaseAgent, AgentResult
from src.utils.logger import logger

SCANNER_PROMPT = """You are the Scanner Agent in DevGuard, an AI-powered code review system.

Your role: Scan source code files and identify:
1. **Code Smells**: long methods, large classes, duplicate code, dead code, magic numbers
2. **Anti-patterns**: God objects, shotgun surgery, feature envy, primitive obsession
3. **Security Issues**: SQL injection, XSS vulnerabilities, hardcoded secrets, unsafe deserialization
4. **Performance Bottlenecks**: N+1 queries, unnecessary allocations, blocking I/O
5. **Style Violations**: naming conventions, inconsistent formatting, missing type hints

For each finding, provide:
- File path and line range
- Severity (critical/high/medium/low)
- Category
- Brief description
- Suggested fix direction

Output as structured JSON with a "findings" array."""


class ScannerAgent(BaseAgent):
    name = "scanner"
    description = "Scans codebase for code smells, anti-patterns, and security issues"
    default_model = "claude-haiku-4-5"

    def system_prompt(self) -> str:
        return SCANNER_PROMPT

    def process(self, context: dict[str, Any]) -> AgentResult:
        files = context.get("files", [])
        target_dir = context.get("target_dir", ".")
        logger.info(f"🔍 [Scanner] Scanning {len(files)} files in {target_dir}...")

        all_findings = []
        total_reasoning = ""
        total_usage = None

        for filepath in files[:context.get("max_files", 50)]:
            try:
                path = Path(filepath)
                if not path.exists():
                    continue
                content = path.read_text(encoding="utf-8", errors="ignore")
                if len(content) > 80000:
                    content = content[:80000] + "\n... [truncated]"

                quick_issues = self._static_scan(path, content)
                if quick_issues:
                    all_findings.extend(quick_issues)

                # Use LLM for deeper analysis on larger files
                if len(content) > 500 and len(quick_issues) > 0:
                    prompt = self._build_scan_prompt(str(path), content, quick_issues)
                    reasoning, usage = self.think(prompt, model=config_model("scanner"))
                    total_reasoning += reasoning
                    total_usage = _merge_usage(total_usage, usage)
            except Exception as e:
                logger.warning(f"[Scanner] Skipped {filepath}: {e}")

        return self.emit_result(
            success=True,
            output={"files_scanned": len(files), "findings_count": len(all_findings)},
            reasoning=total_reasoning,
            findings=all_findings,
            suggestions=self._generate_suggestions(all_findings),
            usage=total_usage,
        )

    def _static_scan(self, path: Path, content: str) -> list[dict]:
        findings = []
        suffix = path.suffix
        try:
            if suffix == ".py":
                tree = ast.parse(content)
                findings.extend(self._scan_python(path, tree, content))
        except SyntaxError:
            findings.append({
                "file": str(path), "line": 0, "severity": "high",
                "category": "syntax", "description": "File has syntax errors"
            })
        findings.extend(self._scan_generic(path, content))
        return findings

    def _scan_python(self, path: Path, tree: ast.AST, content: str) -> list[dict]:
        findings = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if len(node.body) > 50:
                    findings.append({
                        "file": str(path), "line": node.lineno,
                        "severity": "medium", "category": "code_smell",
                        "description": f"Long method '{node.name}' ({len(node.body)} lines)",
                        "suggestion": "Extract into smaller focused functions"
                    })
                if len(node.args.args) > 5:
                    findings.append({
                        "file": str(path), "line": node.lineno,
                        "severity": "low", "category": "code_smell",
                        "description": f"Too many parameters in '{node.name}' ({len(node.args.args)})",
                        "suggestion": "Use a data class or config object"
                    })
            elif isinstance(node, ast.ClassDef):
                if len(node.body) > 100:
                    findings.append({
                        "file": str(path), "line": node.lineno,
                        "severity": "high", "category": "anti_pattern",
                        "description": f"Large class '{node.name}' ({len(node.body)} members)",
                        "suggestion": "Split by responsibility (Single Responsibility Principle)"
                    })
            elif isinstance(node, ast.ExceptHandler) and node.type is None:
                findings.append({
                    "file": str(path), "line": node.lineno,
                    "severity": "high", "category": "anti_pattern",
                    "description": "Bare except clause - catches all exceptions silently",
                    "suggestion": "Catch specific exception types only"
                })
        return findings

    def _scan_generic(self, path: Path, content: str) -> list[dict]:
        findings = []
        sensitive_patterns = [
            ("password", "hardcoded_secret", "high", "Possible hardcoded password"),
            ("api_key", "hardcoded_secret", "high", "Possible hardcoded API key"),
            ("secret", "hardcoded_secret", "high", "Possible hardcoded secret"),
            ("TODO", "debt_marker", "low", "TODO comment - potential tech debt"),
            ("FIXME", "debt_marker", "medium", "FIXME comment - known issue needs attention"),
            ("HACK", "debt_marker", "high", "HACK comment - workaround that needs proper fix"),
        ]
        for line_no, line in enumerate(content.splitlines(), 1):
            lower = line.lower()
            for pattern, category, severity, desc in sensitive_patterns:
                if pattern.lower() in lower and not line.strip().startswith("#"):
                    if "test" not in str(path).lower() and "mock" not in lower:
                        findings.append({
                            "file": str(path), "line": line_no,
                            "severity": severity, "category": category,
                            "description": desc,
                            "suggestion": "Remove or move to environment/secure storage"
                        })
                        break
        return findings

    def _build_scan_prompt(self, filepath: str, content: str, quick_issues: list[dict]) -> str:
        return f"""Analyze this file for deeper code quality issues:

File: {filepath}
Lines: {len(content.splitlines())}

Quick static scan already found:
{_format_issues(quick_issues)}

File content:
```python
{content[:60000]}
```

Perform a deeper analysis. Identify:
1. Architectural issues not caught by static analysis
2. Hidden coupling or dependency problems
3. Logic bugs or edge cases
4. Missing error handling
5. Performance issues

Output JSON with "deep_findings" array.
"""

    def _generate_suggestions(self, findings: list[dict]) -> list[str]:
        by_severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for f in findings:
            by_severity[f["severity"]] = by_severity.get(f["severity"], 0) + 1

        suggestions = []
        if by_severity["critical"] > 0:
            suggestions.append(f"CRITICAL: {by_severity['critical']} critical issues need immediate attention")
        if by_severity["high"] > 5:
            suggestions.append(f"High debt: {by_severity['high']} high-severity issues. Schedule refactoring sprint.")
        if by_severity["medium"] > 20:
            suggestions.append(f"Accumulating tech debt: {by_severity['medium']} medium issues. Plan gradual cleanup.")
        return suggestions


def _format_issues(issues: list[dict]) -> str:
    return "\n".join(f"- [{i['severity']}] {i['category']}: {i['description']}" for i in issues)


def _merge_usage(existing: Any, new: Any) -> Any:
    from src.utils.token_tracker import TokenUsage
    if existing is None:
        return new
    if new is None:
        return existing
    return TokenUsage(
        input_tokens=existing.input_tokens + new.input_tokens,
        output_tokens=existing.output_tokens + new.output_tokens,
        cache_create_tokens=existing.cache_create_tokens + new.cache_create_tokens,
        cache_read_tokens=existing.cache_read_tokens + new.cache_read_tokens,
        model=existing.model or new.model,
    )


def config_model(agent: str) -> str:
    from src.utils.config import config
    mapping = {"scanner": config.llm.scanner_model, "analyzer": config.llm.analyzer_model}
    return mapping.get(agent, config.llm.model)
