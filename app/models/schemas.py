"""Pydantic schemas for API and agent internals."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentTask(BaseModel):
    id: int
    title: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    result: str | None = None


class ExecutionPlan(BaseModel):
    document_type: str
    title: str
    assumptions: list[str] = Field(default_factory=list)
    tasks: list[AgentTask]


class ReflectionResult(BaseModel):
    passed: bool
    issues: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class AgentRequest(BaseModel):
    request: str = Field(..., min_length=5, max_length=5000)


class AgentResponse(BaseModel):
    request: str
    document_type: str
    title: str
    assumptions: list[str]
    task_list: list[AgentTask]
    summary: str
    document_filename: str
    document_path: str
    reflection: ReflectionResult | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
