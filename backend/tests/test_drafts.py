"""The words of an offer, read from its picture (contract, section 22)."""

from __future__ import annotations

import base64
import io
import json
from typing import Any

import httpx
import pytest
from PIL import Image

from app.api import drafts as route
from app.core import rate_limit
from app.core.config import settings
from app.providers.ai.anthropic import AnthropicAi
from app.providers.ai.openai import OpenAiFormat
from app.providers.base import ProviderError
from app.services import drafts
from tests.conftest import requires_db
from tests.world import World, ok, refused

FORM = {"type": "object"}
SEEN = {
    "found": True,
    "title": "جبنة بيضا، كيلو",
    "category": "dairy_eggs",
    "description": "قطع مرتبة.",
}


def _photo(width: int = 1600, height: int = 1200, **save: Any) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "#c9a24b").save(buffer, "JPEG", **save)
    return buffer.getvalue()


# --- What each service would receive ------------------------------------------
def _service(kind: str, answer: httpx.Response, seen: list[httpx.Request]) -> Any:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return answer

    client = httpx.Client(transport=httpx.MockTransport(handle))
    if kind == "anthropic":
        return AnthropicAi(api_key="secret", model="m-1", timeout=9, client=client)
    address = "https://ai.example.com/v1/"
    return OpenAiFormat(api_key="secret", model="m-1", timeout=9, base_url=address, client=client)


def _fill(service: Any) -> dict[str, Any]:
    filled: dict[str, Any] = service.fill(rules="R", question="Q", picture=b"jpeg", form=FORM)
    return filled


def _said(text: str, stop: str = "end_turn") -> httpx.Response:
    blocks = [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]
    return httpx.Response(200, json={"stop_reason": stop, "content": blocks})


def _chose(text: str | None, stop: str = "stop", refusal: str | None = None) -> httpx.Response:
    message = {"role": "assistant", "content": text, "refusal": refusal}
    return httpx.Response(200, json={"choices": [{"finish_reason": stop, "message": message}]})


def test_anthropic_gets_a_picture_and_a_form() -> None:
    seen: list[httpx.Request] = []
    assert _fill(_service("anthropic", _said(json.dumps(SEEN)), seen)) == SEEN
    (request,) = seen
    assert str(request.url) == "https://api.anthropic.com/v1/messages"
    assert request.headers["x-api-key"] == "secret"
    assert request.headers["anthropic-version"] == "2026-10-21"
    body = json.loads(request.content)
    assert set(body) == {"model", "max_tokens", "system", "messages", "output_config"}
    assert (body["model"], body["system"]) == ("m-1", "R")
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": FORM}
    picture, question = body["messages"][0]["content"]
    assert base64.b64decode(picture["source"]["data"]) == b"jpeg"
    assert picture["source"]["media_type"] == "image/jpeg"
    assert question == {"type": "text", "text": "Q"}


def test_the_other_format_gets_the_same() -> None:
    seen: list[httpx.Request] = []
    assert _fill(_service("openai", _chose(json.dumps(SEEN)), seen)) == SEEN
    (request,) = seen
    assert str(request.url) == "https://ai.example.com/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer secret"
    body = json.loads(request.content)
    assert body["messages"][0] == {"role": "system", "content": "R"}
    picture, question = body["messages"][1]["content"]
    assert picture["image_url"]["url"] == "data:image/jpeg;base64,anBlZw=="
    assert question == {"type": "text", "text": "Q"}
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["response_format"]["json_schema"]["schema"] == FORM


@pytest.mark.parametrize(
    ("kind", "answer"),
    [
        ("anthropic", httpx.Response(401, json={"error": "secret"})),
        ("anthropic", _said("{}", stop="refusal")),
        ("anthropic", _said('{"found": tr', stop="max_tokens")),
        ("anthropic", _said("{}", stop="schema_enforcement_failed")),
        ("anthropic", _said("no form")),
        ("anthropic", _said("[1]")),
        ("anthropic", httpx.Response(200, json={"stop_reason": "end_turn"})),
        ("openai", httpx.Response(500)),
        ("openai", _chose("{}", stop="length")),
        ("openai", _chose("{}", stop="content_filter")),
        ("openai", _chose(None, refusal="I cannot")),
        ("openai", _chose(None)),
        ("openai", _chose("[1]")),
        ("openai", httpx.Response(200, json={"choices": []})),
    ],
)
def test_half_an_answer_is_none(kind: str, answer: httpx.Response) -> None:
    with pytest.raises(ProviderError) as problem:
        _fill(_service(kind, answer, []))
    assert "secret" not in str(problem.value)


