"""FastAPI application."""

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.agent.orchestrator import AgentOrchestrator
from app.config import settings
from app.models.schemas import AgentRequest, AgentResponse
from app.utils.guardrails import GuardrailError

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Autonomous Document Agent",
    description=(
        "An autonomous AI agent that plans, executes, and generates "
        "professional Word documents from natural language requests."
    ),
    version="1.0.0",
)

orchestrator = AgentOrchestrator()


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "llm_provider": settings.llm_provider,
        "output_dir": str(settings.output_dir),
    }


@app.post("/agent", response_model=AgentResponse)
async def run_agent(payload: AgentRequest) -> AgentResponse:
    """
    Accept a natural language request, autonomously plan and execute tasks,
    and return a response with the generated Word document path.
    """
    try:
        result = await orchestrator.run(payload.request)
        logger.info("Agent completed: %s -> %s", payload.request[:50], result.document_filename)
        return result
    except GuardrailError as exc:
        raise HTTPException(status_code=400, detail={"error": exc.code, "message": exc.message})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"error": "processing_error", "message": str(exc)})
    except Exception as exc:
        logger.exception("Agent failed")
        raise HTTPException(status_code=500, detail={"error": "internal_error", "message": str(exc)})


@app.get("/documents/{filename}")
async def download_document(filename: str):
    """Download a generated Word document."""
    filepath = settings.output_dir / filename
    if not filepath.exists() or not filepath.suffix == ".docx":
        raise HTTPException(status_code=404, detail="Document not found")
    return FileResponse(
        path=str(filepath),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
