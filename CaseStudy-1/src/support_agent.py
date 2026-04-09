from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from .config import Settings
from .knowledge_base import LocalKnowledgeBase
from .order_service import OrderService
from .schemas import (
    ChatRequest,
    ChatResponse,
    EscalationStatus,
    IntentAnalysis,
    KnowledgeSource,
    OrderRecord,
    WorkflowStatus,
)


ORDER_ID_PATTERN = re.compile(r"\bORD-\d+\b", re.IGNORECASE)
INTENT_OPTIONS = {
    "order_tracking",
    "return_request",
    "refund_request",
    "human_handoff",
    "general_faq",
}


class SupportAgent:
    def __init__(
        self,
        settings: Settings,
        knowledge_base: LocalKnowledgeBase,
        order_service: OrderService,
    ) -> None:
        self.settings = settings
        self.knowledge_base = knowledge_base
        self.order_service = order_service
        self.chat_model = ChatOllama(
            model=settings.chat_model,
            base_url=settings.ollama_base_url,
            temperature=0.2,
        )

    def handle_message(self, request: ChatRequest) -> ChatResponse:
        analysis = self._analyze_intent(request.message, request.order_id)
        order = self._resolve_order(request, analysis)
        sources, retrieval_mode = self.knowledge_base.retrieve(
            request.message,
            self.settings.retrieval_top_k,
        )
        workflow = self._run_workflow(analysis, request, order)
        escalation = self._build_escalation(analysis, request.message, order, workflow)
        reply = self._generate_reply(
            request.message,
            analysis,
            order,
            workflow,
            escalation,
            sources,
        )

        return ChatResponse(
            intent=analysis.intent,
            reply=reply,
            order=order,
            workflow=workflow,
            escalation=escalation,
            sources=sources,
            retrieval_mode=retrieval_mode,
        )

    def _resolve_order(
        self,
        request: ChatRequest,
        analysis: IntentAnalysis,
    ) -> OrderRecord | None:
        explicit_order_id = request.order_id or analysis.detected_order_id
        order = self.order_service.get_order(explicit_order_id)
        if order is not None:
            return order

        if (
            analysis.intent in {"order_tracking", "refund_request"}
            and analysis.requires_order_lookup
            and request.customer_id
        ):
            return self.order_service.get_latest_order_for_customer(request.customer_id)

        return None

    def _analyze_intent(self, message: str, order_id: str | None) -> IntentAnalysis:
        fallback = self._heuristic_intent(message, order_id)
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "Classify the e-commerce support request. "
                    "Return only valid JSON with the keys "
                    "intent, requires_order_lookup, requires_escalation, sentiment, detected_order_id, reason. "
                    "Valid intent values are order_tracking, return_request, refund_request, human_handoff, general_faq.",
                ),
                (
                    "human",
                    "Customer message: {message}\n"
                    "Provided order ID: {order_id}\n"
                    "If no order ID is present, use null.",
                ),
            ]
        )

        try:
            response = self.chat_model.invoke(
                prompt.format_messages(message=message, order_id=order_id or "null")
            )
            parsed = self._extract_json(response.content)
            analysis = IntentAnalysis.model_validate(parsed)
            if analysis.intent not in INTENT_OPTIONS:
                return fallback
            if fallback.requires_escalation:
                analysis.requires_escalation = True
            if fallback.detected_order_id and not analysis.detected_order_id:
                analysis.detected_order_id = fallback.detected_order_id
            return analysis
        except Exception:
            return fallback

    def _heuristic_intent(self, message: str, order_id: str | None) -> IntentAnalysis:
        lowered = message.lower()
        detected_order_id = order_id or self._extract_order_id(message)

        if any(
            phrase in lowered
            for phrase in (
                "human agent",
                "customer executive",
                "representative",
                "supervisor",
                "complaint",
                "angry",
                "escalate",
                "damaged",
                "wrong item",
                "fraud",
            )
        ):
            return IntentAnalysis(
                intent="human_handoff",
                requires_order_lookup=bool(detected_order_id),
                requires_escalation=True,
                sentiment="frustrated",
                detected_order_id=detected_order_id,
                reason="The customer is asking for a human handoff or describing a sensitive issue.",
            )

        if any(phrase in lowered for phrase in ("return", "exchange", "replace")):
            return IntentAnalysis(
                intent="return_request",
                requires_order_lookup=True,
                requires_escalation=any(term in lowered for term in ("damaged", "wrong item")),
                sentiment="neutral",
                detected_order_id=detected_order_id,
                reason="The customer wants to return or replace an item.",
            )

        if any(phrase in lowered for phrase in ("refund", "money back", "reimburse")):
            return IntentAnalysis(
                intent="refund_request",
                requires_order_lookup=True,
                requires_escalation=False,
                sentiment="neutral",
                detected_order_id=detected_order_id,
                reason="The customer is asking for refund status or refund eligibility.",
            )

        if any(
            phrase in lowered
            for phrase in (
                "where is my order",
                "track",
                "tracking",
                "delivery",
                "arrive",
                "shipment",
                "delayed",
            )
        ):
            return IntentAnalysis(
                intent="order_tracking",
                requires_order_lookup=True,
                requires_escalation=False,
                sentiment="frustrated" if "yesterday" in lowered or "delayed" in lowered else "neutral",
                detected_order_id=detected_order_id,
                reason="The customer is asking about order status or delivery timing.",
            )

        return IntentAnalysis(
            intent="general_faq",
            requires_order_lookup=False,
            requires_escalation=False,
            sentiment="neutral",
            detected_order_id=detected_order_id,
            reason="The message appears to be a general FAQ or policy question.",
        )

    def _run_workflow(
        self,
        analysis: IntentAnalysis,
        request: ChatRequest,
        order: OrderRecord | None,
    ) -> WorkflowStatus:
        if analysis.intent == "return_request":
            lookup_id = request.order_id or analysis.detected_order_id
            return self.order_service.initiate_return(lookup_id, request.message)

        if analysis.intent == "refund_request":
            if order is None:
                return WorkflowStatus(
                    action="collect_order_id",
                    status="needs_input",
                    message="Please share your order ID so I can check the refund status.",
                )
            return WorkflowStatus(
                action="refund_lookup",
                status="completed",
                message=f"Current refund status: {order.refund_status.replace('_', ' ')}.",
            )

        if analysis.intent == "order_tracking":
            if order is None:
                return WorkflowStatus(
                    action="collect_order_id",
                    status="needs_input",
                    message="Please share your order ID so I can check the latest delivery update.",
                )

            if order.shipment_status.lower() == "delayed":
                return WorkflowStatus(
                    action="offer_delivery_updates",
                    status="available",
                    message="The shipment is delayed, and proactive delivery updates can be offered.",
                )

            return WorkflowStatus(
                action="tracking_lookup",
                status="completed",
                message="Latest tracking details retrieved from the order record.",
            )

        if analysis.intent == "human_handoff":
            return WorkflowStatus(
                action="handoff",
                status="queued",
                message="A human support specialist should review this conversation.",
            )

        return WorkflowStatus()

    def _build_escalation(
        self,
        analysis: IntentAnalysis,
        customer_message: str,
        order: OrderRecord | None,
        workflow: WorkflowStatus,
    ) -> EscalationStatus:
        reasons: list[str] = []
        needs_escalation = analysis.requires_escalation

        if analysis.intent == "human_handoff":
            reasons.append("Customer requested human support or described a sensitive issue.")

        if workflow.status == "blocked":
            needs_escalation = True
            reasons.append("Self-serve workflow was blocked.")

        if order and order.shipment_status.lower() in {"exception", "lost"}:
            needs_escalation = True
            reasons.append("Shipment requires manual investigation.")

        if not needs_escalation:
            return EscalationStatus(required=False)

        summary = (
            f"Intent={analysis.intent}; "
            f"Order={order.order_id if order else 'unknown'}; "
            f"Workflow={workflow.status}; "
            f"CustomerMessage={customer_message}"
        )
        return EscalationStatus(
            required=True,
            reason=" ".join(reasons) if reasons else "Escalation recommended.",
            handoff_summary=summary,
        )

    def _generate_reply(
        self,
        customer_message: str,
        analysis: IntentAnalysis,
        order: OrderRecord | None,
        workflow: WorkflowStatus,
        escalation: EscalationStatus,
        sources: list[KnowledgeSource],
    ) -> str:
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are an AI customer support agent for an e-commerce platform. "
                    "Use only the supplied context. "
                    "Never invent order details or policy facts. "
                    "Reply like a live chat agent, not like an email. "
                    "Do not use greetings, sign-offs, placeholders, or quoted strings. "
                    "Keep the reply concise, empathetic, action-oriented, and limited to 2 to 4 sentences. "
                    "If information is missing, ask for it clearly. "
                    "If escalation is required, tell the customer a human agent will continue with the provided context.",
                ),
                (
                    "human",
                    "Customer message:\n{customer_message}\n\n"
                    "Intent analysis:\n{analysis_json}\n\n"
                    "Order context:\n{order_json}\n\n"
                    "Workflow result:\n{workflow_json}\n\n"
                    "Escalation:\n{escalation_json}\n\n"
                    "Retrieved knowledge snippets:\n{sources_text}\n\n"
                    "Write the final customer-facing reply in under 120 words. "
                    "Do not mention internal tools, JSON, or source filenames.",
                ),
            ]
        )

        try:
            response = self.chat_model.invoke(
                prompt.format_messages(
                    customer_message=customer_message,
                    analysis_json=json.dumps(analysis.model_dump(), indent=2),
                    order_json=json.dumps(order.model_dump(), indent=2) if order else "null",
                    workflow_json=json.dumps(workflow.model_dump(), indent=2),
                    escalation_json=json.dumps(escalation.model_dump(), indent=2),
                    sources_text=self._format_sources(sources),
                )
            )
            text = self._clean_reply(response.content)
            if text:
                return text
        except Exception:
            pass

        return self._fallback_reply(analysis, order, workflow, escalation, sources)

    def _fallback_reply(
        self,
        analysis: IntentAnalysis,
        order: OrderRecord | None,
        workflow: WorkflowStatus,
        escalation: EscalationStatus,
        sources: list[KnowledgeSource],
    ) -> str:
        if escalation.required:
            return (
                "I've routed this conversation to a human support specialist and included the order context so you "
                "won't need to repeat yourself. "
                f"{workflow.message or 'They will review the issue and continue from here.'}"
            )

        if analysis.intent == "order_tracking":
            if order is None:
                return "Please share your order ID so I can check the latest delivery update for you."
            if order.shipment_status.lower() == "delayed":
                eta = order.updated_eta or order.expected_delivery or "the next available date"
                return (
                    f"Your order {order.order_id} is currently delayed due to logistics issues and is now expected "
                    f"by {eta}. Would you like to receive delivery updates?"
                )
            return (
                f"Your order {order.order_id} is currently marked as {order.shipment_status.lower()}. "
                f"Carrier: {order.carrier or 'not assigned yet'}."
            )

        if analysis.intent == "return_request":
            if workflow.status == "completed":
                return (
                    f"I've initiated the return for order {order.order_id if order else ''}. "
                    f"Your return reference is {workflow.ticket_id}."
                ).strip()
            return workflow.message or "Please share your order ID so I can start the return."

        if analysis.intent == "refund_request":
            if order is None:
                return "Please share your order ID so I can check the refund status."
            return (
                f"The current refund status for order {order.order_id} is "
                f"{order.refund_status.replace('_', ' ')}."
            )

        if sources:
            return f"Here's the most relevant policy guidance I found: {sources[0].excerpt}"

        return "I can help with order tracking, returns, refunds, and escalation to a human agent."

    def _format_sources(self, sources: list[KnowledgeSource]) -> str:
        if not sources:
            return "No sources retrieved."
        return "\n".join(
            f"- {source.source}: {source.excerpt} (score={source.score})"
            for source in sources
        )

    def _extract_order_id(self, message: str) -> str | None:
        match = ORDER_ID_PATTERN.search(message)
        return match.group(0).upper() if match else None

    def _extract_json(self, content: Any) -> dict[str, Any]:
        text = str(content).strip()
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("JSON object not found in model response.")
        return json.loads(text[start : end + 1])

    def _clean_reply(self, content: Any) -> str:
        text = str(content).strip()
        text = text.removeprefix("```").removesuffix("```").strip()
        if text.startswith('"') and text.endswith('"'):
            text = text[1:-1].strip()
        return text
