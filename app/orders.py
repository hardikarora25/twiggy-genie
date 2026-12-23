import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.auth import Diet, Label, token_digest, token_format
from app.cart import CartTotals, LineView, calculate_totals, get_items, validate_increase
from app.commerce_rules import (
    CommerceError, ETAOrigin, commerce_now, delivery_origin, exclusions,
    respects_allergens, respects_diet, travel_minutes,
)
from app.models import Cart, CartLine, CheckoutConfirmation, Dish, Order, OrderLine, Profile, Restaurant

APPROVAL_TTL = timedelta(minutes=5)
HIGH_VALUE_PAISE = 200_000
ACCEPT_AFTER = timedelta(seconds=30)
PREPARE_AFTER = timedelta(seconds=60)


class CheckoutLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet | None = None
    exclude_allergens: list[Label] = Field(default_factory=list, max_length=100)
    max_total_paise: int | None = Field(default=None, strict=True, ge=0, le=999_999_999_999)
    max_eta_minutes: int | None = Field(default=None, strict=True, ge=0)


class OrderSummary(BaseModel):
    restaurant_id: str
    restaurant_name: str
    city: str
    address: str | None
    lines: list[LineView]
    totals: CartTotals
    eta_minutes: int
    eta_origin: ETAOrigin
    prep_minutes: int


class Preview(BaseModel):
    confirmation_id: str
    expires_at: datetime
    summary: OrderSummary
    requires_second_approval: bool


class AdditionalApproval(Preview):
    status: Literal["additional_confirmation_required"] = "additional_confirmation_required"


class OrderView(BaseModel):
    id: UUID
    restaurant_id: str
    total_paise: int
    created_at: datetime
    cancelled_at: datetime | None
    status: str
    summary: OrderSummary | None


def get_checkout_profile(db: Session, owner_id: UUID) -> Profile:
    profile = db.get(Profile, owner_id, with_for_update=True, populate_existing=True)
    if profile is None:
        raise CommerceError(404, "profile_not_found", "Delivery profile not found.")
    return profile


def require_cart(cart: Cart | None) -> Cart:
    if cart is None:
        raise CommerceError(409, "empty_cart", "Add items to your cart before checkout.")
    return cart


def checkout_items(db: Session, owner_id: UUID) -> list[tuple[Dish, int]]:
    items = get_items(db, owner_id)
    if not items:
        raise CommerceError(409, "empty_cart", "Add items to your cart before checkout.")
    restaurant_ids = {dish.restaurant_id for dish, _ in items}
    # Match the seed's lock order. Keep catalogue facts stable through order commit.
    db.scalars(
        select(Restaurant).where(Restaurant.id.in_(restaurant_ids)).order_by(Restaurant.id).with_for_update(read=True)
    ).all()
    db.scalars(
        select(Dish).where(Dish.id.in_([dish.id for dish, _ in items])).order_by(Dish.id).with_for_update(read=True)
    ).all()
    items = get_items(db, owner_id)
    if {dish.restaurant_id for dish, _ in items} != restaurant_ids:
        raise CommerceError(409, "catalogue_changed", "The catalogue changed. Request a fresh preview.")
    return items


