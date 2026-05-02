"""Planner Agent - Creates structured refactoring plans with risk assessment."""

from typing import Any
from src.agents.base import BaseAgent, AgentResult
from src.utils.logger import logger

PLANNER_PROMPT = """You are the Planner Agent in DevGuard, an AI-powered code review system.

Your role: Convert analysis findings into structured, executable refactoring plans.

You create plans that include:
1. **Task Breakdown**: Granular, ordered tasks with clear acceptance criteria
2. **Dependency Ordering**: Tasks ordered by dependency graph (foundation first)
3. **Risk Mitigation**: Each task has a risk score and rollback strategy
4. **Effort Estimation**: Story points or time estimates per task
5. **Validation Gates**: Checkpoints to verify progress before continuing

Your plans must be:
- Executable: each task is small enough to complete in one session
- Ordered: no task depends on a later task
- Safe: each task has a rollback plan
- Measurable: each task has a test to verify success

Output structured JSON with "phases" containing ordered task arrays."""


class PlannerAgent(BaseAgent):
    name = "planner"
    description = "Creates structured, risk-assessed refactoring plans from analysis output"
    default_model = "claude-sonnet-4-6"

    def system_prompt(self) -> str:
        return PLANNER_PROMPT

    def process(self, context: dict[str, Any]) -> AgentResult:
        findings = context.get("findings", [])
        risk_assessment = context.get("risk_assessment", {})
        dep_analysis = context.get("dependency_analysis", {})
        arch_analysis = context.get("architectural_analysis", {})

        logger.info(f"📋 [Planner] Creating refactoring plan for {len(findings)} findings...")

        # Group findings into phases
        phases = self._group_into_phases(findings, risk_assessment, dep_analysis)

        # If there are critical issues, use LLM to create a detailed plan
        critical_count = sum(1 for f in findings if f.get("severity") == "critical")
        high_count = sum(1 for f in findings if f.get("severity") == "high")

        reasoning = ""
        usage = None
        if critical_count > 0 or high_count > 3:
            prompt = self._build_planning_prompt(phases, arch_analysis, risk_assessment)
            reasoning, usage = self.think(prompt)

        return self.emit_result(
            success=True,
            output={
                "phases": phases,
                "total_tasks": sum(len(p["tasks"]) for p in phases),
                "estimated_effort_days": self._estimate_effort(phases),
                "plan": reasoning,
            },
            reasoning=reasoning,
            suggestions=[p["name"] for p in phases],
            usage=usage,
        )

    def _group_into_phases(self, findings: list[dict], risk: dict, deps: dict) -> list[dict]:
        phases = []

        # Phase 1: Security fixes (always first)
        security_findings = [f for f in findings if f.get("category") in ("hardcoded_secret", "sql_injection", "xss")]
        if security_findings:
            phases.append({
                "name": "Phase 1: Security Hardening",
                "priority": "critical",
                "risk_level": "low",
                "tasks": [
                    {
                        "id": f"SEC-{i+1:03d}",
                        "description": f.get("description", ""),
                        "file": f.get("file", ""),
                        "line": f.get("line", 0),
                        "effort_hours": 1,
                        "verification": "Secret removed, env var configured",
                    }
                    for i, f in enumerate(security_findings[:20])
                ],
            })

        # Phase 2: Critical anti-patterns
        critical = [f for f in findings if f.get("severity") == "critical" and f.get("category") != "hardcoded_secret"]
        if critical:
            phases.append({
                "name": "Phase 2: Critical Anti-Pattern Resolution",
                "priority": "high",
                "risk_level": "medium",
                "tasks": [
                    {
                        "id": f"CRIT-{i+1:03d}",
                        "description": f.get("description", ""),
                        "file": f.get("file", ""),
                        "line": f.get("line", 0),
                        "effort_hours": 4,
                        "verification": "Pattern resolved, tests pass, no regression",
                    }
                    for i, f in enumerate(critical[:15])
                ],
            })

        # Phase 3: Architecture improvements
        arch_findings = [f for f in findings if f.get("category") in ("anti_pattern", "architecture")]
        if arch_findings or deps.get("circular_dependencies"):
            tasks = []
            for i, f in enumerate(arch_findings[:10]):
                tasks.append({
                    "id": f"ARCH-{i+1:03d}",
                    "description": f.get("description", ""),
                    "file": f.get("file", ""),
                    "line": f.get("line", 0),
                    "effort_hours": 8,
                    "verification": "Architecture improved, coupling reduced, tests green",
                })
            for i, cycle in enumerate(deps.get("circular_dependencies", [])[:5]):
                tasks.append({
                    "id": f"CYCLE-{i+1:03d}",
                    "description": f"Break circular dependency: {' → '.join(cycle)}",
                    "file": "",
                    "line": 0,
                    "effort_hours": 8,
                    "verification": "Import cycle removed, tests pass",
                })
            if tasks:
                phases.append({
                    "name": "Phase 3: Architecture Improvement",
                    "priority": "medium",
                    "risk_level": "high",
                    "tasks": tasks,
                })

        # Phase 4: Code quality cleanup
        remaining = [f for f in findings if f.get("severity") in ("medium", "low")]
        if remaining:
            phases.append({
                "name": "Phase 4: Code Quality Cleanup",
                "priority": "low",
                "risk_level": "low",
                "tasks": [
                    {
                        "id": f"CLEAN-{i+1:03d}",
                        "description": f.get("description", ""),
                        "file": f.get("file", ""),
                        "line": f.get("line", 0),
                        "effort_hours": 2,
                        "verification": "Code smell resolved, style passes",
                    }
                    for i, f in enumerate(remaining[:30])
                ],
            })

        return phases

    def _build_planning_prompt(self, phases: list[dict], arch: dict, risk: dict) -> str:
        import json
        return f"""Create a detailed, step-by-step refactoring execution plan.

Architecture Score: {arch.get('score', 'N/A')}/100
Risk Level: {risk.get('risk_level', 'unknown')}
Total Tasks: {sum(len(p['tasks']) for p in phases)}

Draft Phases:
{json.dumps(phases, indent=2, ensure_ascii=False)[:30000]}

Please produce:
1. A refined execution order with specific steps
2. For each high-risk task, a rollback plan
3. Critical path analysis — which tasks block others
4. Recommended sprint allocation

Think through dependencies carefully before finalizing the order."""

    def _estimate_effort(self, phases: list[dict]) -> float:
        total_hours = sum(
            task.get("effort_hours", 4)
            for phase in phases
            for task in phase["tasks"]
        )
        return round(total_hours / 8, 1)  # Convert to days
