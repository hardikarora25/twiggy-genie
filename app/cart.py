from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, computed_field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from app.commerce_rules import (
    CommerceError,
    ETAOrigin,
    city_key,
    delivery_origin,
    exclusions,
    is_open,
    respects_allergens,
    respects_diet,
    travel_minutes,
)
from app.models import Cart, CartLine, Dish, Profile

MAX_QUANTITY = 99


class LineView(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price_paise: int
    line_total_paise: int


class CartTotals(BaseModel):
    currency: Literal["INR"] = "INR"
    subtotal_paise: int
    tax_paise: int = 0
    delivery_fee_paise: int = 0
    discount_paise: int = 0

    @computed_field
    @property
    def total_paise(self) -> int:
        return self.subtotal_paise + self.tax_paise + self.delivery_fee_paise - self.discount_paise


class CartView(BaseModel):
    revision: int
    restaurant_id: str | None
    lines: list[LineView]
    totals: CartTotals
    eta_minutes: int | None
    eta_origin: ETAOrigin | None


def calculate_totals(items: list[tuple[Dish, int]]) -> CartTotals:
    subtotal = sum(dish.price * 100 * quantity for dish, quantity in items)
    return CartTotals(subtotal_paise=subtotal)


def get_items(db: Session, owner_id: UUID) -> list[tuple[Dish, int]]:
    rows = db.execute(
        select(Dish, CartLine.quantity)
        .join(CartLine, CartLine.dish_id == Dish.id)
        .where(CartLine.owner_id == owner_id)
        .options(joinedload(Dish.restaurant))
        .order_by(Dish.id)
        .execution_options(populate_existing=True)
    )
    return [(dish, quantity) for dish, quantity in rows]


def cart_view(db: Session, profile: Profile, now: datetime, *, lock: bool = False) -> CartView:
    # A shared lock keeps revision and line reads consistent with cart writers.
    cart = db.get(Cart, profile.user_id, with_for_update={"read": True} if lock else None)
    items = get_items(db, profile.user_id) if cart is not None else []
    restaurant = items[0][0].restaurant if items else None
    if restaurant is not None and any(dish.restaurant_id != restaurant.id for dish, _ in items):
        restaurant = None
    eta = None
    source = None
    if restaurant and city_key(restaurant.city) == city_key(profile.city) and is_open(restaurant, now):
        origin = delivery_origin(db, profile)
        if origin is not None:
            eta = max(dish.prep_minutes for dish, _ in items) + travel_minutes(restaurant, origin)
            source = origin[2]
    return CartView(
        revision=cart.revision if cart else 0,
        restaurant_id=restaurant.id if restaurant else None,
        lines=[
            LineView(
                dish_id=dish.id, name=dish.name, quantity=quantity, unit_price_paise=dish.price * 100,
                line_total_paise=dish.price * 100 * quantity,
            )
            for dish, quantity in items
        ],
        totals=calculate_totals(items),
        eta_minutes=eta,
        eta_origin=source,
    )


def ensure_cart(db: Session, owner_id: UUID) -> Cart:
    db.execute(insert(Cart).values(owner_id=owner_id).on_conflict_do_nothing(index_elements=[Cart.owner_id]))
    return db.scalars(
        select(Cart).where(Cart.owner_id == owner_id).with_for_update().execution_options(populate_existing=True)
    ).one()


def create_cart(db: Session, profile: Profile, now: datetime) -> CartView:
    ensure_cart(db, profile.user_id)
    return cart_view(db, profile, now)


def validate_increase(profile: Profile, items: list[tuple[Dish, int]], now: datetime) -> None:
    if len({dish.restaurant_id for dish, _ in items}) > 1:
        raise CommerceError(409, "mixed_restaurants", "A cart can contain dishes from one restaurant.")
    restaurant = items[0][0].restaurant
    if city_key(profile.city) != city_key(restaurant.city):
        raise CommerceError(409, "outside_delivery_city", "The restaurant is outside your delivery city.")
    if not is_open(restaurant, now):
        raise CommerceError(409, "restaurant_closed", "The restaurant is currently closed.")
    excluded = exclusions(profile.allergens)
    for dish, _ in items:
        if not respects_diet(dish, profile.diet):
            raise CommerceError(409, "diet_conflict", "A cart item conflicts with your dietary profile.")
        if not respects_allergens(dish, excluded):
            raise CommerceError(409, "allergen_conflict", "A cart item conflicts with your allergen exclusions.")
    if calculate_totals(items).total_paise > profile.budget_paise:
        raise CommerceError(409, "budget_exceeded", "The cart total exceeds your profile budget.")


def change_item(
    db: Session,
    owner_id: UUID,
    dish_id: str,
    quantity: int,
    now: datetime,
    *,
    action: Literal["add", "set", "remove"],
) -> CartView:
    profile = db.get(Profile, owner_id, with_for_update=True, populate_existing=True)
    if profile is None:
        raise CommerceError(404, "profile_not_found", "Delivery profile not found.")
    if action == "add":
        cart = ensure_cart(db, owner_id)
    else:
        cart = db.get(Cart, owner_id, with_for_update=True, populate_existing=True)
    line = db.get(CartLine, (owner_id, dish_id)) if cart else None
    if action != "add" and line is None:
        raise CommerceError(404, "cart_item_not_found", "Dish not found in your cart.")
    old_quantity = line.quantity if line else 0
    if action != "remove" and (type(quantity) is not int or not 1 <= quantity <= MAX_QUANTITY):
        raise CommerceError(422, "invalid_quantity", f"Quantity must be an integer from 1 to {MAX_QUANTITY}.")
    if action == "remove":
        next_quantity = 0
    else:
        next_quantity = old_quantity + quantity if action == "add" else quantity
    if next_quantity > MAX_QUANTITY:
        raise CommerceError(422, "invalid_quantity", f"Quantity must be an integer from 1 to {MAX_QUANTITY}.")
    if next_quantity > old_quantity:
        dish = db.get(Dish, dish_id)
        if dish is None:
            raise CommerceError(404, "dish_not_found", "Dish not found.")
        items = [(item, count) for item, count in get_items(db, owner_id) if item.id != dish_id]
        validate_increase(profile, [*items, (dish, next_quantity)], now)
    if action == "remove":
        db.delete(line)
    elif line is None:
        db.add(CartLine(owner_id=owner_id, dish_id=dish_id, quantity=next_quantity))
    elif next_quantity != old_quantity:
        line.quantity = next_quantity
    else:
        return cart_view(db, profile, now)
    cart.revision += 1
    return cart_view(db, profile, now)


def clear_cart(db: Session, profile: Profile, now: datetime) -> CartView:
    cart = db.get(Cart, profile.user_id, with_for_update=True, populate_existing=True)
    if cart is not None:
        result = db.execute(delete(CartLine).where(CartLine.owner_id == profile.user_id))
        if result.rowcount:
            cart.revision += 1
    return cart_view(db, profile, now)
