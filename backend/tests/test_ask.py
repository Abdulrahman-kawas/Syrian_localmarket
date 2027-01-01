"""A sentence in somebody's own words (contract, section 30)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.api import ask as route
from app.core import rate_limit
from app.core.config import settings
from app.providers.ai.anthropic import AnthropicAi
from app.providers.ai.openai import OpenAiFormat
from app.providers.base import ProviderError
from app.services import asks
from tests.conftest import requires_db
from tests.world import World, ok, refused

WEBSITE = Path(__file__).resolve().parents[2] / "website" / "market"
HEARD = {
    "offers": True,
    "product": "جبنة",
    "category": "dairy_eggs",
    "kind": "sale",
    "place": "any",
    "near": True,
    "most": 50,
    "order": "any",
    "topics": [],
}
NOTHING: dict[str, Any] = {"search": None, "topics": []}


class _Stub:
    """Answers what it was given, and remembers what it was asked."""

    def __init__(self, answer: dict[str, Any] | None) -> None:
        self.answer = answer
        self.asked: list[dict[str, Any]] = []

    def fill(self, **question: Any) -> dict[str, Any]:
        self.asked.append(question)
        if self.answer is None:
            raise ProviderError("unreachable")
        return self.answer


def _sorted(said: str = "بدي جبنة", **changes: Any) -> dict[str, Any]:
    return asks.sort_out(_Stub({**HEARD, **changes}), said)


def _search(**changes: Any) -> dict[str, Any]:
    found: dict[str, Any] = _sorted(**changes)["search"]
    return found


# --- What each service would receive ------------------------------------------
@pytest.mark.parametrize("kind", ["anthropic", "openai"])
def test_a_sentence_goes_without_a_picture(kind: str) -> None:
    seen: list[httpx.Request] = []
    said = json.dumps(HEARD)

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        text = [{"type": "text", "text": said}]
        choice = {"finish_reason": "stop", "message": {"role": "assistant", "content": said}}
        return httpx.Response(
            200, json={"stop_reason": "end_turn", "content": text, "choices": [choice]}
        )

    client = httpx.Client(transport=httpx.MockTransport(handle))
    service: Any = (
        AnthropicAi(api_key="secret", model="m-1", timeout=9, client=client)
        if kind == "anthropic"
        else OpenAiFormat(
            api_key="secret",
            model="m-1",
            timeout=9,
            base_url="https://ai.example.com",
            client=client,
        )
    )
    assert asks.sort_out(service, "بدي جبنة")["search"]["q"] == "جبنة"
    (request,) = seen
    (asked,) = (m for m in json.loads(request.content)["messages"] if m["role"] == "user")
    assert asked["content"] == [{"type": "text", "text": "بدي جبنة"}]


# --- What is made of it -------------------------------------------------------
def test_a_wish_becomes_filters() -> None:
    assert _search() == {
        "q": "جبنة",
        "category": "dairy_eggs",
        "offer_type": "sale",
        "governorate": None,
        "near": True,
        "max_price": 50,
        "sort": None,
    }
    there = _search(place="SY-HL", kind="free", order="discount", most=0)
    assert (there["governorate"], there["near"]) == ("SY-HL", False)  # the place they named
    assert (there["offer_type"], there["sort"], there["max_price"]) == ("free", "discount", None)


def test_only_what_we_know_gets_through() -> None:
    odd = _search(category="shoes", kind="stolen", place="SY-XX", near="yes", most="9", order=3)
    assert odd == {
        "q": "جبنة",
        "category": None,
        "offer_type": None,
        "governorate": None,
        "near": False,
        "max_price": None,
        "sort": None,
    }
    assert _search(most=-5)["max_price"] is None and _search(most=True)["max_price"] is None
    assert _search(category=["bread"])["category"] is None
    made_up = _sorted(offers=False, topics=["pay", "refund", 7, ["pay"], "pay", "line", "cancel"])
    assert made_up == {"search": None, "topics": ["pay", "line", "cancel"]}
    assert _sorted(offers=False, topics=["pay", "line", "cancel", "what"])["topics"][-1] == "cancel"
    for topics in (None, "pay", {"pay": 1}, 3):
        assert _sorted(offers="true", topics=topics) == NOTHING


def test_a_name_is_a_name() -> None:
    assert _search(product="  جبنة  بلدية ")["q"] == "جبنة بلدية"
    assert _search(product="<b>milk</b> 3%")["q"] == "b milk b 3%"
    assert _search(product="call 0944 123 456")["q"] == "call"
    assert _search(product="")["q"] is None and _search(product=None)["q"] is None
    long = _search(product="كلمة " * 40)["q"]
    assert len(long) <= 40 and not long.endswith(" ")


def test_no_phone_number_and_no_address_leave_us() -> None:
    model = _Stub(HEARD)
    asks.sort_out(model, "بدي جبنة بأقل من ١٠٠٠٠ ورقمي 0944 123 456 وإيميلي a.b@example.com شكرا")
    (asked,) = model.asked
    assert asked["question"] == "بدي جبنة بأقل من 10000 ورقمي وإيميلي شكرا"
    assert "picture" not in asked
    # Nothing is left to ask about, so nobody is asked.
    assert asks.sort_out(model, "+963 944 123 456") == NOTHING and len(model.asked) == 1


def test_the_form_leaves_nothing_open() -> None:
    assert asks.FORM["additionalProperties"] is False
    assert asks.FORM["required"] == list(asks.FORM["properties"]) == list(HEARD)
    for topic in asks.TOPICS:
        assert f"- {topic}: " in asks.RULES


# --- The answers, which are ours ----------------------------------------------
def test_every_topic_has_its_answer_on_the_website() -> None:
    """The machine names an answer, and the website has the words of it."""
    words = (WEBSITE / "help.js").read_text(encoding="utf-8")
    assert re.findall(r"^  (\w+): \[", words, re.MULTILINE) == list(asks.TOPICS)


# --- The route ----------------------------------------------------------------
@requires_db
def test_off_until_somebody_pays_for_it(world: World) -> None:
    answer = world.person().request("POST", "/ask", json={"text": "كيف بحجز؟"})
    assert answer.status_code == 501
    refused(answer, "FEATURE_OFF")


@requires_db
def test_ask(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    model = _Stub({**HEARD, "topics": ["reserve"]})
    monkeypatch.setattr(route, "ai", lambda: model)
    person = world.person()
    heard = ok(person.request("POST", "/ask", json={"text": "بدي جبنة، وكيف بحجزها؟"}))
    assert heard["topics"] == ["reserve"]
    assert heard["search"]["max_price"] == "50.00"
    # What was understood is exactly what the list of offers takes.
    search = heard["search"]
    filters = {k: search[k] for k in ("q", "category", "offer_type", "max_price")}
    assert person.get("/listings", governorate="SY-DI", **filters)["items"] == []


@requires_db
def test_only_members_and_so_many_a_day(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    model = _Stub(HEARD)
    monkeypatch.setattr(route, "ai", lambda: model)
    assert world.client.post("/api/v1/ask", json={"text": "جبنة"}).status_code == 401
    person = world.person()
    for text in ("", " a ", "x" * 201, None):
        refused(person.request("POST", "/ask", json={"text": text}), "VALIDATION_ERROR")
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setitem(rate_limit._BUDGETS, "ask", (2, 86400))
    monkeypatch.setitem(rate_limit._BUDGETS, "ask_total", (3, 86400))
    ok(person.request("POST", "/ask", json={"text": "جبنة"}))
    ok(person.request("POST", "/ask", json={"text": "لبن"}))
    refused(person.request("POST", "/ask", json={"text": "حليب"}), "RATE_LIMITED")
    other = world.person()
    ok(other.request("POST", "/ask", json={"text": "حليب"}))
    refused(other.request("POST", "/ask", json={"text": "خبز"}), "RATE_LIMITED")
    assert len(model.asked) == 3


@requires_db
def test_trouble_is_said_politely(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(route, "ai", lambda: _Stub(None))
    answer = world.person().request("POST", "/ask", json={"text": "سؤال خاص"})
    assert answer.status_code == 503
    refused(answer, "SERVICE_UNAVAILABLE")
    assert "خاص" not in caplog.text
