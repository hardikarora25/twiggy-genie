"""Exercise the running application with the official Streamable HTTP client."""

import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

EXPECTED_TOOLS = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}


async def evaluator_token(base_url: str, **overrides) -> str:
    profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
    async with httpx.AsyncClient(trust_env=False, timeout=20) as client:
        response = await client.post(f"{base_url}/api/eval/token", json=profile | overrides)
        response.raise_for_status()
        return response.json()["token"]


@asynccontextmanager
async def connect(base_url: str, token: str):
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}, trust_env=False, timeout=30,
    ) as http:
        async with streamable_http_client(f"{base_url}/mcp", http_client=http) as (reader, writer, _):
            async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=30)) as session:
                await session.initialize()
                yield session


async def call(session: ClientSession, name: str, **arguments) -> dict:
    result = await session.call_tool(name, arguments)
    if result.isError or result.structuredContent is None:
        code = (result.structuredContent or {}).get("error", {}).get("code", "unexpected_result")
        raise RuntimeError(f"{name} failed ({code})")
    return result.structuredContent


async def smoke(base_url: str, checkout: bool = False) -> None:
    token = await evaluator_token(base_url)
    async with connect(base_url, token) as client:
        tools = (await client.list_tools()).tools
        if {tool.name for tool in tools} != EXPECTED_TOOLS or not all(
            tool.inputSchema and tool.outputSchema for tool in tools
        ):
            raise RuntimeError("Expected eight typed commerce tools.")
        print("Initialized MCP and discovered eight typed tools.")
        cart = await call(client, "view_cart")
        if cart["lines"]:
            raise RuntimeError("Expected an empty evaluator cart.")
        result = await call(client, "search_restaurants", max_price=500, available_only=checkout)
        if not result["restaurants"]:
            raise RuntimeError("No matching restaurants. Check the catalogue seed and opening hours.")
        venue = result["restaurants"][0]
        menu = await call(client, "get_menu", restaurant_id=venue["id"])
        dish = next((item for item in menu["dishes"] if item["price"] <= 500), None)
        if dish is None:
            raise RuntimeError("No matching dish in the returned menu.")
        print("Verified search, menu and fresh cart.")
        if not checkout:
            return
        await call(client, "add_to_cart", dish_id=dish["id"])
        preview = await call(client, "preview_order")
        summary = preview["summary"]
        print(f"Simulation for one dish {dish['id']!r}, INR {summary['totals']['total_paise'] / 100:.2f}, "
              f"ETA {summary['eta_minutes']} min.")
        if input("Place and cancel this simulated order? Type yes to continue. ").strip().lower() != "yes":
            return
        order = await call(client, "place_order", confirmation_id=preview["confirmation_id"])
        if order["status"] != "PLACED":
            raise RuntimeError("Expected a newly placed simulation order.")
        await call(client, "track_order", order_id=order["id"])
        cancelled = await call(client, "cancel_order", order_id=order["id"])
        if cancelled["status"] != "CANCELLED":
            raise RuntimeError("Cancellation failed.")
        print("Verified all eight tools through simulated checkout, tracking and cancellation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--checkout", action="store_true", help="Offer an interactive simulated order and cancellation.")
    args = parser.parse_args()
    asyncio.run(smoke(args.base_url.rstrip("/"), args.checkout))
