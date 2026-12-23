from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import secrets
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.commerce_rules import commerce_now
from app.main import app
from app.models import Dish, Restaurant
from app.order_api import order_clock


@pytest.fixture
def clock():
    now = [datetime(2026, 12, 26, 7, tzinfo=UTC)]  # 12:30 IST
    app.dependency_overrides[commerce_now] = lambda: now[0]
    app.dependency_overrides[order_clock] = lambda: lambda: now[0]
    try:
        yield now
    finally:
        app.dependency_overrides.pop(commerce_now)
        app.dependency_overrides.pop(order_clock)


@pytest.fixture
def commerce_client(client, test_engine, clock):
    def restaurant(id, name, cuisine, **fields):
        return Restaurant(**dict(
            id=id, name=name, city="Bengaluru", cuisine=cuisine, description="Catalogue text",
            lat=12.0, lng=77.0, rating=4.5, open_hours="10:00-23:00", is_open=True, price_band=2,
        ) | fields)

    def dish(id, restaurant_id, name, price, **fields):
        return Dish(**dict(
            id=id, restaurant_id=restaurant_id, name=name, price=price,
            veg_type="veg", jain_friendly=False, allergens=[], spice_level=0, prep_minutes=12, rating=4.5,
        ) | fields)

    with Session(test_engine) as db:
        db.add_all([
            restaurant("R-A", "Example Kitchen", "North Indian"),
            restaurant("R-B", "Night Kitchen", "Biryani", open_hours="18:00-02:00"),
            restaurant("R-C", "Closed Kitchen", "North Indian", is_open=False, lat=12.04),
            restaurant("R-D", "Other City", "North Indian", city="Mumbai"),
            restaurant("R-E", "Day Kitchen", "North Indian"),
            restaurant("R-F", "Mixed Match", "Chinese"),
        ])
        db.flush()
        db.add_all([
            dish("D-A", "R-A", "Dal", 120, jain_friendly=True, spice_level=3, prep_minutes=18),
            dish("D-B", "R-A", "Rice", 80),
            dish("D-C", "R-A", "Egg curry", 95, veg_type="egg", allergens=["egg"]),
            dish("D-D", "R-A", "Peanut curry", 110, allergens=["peanut"], spice_level=3),
            dish("D-E", "R-B", "Rice bowl", 90),
            dish("D-F", "R-C", "Closed dish", 50),
            dish("D-G", "R-D", "Out-of-city dish", 50),
            dish("D-H", "R-E", "Lentils", 80),
            dish("D-I", "R-F", "Slow and cheap", 60, prep_minutes=30),
            dish("D-J", "R-F", "Fast and costly", 160, prep_minutes=10),
        ])
        db.commit()
    return client


def eval_headers(client, **overrides):
    payload = {"diet": "veg", "allergens": ["groundnuts"], "city": "Bengaluru", "budget": 400}
    response = client.post("/api/eval/token", json=payload | overrides)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_search_filters_are_combined_and_respect_the_profile(commerce_client):
    client = commerce_client
    auth = eval_headers(client)
    response = client.get("/api/dishes", headers=auth, params={
        "cuisine": "north indian", "min_price": 100, "max_price": 130, "min_spice": 3,
        "max_spice": 3, "diet": "jain", "min_rating": 4.5, "max_eta_minutes": 30,
    })
    assert response.status_code == 200
    assert [dish["id"] for dish in response.json()] == ["D-A"]
    assert response.json()[0]["eta_origin"] == "city_average"
    assert response.json()[0]["eta_minutes"] > response.json()[0]["prep_minutes"]

    restaurants = client.get("/api/restaurants", headers=auth, params={
        "cuisine": "North Indian", "veg_type": "veg", "max_price": 85, "min_rating": 4.5,
    })
    assert [row["id"] for row in restaurants.json()] == ["R-A", "R-E"]
    assert all(row["min_price"] == 80 for row in restaurants.json())
    match = client.get("/api/restaurants", headers=auth, params={"cuisine": "Chinese", "max_price": 80, "max_eta_minutes": 15})
    assert match.status_code == 200 and match.json() == []
    assert client.get("/api/dishes", headers=auth, params={"city": "Mumbai"}).json() == []
    assert client.get("/api/dishes", headers=auth, params={"q": "not present"}).json() == []
    assert client.get("/api/dishes", headers=auth, params={"veg_type": "egg"}).json() == []

    egg_profile = eval_headers(client, diet="eggetarian", allergens=[])
    assert [item["id"] for item in client.get("/api/dishes", headers=egg_profile, params={"veg_type": "egg"}).json()] == ["D-C"]
    excluded = client.get("/api/dishes", headers=egg_profile, params=[("exclude_allergens", "eggs"), ("exclude_allergens", "peanuts")])
    assert {"D-C", "D-D"}.isdisjoint({item["id"] for item in excluded.json()})
    unknown = client.get("/api/dishes", headers=auth, params={"exclude_allergens": "unknown ingredient"})
    assert unknown.status_code == 422 and unknown.json()["error"]["code"] == "unknown_allergen"
    invalid = client.get("/api/dishes", headers=auth, params={"min_spice": 5, "max_spice": 0})
    assert invalid.status_code == 422 and invalid.json()["error"]["code"] == "validation_error"


