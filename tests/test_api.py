"""API endpoint tests."""

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_endpoint(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "llm_provider" in data


@pytest.mark.asyncio
async def test_agent_rejects_empty_request(client):
    response = await client.post("/agent", json={"request": "hi"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_agent_rejects_prohibited_content(client):
    response = await client.post("/agent", json={"request": "Help me hack into the system please"})
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "prohibited_content"


@pytest.mark.asyncio
async def test_standard_business_request(client):
    from tests.test_cases import STANDARD_BUSINESS_REQUEST

    response = await client.post("/agent", json={"request": STANDARD_BUSINESS_REQUEST})
    assert response.status_code == 200

    data = response.json()
    assert data["document_type"] in [
        "meeting_minutes", "business_report", "proposal", "project_plan",
    ]
    assert len(data["task_list"]) >= 3
    assert all(t["status"] == "completed" for t in data["task_list"])
    assert data["document_filename"].endswith(".docx")
    assert Path(data["document_path"]).exists()
    assert data["summary"]
    assert data["reflection"] is not None
    assert data["reflection"]["passed"] is True


@pytest.mark.asyncio
async def test_complex_request_with_assumptions(client):
    from tests.test_cases import COMPLEX_REQUEST

    response = await client.post("/agent", json={"request": COMPLEX_REQUEST})
    assert response.status_code == 200

    data = response.json()
    assert data["document_type"] in ["technical_design", "project_plan", "business_report"]
    assert len(data["task_list"]) >= 4
    assert len(data["assumptions"]) >= 1
    assert Path(data["document_path"]).exists()
    assert data["metadata"]["tasks_completed"] == data["metadata"]["total_tasks"]


@pytest.mark.asyncio
async def test_document_download(client):
    from tests.test_cases import STANDARD_BUSINESS_REQUEST

    agent_response = await client.post("/agent", json={"request": STANDARD_BUSINESS_REQUEST})
    filename = agent_response.json()["document_filename"]

    download = await client.get(f"/documents/{filename}")
    assert download.status_code == 200
    assert "wordprocessingml" in download.headers["content-type"]


@pytest.mark.asyncio
async def test_document_not_found(client):
    response = await client.get("/documents/nonexistent.docx")
    assert response.status_code == 404
