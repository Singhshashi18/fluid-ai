# Autonomous Document Agent

A Python autonomous AI agent that accepts natural language requests, creates its own execution plan, executes each step, and produces a polished Microsoft Word (`.docx`) document.

## Quick Start
 
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Add your OPENAI_API_KEY to .env
uvicorn app.main:app --reload --port 8000
pytest -v
```

## OpenAI Setup (for live demo)

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o-mini
```

Tests use `mock`  automatically (no API key needed for `pytest`).

## API

### POST /agent

```json
{"request": "Create meeting minutes for our engineering standup on July 5, 2026."}
```

Returns JSON with `task_list`, `summary`, `assumptions`, `document_filename`, `document_path`.

### GET /documents/{filename}

Download the generated `.docx` file.

## Engineering Improvement: Multi-Step Planning

**What:** The agent uses the LLM to autonomously decompose any user request into a ordered TODO list (4–8 tasks) before executing anything.

**Why chosen:** Business requests are rarely single-step. Planning lets the agent handle ambiguous, multi-step, and conflicting requirements by breaking them into manageable steps and recording assumptions upfront.

**How it improves the agent:**
- Complex requests get a visible execution plan the user can inspect
- Each step runs with context from prior steps
- Missing info is handled via explicit assumptions in the plan, not silent guesses

## Architecture

```
User Request → Planner (creates TODO list) → Executor (runs each step) → Document Generator → JSON Response
```

## Video Demo (8–10 min)

### 1. Live Demo (3–4 min)
```powershell
uvicorn app.main:app --reload --port 8000
python demo.py
```
Show both test cases, the `task_list` in the response, and open the `.docx` from `output/`.

### 2. What You Built (2–3 min)
- FastAPI `POST /agent`
- Planner → Executor → python-docx pipeline
- OpenAI for planning and execution
- JSON response + separate document download

### 3. Debugging Insight (1–2 min)
LLMs return JSON wrapped in markdown code fences → added regex extraction in `planner.py`.

### 4. Tradeoff (1–2 min)
Autonomous planning vs deterministic workflows — chose planning for flexibility on ambiguous requests.

## Test Cases

**Standard:** Meeting minutes for engineering standup (July 5, 2026)

**Complex:** Legacy monolith migration with zero downtime, 3-month deadline, 2 engineers, unknown budget, SOC2 vs minimal infra conflict

Run: `pytest tests/test_api.py -v -k "standard or complex"`
