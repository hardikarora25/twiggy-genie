from collections.abc import Iterable
from datetime import UTC, datetime, time
from math import asin, ceil, cos, radians, sin, sqrt
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Dish, Profile, Restaurant

IST = ZoneInfo("Asia/Kolkata")
ALLERGENS = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
ALLERGEN_ALIASES = {
    "milk": "dairy",
    "eggs": "egg",
    "wheat": "gluten",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "shell_fish": "shellfish",
    "soya": "soy",
    "tree_nuts": "tree_nut",
}
ETAOrigin = Literal["address_coordinates", "city_average"]


class CommerceError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def commerce_now() -> datetime:
    return datetime.now(UTC)


def city_key(city: str) -> str:
    return city.strip().lower()


def allergen_keys(labels: Iterable[str]) -> set[str]:
    keys = set()
    for label in labels:
        key = "_".join(label.strip().lower().replace("-", " ").replace("_", " ").split())
        if key == "nuts":
            keys.update(("peanut", "tree_nut"))
        else:
            keys.add(ALLERGEN_ALIASES.get(key, key))
    return keys


def exclusions(labels: Iterable[str]) -> set[str]:
    keys = allergen_keys(labels)
    if keys - ALLERGENS:
        raise CommerceError(422, "unknown_allergen", "An allergen label could not be matched to the catalogue.")
    return keys


def respects_diet(dish: Dish, diet: str) -> bool:
    if diet == "jain":
        return dish.jain_friendly and dish.veg_type == "veg"
    if diet == "veg":
        return dish.veg_type == "veg"
    if diet == "eggetarian":
        return dish.veg_type in {"veg", "egg"}
    return diet == "nonveg"


def respects_allergens(dish: Dish, excluded: set[str]) -> bool:
    if dish.allergens is None or any(not isinstance(label, str) or not label.strip() for label in dish.allergens):
        return False
    if not excluded:
        return True
    labels = allergen_keys(dish.allergens)
    return labels <= ALLERGENS and labels.isdisjoint(excluded)


def is_open(restaurant: Restaurant, now: datetime) -> bool:
    if not restaurant.is_open:
        return False
    try:
        start, end = (time.fromisoformat(part) for part in restaurant.open_hours.split("-"))
    except ValueError:
        return False
    local = now.astimezone(IST).time()
    if start > end:
        return local >= start or local < end
    return start <= local < end


def delivery_origin(db: Session, profile: Profile) -> tuple[float, float, ETAOrigin] | None:
    if profile.delivery_lat is not None and profile.delivery_lng is not None:
        return profile.delivery_lat, profile.delivery_lng, "address_coordinates"
    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
        .where(func.lower(Restaurant.city) == city_key(profile.city))
    ).one()
    return (lat, lng, "city_average") if lat is not None and lng is not None else None


def travel_minutes(restaurant: Restaurant, origin: tuple[float, float, ETAOrigin]) -> int:
    lat, lng, _ = origin
    lat1, lat2 = radians(restaurant.lat), radians(lat)
    lng_delta = radians(lng - restaurant.lng)
    haversine = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(lng_delta / 2) ** 2
    distance_km = 2 * 6371 * asin(sqrt(min(1, haversine)))
    return ceil(distance_km * 60 / 20)