def build_summary(
    db: Session, profile: Profile, items: list[tuple[Dish, int]], limits: CheckoutLimits, now: datetime,
) -> OrderSummary:
    validate_increase(profile, items, now)
    excluded = exclusions(limits.exclude_allergens)
    if any(not respects_allergens(dish, excluded) for dish, _ in items):
        raise CommerceError(409, "allergen_conflict", "A cart item conflicts with checkout allergen exclusions.")
    if limits.diet and any(not respects_diet(dish, limits.diet) for dish, _ in items):
        raise CommerceError(409, "diet_conflict", "A cart item conflicts with the checkout diet.")
    totals = calculate_totals(items)
    if limits.max_total_paise is not None and totals.total_paise > limits.max_total_paise:
        raise CommerceError(409, "budget_exceeded", "The cart total exceeds the checkout budget.")
    origin = delivery_origin(db, profile)
    if origin is None:
        raise CommerceError(409, "unserviceable_city", "No delivery origin is available for your city.")
    restaurant = items[0][0].restaurant
    prep = max(dish.prep_minutes for dish, _ in items)
    eta = prep + travel_minutes(restaurant, origin)
    if limits.max_eta_minutes is not None and eta > limits.max_eta_minutes:
        raise CommerceError(409, "eta_exceeded", "The estimated delivery time exceeds the checkout limit.")
    return OrderSummary(
        restaurant_id=restaurant.id, restaurant_name=restaurant.name, city=profile.city, address=profile.address,
        lines=[
            LineView(
                dish_id=dish.id, name=dish.name, quantity=quantity, unit_price_paise=dish.price * 100,
                line_total_paise=dish.price * 100 * quantity,
            )
            for dish, quantity in items
        ],
        totals=totals, eta_minutes=eta, eta_origin=origin[2], prep_minutes=prep,
    )


def issue_confirmation(
    db: Session, profile: Profile, cart: Cart, summary: OrderSummary,
    limits: CheckoutLimits, expires_at: datetime, *, stage: int,
) -> Preview:
    token = secrets.token_urlsafe(32)
    db.add(CheckoutConfirmation(
        digest=token_digest(token), owner_id=profile.user_id, cart_revision=cart.revision,
        profile_revision=profile.checkout_revision, summary=summary.model_dump(mode="json"),
        limits=limits.model_dump(mode="json"), stage=stage, expires_at=expires_at,
    ))
    return Preview(
        confirmation_id=token, expires_at=expires_at, summary=summary,
        requires_second_approval=summary.totals.total_paise > HIGH_VALUE_PAISE,
    )


def preview_order(
    db: Session, owner_id: UUID, limits: CheckoutLimits, clock: Callable[[], datetime] = commerce_now,
) -> Preview:
    profile = get_checkout_profile(db, owner_id)
    cart = require_cart(db.get(Cart, owner_id, with_for_update=True, populate_existing=True))
    items = checkout_items(db, owner_id)
    now = clock()
    summary = build_summary(db, profile, items, limits, now)
    db.execute(
        update(CheckoutConfirmation).where(
            CheckoutConfirmation.owner_id == owner_id,
            CheckoutConfirmation.consumed_at.is_(None),
            CheckoutConfirmation.invalidated_at.is_(None),
            CheckoutConfirmation.expires_at > now,
        ).values(invalidated_at=now)
    )
    return issue_confirmation(db, profile, cart, summary, limits, now + APPROVAL_TTL, stage=1)


def get_confirmation(db: Session, owner_id: UUID, token: str | None) -> CheckoutConfirmation:
    if not token:
        raise CommerceError(422, "confirmation_required", "Request a preview and supply its confirmation ID.")
    if token_format.fullmatch(token):
        confirmation = db.scalar(
            select(CheckoutConfirmation).where(
                CheckoutConfirmation.digest == token_digest(token), CheckoutConfirmation.owner_id == owner_id,
            ).with_for_update()
        )
        if confirmation is not None:
            return confirmation
    raise CommerceError(404, "confirmation_not_found", "Confirmation not found. Request a fresh preview.")


