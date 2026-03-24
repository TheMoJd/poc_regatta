# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Is

Financial Audit POC — a Streamlit app that takes a PDF, runs OCR via Mistral API, then audits the extracted content with 3 parallel Gemini agents (maths, semantic, cross-slide). Target: production-grade SaaS quality for the finance domain.

## Commands

```bash
# Run the Streamlit app
streamlit run src/app.py

# Run all tests (mocked API calls)
pytest

# Run a single test file
pytest tests/test_maths_auditor.py

# Run a single test by name
pytest tests/test_maths_auditor.py -k "test_name"

# Run the CLI extraction demo (not the main app)
python src/main.py

# Install dependencies
pip install -r requirements.txt
```

## Architecture

**Pipeline flow:** PDF → Mistral OCR → Markdown → 3 Gemini agents in parallel → AuditReport → Streamlit UI + annotated PDF export.

### Layers

- **Extraction:** `src/extractors/mistral_client.py` — Mistral OCR API. Converts PDF pages to images via `pymupdf` (fitz), sends to Mistral, returns structured dict with pages/tables/images.
- **Agents** (`src/agents/`): Each agent is a class with a single public method. They call Gemini 2.5 Pro and return structured dataclass results.
  - `maths_auditor.py` — Uses Gemini **code execution** to generate and run Python that verifies table sums. Returns `MathsAuditResult`.
  - `semantic_auditor.py` — Text/number coherence + spelling. Returns `SemanticAuditResult` (JSON structured output).
  - `cross_checker.py` — Cross-page coherence (KPIs, labels, dates). Returns `CrossSlideAuditResult` (Pydantic schema via `response_json_schema`).
- **Orchestrator:** `src/core/orchestrator.py` — Submits all agent calls to a `ThreadPoolExecutor` (max 10 workers), collects results into `AuditReport` dataclass. Also defines the output dataclasses (`Anomaly`, `PageAuditResult`, `AuditReport`).
- **PDF Annotator:** `src/core/pdf_annotator.py` — Highlights anomalies on the original PDF using pymupdf based on `search_terms` in each `Anomaly`.
- **Prompts:** `src/prompts/` — System and user prompt templates for each agent. Imported by agents.
- **UI:** `src/app.py` (main Streamlit page) + `src/pages/` (per-agent detail pages).

### Structured Output Pattern

All agents use Gemini structured output: `response_mime_type="application/json"` + `response_json_schema` (from Pydantic models). The MathsAuditor additionally uses `ToolCodeExecution` for server-side Python execution.

## API Keys

Required in `.env` (never committed):
- `MISTRAL_API_KEY` — for OCR extraction
- `GEMINI_API_KEY` — for all 3 audit agents

## Testing

Tests use `pytest` with mocked Gemini responses (see `tests/conftest.py`). Fixtures are Markdown files in `tests/fixtures/`. The mock factory `build_gemini_response()` replicates Gemini's multi-part response structure (text + executable_code + code_execution_result).

To test against real APIs, use `tests/test_maths_auditor_integration.py` (requires real API keys).

## Deployment

Deployed on Render (free tier) via `render.yaml`. Start command: `streamlit run src/app.py`.

## Critical Rules

- **OCR:** Use Mistral API only. Never Tesseract or PyPDF2.
- **Math verification:** Agents must generate Python code that asserts sums — never calculate sums directly.
- **PDF images:** Use `pymupdf` (fitz) only for converting PDF pages to images.
- **Agents must be stateless:** Pure function or simple class taking `(context, data)` → `(analysis, flags)`.
- **Error handling:** If Mistral fails, flag the page as "UNREADABLE" (Purple Code), do not hallucinate.
