"""LLM client with Groq, Ollama, and mock providers."""

import json
import logging
import re
from abc import ABC, abstractmethod

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class LLMClient(ABC):
    @abstractmethod
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        pass


class OpenAIClient(LLMClient):
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not configured")

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{settings.openai_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openai_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.4,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


class GroqClient(LLMClient):
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY is not configured")

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.4,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


class OllamaClient(LLMClient):
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "stream": False,
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"]


class MockLLMClient(LLMClient):
    """Deterministic mock LLM for offline testing and demos without API keys."""

    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        prompt_lower = user_prompt.lower()

        if "create an execution plan" in system_prompt.lower() or "execution plan" in prompt_lower:
            return self._mock_plan(user_prompt)
        if "execute this task" in system_prompt.lower():
            return self._mock_task_result(user_prompt)
        if "reflect" in system_prompt.lower() or "quality review" in system_prompt.lower():
            return json.dumps(
                {
                    "passed": True,
                    "issues": [],
                    "suggestions": ["Document structure is clear and complete."],
                }
            )
        if "synthesize" in system_prompt.lower() or "final summary" in system_prompt.lower():
            return (
                "The agent completed all planned steps and generated a structured business "
                "document based on the user request."
            )
        return self._mock_document_content(user_prompt)

    def _mock_plan(self, user_prompt: str) -> str:
        request = user_prompt.split("User request:")[-1].strip() if "User request:" in user_prompt else user_prompt
        request_lower = request.lower()

        if any(word in request_lower for word in ["meeting", "minutes", "standup"]):
            doc_type, title = "meeting_minutes", "Team Standup Meeting Minutes"
            tasks = [
                {"title": "Identify meeting context", "description": "Extract date, attendees, and agenda from request"},
                {"title": "Capture discussion points", "description": "Summarize key topics discussed"},
                {"title": "Record action items", "description": "List owners and deadlines for follow-ups"},
                {"title": "Format meeting minutes", "description": "Structure document with standard sections"},
            ]
        elif any(word in request_lower for word in ["conflict", "ambiguous", "migrate", "legacy"]):
            doc_type, title = "technical_design", "Legacy System Migration Technical Design"
            tasks = [
                {"title": "Resolve conflicting requirements", "description": "Prioritize uptime vs speed-to-market with phased rollout"},
                {"title": "Define assumptions", "description": "Document missing budget, timeline, and team size assumptions"},
                {"title": "Draft migration strategy", "description": "Propose phased migration with rollback plan"},
                {"title": "Assess risks", "description": "Identify technical and operational risks"},
                {"title": "Create implementation roadmap", "description": "Break work into phases with milestones"},
                {"title": "Compile technical design document", "description": "Assemble all sections into final document"},
            ]
            assumptions = [
                "Budget assumed at $250K based on typical mid-size migration projects",
                "Timeline assumed as 6 months with 2-week sprint cycles",
                "Team size assumed as 4 engineers + 1 PM",
                "Zero-downtime requirement prioritized over fast delivery",
            ]
            return json.dumps(
                {
                    "document_type": doc_type,
                    "title": title,
                    "assumptions": assumptions,
                    "tasks": [{"id": i + 1, **task} for i, task in enumerate(tasks)],
                }
            )
        else:
            doc_type, title = "business_proposal", "Q2 Marketing Campaign Proposal"
            tasks = [
                {"title": "Analyze campaign objectives", "description": "Define goals, target audience, and KPIs"},
                {"title": "Research market context", "description": "Gather industry benchmarks and competitor insights"},
                {"title": "Draft budget breakdown", "description": "Allocate spend across channels"},
                {"title": "Create timeline", "description": "Define campaign phases and milestones"},
                {"title": "Compile proposal document", "description": "Assemble all sections into final Word document"},
            ]

        return json.dumps(
            {
                "document_type": doc_type,
                "title": title,
                "assumptions": [],
                "tasks": [{"id": i + 1, **task} for i, task in enumerate(tasks)],
            }
        )

    def _mock_task_result(self, user_prompt: str) -> str:
        task_match = re.search(r"Task:\s*(.+?)(?:\nDescription:|$)", user_prompt, re.DOTALL)
        task_title = task_match.group(1).strip() if task_match else "Task"
        prompt_lower = user_prompt.lower()

        if "meeting" in prompt_lower or "minutes" in prompt_lower or "standup" in prompt_lower:
            sections = [
                {
                    "heading": "Meeting Details",
                    "content": (
                        "Date: July 5, 2026\n"
                        "Attendees: Sarah Chen (PM), James Okonkwo (Eng Lead), Priya Sharma (Design), Alex Rivera (QA)\n"
                        "Facilitator: Sarah Chen"
                    ),
                },
                {
                    "heading": "Discussion Points",
                    "content": (
                        "1. Sprint 14 retrospective highlighted improved velocity (+12%).\n"
                        "2. API latency issue in staging environment under investigation.\n"
                        "3. New onboarding flow designs approved for development."
                    ),
                },
                {
                    "heading": "Action Items",
                    "content": (
                        "1. James to deploy hotfix for staging API by EOD Monday (Owner: James)\n"
                        "2. Priya to share final mockups in Figma by Wednesday (Owner: Priya)\n"
                        "3. Alex to expand regression test suite for onboarding flow (Owner: Alex)"
                    ),
                },
            ]
        elif "migrate" in prompt_lower or "legacy" in prompt_lower or "conflict" in prompt_lower:
            sections = [
                {
                    "heading": "Executive Summary",
                    "content": (
                        "This technical design proposes a phased migration from the legacy monolith "
                        "to a microservices architecture, prioritizing zero-downtime over fast delivery."
                    ),
                },
                {
                    "heading": "Requirements Resolution",
                    "content": (
                        "Conflict: Zero-downtime vs 3-month deadline.\n"
                        "Resolution: Phased migration over 6 months with feature flags and parallel running systems."
                    ),
                },
                {
                    "heading": "Migration Strategy",
                    "content": (
                        "Phase 1 (Weeks 1-8): Extract authentication service, deploy alongside legacy auth.\n"
                        "Phase 2 (Weeks 9-16): Migrate order processing with dual-write pattern.\n"
                        "Phase 3 (Weeks 17-24): Decommission legacy modules, full cutover."
                    ),
                },
                {
                    "heading": "Risk Assessment",
                    "content": (
                        "1. Data consistency during dual-write — mitigated by idempotent event sourcing.\n"
                        "2. Team skill gap on Kubernetes — mitigated by 2-week training sprint.\n"
                        "3. Budget overrun — mitigated by strict phase gates and monthly reviews."
                    ),
                },
                {
                    "heading": "Implementation Roadmap",
                    "content": (
                        "Month 1-2: Infrastructure setup, CI/CD pipeline, auth service extraction.\n"
                        "Month 3-4: Order service migration, integration testing.\n"
                        "Month 5-6: Remaining services, performance tuning, legacy decommission."
                    ),
                },
            ]
        else:
            sections = [
                {
                    "heading": "Campaign Overview",
                    "content": (
                        "Q2 digital marketing campaign targeting mid-market SaaS buyers aged 28-45, "
                        "with a goal of 15% increase in qualified leads."
                    ),
                },
                {
                    "heading": "Budget Breakdown",
                    "content": (
                        "Total Budget: $120,000\n"
                        "1. Paid Search (Google Ads): $45,000 (37.5%)\n"
                        "2. LinkedIn Sponsored Content: $30,000 (25%)\n"
                        "3. Content Marketing & SEO: $25,000 (20.8%)\n"
                        "4. Webinar Series: $12,000 (10%)\n"
                        "5. Analytics & Tools: $8,000 (6.7%)"
                    ),
                },
                {
                    "heading": "Timeline",
                    "content": (
                        "April: Campaign setup, creative development, landing page launch.\n"
                        "May-June: Active campaign, weekly optimization, A/B testing.\n"
                        "July: Campaign wrap-up, performance analysis, recommendations."
                    ),
                },
                {
                    "heading": "Expected KPIs",
                    "content": (
                        "1. 500+ Marketing Qualified Leads (MQLs)\n"
                        "2. Cost per MQL under $240\n"
                        "3. 3.5% landing page conversion rate\n"
                        "4. 25% email open rate on nurture sequences"
                    ),
                },
            ]

        return json.dumps(
            {
                "result": f"Completed: {task_title}. Generated structured content with relevant business details.",
                "sections": sections,
            }
        )

    def _mock_document_content(self, user_prompt: str) -> str:
        return json.dumps(
            {
                "sections": [
                    {
                        "heading": "Executive Summary",
                        "content": (
                            "This document addresses the user request with a structured analysis, "
                            "clear recommendations, and actionable next steps."
                        ),
                    },
                    {
                        "heading": "Background",
                        "content": (
                            "The initiative aligns with organizational goals to improve efficiency, "
                            "reduce operational risk, and deliver measurable business outcomes."
                        ),
                    },
                    {
                        "heading": "Key Findings",
                        "content": (
                            "1. Current processes have optimization opportunities.\n"
                            "2. Stakeholder alignment is critical for success.\n"
                            "3. Phased implementation reduces delivery risk."
                        ),
                    },
                    {
                        "heading": "Recommendations",
                        "content": (
                            "Proceed with a phased approach, establish clear KPIs, and assign "
                            "ownership for each workstream."
                        ),
                    },
                    {
                        "heading": "Next Steps",
                        "content": (
                            "1. Finalize scope and budget approval.\n"
                            "2. Kick off Phase 1 within two weeks.\n"
                            "3. Schedule weekly status reviews."
                        ),
                    },
                ]
            }
        )


def get_llm_client() -> LLMClient:
    provider = settings.llm_provider.lower()
    if provider == "openai":
        return OpenAIClient()
    if provider == "groq":
        return GroqClient()
    if provider == "ollama":
        return OllamaClient()
    return MockLLMClient()
