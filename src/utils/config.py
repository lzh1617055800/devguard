import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class LLMConfig:
    provider: str = "anthropic"
    model: str = os.getenv("DEFAULT_MODEL", "claude-sonnet-4-6")
    analyzer_model: str = os.getenv("ANALYZER_MODEL", "claude-opus-4-7")
    scanner_model: str = os.getenv("SCANNER_MODEL", "claude-haiku-4-5")
    api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_base_url: str = field(default_factory=lambda: os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    max_tokens: int = 4096
    temperature: float = 0.3


@dataclass
class ProjectConfig:
    root_dir: Path = field(default_factory=Path.cwd)
    target_dirs: list[str] = field(default_factory=lambda: ["src", "lib", "app"])
    exclude_patterns: list[str] = field(default_factory=lambda: [
        "__pycache__", "node_modules", ".git", "venv", ".venv",
        "dist", "build", "*.pyc", "*.pyo"
    ])
    supported_languages: list[str] = field(default_factory=lambda: [
        ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java"
    ])
    max_tokens_per_session: int = int(os.getenv("MAX_TOKENS_PER_SESSION", "5000000"))


@dataclass
class Config:
    llm: LLMConfig = field(default_factory=LLMConfig)
    project: ProjectConfig = field(default_factory=ProjectConfig)
    log_dir: Path = field(default_factory=lambda: Path(os.getenv("LOG_DIR", "./logs")))


config = Config()
