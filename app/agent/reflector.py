"""Reflection/self-check: validates output quality before finalizing."""

import json
import logging
import re

from app.llm.client import LLMClient
from app.models.schemas import ExecutionPlan, ReflectionResult

logger = logging.getLogger(__name__)

REFLECTOR_SYSTEM = """You are a quality review agent. Review the generated document plan and content
against the original user request.

Return ONLY valid JSON:
{
  "passed": true or false,
  "issues": ["list of problems if any"],
  "suggestions": ["improvement suggestions"]
}

Check for:
- Completeness against user request
- Logical structure
- Missing critical sections
- Unresolved conflicting requirements (should be addressed via assumptions)
- Professional tone

Pass if the document is reasonably complete and usable. Minor gaps are OK if assumptions were made."""


class Reflector:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    async def review(
        self,
        user_request: str,
        plan: ExecutionPlan,
        sections: list[dict],
        task_results: list[str],
    ) -> ReflectionResult:
        sections_preview = json.dumps(sections[:10], indent=2)[:3000]
        results_preview = "\n".join(task_results[-5:])[:2000]

        user_prompt = (
            f"Original request:\n{user_request}\n\n"
            f"Document type: {plan.document_type}\n"
            f"Title: {plan.title}\n"
            f"Assumptions: {json.dumps(plan.assumptions)}\n\n"
            f"Task results:\n{results_preview}\n\n"
            f"Document sections:\n{sections_preview}\n\n"
            f"Perform a quality review."
        )

        raw = await self.llm.complete(REFLECTOR_SYSTEM, user_prompt)
        parsed = self._parse_json(raw)

        return ReflectionResult(
            passed=bool(parsed.get("passed", True)),
            issues=parsed.get("issues", []),
            suggestions=parsed.get("suggestions", []),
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
                try:
                    return json.loads(brace_match.group())
                except json.JSONDecodeError:
                    pass
            return {"passed": True, "issues": [], "suggestions": []}
