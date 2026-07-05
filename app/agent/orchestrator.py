"""Agent orchestrator: plan -> execute -> reflect -> document with retry & recovery."""

import logging

from app.agent.executor import Executor
from app.agent.planner import Planner
from app.agent.reflector import Reflector
from app.config import settings
from app.llm.client import get_llm_client
from app.models.schemas import AgentResponse, AgentTask, ReflectionResult, TaskStatus
from app.tools.document import DocumentGenerator
from app.utils.guardrails import validate_request

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """
    Autonomous agent workflow:
    1. Validate request (guardrails)
    2. Create multi-step execution plan
    3. Execute each task sequentially with context
    4. Reflect/self-check output quality
    5. Retry failed steps if needed
    6. Generate Word document
    """

    def __init__(self):
        self.llm = get_llm_client()
        self.planner = Planner(self.llm)
        self.executor = Executor(self.llm)
        self.reflector = Reflector(self.llm)
        self.doc_generator = DocumentGenerator()

    async def run(self, raw_request: str) -> AgentResponse:
        user_request = validate_request(raw_request)
        self.executor.reset()

        plan = await self.planner.create_plan(user_request)
        logger.info("Plan created: %s with %d tasks", plan.title, len(plan.tasks))

        prior_results: list[str] = []
        plan_context = f"Type: {plan.document_type}, Title: {plan.title}"

        for task in plan.tasks:
            await self._execute_with_retry(task, user_request, plan_context, prior_results)
            if task.result:
                prior_results.append(f"{task.title}: {task.result}")

        sections = self.executor.accumulated_sections
        if not sections:
            sections = self._fallback_sections(plan, prior_results)

        reflection = await self.reflector.review(user_request, plan, sections, prior_results)

        if not reflection.passed:
            sections = await self._apply_reflection_fixes(
                user_request, plan, sections, reflection, prior_results
            )
            reflection = await self.reflector.review(user_request, plan, sections, prior_results)

        filename, filepath = self.doc_generator.generate(plan, sections, prior_results)
        summary = await self._generate_summary(user_request, plan, prior_results)

        return AgentResponse(
            request=user_request,
            document_type=plan.document_type,
            title=plan.title,
            assumptions=plan.assumptions,
            task_list=plan.tasks,
            summary=summary,
            document_filename=filename,
            document_path=str(filepath),
            reflection=reflection,
            metadata={
                "llm_provider": settings.llm_provider,
                "tasks_completed": sum(1 for t in plan.tasks if t.status == TaskStatus.COMPLETED),
                "total_tasks": len(plan.tasks),
            },
        )

    async def _execute_with_retry(
        self,
        task: AgentTask,
        user_request: str,
        plan_context: str,
        prior_results: list[str],
    ) -> None:
        last_error: Exception | None = None

        for attempt in range(settings.max_retries + 1):
            try:
                await self.executor.execute_task(task, user_request, plan_context, prior_results)
                return
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Task '%s' failed (attempt %d/%d): %s",
                    task.title,
                    attempt + 1,
                    settings.max_retries + 1,
                    exc,
                )
                task.status = TaskStatus.PENDING

        task.status = TaskStatus.FAILED
        task.result = f"Task failed after retries: {last_error}"
        logger.error("Task '%s' permanently failed", task.title)

    async def _apply_reflection_fixes(
        self,
        user_request: str,
        plan,
        sections: list[dict],
        reflection: ReflectionResult,
        prior_results: list[str],
    ) -> list[dict]:
        fix_task = AgentTask(
            id=len(plan.tasks) + 1,
            title="Apply quality improvements",
            description=f"Fix issues: {'; '.join(reflection.issues)}. Suggestions: {'; '.join(reflection.suggestions)}",
        )
        await self._execute_with_retry(fix_task, user_request, plan.title, prior_results)
        plan.tasks.append(fix_task)
        if fix_task.result:
            prior_results.append(f"{fix_task.title}: {fix_task.result}")
        return self.executor.accumulated_sections or sections

    def _fallback_sections(self, plan, prior_results: list[str]) -> list[dict]:
        sections = []
        if plan.assumptions:
            sections.append({
                "heading": "Assumptions",
                "content": "\n".join(f"- {a}" for a in plan.assumptions),
            })
        for i, result in enumerate(prior_results, 1):
            sections.append({"heading": f"Section {i}", "content": result})
        return sections

    async def _generate_summary(self, user_request: str, plan, prior_results: list[str]) -> str:
        system = "You provide a concise final summary of an autonomous agent run. Be professional and brief."
        user_prompt = (
            f"Request: {user_request}\n"
            f"Document: {plan.title} ({plan.document_type})\n"
            f"Tasks completed: {len(plan.tasks)}\n"
            f"Results preview: {' | '.join(prior_results[:3])}\n"
            f"Provide a final summary for the API response."
        )
        return await self.llm.complete(system, user_prompt)
