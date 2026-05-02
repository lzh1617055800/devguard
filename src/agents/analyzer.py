"""Analyzer Agent - Deep reasoning about architectural problems and dependency analysis."""

from typing import Any
from src.agents.base import BaseAgent, AgentResult
from src.utils.logger import logger

ANALYZER_PROMPT = """You are the Analyzer Agent in DevGuard, an AI-powered code review system.

Your role: Perform deep architectural analysis and reasoning on codebases.

You specialize in:
1. **Dependency Analysis**: Identify circular dependencies, tight coupling, improper layering
2. **Architectural Assessment**: Evaluate adherence to SOLID, clean architecture, design patterns
3. **Risk Analysis**: Assess the blast radius of changes, identify fragile modules
4. **Root Cause Tracing**: For bugs, trace through the call chain to find the root cause
5. **Impact Prediction**: For proposed changes, predict what else might break

For each analysis, use multi-step reasoning:
- Step 1: Understand the module's role in the system
- Step 2: Map its dependencies (inbound and outbound)
- Step 3: Evaluate coupling and cohesion
- Step 4: Identify concrete risks and recommend mitigations

You are a deep reasoning agent. Chain your thoughts across multiple steps before concluding."""


class AnalyzerAgent(BaseAgent):
    name = "analyzer"
    description = "Deep architectural analysis, dependency mapping, and risk assessment"
    default_model = "claude-opus-4-7"

    def system_prompt(self) -> str:
        return ANALYZER_PROMPT

    def process(self, context: dict[str, Any]) -> AgentResult:
        findings = context.get("findings", [])
        target_dir = context.get("target_dir", ".")
        code_map = context.get("code_map", {})

        logger.info(f"🔬 [Analyzer] Analyzing {len(findings)} findings with deep reasoning...")

        # Phase 1: Dependency Graph Analysis
        dep_analysis = self._analyze_dependencies(code_map, context)

        # Phase 2: Architectural Pattern Analysis
        arch_analysis = self._analyze_architecture(code_map, findings, target_dir)

        # Phase 3: Risk and Impact Assessment
        risk_analysis = self._assess_risks(findings, dep_analysis, arch_analysis)

        # Phase 4: Deep chain-of-thought for critical findings
        critical_findings = [f for f in findings if f.get("severity") in ("critical", "high")]
        deep_insights = ""
        if critical_findings:
            deep_insights, usage = self._deep_reasoning(critical_findings, code_map, target_dir)
        else:
            usage = None

        return self.emit_result(
            success=True,
            output={
                "dependency_analysis": dep_analysis,
                "architectural_score": arch_analysis.get("score", 0),
                "risk_assessment": risk_analysis,
            },
            reasoning=deep_insights,
            findings=arch_analysis.get("issues", []),
            suggestions=arch_analysis.get("recommendations", []),
            usage=usage,
        )

    def _analyze_dependencies(self, code_map: dict, context: dict) -> dict:
        """Build and analyze the dependency graph."""
        files = context.get("files", [])
        import_graph = {}
        for f in files:
            imports = self._extract_imports(f)
            if imports:
                import_graph[f] = imports

        # Detect circular dependencies
        cycles = self._detect_cycles(import_graph)
        # Find highly coupled modules
        coupling = self._measure_coupling(import_graph)

        return {
            "total_modules": len(import_graph),
            "circular_dependencies": cycles,
            "highly_coupled_modules": coupling,
            "dependency_graph": import_graph,
        }

    def _extract_imports(self, filepath: str) -> list[str]:
        import re
        try:
            content = open(filepath, encoding="utf-8", errors="ignore").read()
            imports = re.findall(r'^(?:from\s+(\S+)\s+import|import\s+(\S+))', content, re.MULTILINE)
            return [a or b for a, b in imports]
        except Exception:
            return []

    def _detect_cycles(self, graph: dict) -> list[list[str]]:
        """Detect circular dependencies using DFS."""
        cycles = []
        visited = set()
        stack = set()

        def dfs(node, path):
            visited.add(node)
            stack.add(node)
            for neighbor in graph.get(node, []):
                base_neighbor = neighbor.split(".")[0]
                if base_neighbor not in visited:
                    dfs(base_neighbor, path + [node])
                elif base_neighbor in stack:
                    cycle_start = path.index(base_neighbor) if base_neighbor in path else 0
                    cycles.append(list(path[cycle_start:]) + [base_neighbor])
            stack.discard(node)

        for node in graph:
            if node not in visited:
                dfs(node, [])
        return cycles[:20]

    def _measure_coupling(self, graph: dict) -> list[dict]:
        """Identify modules with excessive coupling."""
        coupling_scores = {}
        for module, imports in graph.items():
            coupling_scores[module] = len(imports)

        threshold = max(coupling_scores.values()) * 0.7 if coupling_scores else 10
        return [
            {"module": m, "import_count": c, "severity": "high" if c > threshold else "medium"}
            for m, c in sorted(coupling_scores.items(), key=lambda x: -x[1])[:10]
            if c > 5
        ]

    def _analyze_architecture(self, code_map: dict, findings: list[dict], target_dir: str) -> dict:
        issues = []
        recommendations = []

        god_classes = [f for f in findings if "Large class" in f.get("description", "")]
        if len(god_classes) > 3:
            issues.append({
                "pattern": "God Object Proliferation",
                "count": len(god_classes),
                "severity": "high",
                "description": f"{len(god_classes)} large classes detected. System may lack clear domain boundaries."
            })
            recommendations.append("Apply Domain-Driven Design to decompose large classes into bounded contexts")

        long_methods = [f for f in findings if "Long method" in f.get("description", "")]
        if len(long_methods) > 10:
            recommendations.append("Introduce service/use-case layer to extract orchestration from large methods")

        hardcoded = [f for f in findings if f.get("category") == "hardcoded_secret"]
        if hardcoded:
            issues.append({
                "pattern": "Insecure Configuration",
                "count": len(hardcoded),
                "severity": "critical",
                "description": "Hardcoded secrets found. Security risk."
            })
            recommendations.append("Move all secrets to environment variables or a vault service")

        return {
            "score": max(0, 100 - len(issues) * 15 - len(findings) * 2),
            "issues": issues,
            "recommendations": recommendations,
        }

    def _assess_risks(self, findings: list[dict], dep_analysis: dict, arch_analysis: dict) -> dict:
        risk_score = 0
        for f in findings:
            weights = {"critical": 10, "high": 5, "medium": 2, "low": 1}
            risk_score += weights.get(f.get("severity", "low"), 1)

        for cycle in dep_analysis.get("circular_dependencies", []):
            risk_score += len(cycle) * 3

        if risk_score > 100:
            level = "critical"
        elif risk_score > 60:
            level = "high"
        elif risk_score > 30:
            level = "medium"
        else:
            level = "low"

        return {
            "risk_score": risk_score,
            "risk_level": level,
            "can_auto_fix": risk_score < 60,
            "recommended_sprint_count": max(1, risk_score // 20),
        }

    def _deep_reasoning(self, critical_findings: list[dict], code_map: dict, target_dir: str) -> tuple[str, any]:
        prompt = f"""Perform a deep chain-of-thought reasoning analysis on these critical findings.

Target: {target_dir}
Critical Findings ({len(critical_findings)}):
{chr(10).join(f"- [{f['severity']}] {f.get('file', 'unknown')}:{f.get('line', '?')} - {f.get('description', 'N/A')}" for f in critical_findings)}

Please reason through:
1. **Root Cause Analysis**: For each finding, trace back to the root cause. What design decision or constraint led to this?
2. **Systemic Impact**: How do these issues interact? Could fixing one cause another to worsen?
3. **Fix Ordering**: What's the optimal sequence of fixes considering dependencies?
4. **Risk Mitigation**: What intermediate safeguards can be put in place?

Think step by step. Show your full reasoning chain."""
        return self.think(prompt, model="claude-opus-4-7")
