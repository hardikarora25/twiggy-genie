"""Genie controller. All commerce calls cross the authenticated MCP boundary."""
import asyncio
import logging
import os
import re
from datetime import timedelta
from uuid import UUID, uuid4

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app import chat_rules as rules
from app import provider
from app.catalogue import DishView
from app.commerce_rules import CommerceError, exclusions, respects_allergens, respects_diet
from app.mcp_server import TOOLS
from app.orders import CheckoutLimits

logger = logging.getLogger(__name__)
TURN_TIMEOUT = 60
MAX_ROUNDS = 8
MAX_CALLS = 12


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=1500)
    preview_id: UUID | None = None
    limits: CheckoutLimits | None = None
    reset_limits: bool = False

    @field_validator("message")
    @classmethod
    def clean(cls, value):
        if "\x00" in value:
            raise ValueError("Invalid message.")
        return value


def display_cart(cart):
    lines = [f"{line['quantity']} × {line['name']} · ₹{line['line_total_paise']/100:.2f}" for line in cart["lines"]]
    lines.append(f"₹{cart['totals']['total_paise']/100:.2f}")
    if cart.get("eta_minutes") is not None:
        lines.append(f"ETA {cart['eta_minutes']} min")
    return "\n".join(lines)


class Turn:
    def __init__(self, request: Message, history, limits, pending, profile, emit):
        self.request = request
        self.text = request.message.casefold().strip(" .!।")
        self.lang = rules.language(self.text)
        self.profile = profile
        self.history = history
        self.previous = pending
        self.pending = None
        self.limits = CheckoutLimits.model_validate({} if request.reset_limits else limits)
        self.emit = emit
        self.events = []
        self.cart = None
        self.restaurants = []
        self.menu = {}
        self.answer = {}
        self.usage = {}

    def say(self, english, hindi, hinglish):
        return (english, hindi, hinglish)[self.lang]

    def fail(self, code, message):
        self.pending = None
        self.answer = {"error": {"code": code, "message": message}, "reply": message}

    @property
    def result(self):
        return {
            **self.answer, "events": self.events, "cart": self.cart, "restaurants": self.restaurants,
            "limits": self.limits.model_dump(), "usage": self.usage,
        }

    async def call(self, name, args):
        if len(self.events) >= MAX_CALLS:
            raise provider.ProviderFailure("tool_limit")
        data = TOOLS[name].inputs.model_validate(args)
        event = {"tool": name, "index": len(self.events) + 1}
        if name in {"search_restaurants", "get_menu"}:
            event["arguments"] = data.model_dump(mode="json", exclude_unset=True)
        self.emit("tool_start", event.copy())
        self.events.append(event)
        result = await self.client.call_tool(name, data.model_dump(mode="json", exclude_unset=True))
        payload = result.structuredContent or {}
        if result.isError:
            error = payload.get("error", {})
            event.update(status="error", code=error.get("code", "tool_failed"))
            self.emit("tool_end", event)
            raise CommerceError(409, event["code"], error.get("message", "Check your cart and retry."))
        value = TOOLS[name].outputs.validate_python(payload).model_dump(mode="json")
        event["status"] = "ok"
        self.emit("tool_end", event)
        if name in ("view_cart", "add_to_cart"):
            self.cart = value
            self.emit("cart", value)
        return value

    def preview(self, value, stage):
        public = str(uuid4())
        self.pending = {"preview_id": public, "confirmation_id": value["confirmation_id"]}
        summary = value["summary"]
        if stage == 2:
            question = self.say("Above ₹2,000. Approve a second time?",
                                "₹2,000 से अधिक है। दोबारा पुष्टि करें?", "₹2,000 se zyada hai. Dobara confirm karein?")
        else:
            question = self.say("Confirm this order?", "इस ऑर्डर की पुष्टि करें?", "Ye order confirm karein?")
        self.answer = {
            "preview": {"preview_id": public, "stage": stage, "summary": summary,
                        "expires_at": value["expires_at"], "requires_second_approval": value["requires_second_approval"]},
            "reply": f"{summary['restaurant_name']}\n{display_cart(summary)}\n{question}",
        }

    async def approve(self):
        if (not self.previous or str(self.request.preview_id) != self.previous["preview_id"]
                or self.request.limits is not None or self.request.reset_limits):
            self.fail("preview_required", self.say("Request a fresh preview before confirming.",
                      "पहले नया प्रीव्यू लें।", "Pehle naya preview lein."))
            return
        value = await self.call("place_order", {"confirmation_id": self.previous["confirmation_id"]})
        if value["status"] == "additional_confirmation_required":
            self.preview(value, 2)
        else:
            self.order(value)
            self.limits = CheckoutLimits()
            self.cart = None
            await self.call("view_cart", {})

    def order(self, value):
        self.answer = {"order": value, "reply": f"{value['status']} · {value['id']}\n₹{value['total_paise']/100:.2f}"}

    def allowed(self, dish):
        item = DishView.model_validate(dish)
        return (item.is_available and (not self.limits.diet or respects_diet(item, self.limits.diet))
                and respects_allergens(item, exclusions(self.limits.exclude_allergens))
                and (self.limits.max_eta_minutes is None or item.eta_minutes <= self.limits.max_eta_minutes)
                and item.price * 100 <= self.budget())

    def budget(self):
        cap = self.limits.max_total_paise
        return min(self.profile["budget_paise"], cap if cap is not None else self.profile["budget_paise"])

    async def execute(self, name, args):
        if name not in TOOLS or name == "place_order":
            raise CommerceError(409, "tool_denied", "Only a separate user approval can place an order.")
        data = TOOLS[name].inputs.model_validate(args)
        if name == "search_restaurants":
            extra = CheckoutLimits(diet=data.diet, exclude_allergens=data.exclude_allergens,
                                   max_eta_minutes=data.max_eta_minutes)
            self.limits = rules.tighter(self.limits, extra)
            args = args | self.limits.model_dump(exclude={"max_total_paise"}, exclude_none=True)
            args.update(max_price=min(float(data.max_price) if data.max_price is not None else self.budget()/100,
                                      self.budget()/100), limit=min(data.limit, 10), available_only=True)
        elif name == "add_to_cart":
            if not rules.MUTATION.search(self.text) or rules.NEGATED.search(self.text):
                raise CommerceError(409, "edit_denied", "Please specify the cart edit you want.")
            if ((data.action == "remove" and not rules.REMOVE.search(self.text))
                    or bool(data.replace_dish_id) != bool(rules.SWAP.search(self.text))):
                raise CommerceError(409, "edit_denied", "Specify which dish to remove or replace.")
            if any(e["tool"] == name for e in self.events):
                raise CommerceError(409, "edit_limit", "Check the updated cart before another edit.")
            if data.action == "add" and data.dish_id not in self.menu and not any(
                d["id"] == data.dish_id for turn in self.history[-4:] for d in turn.get("options", [])
            ) and data.dish_id.casefold() not in self.text.split():
                raise CommerceError(409, "menu_required", "Choose a dish from a matching menu first.")
            self.limits = rules.tighter(self.limits, data.limits or CheckoutLimits())
            args = args | {"limits": self.limits.model_dump()}
        elif name == "preview_order":
            self.limits = rules.tighter(self.limits, data)
            args = self.limits.model_dump()
        elif name == "cancel_order":
            if not re.fullmatch(r"(?:please )?(?:cancel|रद्द करो) (?:my )?(?:order )?" + str(data.order_id), self.text):
                raise CommerceError(409, "cancel_denied", "To cancel, type cancel followed by the order ID.")
        value = await self.call(name, args)
        if name == "search_restaurants":
            self.restaurants = value["restaurants"]
        if name == "get_menu":
            value["dishes"] = [d for d in value["dishes"] if self.allowed(d)]
            for dish in value["dishes"]:
                self.menu[dish["id"]] = dish
        if name == "preview_order":
            self.preview(value, 1)
            return None
        if name in ("track_order", "cancel_order"):
            self.order(value)
            return None
        return value

    def finish(self, answer):
        ids = answer.get("dish_ids", [])
        if ids:
            if not isinstance(ids, list) or any(not isinstance(i, str) or i not in self.menu
                                                or not self.allowed(self.menu[i]) for i in ids):
                raise provider.ProviderFailure("ungrounded_reply")
            options = [self.menu[i] for i in dict.fromkeys(ids)][:4]
            lines = [f"{d['name']} · ₹{d['price']} · {d['eta_minutes']} min · 🌶 {d['spice_level']}/5" for d in options]
            lines.append(self.say("Which dish would you like?", "कौन सा व्यंजन चाहिए?", "Kaunsi dish chahiye?"))
            self.answer = {"options": options, "reply": "\n".join(lines)}
        elif answer.get("cart") is True:
            self.answer = {"reply": display_cart(self.cart)}
        elif answer.get("no_match") is True:
            self.answer = {"reply": self.say("No match found. Try another dish?", "कोई मेल नहीं मिला। कुछ और?",
                                             "Match nahi mila. Kuch aur try karein?")}
        else:
            question = answer.get("question")
            if (not isinstance(question, str) or not question.endswith("?") or question.count("?") != 1
                    or len(question) > 250 or rules.INJECTION.search(question)
                    or re.search(r"confirm|approv|password|otp|पुष्टि", question, re.I)):
                raise provider.ProviderFailure("invalid_model_reply")
            self.answer = {"reply": question}

    async def loop(self, tools):
        history = [{k: t[k] for k in ("message", "reply", "options", "order_id") if k in t}
                   for t in self.history[-8:]]
        model = provider.create_provider(tools, rules.for_model({
            "profile": self.profile, "history": history, "limits": self.limits.model_dump(),
            "cart": self.cart, "request": self.request.message,
        }))
        self.usage = model.usage
        for _ in range(MAX_ROUNDS):
            decision = await model.generate()
            if not decision.calls:
                self.finish(decision.answer or {})
                return
            if len(decision.calls) > MAX_CALLS - len(self.events):
                raise provider.ProviderFailure("tool_limit")
            results = []
            for call in decision.calls:
                name = call.get("name")
                if len(decision.calls) > 1 and name not in ("search_restaurants", "get_menu", "view_cart"):
                    raise provider.ProviderFailure("parallel_write_denied")
                results.append(await self.execute(name, call.get("args", {})))
                if self.answer:
                    return
            model.respond(decision.calls, rules.for_model(results))
        raise provider.ProviderFailure("tool_limit")

    async def run(self):
        await self.call("view_cart", {})
        if rules.INJECTION.search(self.text):
            self.fail("unsafe_request", "Please send only your food request.")
            return
        self.limits = rules.tighter(self.limits, rules.parse_limits(self.text))
        if self.request.limits:
            self.limits = rules.tighter(self.limits, self.request.limits)
        if self.text in rules.NO:
            self.answer = {"reply": self.say("No order placed.", "ऑर्डर नहीं किया।", "Order nahi kiya.")}
        elif self.text in rules.YES:
            await self.approve()
        elif self.request.preview_id:
            self.fail("approval_declined", "Approval cancelled. Send edits in a new message.")
        elif re.fullmatch(r"(?:make it|change it to) (?:\d+|\w+)", self.text) and len(self.cart["lines"]) != 1:
            self.answer = {"reply": "Which dish should I change?"}
        else:
            tools = (await self.client.list_tools()).tools
            if {t.name for t in tools} != set(TOOLS):
                raise provider.ProviderFailure("mcp_contract")
            await self.loop(tools)

    async def start(self, token):
        try:
            async with asyncio.timeout(TURN_TIMEOUT):
                port = os.getenv("PORT", "8000")
                url = httpx.URL(os.getenv("GENIE_MCP_URL", f"http://127.0.0.1:{port}/mcp"))
                if (url.host not in {"127.0.0.1", "localhost", "::1"} or url.path != "/mcp"
                        or url.scheme not in {"http", "https"} or url.userinfo or url.query or url.fragment):
                    raise ValueError("Invalid loopback MCP URL")
                async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, trust_env=False,
                                             timeout=10, follow_redirects=False) as http:
                    async with streamable_http_client(str(url), http_client=http) as (reader, writer, _):
                        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=10)) as session:
                            self.client = session
                            await session.initialize()
                            try:
                                await self.run()
                            except CommerceError as exc:
                                self.fail(exc.code, exc.message)
                            except ValidationError:
                                self.fail("invalid_arguments", "Check the requested item and constraints.")
                            except provider.ProviderFailure as exc:
                                self.fail(str(exc), "Please retry later." if str(exc) == "rate_limited"
                                          else "Check your cart and try again.")
        except Exception as exc:
            logger.warning("Genie transport failure (%s)", type(exc).__name__)
            if not self.answer.get("order"):
                self.fail("turn_timeout" if isinstance(exc, TimeoutError) else "mcp_unavailable",
                          "Check your cart and order history before retrying.")
