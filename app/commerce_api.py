from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from app import cart, catalogue
from app.auth import ActiveSession, Database
from app.commerce_rules import commerce_now

Search = Annotated[catalogue.CatalogueFilters, Query()]
Now = Annotated[datetime, Depends(commerce_now)]
SourceID = Annotated[str, Path(min_length=1, max_length=100)]
Quantity = Annotated[int, Field(strict=True, ge=1, le=cart.MAX_QUANTITY)]


class ErrorInfo(BaseModel):
    code: str
    message: str


class InvalidField(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class ErrorResponse(BaseModel):
    error: ErrorInfo
    detail: str | list[InvalidField]


NOT_FOUND = {404: {"model": ErrorResponse, "description": "Restaurant, dish, or cart item not found"}}
CONFLICT = {409: {"model": ErrorResponse, "description": "Cart or delivery rule conflict"}}
router = APIRouter(prefix="/api", tags=["commerce"], responses={
    401: {"model": ErrorResponse, "description": "Bearer token required"},
    422: {"model": ErrorResponse, "description": "Invalid request"},
})


class SetQuantity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: Quantity


class AddItem(SetQuantity):
    quantity: Quantity = 1
    dish_id: str = Field(min_length=1, max_length=100)


@router.get("/restaurants")
def restaurants(filters: Search, db: Database, session: ActiveSession, now: Now) -> list[catalogue.RestaurantMatch]:
    return catalogue.search_restaurants(db, session.user.profile, filters, now)


@router.get("/restaurants/{restaurant_id}", responses=NOT_FOUND)
def restaurant(restaurant_id: SourceID, db: Database, session: ActiveSession, now: Now) -> catalogue.RestaurantDetail:
    return catalogue.get_restaurant(db, session.user.profile, restaurant_id, now)


@router.get("/restaurants/{restaurant_id}/menu", responses=NOT_FOUND | CONFLICT)
def menu(restaurant_id: SourceID, db: Database, session: ActiveSession, now: Now) -> catalogue.MenuView:
    return catalogue.get_menu(db, session.user.profile, restaurant_id, now)


@router.get("/dishes")
def dishes(filters: Search, db: Database, session: ActiveSession, now: Now) -> list[catalogue.DishView]:
    return catalogue.search_dishes(db, session.user.profile, filters, now)


@router.get("/cart")
def view_cart(db: Database, session: ActiveSession, now: Now) -> cart.CartView:
    return cart.cart_view(db, session.user.profile, now, lock=True)


@router.put("/cart")
def create_cart(db: Database, session: ActiveSession, now: Now) -> cart.CartView:
    result = cart.create_cart(db, session.user.profile, now)
    db.commit()
    return result


@router.delete("/cart")
def clear_cart(db: Database, session: ActiveSession, now: Now) -> cart.CartView:
    result = cart.clear_cart(db, session.user.profile, now)
    db.commit()
    return result


@router.post("/cart/items", responses=NOT_FOUND | CONFLICT)
def add_item(data: AddItem, db: Database, session: ActiveSession, now: Now) -> cart.CartView:
    result = cart.change_item(db, session.user_id, data.dish_id, data.quantity, now, action="add")
    db.commit()
    return result


@router.patch("/cart/items/{dish_id}", responses=NOT_FOUND | CONFLICT)
def set_quantity(dish_id: SourceID, data: SetQuantity, db: Database, session: ActiveSession, now: Now) -> cart.CartView:
    result = cart.change_item(db, session.user_id, dish_id, data.quantity, now, action="set")
    db.commit()
    return result


@router.delete("/cart/items/{dish_id}", responses=NOT_FOUND)
def remove_item(dish_id: SourceID, db: Database, session: ActiveSession, now: Now) -> cart.CartView:
    result = cart.change_item(db, session.user_id, dish_id, 0, now, action="remove")
    db.commit()
    return result
