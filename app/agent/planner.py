"""Multi-step planning: agent creates its own execution plan from user request."""

import json
import logging
import re

from app.llm.client import LLMClient
from app.models.schemas import AgentTask, ExecutionPlan

logger = logging.getLogger(__name__)

PLANNER_SYSTEM = """You are an autonomous planning agent. Given a user request, create a detailed
execution plan to produce a professional business Word document.

Return ONLY valid JSON with this structure:
{
  "document_type": "proposal|meeting_minutes|project_plan|business_report|technical_design|sop|product_spec",
  "title": "Document Title",
  "assumptions": ["assumption if info is missing or ambiguous"],
  "tasks": [
    {"id": 1, "title": "Short task title", "description": "What to do in this step"}
  ]
}

Rules:
- Create 4-8 concrete, ordered tasks
- If information is missing or requirements conflict, list reasonable assumptions
- Tasks should be executable steps leading to a polished document
- Do not include markdown or extra text outside the JSON"""


class Planner:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    async def create_plan(self, user_request: str) -> ExecutionPlan:
        user_prompt = f"User request:\n{user_request}\n\nCreate an execution plan."
        raw = await self.llm.complete(PLANNER_SYSTEM, user_prompt)
        plan_data = self._parse_json(raw)

        tasks = [
            AgentTask(
                id=t.get("id", i + 1),
                title=t["title"],
                description=t["description"],
            )
            for i, t in enumerate(plan_data.get("tasks", []))
        ]

        if not tasks:
            raise ValueError("Planner returned an empty task list")

        return ExecutionPlan(
            document_type=plan_data.get("document_type", "business_report"),
            title=plan_data.get("title", "Generated Document"),
            assumptions=plan_data.get("assumptions", []),
            tasks=tasks,
        )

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
                return json.loads(brace_match.group())
            raise ValueError(f"Planner returned invalid JSON: {raw[:200]}")
