"""One opt-in Hinglish journey with real Gemini and isolated Streamable HTTP MCP."""
from pathlib import Path

import httpx
import pytest

from app import db
from app.seed import seed_catalogue
from scripts.mcp_smoke import call, connect, evaluator_token


@pytest.mark.anyio
async def test_live_hinglish_journey(http_server):
    with db.session_factory()() as session:
        assert seed_catalogue(session, Path("data/raw")) == (120, 3000)

    token = await evaluator_token(http_server, city="Bengaluru", budget=3000)
    async with connect(http_server, token) as mcp:
        restaurants = (await call(mcp, "search_restaurants", max_price=350))["restaurants"]
        for restaurant in restaurants:
            menu = (await call(mcp, "get_menu", restaurant_id=restaurant["id"]))["dishes"]
            choices = [d for d in menu if d["is_available"] and d["price"] <= 350]
            pair = next(((a, b) for a in choices for b in choices
                         if a["spice_level"] > b["spice_level"] and a["name"] != b["name"]), None)
            if pair:
                break
        else:
            pytest.fail("No suitable official catalogue pair")
    first, replacement = pair
    cap = max(first["price"], replacement["price"]) + 1
    oversize = cap // replacement["price"] + 1
    assert oversize * replacement["price"] < 3000  # The chat cap, not the profile cap, must reject it.

    async with httpx.AsyncClient(base_url=http_server, timeout=75, trust_env=False,
                                 headers={"Authorization": f"Bearer {token}"}) as client:
        async def orders():
            response = await client.get("/api/orders")
            assert response.status_code == 200
            return response.json()

        async def turn(label, message, *, preview_id=None, allow_error=None):
            payload = {"message": message}
            if preview_id is not None:
                payload["preview_id"] = preview_id
            response = await client.post("/api/chat", json=payload)
            assert response.status_code == 200
            result = response.json()
            code = result.get("error", {}).get("code")
            tools = [f"{e['tool']}={e.get('status', 'unfinished')}" for e in result["events"]]
            print(f"{label}: tools={','.join(tools)} error={code or 'none'}", flush=True)
            assert "confirmation_id" not in response.text
            if code in {"rate_limited", "provider_http_429"}:
                pytest.fail("Gemini quota error. Stop live testing.")
            assert code in (None, allow_error), code
            return result

        question = await turn("clarification", "Wahi wala add kar do.")
        assert question["reply"].count("?") == 1 and not question["cart"]["lines"]
        assert not await orders()

        initial = await turn(
            "order and preview",
            f"{restaurant['name']} se ek {first['name']} ({first['id']}) cart mein daal do. "
            f"Budget under ₹{cap} hai, checkout preview dikhao.",
        )
        assert initial["limits"]["max_total_paise"] == cap * 100 - 1
        assert [line["dish_id"] for line in initial["preview"]["summary"]["lines"]] == [first["id"]]
        assert not await orders()
        old_preview = initial["preview"]["preview_id"]

        swapped = await turn(
            "swap and preview",
            f"{first['name']} ({first['id']}) ko isi restaurant ke kam spicy "
            f"{replacement['name']} ({replacement['id']}) se badal do aur naya checkout preview dikhao.",
        )
        assert [line["dish_id"] for line in swapped["cart"]["lines"]] == [replacement["id"]]
        assert swapped["preview"]["preview_id"] != old_preview
        assert not await orders()

        wrong = await turn("stale consent", "haan", preview_id=old_preview, allow_error="preview_required")
        assert wrong["error"]["code"] == "preview_required" and not await orders()

        over_budget = await turn(
            "budget guardrail",
            f"{replacement['name']} ({replacement['id']}) ki quantity {oversize} set kar do.",
            allow_error="budget_exceeded",
        )
        assert over_budget["error"]["code"] == "budget_exceeded"
        assert over_budget["cart"]["lines"][0]["quantity"] == 1 and not await orders()

        quote = await turn("fresh preview", "Ab checkout preview dikhao.")
        assert quote["preview"]["summary"]["lines"][0]["dish_id"] == replacement["id"]
        assert quote["preview"]["summary"]["totals"]["total_paise"] < cap * 100
        assert not await orders()
        approved = await turn("explicit approval", "haan", preview_id=quote["preview"]["preview_id"])
        assert approved["order"]["status"] == "PLACED" and not approved["cart"]["lines"]
        assert len(await orders()) == 1
