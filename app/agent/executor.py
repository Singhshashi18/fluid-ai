"""Task executor with tool orchestration."""

import json
import logging
import re

from app.llm.client import LLMClient
from app.models.schemas import AgentTask, TaskStatus

logger = logging.getLogger(__name__)

EXECUTOR_SYSTEM = """You are a task execution agent. Execute the given task step and produce
detailed, professional content suitable for a business document.

Return ONLY valid JSON:
{
  "result": "Detailed output for this task step",
  "sections": [
    {"heading": "Section Name", "content": "Section content with bullet points if needed"}
  ]
}

Be specific, use mock data where appropriate, and maintain professional tone."""


class Executor:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self._accumulated_sections: list[dict] = []

    @property
    def accumulated_sections(self) -> list[dict]:
        return self._accumulated_sections

    def reset(self) -> None:
        self._accumulated_sections = []

    async def execute_task(
        self,
        task: AgentTask,
        user_request: str,
        plan_context: str,
        prior_results: list[str],
    ) -> AgentTask:
        task.status = TaskStatus.IN_PROGRESS

        prior_context = "\n".join(f"- {r}" for r in prior_results[-3:]) if prior_results else "None"
        user_prompt = (
            f"Original user request:\n{user_request}\n\n"
            f"Document context:\n{plan_context}\n\n"
            f"Prior step results:\n{prior_context}\n\n"
            f"Task: {task.title}\nDescription: {task.description}\n\n"
            f"Execute this task now."
        )

        raw = await self.llm.complete(EXECUTOR_SYSTEM, user_prompt)
        parsed = self._parse_json(raw)

        task.result = parsed.get("result", raw)
        sections = parsed.get("sections", [])
        if sections:
            self._accumulated_sections.extend(sections)

        task.status = TaskStatus.COMPLETED
        return task

    def _parse_json(self, raw: str) -> dict:
        cleaned = raw.strip()
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
        if fence_match:
            cleaned = fence_match.group(1).strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            brace_match = re.search(r"\{[\s\S]*\}", cleaned)
            if brace_match:
                try:
                    return json.loads(brace_match.group())
                except json.JSONDecodeError:
                    pass
            return {"result": raw, "sections": []}
