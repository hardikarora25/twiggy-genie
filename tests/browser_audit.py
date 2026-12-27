"""Opt-in browser acceptance test with a scripted LLM and real isolated commerce."""
from live_browser import run_browser
from test_genie import answer, model, tool


def test_scripted_browser_audit(running_app, model, now):
    model.steps += [
        tool("search_restaurants"),
        tool("get_menu", restaurant_id="R1"),
        answer(dish_ids=["D1"]),
        tool("add_to_cart", dish_id="D1"),
        tool("preview_order"),
    ]
    run_browser(running_app, {"TWIGGY_TEST_WEB_CLOCK": now[0].isoformat()})
    assert not model.steps
