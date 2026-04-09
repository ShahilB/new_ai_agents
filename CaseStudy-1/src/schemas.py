from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Customer message from chat.")
    customer_id: Optional[str] = Field(
        default=None, description="Optional customer identifier."
    )
    order_id: Optional[str] = Field(default=None, description="Optional order identifier.")


class OrderRecord(BaseModel):
    order_id: str
    customer_id: str
    item_name: str
    order_status: str
    shipment_status: str
    carrier: Optional[str] = None
    tracking_number: Optional[str] = None
    expected_delivery: Optional[str] = None
    updated_eta: Optional[str] = None
    delivered_at: Optional[str] = None
    return_eligible: bool = False
    return_requested: bool = False
    refund_status: str = "not_started"
    last_update: Optional[str] = None
    notes: Optional[str] = None


class KnowledgeSource(BaseModel):
    source: str
    excerpt: str
    score: float


class WorkflowStatus(BaseModel):
    action: str = "none"
    status: str = "not_triggered"
    message: Optional[str] = None
    ticket_id: Optional[str] = None


class EscalationStatus(BaseModel):
    required: bool = False
    reason: Optional[str] = None
    handoff_summary: Optional[str] = None


class IntentAnalysis(BaseModel):
    intent: str = "general_faq"
    requires_order_lookup: bool = False
    requires_escalation: bool = False
    sentiment: str = "neutral"
    detected_order_id: Optional[str] = None
    reason: str = "Fallback intent detection was used."


class ChatResponse(BaseModel):
    intent: str
    reply: str
    order: Optional[OrderRecord] = None
    workflow: WorkflowStatus
    escalation: EscalationStatus
    sources: list[KnowledgeSource] = Field(default_factory=list)
    retrieval_mode: str = "lexical"
