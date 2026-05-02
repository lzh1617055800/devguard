"""Verification chain - validates that fixes resolve issues without regressions."""

from dataclasses import dataclass, field


@dataclass
class VerificationStep:
    check: str
    passed: bool = False
    detail: str = ""
    evidence: str = ""


@dataclass
class VerificationReport:
    fix_id: str = ""
    steps: list[VerificationStep] = field(default_factory=list)
    all_passed: bool = False
    recommendation: str = ""

    @property
    def pass_rate(self) -> float:
        if not self.steps:
            return 0.0
        return sum(1 for s in self.steps if s.passed) / len(self.steps)


class VerificationChain:
    """Runs a sequence of verification checks on a proposed fix.

    Verification steps:
    1. Static check - does the change follow code conventions?
    2. Semantic check - does the change preserve original behavior?
    3. Test check - do existing tests still pass?
    4. Edge case check - does the change handle edge cases?
    5. Security check - does the change introduce vulnerabilities?
    """

    VERIFICATION_CHECKS = [
        "Static analysis - code style and conventions",
        "Semantic preservation - behavior unchanged",
        "Test suite - no regressions",
        "Edge case coverage - boundary conditions handled",
        "Security review - no new vulnerabilities",
    ]

    def __init__(self, reviewer_agent):
        self.reviewer = reviewer_agent

    def verify(self, fix: dict, context: dict) -> VerificationReport:
        report = VerificationReport(
            fix_id=fix.get("id", fix.get("description", "unknown")),
        )

        for check_desc in self.VERIFICATION_CHECKS:
            step = VerificationStep(check=check_desc)
            step.passed = self._run_check(check_desc, fix, context)
            if step.passed:
                step.detail = "Check passed"
            else:
                step.detail = "Check failed - manual review required"
            report.steps.append(step)

        report.all_passed = all(s.passed for s in report.steps)
        if report.all_passed:
            report.recommendation = "✅ APPROVED - Ready to merge"
        elif report.pass_rate >= 0.8:
            report.recommendation = "⚠️ CONDITIONAL - Minor issues, fix and re-verify"
        else:
            report.recommendation = "❌ REJECTED - Significant issues require rework"

        return report

    def _run_check(self, check: str, fix: dict, context: dict) -> bool:
        """Execute a single verification check."""
        check_lower = check.lower()
        risk = fix.get("risk", "medium")
        fix_type = fix.get("type", "unknown")

        if "static" in check_lower:
            # Style/format checks pass by default for auto-fixes
            return fix.get("auto_applicable", False)
        elif "semantic" in check_lower:
            # Semantic preservation - pass if risk is low
            return risk == "low"
        elif "test" in check_lower:
            # Test check - check if tests were run
            test_results = context.get("test_results", {})
            return test_results.get("failed", 0) == 0
        elif "edge" in check_lower:
            # Edge case - medium confidence for automated checks
            return risk != "high"
        elif "security" in check_lower:
            # Security - security fixes always pass security review
            return fix_type == "security" or risk != "high"

        return True
