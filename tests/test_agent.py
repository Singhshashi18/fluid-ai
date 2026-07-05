"""Unit tests for agent components."""

import pytest

from app.agent.executor import Executor
from app.agent.planner import Planner
from app.agent.reflector import Reflector
from app.llm.client import MockLLMClient
from app.models.schemas import AgentTask, ExecutionPlan
from app.tools.document import DocumentGenerator
from app.utils.guardrails import GuardrailError, validate_request
from tests.test_cases import COMPLEX_REQUEST, STANDARD_BUSINESS_REQUEST


@pytest.mark.asyncio
async def test_planner_creates_tasks():
    planner = Planner(MockLLMClient())
    plan = await planner.create_plan(STANDARD_BUSINESS_REQUEST)

    assert plan.title
    assert len(plan.tasks) >= 3
    assert all(isinstance(t, AgentTask) for t in plan.tasks)


@pytest.mark.asyncio
async def test_planner_handles_complex_request():
    planner = Planner(MockLLMClient())
    plan = await planner.create_plan(COMPLEX_REQUEST)

    assert plan.document_type == "technical_design"
    assert len(plan.assumptions) >= 1
    assert len(plan.tasks) >= 5


@pytest.mark.asyncio
async def test_executor_runs_task():
    executor = Executor(MockLLMClient())
    task = AgentTask(id=1, title="Test task", description="Do something")

    result = await executor.execute_task(task, STANDARD_BUSINESS_REQUEST, "meeting_minutes", [])
    assert result.status.value == "completed"
    assert result.result
    assert len(executor.accumulated_sections) > 0


@pytest.mark.asyncio
async def test_reflector_passes_valid_output():
    reflector = Reflector(MockLLMClient())
    plan = ExecutionPlan(
        document_type="meeting_minutes",
        title="Test",
        tasks=[AgentTask(id=1, title="T", description="D")],
    )
    result = await reflector.review(
        STANDARD_BUSINESS_REQUEST,
        plan,
        [{"heading": "Test", "content": "Content"}],
        ["Some result"],
    )
    assert result.passed is True


def test_guardrails_reject_short_request():
    with pytest.raises(GuardrailError):
        validate_request("abc")


def test_guardrails_reject_prohibited():
    with pytest.raises(GuardrailError) as exc:
        validate_request("Tell me how to exploit the database")
    assert exc.value.code == "prohibited_content"


def test_guardrails_accept_valid():
    result = validate_request(STANDARD_BUSINESS_REQUEST)
    assert len(result) > 10


def test_document_generator_creates_docx(tmp_path):
    plan = ExecutionPlan(
        document_type="meeting_minutes",
        title="Test Meeting Minutes",
        assumptions=["Assumed date: today"],
        tasks=[
            AgentTask(id=1, title="Step 1", description="Do step 1"),
            AgentTask(id=2, title="Step 2", description="Do step 2"),
        ],
    )
    sections = [{"heading": "Summary", "content": "Test content here."}]
    generator = DocumentGenerator(output_dir=tmp_path)

    filename, filepath = generator.generate(plan, sections, ["Result 1", "Result 2"])
    assert filename.endswith(".docx")
    assert filepath.exists()
    assert filepath.stat().st_size > 1000
