# AI Customer Support Agent for E-Commerce

This project implements **Case Study 1** as a local, free-to-run prototype using **LangChain** and **Ollama**.

It supports:

- FAQ and policy answers with retrieval-augmented generation (RAG)
- Order status lookup from mock order data
- Self-serve return initiation
- Refund status checks
- Escalation to a human agent with context handoff

## Architecture

1. A customer sends a message to the `/chat` endpoint.
2. The agent detects intent and entities.
3. Relevant policy snippets are retrieved from the local knowledge base.
4. Mock order data is fetched when the request is order-specific.
5. The system generates a grounded reply or triggers a simple workflow.
6. Sensitive or blocked cases are escalated with a handoff summary.

## Tech Stack

- `FastAPI` for the local API
- `LangChain` for prompts, message flow, and document processing
- `Ollama` for local LLM inference and local embeddings
- In-memory retrieval over local markdown knowledge base files

## Project Structure

```text
.
|-- data/
|   |-- knowledge_base/
|   |-- orders.json
|-- src/
|   |-- api.py
|   |-- config.py
|   |-- knowledge_base.py
|   |-- order_service.py
|   |-- schemas.py
|   |-- support_agent.py
|-- main.py
|-- requirements.txt
```

## Setup

1. Install Ollama from [https://ollama.com](https://ollama.com).
2. Start Ollama:

```powershell
ollama serve
```

3. Pull the local models:

```powershell
ollama pull llama3.2:latest
ollama pull mxbai-embed-large:latest
```

4. Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

5. Install dependencies:

```powershell
pip install -r requirements.txt
```

6. Copy `.env.example` to `.env` if you want to override model names or retrieval settings.

7. Start the API:

```powershell
uvicorn main:app --reload
```

8. Open the interactive docs:

```text
http://127.0.0.1:8000/docs
```

## Sample Request

```json
POST /chat
{
  "customer_id": "CUST-1001",
  "message": "Where is my order? It was supposed to arrive yesterday."
}
```

Example questions to try:

- `Where is my order? It was supposed to arrive yesterday.`
- `I want to return the item I received.`
- `What is the refund status for ORD-1003?`
- `My order ORD-1004 is still not here and I want a human agent.`

## Notes

- The default configuration expects `llama3.2:latest` for chat and `mxbai-embed-large:latest` for embeddings.
- If Ollama is not reachable, retrieval falls back to lexical matching and response generation falls back to deterministic templates so the demo still runs.
- The order store is mocked in `data/orders.json` for demonstration purposes.
