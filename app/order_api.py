from collections.abc import Callable
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app import orders
from app.auth import ActiveSession, Database
from app.commerce_api import ErrorResponse, Now
from app.commerce_rules import commerce_now

router = APIRouter(prefix="/api", tags=["checkout and orders"], responses={
    401: {"model": ErrorResponse, "description": "Bearer token required"},
    422: {"model": ErrorResponse, "description": "Invalid request or missing confirmation"},
})
NOT_FOUND = {404: {"model": ErrorResponse, "description": "Order or confirmation not found"}}
CONFLICT = {409: {"model": ErrorResponse, "description": "Checkout or order state conflict"}}


def order_clock() -> Callable[[], datetime]:
    return commerce_now


Clock = Annotated[Callable[[], datetime], Depends(order_clock)]


class PlaceOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_id: str | None = Field(default=None, max_length=128)


@router.post("/checkout/preview", responses=CONFLICT)
def preview(
    response: Response, db: Database, session: ActiveSession, clock: Clock, limits: orders.CheckoutLimits | None = None,
) -> orders.Preview:
    result = orders.preview_order(db, session.user_id, limits or orders.CheckoutLimits(), clock)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/orders", status_code=201, responses=NOT_FOUND | CONFLICT | {
    202: {"model": orders.AdditionalApproval, "description": "A separate approval is required"},
    410: {"model": ErrorResponse, "description": "Confirmation expired"},
})
def place(
    response: Response, db: Database, session: ActiveSession, clock: Clock, data: PlaceOrder | None = None,
) -> orders.OrderView | orders.AdditionalApproval:
    result = orders.place_order(db, session.user_id, data.confirmation_id if data else None, clock)
    db.commit()
    if isinstance(result, orders.AdditionalApproval):
        response.status_code = 202
        response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/orders")
def history(
    db: Database, session: ActiveSession, now: Now,
    limit: Annotated[int, Query(ge=1, le=100)] = 25, offset: Annotated[int, Query(ge=0)] = 0,
) -> list[orders.OrderView]:
    return orders.order_history(db, session.user_id, now, limit, offset)


@router.get("/orders/{order_id}", responses=NOT_FOUND)
def track(order_id: UUID, db: Database, session: ActiveSession, now: Now) -> orders.OrderView:
    return orders.track_order(db, session.user_id, order_id, now)


@router.post("/orders/{order_id}/cancel", responses=NOT_FOUND | CONFLICT)
def cancel(order_id: UUID, db: Database, session: ActiveSession, clock: Clock) -> orders.OrderView:
    result = orders.cancel_order(db, session.user_id, order_id, clock)
    db.commit()
    return result
