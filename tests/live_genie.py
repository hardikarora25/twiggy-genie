"""Opt-in Gemini test with isolated evaluator data. Run this file explicitly."""
from pathlib import Path

import httpx
import pytest

from app import db
from app.seed import seed_catalogue
from scripts.mcp_smoke import evaluator_token


@pytest.mark.anyio
async def test_real_gemini(http_server):
    with db.session_factory()() as session:
        assert seed_catalogue(session, Path("data/raw")) == (120, 3000)
    token = await evaluator_token(http_server)
    async with httpx.AsyncClient(base_url=http_server, timeout=75, trust_env=False,
                                 headers={"Authorization": f"Bearer {token}"}) as client:
        result = await client.post("/api/chat", json={
            "message": "Suggest one available vegetarian dish under ₹500. Search restaurants and check the menu."
        })
        assert result.status_code == 200
        body = result.json()
        if "error" in body:
            pytest.fail(body["error"]["code"])
        names = [event["tool"] for event in body["events"]]
        assert "search_restaurants" in names and "get_menu" in names
        assert body["options"][0]["price"] < 500 and body["cart"]["lines"] == []
        selected = body["options"][0]
        second = await client.post("/api/chat", json={
            "message": "Add one of the first option you just suggested and show the checkout preview."
        })
        quote = second.json()
        if "error" in quote:
            pytest.fail(quote["error"]["code"])
        assert quote["preview"]["summary"]["lines"][0]["dish_id"] == selected["id"]
        assert (await client.get("/api/orders")).json() == []
        approved = await client.post("/api/chat", json={"message": "yes", "preview_id": quote["preview"]["preview_id"]})
        assert approved.json()["order"]["status"] == "PLACED"