def test_restaurant_menu_hours_and_address_eta(commerce_client, clock):
    client = commerce_client
    profile = {
        "city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 400,
        "address": "Example address", "delivery_lat": 12, "delivery_lng": 77,
        "email": f"{uuid4().hex}@example.com", "password": secrets.token_urlsafe(24),
    }
    assert client.post("/api/auth/signup", json=profile | {"delivery_lng": None}).status_code == 422
    signup = client.post("/api/auth/signup", json=profile)
    assert signup.status_code == 201
    auth = {"Authorization": f"Bearer {signup.json()['token']}"}
    menu = client.get("/api/restaurants/R-A/menu", headers=auth).json()
    assert menu["restaurant"]["is_open"]
    assert [item["id"] for item in menu["dishes"]] == ["D-A", "D-B"]
    assert menu["dishes"][0]["eta_minutes"] == 18
    assert menu["dishes"][0]["eta_origin"] == "address_coordinates"
    outside = client.get("/api/restaurants/R-D", headers=auth)
    assert outside.status_code == 404 and outside.json()["error"]["code"] == "restaurant_not_found"
    assert client.get("/api/restaurants/R-B", headers=auth).json()["is_open"] is False

    clock[0] = datetime(2026, 12, 26, 19, tzinfo=UTC)  # 00:30 IST
    assert client.get("/api/restaurants/R-B", headers=auth).json()["is_open"] is True
    clock[0] = datetime(2026, 12, 26, 20, 30, tzinfo=UTC)  # 02:00 IST
    assert client.get("/api/restaurants/R-B", headers=auth).json()["is_open"] is False
    search = client.get("/api/dishes", headers=auth, params={"available_only": "false", "q": "Closed dish"})
    assert search.json()[0]["is_available"] is False


