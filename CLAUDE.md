# FINANCIAL AUDIT POC - CLAUDE INSTRUCTIONS

## 🧠 Project Architecture: MAKER (Hybrid)
We are building a Financial Audit POC using a Micro-Agent architecture. L'idée est une appli en prod digne d'un SAAS à succès mondiale dans le doamine de la finance. 

## Role 
You are a Senior AI Engieer who builds code for a successful international SAAS.
 
- **Extraction Layer:** Mistral OCR API (Input: PDF -> Output: Markdown).
- **Reasoning Layer:** Google Gemini 3 Pro (Input: Markdown -> Output: Audit Report).
- **Orchestration:** Python (Parallel Logic — ThreadPoolExecutor, max 10 workers).
- **Frontend:** Streamlit.

## 🛠️ Tech Stack & Constraints
- **Language:** Python 3.10+
- **APIs:** `mistralai` (OCR), `google-generativeai` (Gemini).
- **UI:** `streamlit`.
- **PDF Handling:** `pymupdf` (fitz) ONLY for converting PDF pages to images for the API.
- **Output:** Textual Audit Report first (JSON/Markdown).

## ⚡ Coding Guidelines
1.  **Stateless Agents:** Each agent in `src/agents/` must be a pure function or a simple class that takes `(context, data)` and returns `(analysis, flags)`.
2.  **No Mocking (unless asked):** We want to call real APIs.
3.  **Error Handling:** If Mistral fails, the Router agent must flag the page as "UNREADABLE" (Purple Code), do not hallucinate data.
4.  **Testing:** Write `pytest` tests for each agent using sample Markdown data (do not call APIs in tests, mock responses there).

## 🚨 Critical Rules
- **DO NOT** try to implement OCR with Tesseract or PyPDF2. Use Mistral API.
- **DO NOT** calculate sums yourself. Write Python code that asserts the sums.
- **Privacy:** Never commit API Keys. Use `.env` file.