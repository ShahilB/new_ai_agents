from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from .schemas import OrderRecord, WorkflowStatus


class OrderService:
    def __init__(self, orders_path: Path) -> None:
        payload = json.loads(orders_path.read_text(encoding="utf-8"))
        self.orders = {
            item["order_id"].upper(): OrderRecord.model_validate(item) for item in payload
        }
        self.return_requests: dict[str, str] = {}

    def get_order(self, order_id: str | None) -> OrderRecord | None:
        if not order_id:
            return None
        return self.orders.get(order_id.upper())

    def get_latest_order_for_customer(self, customer_id: str | None) -> OrderRecord | None:
        if not customer_id:
            return None

        matches = [
            order
            for order in self.orders.values()
            if order.customer_id.lower() == customer_id.lower()
        ]
        matches.sort(key=lambda order: order.last_update or "", reverse=True)
        return matches[0] if matches else None

    def initiate_return(self, order_id: str | None, reason: str) -> WorkflowStatus:
        del reason
        order = self.get_order(order_id)
        if order is None:
            return WorkflowStatus(
                action="collect_order_id",
                status="needs_input",
                message="Please share your order ID so I can start the return.",
            )

        if order.return_requested:
            existing_ticket = self.return_requests.get(order.order_id, "RET-IN-PROGRESS")
            return WorkflowStatus(
                action="return_request",
                status="already_started",
                message="A return has already been initiated for this order.",
                ticket_id=existing_ticket,
            )

        if not order.return_eligible:
            return WorkflowStatus(
                action="return_request",
                status="blocked",
                message=(
                    "This order is not eligible for a self-serve return right now. "
                    "A human agent can review special handling options."
                ),
            )

        ticket_id = f"RET-{uuid4().hex[:8].upper()}"
        self.return_requests[order.order_id] = ticket_id
        order.return_requested = True
        order.refund_status = "pending_after_inspection"

        return WorkflowStatus(
            action="return_request",
            status="completed",
            message=(
                f"Return initiated for {order.item_name}. "
                f"Use the prepaid label sent to the customer email."
            ),
            ticket_id=ticket_id,
        )
