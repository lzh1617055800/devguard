"""Orchestrator - Coordinates the multi-agent pipeline.

5-Agent Pipeline:
  Scanner → Analyzer → Planner → Fixer → Reviewer

With long-chain reasoning at the Analyzer stage.
"""

from pathlib import Path
from typing import Any
from rich.console import Console
from rich.panel import Panel

from src.utils.config import config
from src.utils.logger import setup_logger
from src.utils.token_tracker import TokenTracker
from src.tools.code_parser import find_files, build_code_map
from src.tools.report_gen import generate_markdown_report, generate_json_report

from src.agents.scanner import ScannerAgent
from src.agents.analyzer import AnalyzerAgent
from src.agents.planner import PlannerAgent
from src.agents.fixer import FixerAgent
from src.agents.reviewer import ReviewerAgent

from src.chains.reasoning import ReasoningEngine, ReasoningChain
from src.chains.verification import VerificationChain

console = Console()


class DevGuardOrchestrator:
    """Orchestrates the full 5-agent analysis pipeline with long-chain reasoning."""

    def __init__(self, target_dir: str | Path = "."):
        self.target_dir = Path(target_dir).resolve()
        self.logger = setup_logger("devguard.orchestrator", config.log_dir)
        self.tracker = TokenTracker(
            max_tokens=config.project.max_tokens_per_session,
            log_dir=config.log_dir,
        )

        # Initialize all agents
        self.scanner = ScannerAgent(tracker=self.tracker)
        self.analyzer = AnalyzerAgent(tracker=self.tracker)
        self.planner = PlannerAgent(tracker=self.tracker)
        self.fixer = FixerAgent(tracker=self.tracker)
        self.reviewer = ReviewerAgent(tracker=self.tracker)

        # Reasoning engines
        self.reasoning = ReasoningEngine(self.analyzer)
        self.verification = VerificationChain(self.reviewer)

        self.pipeline_state: dict[str, Any] = {}

    def run(self, mode: str = "full") -> dict:
        """Execute the analysis pipeline.

        Args:
            mode: "full" (scan+analyze+plan+fix+review),
                  "scan" (scan only),
                  "analyze" (scan+analyze),
                  "fix" (full with auto-fix)
        """
        console.print(Panel.fit(
            "[bold cyan]DevGuard[/bold cyan] - AI-Powered Code Review & Technical Debt Management\n"
            f"Target: {self.target_dir}",
            border_style="cyan"
        ))

        files = find_files(str(self.target_dir), config.project.supported_languages)
        self.logger.info(f"Found {len(files)} source files to analyze")

        code_map = build_code_map(files)
        self.logger.info(f"Built code map: {len(code_map)} modules indexed")

        base_context = {
            "target_dir": str(self.target_dir),
            "files": [str(f) for f in files],
            "code_map": code_map,
        }

        # Stage 1: Scan
        console.print("\n[bold]Stage 1/5:[/bold] 🔍 Scanning codebase...")
        scan_result = self.scanner.process({**base_context, "max_files": 200})
        self.pipeline_state["scan"] = scan_result
        self._print_stage_result("Scan", scan_result)

        if mode == "scan":
            return self._finalize(base_context)

        # Stage 2: Analyze with deep reasoning
        console.print("\n[bold]Stage 2/5:[/bold] 🔬 Deep architectural analysis...")
        analyze_context = {
            **base_context,
            "findings": scan_result.findings,
        }
        analyze_result = self.analyzer.process(analyze_context)
        self.pipeline_state["analyze"] = analyze_result
        self._print_stage_result("Analyze", analyze_result)

        if mode == "analyze":
            return self._finalize(base_context)

        # Run long-chain reasoning for critical issues
        critical = [f for f in scan_result.findings if f.get("severity") == "critical"]
        if critical:
            console.print("\n[bold cyan]🧠 Running long-chain reasoning on critical findings...[/bold cyan]")
            chain = ReasoningChain(name="Critical Issue Root Cause Analysis")
            chain.add_step("Identify Dependencies", "What modules and functions are directly affected?")
            chain.add_step("Trace Root Cause", "What design decision or constraint led to these issues?")
            chain.add_step("Assess Systemic Impact", "How do these issues interact across the codebase?")
            chain.add_step("Evaluate Fix Options", "What are the possible fix strategies and their trade-offs?")
            self.reasoning.execute_chain(chain, base_context)
            self.pipeline_state["reasoning_chain"] = chain.to_dict()
            console.print(f"  Reasoning chain: {len(chain.steps)} steps, confidence: {chain.total_confidence:.0%}")

        # Stage 3: Plan
        console.print("\n[bold]Stage 3/5:[/bold] 📋 Creating refactoring plan...")
        plan_context = {
            **base_context,
            "findings": scan_result.findings,
            "risk_assessment": analyze_result.output.get("risk_assessment", {}),
            "dependency_analysis": analyze_result.output.get("dependency_analysis", {}),
            "architectural_analysis": analyze_result.output,
        }
        plan_result = self.planner.process(plan_context)
        self.pipeline_state["plan"] = plan_result
        self._print_stage_result("Plan", plan_result)

        if mode == "plan":
            return self._finalize(base_context)

        # Stage 4: Fix
        console.print("\n[bold]Stage 4/5:[/bold] 🔧 Generating fixes...")
        fix_context = {
            **base_context,
            "findings": scan_result.findings,
            "plan": plan_result.output,
        }
        fix_result = self.fixer.process(fix_context)
        self.pipeline_state["fix"] = fix_result
        self._print_stage_result("Fix", fix_result)

        # Stage 5: Review
        console.print("\n[bold]Stage 5/5:[/bold] ✅ Reviewing and validating...")
        review_context = {
            **base_context,
            "fixes": fix_result.output.get("auto_fixes", []),
        }
        review_result = self.reviewer.process(review_context)
        self.pipeline_state["review"] = review_result
        self._print_stage_result("Review", review_result)

        # Verification chain for each fix
        auto_fixes = fix_result.output.get("auto_fixes", [])
        if auto_fixes:
            verification_results = []
            for fix in auto_fixes[:10]:
                vr = self.verification.verify(fix, review_context)
                verification_results.append(vr)
            self.pipeline_state["verification"] = [
                {"fix": v.fix_id, "passed": v.all_passed, "recommendation": v.recommendation}
                for v in verification_results
            ]

        return self._finalize(base_context)

    def _print_stage_result(self, name: str, result: Any):
        """Print a compact summary of a pipeline stage result."""
        if result.success:
            output_info = ", ".join(
                f"{k}={v}" for k, v in result.output.items()
                if isinstance(v, (int, float, str))
            )
            console.print(f"  ✅ [green]{name} complete[/green] - {output_info}")
        else:
            console.print(f"  ❌ [red]{name} failed[/red] - {result.error}")

        for suggestion in result.suggestions[:3]:
            console.print(f"     💡 {suggestion}")

    def _finalize(self, base_context: dict) -> dict:
        """Generate reports and finalize the pipeline."""
        console.print("\n" + "─" * 60)

        all_findings = self.pipeline_state.get("scan", None)
        findings_list = all_findings.findings if all_findings else []
        plan = self.pipeline_state.get("plan", None)
        plan_output = plan.output if plan else {}
        token_summary = self.tracker.summary()

        # Generate reports
        report_dir = config.log_dir / "reports"
        md_report = generate_markdown_report(
            findings_list, plan_output, token_summary,
            target_dir=str(self.target_dir),
            output_path=report_dir / "analysis_report.md",
        )
        json_report = generate_json_report(
            findings_list, plan_output, token_summary,
            target_dir=str(self.target_dir),
            output_path=report_dir / "analysis_report.json",
        )

        # Save token report
        self.tracker.save_report(report_dir / "token_usage.json")

        # Print summary
        self.tracker.print_summary()

        console.print(f"\n[bold green]Reports saved to:[/bold green] {report_dir}")
        console.print(f"  📄 {report_dir / 'analysis_report.md'}")
        console.print(f"  📊 {report_dir / 'analysis_report.json'}")
        console.print(f"  💰 {report_dir / 'token_usage.json'}")

        return {
            "findings_count": len(findings_list),
            "plan_phases": len(plan_output.get("phases", [])),
            "token_summary": token_summary,
            "pipeline_state": {
                k: {
                    "success": v.success,
                    "output_keys": list(v.output.keys()),
                }
                for k, v in self.pipeline_state.items()
                if hasattr(v, 'success')
            },
        }
