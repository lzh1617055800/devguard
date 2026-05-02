"""Fixer Agent - Generates specific code changes following best practices."""

from typing import Any
from src.agents.base import BaseAgent, AgentResult
from src.utils.logger import logger

FIXER_PROMPT = """You are the Fixer Agent in DevGuard, an AI-powered code review system.

Your role: Generate precise, safe code changes to fix identified issues.

You follow these principles:
1. **Minimal Change**: Make the smallest change that fixes the issue
2. **Preserve Behavior**: Never change business logic while refactoring
3. **Add Tests**: When fixing a bug, add a regression test
4. **Follow Conventions**: Match the existing code style and patterns
5. **Safe Defaults**: When uncertain, choose the safer approach

For each fix, output:
- The exact old code block
- The exact new code block
- Rationale for the change
- Risk assessment (low/medium/high)
- Suggested test to verify

Output as JSON with a "fixes" array."""


class FixerAgent(BaseAgent):
    name = "fixer"
    description = "Generates precise, minimal code changes for identified issues"
    default_model = "claude-sonnet-4-6"

    def system_prompt(self) -> str:
        return FIXER_PROMPT

    def process(self, context: dict[str, Any]) -> AgentResult:
        findings = context.get("findings", [])
        plan = context.get("plan", {})

        logger.info(f"🔧 [Fixer] Generating fixes for {len(findings)} findings...")

        # Focus on auto-fixable issues first
        auto_fixable = [
            f for f in findings
            if f.get("category") in ("code_smell", "hardcoded_secret", "style")
            and f.get("severity") != "critical"
        ]

        fixes = []
        for finding in auto_fixable[:20]:
            fix = self._generate_static_fix(finding)
            if fix:
                fixes.append(fix)

        # For complex issues, use LLM
        complex_issues = [
            f for f in findings
            if f.get("severity") in ("critical", "high")
            and f.get("category") not in ("hardcoded_secret", "style")
        ]

        reasoning = ""
        usage = None
        if complex_issues:
            prompt = self._build_fix_prompt(complex_issues)
            reasoning, usage = self.think(prompt)

        return self.emit_result(
            success=True,
            output={
                "fixes_generated": len(fixes),
                "auto_fixes": fixes,
                "complex_fixes_count": len(complex_issues),
            },
            reasoning=reasoning,
            suggestions=[f"Generated {len(fixes)} auto-fixes, {len(complex_issues)} need manual review"],
            usage=usage,
        )

    def _generate_static_fix(self, finding: dict) -> dict | None:
        category = finding.get("category", "")
        description = finding.get("description", "")
        filepath = finding.get("file", "")

        if category == "hardcoded_secret":
            return {
                "file": filepath,
                "line": finding.get("line"),
                "type": "security",
                "description": f"Replace hardcoded secret with environment variable",
                "old_pattern": description,
                "new_pattern": "Use os.getenv('VARIABLE_NAME') or config service",
                "risk": "low",
                "auto_applicable": True,
            }

        if "Long method" in description:
            return {
                "file": filepath,
                "line": finding.get("line"),
                "type": "refactor",
                "description": "Extract method - break long function into smaller units",
                "old_pattern": description,
                "new_pattern": "Extract logical blocks into private helper methods",
                "risk": "medium",
                "auto_applicable": False,
            }

        return None

    def _build_fix_prompt(self, issues: list[dict]) -> str:
        import json
        return f"""Generate precise code fixes for these issues:

{json.dumps(issues, indent=2, ensure_ascii=False)[:30000]}

For each issue provide:
1. The exact code block to change
2. The replacement code block
3. Why this fix is correct
4. Risk level
5. A test to verify the fix works
"""
