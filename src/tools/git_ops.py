"""Git integration tools for branch management and PR creation."""

import subprocess
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime


@dataclass
class GitStatus:
    branch: str = ""
    changed_files: list[str] | None = None
    ahead: int = 0
    behind: int = 0
    is_clean: bool = True

    def __post_init__(self):
        if self.changed_files is None:
            self.changed_files = []


def get_status(repo_path: str | Path = ".") -> GitStatus:
    """Get the current git repository status."""
    repo = Path(repo_path)
    status = GitStatus()

    try:
        result = subprocess.run(
            ["git", "branch", "--show-current"],
            capture_output=True, text=True, cwd=str(repo), timeout=10
        )
        status.branch = result.stdout.strip()
    except Exception:
        return status

    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True, text=True, cwd=str(repo), timeout=10
        )
        status.changed_files = [
            line[3:] for line in result.stdout.strip().split("\n") if line
        ]
        status.is_clean = len(status.changed_files) == 0
    except Exception:
        pass

    return status


def create_branch(name: str, repo_path: str | Path = ".") -> bool:
    """Create a new git branch for refactoring work."""
    try:
        subprocess.run(
            ["git", "checkout", "-b", name],
            capture_output=True, text=True, cwd=str(repo_path), timeout=10
        )
        return True
    except Exception:
        return False


def commit_changes(message: str, files: list[str] | None = None, repo_path: str | Path = ".") -> bool:
    """Stage and commit changes."""
    try:
        if files:
            subprocess.run(
                ["git", "add"] + files,
                capture_output=True, text=True, cwd=str(repo_path), timeout=10
            )
        else:
            subprocess.run(
                ["git", "add", "-A"],
                capture_output=True, text=True, cwd=str(repo_path), timeout=10
            )
        subprocess.run(
            ["git", "commit", "-m", message],
            capture_output=True, text=True, cwd=str(repo_path), timeout=10
        )
        return True
    except Exception:
        return False


def get_diff(repo_path: str | Path = ".") -> str:
    """Get the current diff."""
    try:
        result = subprocess.run(
            ["git", "diff", "--stat"],
            capture_output=True, text=True, cwd=str(repo_path), timeout=10
        )
        return result.stdout.strip()
    except Exception:
        return ""


def generate_branch_name(prefix: str = "devguard") -> str:
    """Generate a unique branch name for refactoring work."""
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{prefix}/auto-fix-{timestamp}"