def test_cart_mutations_totals_and_rejections(commerce_client, clock):
    client = commerce_client
    auth = eval_headers(client)
    assert client.get("/api/cart", headers=auth).json()["lines"] == []
    assert client.put("/api/cart", headers=auth).json()["revision"] == 0
    assert client.put("/api/cart", headers=auth).json()["revision"] == 0
    for quantity in (0, -1, 2.5, "2", 100):
        invalid = client.post("/api/cart/items", headers=auth, json={"dish_id": "D-A", "quantity": quantity})
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "validation_error"
    missing = client.post("/api/cart/items", headers=auth, json={"dish_id": "missing"})
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "dish_not_found"

    for dish, code in (
        ("D-C", "diet_conflict"), ("D-D", "allergen_conflict"), ("D-E", "restaurant_closed"),
        ("D-F", "restaurant_closed"), ("D-G", "outside_delivery_city"),
    ):
        rejected = client.post("/api/cart/items", headers=auth, json={"dish_id": dish})
        assert rejected.status_code == 409 and rejected.json()["error"]["code"] == code
    assert client.get("/api/cart", headers=auth).json()["revision"] == 0

    for dish in ("D-A", "D-A", "D-B"):
        added = client.post("/api/cart/items", headers=auth, json={"dish_id": dish})
        assert added.status_code == 200
    state = added.json()
    assert state["revision"] == 3
    assert [item["quantity"] for item in state["lines"]] == [2, 1]
    assert [item["line_total_paise"] for item in state["lines"]] == [24000, 8000]
    assert state["totals"] == {
        "currency": "INR", "subtotal_paise": 32000, "tax_paise": 0, "delivery_fee_paise": 0,
        "discount_paise": 0, "total_paise": 32000,
    }
    assert state["eta_minutes"] > 18 and state["restaurant_id"] == "R-A"
    rejected = client.patch("/api/cart/items/D-A", headers=auth, json={"quantity": 3})
    assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "budget_exceeded"
    mixed = client.post("/api/cart/items", headers=auth, json={"dish_id": "D-H"})
    assert mixed.status_code == 409 and mixed.json()["error"]["code"] == "mixed_restaurants"
    assert client.get("/api/cart", headers=auth).json() == state

    boundary = client.patch("/api/cart/items/D-B", headers=auth, json={"quantity": 2})
    assert boundary.status_code == 200 and boundary.json()["totals"]["total_paise"] == 40000
    clock[0] = datetime(2026, 12, 26, 19, tzinfo=UTC)
    reduced = client.patch("/api/cart/items/D-A", headers=auth, json={"quantity": 1})
    assert reduced.status_code == 200 and reduced.json()["eta_minutes"] is None
    assert client.delete("/api/cart/items/D-B", headers=auth).json()["totals"]["total_paise"] == 12000
    empty = client.delete("/api/cart", headers=auth).json()
    assert empty["totals"]["total_paise"] == 0 and empty["lines"] == []
    assert client.delete("/api/cart", headers=auth).json()["revision"] == empty["revision"]


def test_cart_is_scoped_to_the_authenticated_owner(commerce_client):
    client = commerce_client
    alice = eval_headers(client)
    bob = eval_headers(client)
    for path in ("/api/cart", "/api/restaurants", "/api/dishes"):
        denied = client.get(path)
        assert denied.status_code == 401
        assert denied.headers["WWW-Authenticate"] == "Bearer"
        assert denied.json()["error"]["code"] == "unauthorized"
    invalid = client.post("/api/cart/items", headers={"Authorization": "Bearer invalid"}, json={"dish_id": "D-A"})
    assert invalid.status_code == 401

    original = client.post("/api/cart/items", headers=alice, json={"dish_id": "D-A", "quantity": 2}).json()
    assert client.get("/api/cart", headers=bob).json()["lines"] == []
    forbidden = client.patch("/api/cart/items/D-A", headers=bob, json={"quantity": 1})
    assert forbidden.status_code == 404 and forbidden.json()["error"]["code"] == "cart_item_not_found"
    assert client.delete("/api/cart/items/D-A", headers=bob).status_code == 404
    assert client.post("/api/cart/items", headers=bob, json={"dish_id": "D-A", "owner_id": str(uuid4())}).status_code == 422
    assert client.post("/api/cart/items", headers=bob, json={"dish_id": "D-A"}).status_code == 200
    assert client.delete("/api/cart", headers=bob).json()["lines"] == []
    assert client.get("/api/cart", headers=alice).json() == original


def test_concurrent_adds_keep_both_updates(commerce_client):
    client = commerce_client
    auth = eval_headers(client)

    def add():
        return client.post("/api/cart/items", headers=auth, json={"dish_id": "D-A"})

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = executor.submit(add), executor.submit(add)
        assert [first.result().status_code, second.result().status_code] == [200, 200]
    final = client.get("/api/cart", headers=auth).json()
    assert final["revision"] == 2 and final["lines"][0]["quantity"] == 2


def preview_checkout(client, auth, dish_id="D-A", quantity=1):
    added = client.post("/api/cart/items", headers=auth, json={"dish_id": dish_id, "quantity": quantity})
    assert added.status_code == 200
    preview = client.post("/api/checkout/preview", headers=auth)
    assert preview.status_code == 200
    return preview.json()


def place(client, auth, preview):
    return client.post("/api/orders", headers=auth, json={"confirmation_id": preview["confirmation_id"]})


