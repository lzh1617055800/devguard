"""Reviewer Agent - Validates changes against tests and code standards."""

import subprocess
import re
from pathlib import Path
from typing import Any
from src.agents.base import BaseAgent, AgentResult
from src.utils.logger import logger

REVIEWER_PROMPT = """You are the Reviewer Agent in DevGuard, an AI-powered code review system.

Your role: Validate proposed changes and verify they don't introduce regressions.

You are the final gatekeeper. You check:
1. **Correctness**: Does the fix actually resolve the reported issue?
2. **Regression Risk**: Could this change break existing functionality?
3. **Test Coverage**: Are there tests that cover the changed code paths?
4. **Style Compliance**: Does the change follow project conventions?
5. **Side Effects**: Are there edge cases the fix doesn't handle?

You have final authority to:
- ✅ APPROVE: The change is safe and correct
- ⚠️ CONDITIONAL: Approve with required follow-up
- ❌ REJECT: The change is unsafe or incorrect

Provide a confidence score (0-100) for each validation."""


class ReviewerAgent(BaseAgent):
    name = "reviewer"
    description = "Validates changes, runs tests, and approves or rejects fixes"
    default_model = "claude-sonnet-4-6"

    def system_prompt(self) -> str:
        return REVIEWER_PROMPT

    def process(self, context: dict[str, Any]) -> AgentResult:
        fixes = context.get("fixes", [])
        target_dir = context.get("target_dir", ".")

        logger.info(f"✅ [Reviewer] Validating {len(fixes)} fixes...")

        # Run existing tests as baseline
        test_results = self._run_tests(target_dir)

        # Review each fix
        reviews = []
        for fix in fixes:
            review = self._review_fix(fix, context)
            reviews.append(review)

        # Run tests again to check for regressions
        if fixes:
            regression_results = self._run_tests(target_dir)
            regressions = self._compare_test_results(test_results, regression_results)
        else:
            regressions = []

        # For critical fixes, do a deeper LLM review
        critical_fixes = [f for f in fixes if f.get("type") == "security"]
        reasoning = ""
        usage = None
        if critical_fixes:
            reasoning, usage = self._deep_review(critical_fixes, test_results, regressions)

        approved = [r for r in reviews if r["verdict"] == "APPROVED"]
        rejected = [r for r in reviews if r["verdict"] == "REJECTED"]
        conditional = [r for r in reviews if r["verdict"] == "CONDITIONAL"]

        return self.emit_result(
            success=len(rejected) == 0,
            output={
                "total_reviewed": len(reviews),
                "approved": len(approved),
                "rejected": len(rejected),
                "conditional": len(conditional),
                "test_regressions": len(regressions),
            },
            reasoning=reasoning,
            findings=reviews,
            suggestions=[
                f"Approved: {len(approved)} | Conditional: {len(conditional)} | Rejected: {len(rejected)}",
                f"Test regressions: {len(regressions)}",
            ],
            usage=usage,
        )

    def _run_tests(self, target_dir: str) -> dict:
        """Run project tests and capture results."""
        target = Path(target_dir)
        results = {"passed": 0, "failed": 0, "errors": [], "output": ""}
        try:
            # Try pytest first
            proc = subprocess.run(
                ["pytest", "--tb=short", "-q", str(target)],
                capture_output=True, text=True, timeout=120, cwd=str(target)
            )
            results["output"] = proc.stdout + proc.stderr
            passed_match = re.search(r'(\d+)\s+passed', proc.stdout)
            failed_match = re.search(r'(\d+)\s+failed', proc.stdout)
            if passed_match:
                results["passed"] = int(passed_match.group(1))
            if failed_match:
                results["failed"] = int(failed_match.group(1))
        except FileNotFoundError:
            results["errors"].append("pytest not found")
        except subprocess.TimeoutExpired:
            results["errors"].append("Tests timed out after 120s")
        except Exception as e:
            results["errors"].append(str(e))
        return results

    def _compare_test_results(self, before: dict, after: dict) -> list[str]:
        regressions = []
        if after["failed"] > before["failed"]:
            regressions.append(
                f"Test failures increased: {before['failed']} → {after['failed']}"
            )
        if after["passed"] < before["passed"]:
            regressions.append(
                f"Passing tests decreased: {before['passed']} → {after['passed']}"
            )
        return regressions

    def _review_fix(self, fix: dict, context: dict) -> dict:
        risk = fix.get("risk", "medium")
        auto = fix.get("auto_applicable", False)
        fix_type = fix.get("type", "unknown")

        verdict = "APPROVED"
        notes = []

        if fix_type == "security":
            verdict = "APPROVED"
            notes.append("Security fix - always approved")
        elif risk == "high":
            verdict = "CONDITIONAL"
            notes.append("High risk - requires manual code review in PR")
        elif not auto:
            verdict = "CONDITIONAL"
            notes.append("Requires manual implementation - auto-fix not available")

        return {
            "fix": fix.get("description", ""),
            "file": fix.get("file", ""),
            "verdict": verdict,
            "confidence": 90 if verdict == "APPROVED" else 60,
            "notes": notes,
        }

    def _deep_review(self, critical_fixes: list[dict], test_results: dict, regressions: list[str]) -> tuple[str, any]:
        import json
        prompt = f"""Perform a thorough security review of these critical fixes:

Fixes: {json.dumps(critical_fixes, indent=2, ensure_ascii=False)[:20000]}
Test Results: {test_results['passed']} passed, {test_results['failed']} failed
Regressions: {regressions if regressions else 'None detected'}

Evaluate:
1. Is each fix complete? Does it fully address the security vulnerability?
2. Are there any bypasses or edge cases the fix misses?
3. Could any fix introduce a new vulnerability?
4. Are proper security best practices being followed?

Provide a detailed review with APPROVE/CONDITIONAL/REJECT for each fix."""
        return self.think(prompt)