# --- What may be written ------------------------------------------------------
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


def _draft(**changes: Any) -> dict[str, Any]:
    return drafts.write(_Stub({**SEEN, **changes}), b"", "ar")


@pytest.mark.parametrize(
    "said",
    [
        "صالحة لحد 12/2027.",
        "تاريخها 3.4.2027.",
        "طازجة اليوم.",
        "آمنة للأطفال.",
        "خالي من الغلوتين.",
        "بسعر 500 ل.س.",
        "Fresh from the oven.",
        "Best before May.",
        "Gluten-free and healthy.",
        "Costs $3.",
        "Contains milk.",
    ],
)
def test_no_word_about_date_price_or_safety(said: str) -> None:
    drawn = _draft(description=f"قطع مرتبة بعلبة. {said} لون أبيض.")
    assert drawn["description"] == "قطع مرتبة بعلبة. لون أبيض."


def test_names_lose_only_the_word() -> None:
    assert _draft(title="جبنة طازجة، كيلو")["title"] == "جبنة، كيلو"
    assert _draft(title="خبز عربي")["title"] == "خبز عربي"
    assert _draft(title="طازج")["title"] is None


def test_no_phone_number_and_not_too_long() -> None:
    assert "0944" not in _draft(description="علبة كرتون 0944 123 456 بيضا.")["description"]
    long = _draft(title="كلمة " * 60, description="كلمة طويلة " * 200)
    assert len(long["title"]) <= 80 and len(long["description"]) <= 300


def test_a_picture_of_something_else() -> None:
    nothing = {"found": False, "title": None, "category": None, "description": None}
    assert _draft(found=False) == nothing
    assert _draft(category="shoes") == nothing
    assert _draft(found="yes") == nothing


# --- The route ----------------------------------------------------------------
def _send(person: Any, raw: bytes, kind: str = "image/jpeg", **data: str) -> Any:
    files = {"file": ("photo.jpg", raw, kind)}
    return person.request("POST", "/listings/draft", files=files, data=data)


@requires_db
def test_off_until_somebody_pays_for_it(world: World) -> None:
    person = world.person()
    assert person.get("/config")["features"]["ai"] is False
    answer = _send(person, _photo())
    assert answer.status_code == 501
    refused(answer, "FEATURE_OFF")


@requires_db
def test_a_draft_from_a_picture(world: World, monkeypatch) -> None:
    model = _Stub(SEEN)
    monkeypatch.setattr(route, "ai", lambda: model)
    person = world.person()
    exif = Image.Exif()
    exif[0x010F] = "MyCamera"
    assert ok(_send(person, _photo(exif=exif), lang="en")) == SEEN
    (asked,) = model.asked
    sent = Image.open(io.BytesIO(asked["picture"]))
    # Small, and without a word about the camera or the place.
    assert (sent.format, sent.size) == ("JPEG", (640, 480))
    assert b"MyCamera" not in asked["picture"] and not sent.getexif()
    assert "English" in asked["question"]
    assert asked["form"]["additionalProperties"] is False
    assert set(asked["form"]["required"]) == set(asked["form"]["properties"])


@requires_db
def test_only_members_pictures_and_so_many_a_day(world: World, monkeypatch) -> None:
    model = _Stub(SEEN)
    monkeypatch.setattr(route, "ai", lambda: model)
    visitor = world.client.post("/api/v1/listings/draft", files={"file": ("a", b"x", "image/png")})
    assert visitor.status_code == 401
    person = world.person()
    refused(_send(person, b"<html>"), "UNSUPPORTED_MEDIA")
    refused(_send(person, _photo(), "text/html"), "UNSUPPORTED_MEDIA")
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setitem(rate_limit._BUDGETS, "draft", (2, 86400))
    monkeypatch.setitem(rate_limit._BUDGETS, "draft_total", (3, 86400))
    ok(_send(person, _photo()))
    ok(_send(person, _photo()))
    refused(_send(person, _photo()), "RATE_LIMITED")
    other = world.person()
    ok(_send(other, _photo()))
    refused(_send(other, _photo()), "RATE_LIMITED")  # everybody together
    assert len(model.asked) == 3


@requires_db
def test_trouble_is_said_politely(world: World, monkeypatch) -> None:
    monkeypatch.setattr(route, "ai", lambda: _Stub(None))
    answer = _send(world.person(), _photo())
    assert answer.status_code == 503
    refused(answer, "SERVICE_UNAVAILABLE")