def test_checkout_snapshot_owner_and_simulation(commerce_client, test_engine, clock):
    client = commerce_client
    owner, other = eval_headers(client), eval_headers(client)
    preview = preview_checkout(client, owner)
    assert preview["summary"]["totals"]["total_paise"] == 12000
    assert preview["summary"]["eta_origin"] == "city_average"
    assert place(client, other, preview).status_code == 404
    placed = place(client, owner, preview)
    assert placed.status_code == 201
    order = placed.json()
    path = f"/api/orders/{order['id']}"
    assert order["status"] == "PLACED" and order["summary"] == preview["summary"]
    assert client.get("/api/cart", headers=owner).json()["lines"] == []
    assert client.get("/api/orders", headers=owner).json() == [order]
    assert client.get("/api/orders", headers=other).json() == []
    assert client.get(path, headers=other).status_code == 404
    assert client.post(f"{path}/cancel", headers=other).status_code == 404
    replay = place(client, owner, preview)
    assert replay.status_code == 409 and replay.json()["error"]["code"] == "confirmation_used"
    with Session(test_engine) as db:
        dish = db.get(Dish, "D-A")
        dish.name = "Renamed catalogue item"
        dish.price = 299
        db.commit()
    start = clock[0]
    for elapsed, status in (
        (30, "ACCEPTED"), (60, "PREPARING"), (60 + 18 * 60, "OUT_FOR_DELIVERY"),
        (60 + order["summary"]["eta_minutes"] * 60, "DELIVERED"),
    ):
        clock[0] = start + timedelta(seconds=elapsed)
        tracked = client.get(path, headers=owner).json()
        assert tracked["status"] == status and tracked["summary"] == order["summary"]
    rejected = client.post(f"{path}/cancel", headers=owner)
    assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "cancellation_closed"


def test_missing_expired_and_changed_cart_confirmations(commerce_client, clock):
    client = commerce_client
    owner = eval_headers(client)
    rejected = client.post("/api/orders", headers=owner, json={})
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "confirmation_required"
    assert client.post("/api/orders", headers=owner, json={"confirmation_id": "fake"}).status_code == 404
    preview = preview_checkout(client, owner)
    assert client.patch("/api/cart/items/D-A", headers=owner, json={"quantity": 2}).status_code == 200
    assert client.patch("/api/cart/items/D-A", headers=owner, json={"quantity": 1}).status_code == 200
    stale = place(client, owner, preview)
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "confirmation_stale"
    preview = client.post("/api/checkout/preview", headers=owner).json()
    clock[0] += timedelta(minutes=5)
    expired = place(client, owner, preview)
    assert expired.status_code == 410 and expired.json()["error"]["code"] == "confirmation_expired"
    assert client.get("/api/orders", headers=owner).json() == []
    assert client.get("/api/cart", headers=owner).json()["lines"][0]["quantity"] == 1


def test_high_value_requires_a_separate_confirmation(commerce_client):
    client = commerce_client
    owner = eval_headers(client, budget=2500)
    preview = preview_checkout(client, owner, quantity=17)
    assert preview["requires_second_approval"]
    first = place(client, owner, preview)
    assert first.status_code == 202
    second = first.json()
    assert second["status"] == "additional_confirmation_required"
    assert second["confirmation_id"] != preview["confirmation_id"]
    assert second["expires_at"] == preview["expires_at"]
    assert client.get("/api/orders", headers=owner).json() == []
    assert place(client, owner, preview).status_code == 409
    assert place(client, owner, second).status_code == 201
    assert place(client, owner, second).status_code == 409
    exact = preview_checkout(client, owner, dish_id="D-B", quantity=25)
    assert exact["summary"]["totals"]["total_paise"] == 200000
    assert not exact["requires_second_approval"]
    assert place(client, owner, exact).status_code == 201


def test_second_approval_and_replaced_previews_are_invalidated(commerce_client):
    client = commerce_client
    owner = eval_headers(client, budget=2500)
    first = preview_checkout(client, owner, quantity=17)
    newest = client.post("/api/checkout/preview", headers=owner, json={"max_total_paise": 220000}).json()
    stale = place(client, owner, first)
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "confirmation_stale"
    prompted = place(client, owner, newest)
    assert prompted.status_code == 202
    assert client.patch("/api/cart/items/D-A", headers=owner, json={"quantity": 16}).status_code == 200
    stale = place(client, owner, prompted.json())
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "confirmation_stale"
    assert client.get("/api/orders", headers=owner).json() == []


