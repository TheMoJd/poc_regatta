# FINANCIAL AUDIT POC - CLAUDE INSTRUCTIONS

## Project Architecture: MAKER (Hybrid)
We are building a Financial Audit POC using a Micro-Agent architecture. L'idee est une appli en prod digne d'un SAAS a succes mondiale dans le domaine de la finance.

## Role
You are a Senior AI Engineer who builds code for a successful international SAAS.

- **Extraction Layer:** Mistral OCR API (Input: PDF -> Output: Markdown).
- **Reasoning Layer:** Google Gemini 2.5 Pro (Input: Markdown -> Output: Audit Report).
- **Orchestration:** Python (Parallel Logic — ThreadPoolExecutor, max 10 workers).
- **Frontend:** Streamlit.
- **Deployment:** Render (free tier, render.yaml config).

## Agents implemented
- **Agent A (MathsAuditor):** Gemini 2.5 Pro with code execution — generates Python to verify sums. Structured JSON output.
- **Agent B (SemanticAuditor):** Gemini 2.5 Pro — text/number coherence + spelling. Structured JSON output.
- **Agent C (CrossSlideAuditor):** Gemini 2.5 Pro — cross-page coherence (KPIs, labels, dates). Pydantic structured output via `response_json_schema`.

## Tech Stack & Constraints
- **Language:** Python 3.10+
- **APIs:** `mistralai` (OCR), `google-genai` (Gemini).
- **UI:** `streamlit`.
- **PDF Handling:** `pymupdf` (fitz) ONLY for converting PDF pages to images for the API.
- **Output:** Textual Audit Report (JSON/Markdown).
- **Structured Output:** Pydantic models + `response_mime_type="application/json"` + `response_json_schema`.

## Coding Guidelines
1. **Stateless Agents:** Each agent in `src/agents/` must be a pure function or a simple class that takes `(context, data)` and returns `(analysis, flags)`.
2. **No Mocking (unless asked):** We want to call real APIs.
3. **Error Handling:** If Mistral fails, the Router agent must flag the page as "UNREADABLE" (Purple Code), do not hallucinate data.
4. **Testing:** Write `pytest` tests for each agent using sample Markdown data (do not call APIs in tests, mock responses there).

## App Flow
- Single-step: Upload PDF → one click → OCR + Audit (all 3 agents in parallel) → Results displayed.
- Image detection enabled by default in OCR.
- Cross-slide section always visible (shows "no issues" or findings).
- Export: JSON report + OCR Markdown.

## Critical Rules
- **DO NOT** try to implement OCR with Tesseract or PyPDF2. Use Mistral API.
- **DO NOT** calculate sums yourself. Write Python code that asserts the sums.
- **Privacy:** Never commit API Keys. Use `.env` file.
