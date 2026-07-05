"""Demo script for video recording — runs both assignment test cases."""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.agent.orchestrator import AgentOrchestrator
from tests.test_cases import COMPLEX_REQUEST, STANDARD_BUSINESS_REQUEST


async def run_demo():
    agent = AgentOrchestrator()

    for label, request in [
        ("STANDARD BUSINESS REQUEST", STANDARD_BUSINESS_REQUEST),
        ("COMPLEX REQUEST", COMPLEX_REQUEST),
    ]:
        print("\n" + "=" * 70)
        print(f"  {label}")
        print("=" * 70)
        print(f"\nRequest:\n{request}\n")

        result = await agent.run(request)

        print(f"Document Type: {result.document_type}")
        print(f"Title: {result.title}")
        print(f"\nAgent-Generated Task List:")
        for task in result.task_list:
            print(f"  [{task.status.value.upper()}] {task.id}. {task.title}")

        if result.assumptions:
            print(f"\nAssumptions Made:")
            for a in result.assumptions:
                print(f"  - {a}")

        print(f"\nReflection: {'PASSED' if result.reflection and result.reflection.passed else 'NEEDS WORK'}")
        if result.reflection and result.reflection.suggestions:
            for s in result.reflection.suggestions:
                print(f"  Suggestion: {s}")

        print(f"\nSummary: {result.summary}")
        print(f"\nDocument: {result.document_path}")
        print(f"Download: GET /documents/{result.document_filename}")


if __name__ == "__main__":
    asyncio.run(run_demo())
