from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import Diet, Label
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
from app.models import Dish, Profile, Restaurant


class CatalogueFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: Label | None = None
    cuisine: Label | None = None
    q: Label | None = None
    dish_q: Label | None = None
    diet: Diet | None = None
    veg_type: Literal["veg", "egg", "nonveg"] | None = None
    exclude_allergens: list[Label] = Field(default_factory=list, max_length=100)
    min_price: Decimal = Field(default=Decimal(0), ge=0, max_digits=12, decimal_places=2)
    max_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    min_spice: int = Field(default=0, ge=0, le=5)
    max_spice: int = Field(default=5, ge=0, le=5)
    min_rating: float = Field(default=0, ge=0, le=5)
    max_eta_minutes: int | None = Field(default=None, ge=0)
    available_only: bool = True
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_ranges(self):
        if self.min_spice > self.max_spice or (
            self.max_price is not None and self.min_price > self.max_price
        ):
            raise ValueError("Minimum filters must be less than or equal to maximum filters.")
        return self


class RestaurantView(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    dataset_is_open: bool
    is_open: bool
    price_band: int


class RestaurantDetail(RestaurantView):
    description: str
    lat: float
    lng: float


class RestaurantMatch(RestaurantView):
    min_price: int
    eta_minutes: int
    eta_origin: ETAOrigin


class DishView(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    cuisine: str
    is_available: bool
    eta_minutes: int
    eta_origin: ETAOrigin


class MenuView(BaseModel):
    restaurant: RestaurantDetail
    dishes: list[DishView]


def restaurant_view(restaurant: Restaurant, open_now: bool) -> dict:
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "dataset_is_open": restaurant.is_open,
        "is_open": open_now,
        "price_band": restaurant.price_band,
    }


def in_city(db: Session, profile: Profile, restaurant_id: str) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None or city_key(restaurant.city) != city_key(profile.city):
        raise CommerceError(404, "restaurant_not_found", "Restaurant not found in your delivery city.")
    return restaurant


def restaurant_detail(restaurant: Restaurant, now: datetime) -> RestaurantDetail:
    return RestaurantDetail(
        **restaurant_view(restaurant, is_open(restaurant, now)),
        description=restaurant.description, lat=restaurant.lat, lng=restaurant.lng,
    )


def get_restaurant(db: Session, profile: Profile, restaurant_id: str, now: datetime) -> RestaurantDetail:
    return restaurant_detail(in_city(db, profile, restaurant_id), now)


def view_dish(dish: Dish, restaurant: Restaurant, open_now: bool, travel: int, origin: ETAOrigin) -> DishView:
    return DishView(
        id=dish.id, restaurant_id=dish.restaurant_id, name=dish.name, veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly, spice_level=dish.spice_level, allergens=dish.allergens,
        price=dish.price, prep_minutes=dish.prep_minutes, rating=dish.rating,
        cuisine=restaurant.cuisine, is_available=open_now, eta_minutes=dish.prep_minutes + travel,
        eta_origin=origin,
    )


def matching_dishes(
    db: Session, profile: Profile, filters: CatalogueFilters, now: datetime, *, restaurant_search: bool,
    diet_conflicts_only: bool = False,
) -> Iterator[tuple[Restaurant, bool, list[DishView]]]:
    excluded = exclusions([*profile.allergens, *filters.exclude_allergens])
    city = city_key(profile.city)
    if filters.city is not None and city_key(filters.city) != city:
        return
    origin = delivery_origin(db, profile)
    if origin is None:
        return
    query = select(Restaurant).where(func.lower(Restaurant.city) == city).options(selectinload(Restaurant.dishes))
    if filters.cuisine:
        query = query.where(func.lower(Restaurant.cuisine) == filters.cuisine.lower())
    term = filters.q.casefold() if filters.q else ""
    dish_term = filters.dish_q.casefold() if filters.dish_q else ""
    for restaurant in db.scalars(query.order_by(Restaurant.rating.desc(), Restaurant.id)):
        open_now = is_open(restaurant, now)
        if filters.available_only and not open_now:
            continue
        if restaurant_search and (restaurant.rating < filters.min_rating or term not in restaurant.name.casefold()):
            continue
        travel = travel_minutes(restaurant, origin)
        dishes = [
            view_dish(dish, restaurant, open_now, travel, origin[2])
            for dish in restaurant.dishes
            if (restaurant_search or (dish.rating >= filters.min_rating and term in dish.name.casefold()))
            and dish_term in dish.name.casefold()
            and (filters.veg_type is None or dish.veg_type == filters.veg_type)
            and (respects_diet(dish, profile.diet)
                 and (filters.diet is None or respects_diet(dish, filters.diet))) != diet_conflicts_only
            and respects_allergens(dish, excluded)
            and filters.min_price <= dish.price
            and (filters.max_price is None or dish.price <= filters.max_price)
            and filters.min_spice <= dish.spice_level <= filters.max_spice
            and (filters.max_eta_minutes is None or travel + dish.prep_minutes <= filters.max_eta_minutes)
        ]
        if dishes:
            yield restaurant, open_now, dishes


def search_restaurants(db: Session, profile: Profile, filters: CatalogueFilters, now: datetime) -> list[RestaurantMatch]:
    matches = [
        RestaurantMatch(
            **restaurant_view(restaurant, open_now),
            min_price=min(dish.price for dish in dishes),
            eta_minutes=min(dish.eta_minutes for dish in dishes),
            eta_origin=dishes[0].eta_origin,
        )
        for restaurant, open_now, dishes in matching_dishes(db, profile, filters, now, restaurant_search=True)
    ]
    return matches[filters.offset:filters.offset + filters.limit]


def search_dishes(db: Session, profile: Profile, filters: CatalogueFilters, now: datetime) -> list[DishView]:
    matches = [
        dish
        for _, _, dishes in matching_dishes(db, profile, filters, now, restaurant_search=False)
        for dish in dishes
    ]
    matches.sort(key=lambda dish: (-dish.rating, dish.id))
    return matches[filters.offset:filters.offset + filters.limit]


def named_dish_conflicts_with_diet(
    db: Session, profile: Profile, filters: CatalogueFilters, now: datetime,
) -> bool:
    """Return a reason only. Never expose incompatible dishes or restaurants."""
    if not filters.dish_q or filters.offset or filters.available_only:
        return False
    return next(matching_dishes(
        db, profile, filters, now, restaurant_search=True, diet_conflicts_only=True,
    ), None) is not None


def get_menu(db: Session, profile: Profile, restaurant_id: str, now: datetime) -> MenuView:
    restaurant = in_city(db, profile, restaurant_id)
    detail = restaurant_detail(restaurant, now)
    origin = delivery_origin(db, profile)
    excluded = exclusions(profile.allergens)
    if origin is None:
        raise CommerceError(409, "unserviceable_city", "No delivery origin is available for your city.")
    travel = travel_minutes(restaurant, origin)
    dishes = [
        view_dish(dish, restaurant, detail.is_open, travel, origin[2])
        for dish in sorted(restaurant.dishes, key=lambda dish: (-dish.rating, dish.id))
        if respects_diet(dish, profile.diet) and respects_allergens(dish, excluded)
    ]
    return MenuView(restaurant=detail, dishes=dishes)
