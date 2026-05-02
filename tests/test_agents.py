"""Tests for DevGuard agents and orchestration."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestScannerAgent:
    def test_static_scan_finds_long_method(self):
        from src.agents.scanner import ScannerAgent
        agent = ScannerAgent()
        content = "def foo():\n" + "    pass\n" * 60
        findings = agent._static_scan(Path("test.py"), content)
        long_method = [f for f in findings if "Long method" in f.get("description", "")]
        assert len(long_method) == 1

    def test_static_scan_finds_hardcoded_password(self):
        from src.agents.scanner import ScannerAgent
        agent = ScannerAgent()
        content = 'PASSWORD = "secret123"'
        findings = agent._static_scan(Path("test.py"), content)
        secrets = [f for f in findings if f.get("category") == "hardcoded_secret"]
        assert len(secrets) >= 1

    def test_static_scan_skips_test_files(self):
        from src.agents.scanner import ScannerAgent
        agent = ScannerAgent()
        content = 'password = "test"'
        findings = agent._static_scan(Path("test_secrets.py"), content)
        secrets = [f for f in findings if f.get("category") == "hardcoded_secret"]
        assert len(secrets) == 0


class TestAnalyzerAgent:
    def test_detect_circular_dependency(self):
        from src.agents.analyzer import AnalyzerAgent
        agent = AnalyzerAgent()
        graph = {
            "a.py": ["b.py"],
            "b.py": ["c.py"],
            "c.py": ["a.py"],
        }
        cycles = agent._detect_cycles(graph)
        assert len(cycles) >= 1

    def test_no_cycles_in_tree(self):
        from src.agents.analyzer import AnalyzerAgent
        agent = AnalyzerAgent()
        graph = {
            "a.py": ["b.py", "c.py"],
            "b.py": ["d.py"],
            "c.py": ["d.py"],
            "d.py": [],
        }
        cycles = agent._detect_cycles(graph)
        assert len(cycles) == 0


class TestPlannerAgent:
    def test_group_security_first(self):
        from src.agents.planner import PlannerAgent
        agent = PlannerAgent()
        findings = [
            {"severity": "medium", "category": "code_smell", "description": "Long method"},
            {"severity": "critical", "category": "hardcoded_secret", "description": "Password in code"},
        ]
        phases = agent._group_into_phases(findings, {"risk_level": "high"}, {})
        assert len(phases) >= 1
        assert "Security" in phases[0]["name"]


class TestTokenTracker:
    def test_record_and_summary(self):
        from src.utils.token_tracker import TokenTracker, TokenUsage
        tracker = TokenTracker(max_tokens=10000)
        tracker.record("scanner", TokenUsage(input_tokens=100, output_tokens=50))
        tracker.record("scanner", TokenUsage(input_tokens=200, output_tokens=75))
        tracker.record("analyzer", TokenUsage(input_tokens=500, output_tokens=300))

        s = tracker.summary()
        assert s["total_input"] == 800
        assert s["total_output"] == 425
        assert s["total_tokens"] == 1225
        assert "scanner" in s["agents"]
        assert "analyzer" in s["agents"]
        assert s["agents"]["scanner"]["calls"] == 2

    def test_budget_tracking(self):
        from src.utils.token_tracker import TokenTracker, TokenUsage
        tracker = TokenTracker(max_tokens=1000)
        tracker.record("test_agent", TokenUsage(input_tokens=400, output_tokens=300))
        assert tracker.budget_used_pct == 70.0
        assert tracker.budget_remaining == 300


class TestReasoningChain:
    def test_chain_creation(self):
        from src.chains.reasoning import ReasoningChain
        chain = ReasoningChain(name="Test Chain")
        chain.add_step("Step 1", "What is the root cause?")
        chain.add_step("Step 2", "What is the impact?")
        assert len(chain.steps) == 2
        assert chain.steps[0].step_id == 1

    def test_chain_serialization(self):
        from src.chains.reasoning import ReasoningChain
        chain = ReasoningChain(name="Test Chain")
        step = chain.add_step("Test", "What?")
        step.answer = "Answer"
        step.confidence = 0.9
        chain.finalize("Conclusion", 0.95)
        d = chain.to_dict()
        assert d["name"] == "Test Chain"
        assert d["total_confidence"] == 0.95
        assert len(d["steps"]) == 1


class TestVerificationChain:
    def test_all_checks_run(self):
        from src.chains.verification import VerificationChain
        chain = VerificationChain(None)  # agent not needed for structure test
        assert len(chain.VERIFICATION_CHECKS) == 5

    def test_verify_low_risk_fix(self):
        from src.chains.verification import VerificationChain
        chain = VerificationChain(None)
        fix = {"id": "test-001", "risk": "low", "type": "refactor", "auto_applicable": True}
        context = {"test_results": {"failed": 0}}
        report = chain.verify(fix, context)

        assert report.pass_rate > 0.5
        assert len(report.steps) == 5


class TestCodeParser:
    def test_find_files(self):
        from src.tools.code_parser import find_files
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "test.py").write_text("print('hello')")
            files = find_files(tmp, [".py"])
            assert len(files) == 1

    def test_parse_file_metrics(self):
        from src.tools.code_parser import parse_file
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write("def foo():\n    pass\n\nclass Bar:\n    def baz(self):\n        return 1\n")
            f.flush()
            metrics = parse_file(f.name)
            Path(f.name).unlink()
            if metrics:
                assert metrics.functions == 2
                assert metrics.classes == 1
                assert metrics.lines == 5