def place_order(
    db: Session, owner_id: UUID, token: str | None, clock: Callable[[], datetime] = commerce_now,
) -> OrderView | AdditionalApproval:
    profile = get_checkout_profile(db, owner_id)
    cart = db.get(Cart, owner_id, with_for_update=True, populate_existing=True)
    confirmation = get_confirmation(db, owner_id, token)
    if confirmation.consumed_at is not None:
        raise CommerceError(409, "confirmation_used", "This confirmation was already used. Check your order history.")
    if confirmation.expires_at <= clock():
        raise CommerceError(410, "confirmation_expired", "The confirmation expired. Request a fresh preview.")
    if confirmation.invalidated_at is not None:
        raise CommerceError(409, "confirmation_stale", "A newer preview replaced this confirmation.")
    if cart is None or confirmation.cart_revision != cart.revision:
        raise CommerceError(409, "confirmation_stale", "The cart changed. Request a fresh preview.")
    items = checkout_items(db, owner_id)
    now = clock()
    if confirmation.expires_at <= now:
        raise CommerceError(410, "confirmation_expired", "The confirmation expired. Request a fresh preview.")
    limits = CheckoutLimits.model_validate(confirmation.limits)
    summary = build_summary(db, profile, items, limits, now)
    snapshot = summary.model_dump(mode="json")
    if confirmation.profile_revision != profile.checkout_revision or confirmation.summary != snapshot:
        raise CommerceError(409, "confirmation_stale", "The delivery profile or preview changed. Request a fresh preview.")

    confirmation.consumed_at = now
    if confirmation.stage == 1 and summary.totals.total_paise > HIGH_VALUE_PAISE:
        second = issue_confirmation(db, profile, cart, summary, limits, confirmation.expires_at, stage=2)
        return AdditionalApproval(**second.model_dump())

    order = Order(
        owner_id=owner_id, restaurant_id=summary.restaurant_id, cart_revision=cart.revision,
        total_paise=summary.totals.total_paise, summary=snapshot, created_at=now, status="PLACED",
        lines=[
            OrderLine(dish_id=line.dish_id, dish_name=line.name, quantity=line.quantity,
                      unit_price_paise=line.unit_price_paise)
            for line in summary.lines
        ],
    )
    db.add(order)
    db.execute(delete(CartLine).where(CartLine.owner_id == owner_id))
    cart.revision += 1
    db.flush()
    return order_view(order, now)


def order_view(order: Order, now: datetime) -> OrderView:
    summary = OrderSummary.model_validate(order.summary) if order.summary is not None else None
    status = order.status
    if order.cancelled_at is not None:
        status = "CANCELLED"
    elif summary is not None and status == "PLACED":
        elapsed = now - order.created_at
        out_after = PREPARE_AFTER + timedelta(minutes=summary.prep_minutes)
        delivered_after = out_after + timedelta(minutes=max(1, summary.eta_minutes - summary.prep_minutes))
        if elapsed >= delivered_after:
            status = "DELIVERED"
        elif elapsed >= out_after:
            status = "OUT_FOR_DELIVERY"
        elif elapsed >= PREPARE_AFTER:
            status = "PREPARING"
        elif elapsed >= ACCEPT_AFTER:
            status = "ACCEPTED"
    return OrderView(
        id=order.id, restaurant_id=order.restaurant_id, total_paise=order.total_paise, created_at=order.created_at,
        cancelled_at=order.cancelled_at, status=status, summary=summary,
    )


def owned_order(db: Session, owner_id: UUID, order_id: UUID, *, lock: bool = False) -> Order:
    query = select(Order).where(Order.owner_id == owner_id, Order.id == order_id)
    order = db.scalar(query.with_for_update() if lock else query)
    if order is None:
        raise CommerceError(404, "order_not_found", "Order not found.")
    return order


def track_order(db: Session, owner_id: UUID, order_id: UUID, now: datetime) -> OrderView:
    return order_view(owned_order(db, owner_id, order_id), now)


def order_history(db: Session, owner_id: UUID, now: datetime, limit: int, offset: int) -> list[OrderView]:
    query = select(Order).where(Order.owner_id == owner_id).order_by(Order.created_at.desc(), Order.id.desc())
    return [order_view(order, now) for order in db.scalars(query.limit(limit).offset(offset))]


def cancel_order(
    db: Session, owner_id: UUID, order_id: UUID, clock: Callable[[], datetime] = commerce_now,
) -> OrderView:
    order = owned_order(db, owner_id, order_id, lock=True)
    now = clock()
    view = order_view(order, now)
    if view.status == "CANCELLED":
        return view
    if view.status not in {"PLACED", "ACCEPTED"}:
        raise CommerceError(409, "cancellation_closed", "Orders can only be cancelled before preparation.")
    order.status = "CANCELLED"
    order.cancelled_at = now
    return order_view(order, now)
