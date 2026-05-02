"""Long-chain reasoning engine for complex code analysis.

This module implements multi-step reasoning chains where each step
builds on the output of previous steps, enabling deep analysis that
single-pass LLM calls cannot achieve.
"""

from typing import Any
from dataclasses import dataclass, field


@dataclass
class ReasoningStep:
    """A single step in a reasoning chain."""
    step_id: int
    name: str
    question: str
    answer: str = ""
    confidence: float = 0.0
    sources: list[str] = field(default_factory=list)


@dataclass
class ReasoningChain:
    """A complete multi-step reasoning process."""
    name: str
    steps: list[ReasoningStep] = field(default_factory=list)
    conclusion: str = ""
    total_confidence: float = 0.0

    def add_step(self, name: str, question: str) -> ReasoningStep:
        step = ReasoningStep(
            step_id=len(self.steps) + 1,
            name=name,
            question=question,
        )
        self.steps.append(step)
        return step

    def finalize(self, conclusion: str, confidence: float):
        self.conclusion = conclusion
        self.total_confidence = confidence

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "steps": [
                {
                    "id": s.step_id,
                    "name": s.name,
                    "question": s.question,
                    "answer": s.answer[:500] if s.answer else "",
                    "confidence": s.confidence,
                    "sources": s.sources,
                }
                for s in self.steps
            ],
            "conclusion": self.conclusion,
            "total_confidence": self.total_confidence,
        }


class ReasoningEngine:
    """Executes multi-step reasoning chains for code analysis.

    This enables deep code analysis that goes beyond what a single
    LLM call can do by breaking complex questions into a sequence
    of interdependent steps.
    """

    def __init__(self, agent):
        self.agent = agent

    def execute_chain(self, chain: ReasoningChain, context: dict) -> ReasoningChain:
        """Execute all steps in a reasoning chain sequentially."""
        accumulated_context = dict(context)

        for step in chain.steps:
            prompt = self._build_step_prompt(step, accumulated_context, chain)
            answer, usage = self.agent.think(prompt)
            step.answer = answer
            step.confidence = self._estimate_confidence(answer)
            accumulated_context[f"step_{step.step_id}_result"] = answer

        conclusion_prompt = self._build_conclusion_prompt(chain, accumulated_context)
        conclusion, _ = self.agent.think(conclusion_prompt)
        conf = self._estimate_confidence(conclusion)
        chain.finalize(conclusion, conf)

        return chain

    def _build_step_prompt(self, step: ReasoningStep, context: dict, chain: ReasoningChain) -> str:
        previous = ""
        for s in chain.steps:
            if s.step_id < step.step_id and s.answer:
                prev_short = s.answer[:1000] + "..." if len(s.answer) > 1000 else s.answer
                previous += f"\nStep {s.step_id} ({s.name}): {prev_short}\n"

        return f"""You are performing step {step.step_id} of a {len(chain.steps)}-step reasoning chain: "{chain.name}"

Current step: **{step.name}**
Question to answer: {step.question}

Previous reasoning:
{previous if previous else '(This is the first step - no previous context)'}

Context:
- Target: {context.get('target_dir', 'unknown')}
- Available info: {list(context.keys())}

Focus ONLY on answering the current question. Build on previous steps' findings.
Provide your reasoning step by step, then state your answer clearly."""

    def _build_conclusion_prompt(self, chain: ReasoningChain, context: dict) -> str:
        steps_text = ""
        for s in chain.steps:
            answer_short = s.answer[:800] + "..." if len(s.answer) > 800 else s.answer
            steps_text += f"\n### Step {s.step_id}: {s.name} (confidence: {s.confidence:.0%})\n{answer_short}\n"

        return f"""Synthesize the following reasoning chain into a final conclusion:

Chain: {chain.name}
{steps_text}

Based on ALL steps above, provide:
1. A clear, concise conclusion
2. Your confidence level (0-100)
3. Key evidence supporting the conclusion
4. Any remaining uncertainties or areas needing more investigation"""

    def _estimate_confidence(self, text: str) -> float:
        """Estimate confidence from response text."""
        low_markers = ["uncertain", "unclear", "maybe", "possibly", "might", "could be", "hard to say"]
        high_markers = ["clearly", "definitely", "certainly", "confident", "obviously"]

        text_lower = text.lower()
        low_count = sum(1 for m in low_markers if m in text_lower)
        high_count = sum(1 for m in high_markers if m in text_lower)

        base = 0.7
        base -= low_count * 0.1
        base += high_count * 0.05
        return max(0.3, min(0.95, base))
