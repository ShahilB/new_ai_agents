from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request

from .config import get_settings
from .knowledge_base import LocalKnowledgeBase
from .order_service import OrderService
from .schemas import ChatRequest, ChatResponse, OrderRecord
from .support_agent import SupportAgent


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    knowledge_base = LocalKnowledgeBase(settings)
    order_service = OrderService(settings.orders_path)
    app.state.agent = SupportAgent(settings, knowledge_base, order_service)
    yield


app = FastAPI(
    title="AI Customer Support Agent",
    description=(
        "Local e-commerce support assistant powered by LangChain and Ollama. "
        "Includes FAQ retrieval, order lookups, return initiation, and human escalation."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health(request: Request) -> dict[str, str]:
    agent: SupportAgent = request.app.state.agent
    return {
        "status": "ok",
        "chat_model": agent.settings.chat_model,
        "embedding_model": agent.settings.embedding_model,
    }


@app.get("/orders/{order_id}", response_model=OrderRecord)
def get_order(order_id: str, request: Request) -> OrderRecord:
    agent: SupportAgent = request.app.state.agent
    order = agent.order_service.get_order(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    return order


@app.post("/chat", response_model=ChatResponse)
def chat(request_body: ChatRequest, request: Request) -> ChatResponse:
    agent: SupportAgent = request.app.state.agent
    return agent.handle_message(request_body)
