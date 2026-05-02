"""Test execution and validation tools."""

import subprocess
import re
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class TestResult:
    total: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    duration_seconds: float = 0.0
    failures_detail: list[str] = field(default_factory=list)
    output: str = ""


def run_tests(target_dir: str | Path, test_pattern: str = "test_*.py") -> TestResult:
    """Run the project test suite."""
    target = Path(target_dir)
    result = TestResult()

    try:
        proc = subprocess.run(
            ["pytest", "-v", "--tb=short", f"--override-ini=python_files={test_pattern}", str(target)],
            capture_output=True, text=True, timeout=300, cwd=str(target)
        )
        result.output = proc.stdout + "\n" + proc.stderr

        passed_match = re.search(r'(\d+)\s+passed', proc.stdout)
        failed_match = re.search(r'(\d+)\s+failed', proc.stdout)
        error_match = re.search(r'(\d+)\s+errors?', proc.stdout)
        skipped_match = re.search(r'(\d+)\s+skipped', proc.stdout)
        duration_match = re.search(r'in\s+([\d.]+)s', proc.stdout)

        if passed_match:
            result.passed = int(passed_match.group(1))
        if failed_match:
            result.failed = int(failed_match.group(1))
        if error_match:
            result.errors = int(error_match.group(1))
        if skipped_match:
            result.skipped = int(skipped_match.group(1))
        if duration_match:
            result.duration_seconds = float(duration_match.group(1))

        result.total = result.passed + result.failed + result.errors + result.skipped

        # Extract failure details
        failure_blocks = re.findall(r'FAILED\s+(.+?)\n(.+?)(?=\n\n|\Z)', proc.stdout, re.DOTALL)
        result.failures_detail = [f"{f[0]}: {f[1][:200]}" for f in failure_blocks]

    except FileNotFoundError:
        result.errors = -1
        result.failures_detail.append("pytest not found - install with: pip install pytest")
    except subprocess.TimeoutExpired:
        result.errors = -1
        result.failures_detail.append("Tests timed out after 300 seconds")
    except Exception as e:
        result.errors = -1
        result.failures_detail.append(str(e))

    return result


def run_single_test(test_path: str | Path, repo_path: str | Path = ".") -> TestResult:
    """Run a single test file."""
    path = Path(test_path)
    return run_tests(repo_path, test_pattern=path.name)
