from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from src.utils.config import config
from src.utils.token_tracker import TokenTracker, TokenUsage
from src.utils.logger import logger

try:
    from anthropic import Anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False
    Anthropic = None


@dataclass
class AgentResult:
    success: bool
    agent_name: str
    output: dict[str, Any] = field(default_factory=dict)
    reasoning: str = ""
    findings: list[dict] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    token_usage: TokenUsage | None = None
    error: str = ""


class BaseAgent(ABC):
    """Base class for all DevGuard agents with LLM integration."""

    name: str = "base"
    description: str = "Base agent"
    default_model: str = "claude-sonnet-4-6"

    def __init__(self, tracker: TokenTracker | None = None):
        self.tracker = tracker
        self.client = Anthropic(api_key=config.llm.api_key) if HAS_ANTHROPIC else None
        self.model = config.llm.model

    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system prompt defining this agent's role and behavior."""
        ...

    @abstractmethod
    def process(self, context: dict[str, Any]) -> AgentResult:
        """Execute this agent's primary task."""
        ...

    def think(self, prompt: str, model: str | None = None) -> tuple[str, TokenUsage]:
        """Send a prompt to the LLM and get a response with extended thinking."""
        if not HAS_ANTHROPIC or self.client is None:
            raise RuntimeError(
                "anthropic SDK not installed. Install with: pip install anthropic"
            )
        model = model or self.model
        logger.info(f"🤔 [{self.name}] Reasoning with {model}...")

        response = self.client.messages.create(
            model=model,
            max_tokens=config.llm.max_tokens,
            system=self.system_prompt(),
            messages=[{"role": "user", "content": prompt}],
        )

        content = ""
        for block in response.content:
            if block.type == "text":
                content += block.text
            elif block.type == "thinking":
                content += f"\n[Thinking]: {block.thinking}\n"

        usage = TokenUsage(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            cache_create_tokens=getattr(response.usage, 'cache_creation_input_tokens', 0),
            cache_read_tokens=getattr(response.usage, 'cache_read_input_tokens', 0),
            model=response.model,
        )

        if self.tracker:
            self.tracker.record(self.name, usage)

        logger.debug(f"[{self.name}] Input: {usage.input_tokens} | Output: {usage.output_tokens}")
        return content, usage

    def emit_result(self, success: bool, output: dict, reasoning: str = "",
                    findings: list[dict] | None = None,
                    suggestions: list[str] | None = None,
                    usage: TokenUsage | None = None,
                    error: str = "") -> AgentResult:
        return AgentResult(
            success=success,
            agent_name=self.name,
            output=output,
            reasoning=reasoning,
            findings=findings or [],
            suggestions=suggestions or [],
            token_usage=usage,
            error=error,
        )
