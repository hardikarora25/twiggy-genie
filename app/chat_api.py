"""One persistent conversation per account, with short database transactions."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool

from app import db
from app.auth import ActiveSession, Database, bearer, token_digest
from app.commerce_rules import CommerceError, commerce_now
from app.genie import TURN_TIMEOUT, Message, Turn
from app.models import Cart, CheckoutConfirmation, Conversation, Profile

router = APIRouter(prefix="/api/chat", tags=["Genie"])
Credentials = Annotated[HTTPAuthorizationCredentials, Depends(bearer)]


@router.get("/history")
def history(session: ActiveSession, database: Database, response: Response):
    response.headers["Cache-Control"] = "no-store"
    row = database.get(Conversation, session.user_id)
    pending_id = None
    if row and row.pending:
        valid = database.scalar(
            select(CheckoutConfirmation.digest)
            .join(Cart, Cart.owner_id == CheckoutConfirmation.owner_id)
            .join(Profile, Profile.user_id == CheckoutConfirmation.owner_id)
            .where(
                CheckoutConfirmation.digest == token_digest(row.pending["confirmation_id"]),
                CheckoutConfirmation.owner_id == session.user_id,
                CheckoutConfirmation.cart_revision == Cart.revision,
                CheckoutConfirmation.profile_revision == Profile.checkout_revision,
                CheckoutConfirmation.consumed_at.is_(None),
                CheckoutConfirmation.invalidated_at.is_(None),
                CheckoutConfirmation.expires_at > commerce_now(),
            )
        )
        if valid:
            pending_id = row.pending["preview_id"]
    return {"turns": row.turns if row else [], "limits": row.limits if row else {},
            "pending_preview_id": pending_id}


@router.post("/new")
def new_chat(session: ActiveSession, database: Database, response: Response):
    row = database.get(Conversation, session.user_id, with_for_update=True)
    if row and row.busy_until and row.busy_until > datetime.now(UTC):
        raise CommerceError(409, "conversation_busy", "Wait for the current reply before starting a new chat.")
    if row:
        row.turns = []
        row.limits = {}
        row.pending = None
        database.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"turns": [], "limits": {}, "pending_preview_id": None}


def reserve(request: Message, session: ActiveSession, database: Database, credentials: Credentials):
    owner = session.user_id
    profile = session.user.profile
    context = {key: getattr(profile, key) for key in ("city", "diet", "allergens", "budget_paise")}
    database.execute(insert(Conversation).values(owner_id=owner, turns=[], limits={}).on_conflict_do_nothing())
    row = database.get(Conversation, owner, with_for_update=True)
    now = datetime.now(UTC)
    if row.busy_until and row.busy_until > now:
        raise CommerceError(409, "conversation_busy", "Wait for the current reply before sending another message.")
    lease = row.lease = uuid4()
    row.busy_until = now + timedelta(seconds=TURN_TIMEOUT + 15)
    state = (row.turns, row.limits, row.pending, context)
    row.pending = None  # Any new turn consumes the preceding approval opportunity.
    database.commit()
    return owner, lease, credentials.credentials, request, state


Reserved = Annotated[tuple, Depends(reserve)]


def save(owner, lease, turn):
    with db.session_factory().begin() as database:
        row = database.get(Conversation, owner, with_for_update=True)
        if row is None or row.lease != lease:
            raise CommerceError(409, "turn_expired", "Reload your cart and order history.")
        row.lease = row.busy_until = None
        record = {"message": turn.request.message, "created_at": datetime.now(UTC).isoformat(),
                  "events": turn.events, "limits": turn.limits.model_dump(), "reply": turn.answer["reply"]}
        for key in ("options", "restaurants", "error", "preview"):
            if key in turn.answer:
                record[key] = turn.answer[key]
        if turn.restaurants:
            record["restaurants"] = turn.restaurants
        if "order" in turn.answer:
            record["order_id"] = turn.answer["order"]["id"]
        row.turns = [*row.turns[-49:], record]
        row.pending = turn.pending
        row.limits = turn.limits.model_dump()


async def process(reservation, emit):
    owner, lease, token, request, state = reservation
    turn = Turn(request, *state, emit)
    try:
        await turn.start(token)
    finally:
        if not turn.answer:
            turn.fail("turn_interrupted", "Check your cart and order history.")
        await run_in_threadpool(save, owner, lease, turn)
    return turn.result


@router.post("")
async def chat(reservation: Reserved, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return await process(reservation, lambda *_: None)


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/stream")
async def stream(reservation: Reserved):
    async def events():
        queue = asyncio.Queue()

        async def produce():
            try:
                result = await process(reservation, lambda name, data: queue.put_nowait(sse(name, data)))
                for line in result["reply"].splitlines(keepends=True):
                    queue.put_nowait(sse("delta", {"text": line}))
                queue.put_nowait(sse("done", result))
            except Exception:
                queue.put_nowait(sse("error", {"code": "turn_interrupted", "message": "Reload history."}))
            finally:
                queue.put_nowait(None)

        task = asyncio.create_task(produce())
        try:
            while (event := await queue.get()) is not None:
                yield event
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