@pytest.mark.parametrize("same_token", [True, False])
def test_concurrent_order_attempts_create_one_order(commerce_client, same_token):
    client = commerce_client
    owner = eval_headers(client)
    first = preview_checkout(client, owner)
    second = first if same_token else client.post("/api/checkout/preview", headers=owner).json()
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda preview: place(client, owner, preview), [first, second]))
    assert sorted(response.status_code for response in responses) == [201, 409]
    assert len(client.get("/api/orders", headers=owner).json()) == 1


def test_cancel_is_terminal_and_repeatable(commerce_client, clock):
    client = commerce_client
    owner = eval_headers(client)
    order = place(client, owner, preview_checkout(client, owner)).json()
    path = f"/api/orders/{order['id']}"
    clock[0] += timedelta(seconds=30)
    cancelled = client.post(f"{path}/cancel", headers=owner).json()
    assert cancelled["status"] == "CANCELLED" and cancelled["cancelled_at"]
    clock[0] += timedelta(hours=1)
    assert client.get(path, headers=owner).json() == cancelled
    assert client.post(f"{path}/cancel", headers=owner).json() == cancelled


@pytest.mark.parametrize(("change", "error"), [
    ("budget", "budget_exceeded"), ("allergens", "allergen_conflict"), ("diet", "diet_conflict"),
    ("city", "outside_delivery_city"), ("address", "confirmation_stale"),
    ("price", "confirmation_stale"), ("hours", "restaurant_closed"), ("availability", "restaurant_closed"),
])
def test_place_revalidates_preview_against_live_constraints(commerce_client, test_engine, clock, change, error):
    client = commerce_client
    owner = eval_headers(client)
    preview = preview_checkout(client, owner, dish_id="D-B")
    if change in {"budget", "allergens", "diet", "city", "address"}:
        profile = {
            "city": "Bengaluru", "diet": "veg", "allergens": ["groundnuts"], "budget": 400,
            "address": "New example address",
        }
        edits = {"budget": 79, "allergens": ["dairy"], "diet": "jain", "city": "Mumbai", "address": profile["address"]}
        if change == "allergens":
            with Session(test_engine) as db:
                db.get(Dish, "D-B").allergens = ["dairy"]
                db.commit()
        assert client.put("/api/profile", headers=owner, json=profile | {change: edits[change]}).status_code == 200
    elif change == "price":
        with Session(test_engine) as db:
            db.get(Dish, "D-B").price = 81
            db.commit()
    elif change == "availability":
        with Session(test_engine) as db:
            db.get(Restaurant, "R-A").is_open = False
            db.commit()
    elif change == "hours":
        clock[0] = datetime(2026, 12, 26, 17, 29, tzinfo=UTC)  # 22:59 IST
        preview = client.post("/api/checkout/preview", headers=owner).json()
        clock[0] += timedelta(minutes=1)
    rejected = place(client, owner, preview)
    assert rejected.status_code == 409 and rejected.json()["error"]["code"] == error
    assert client.get("/api/orders", headers=owner).json() == []


def test_checkout_limits_only_tighten_profile(commerce_client):
    client = commerce_client
    owner = eval_headers(client)
    preview_checkout(client, owner, dish_id="D-B")
    for limit, code in (
        ({"max_total_paise": 7999}, "budget_exceeded"), ({"max_eta_minutes": 1}, "eta_exceeded"),
        ({"diet": "jain"}, "diet_conflict"),
    ):
        rejected = client.post("/api/checkout/preview", headers=owner, json=limit)
        assert rejected.status_code == 409 and rejected.json()["error"]["code"] == code


def test_reverting_a_profile_edit_does_not_restore_confirmation(commerce_client):
    client = commerce_client
    owner = eval_headers(client)
    profile = {"city": "Bengaluru", "diet": "veg", "allergens": ["groundnuts"],
               "budget": 400, "address": "Example address"}
    assert client.put("/api/profile", headers=owner, json=profile).status_code == 200
    preview = preview_checkout(client, owner)
    assert client.put("/api/profile", headers=owner, json=profile | {"budget": 401}).status_code == 200
    assert client.put("/api/profile", headers=owner, json=profile).status_code == 200
    rejected = place(client, owner, preview)
    assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "confirmation_stale"
    assert client.get("/api/orders", headers=owner).json() == []
