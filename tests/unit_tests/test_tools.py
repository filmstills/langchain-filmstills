from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool, ToolException
from pydantic import SecretStr

from langchain_filmstills import FilmstillsSearch, FilmstillsToolkit, __version__

from .conftest import KEY, SHOT_ID, Api, clip, refusal, shot

FILTERS = {
    "shot": "wide", "light": "low_key", "color": "teal,orange", "faces": "1", "aspect": "2.39", "kind": "film",
    "decade": "1980", "film": "alien-1979",
}  # fmt: skip
FOUND = {"data": [shot()], "next_cursor": "abc"}


def tools(api: Api) -> dict[str, BaseTool]:
    toolkit = FilmstillsToolkit(api_key=SecretStr(KEY), base_url=api.url)
    return {tool.name: tool for tool in toolkit.get_tools()}


@pytest.fixture(params=["sync", "async"])
def call(request: pytest.FixtureRequest, api: Api) -> Any:
    """Calls a tool as an agent does, and gives its ToolMessage."""

    def invoke(name: str, arguments: dict[str, Any]) -> ToolMessage:
        tool = tools(api)[name]
        tool_call = {"name": name, "args": arguments, "id": "1", "type": "tool_call"}
        message = tool.invoke(tool_call) if request.param == "sync" else asyncio.run(tool.ainvoke(tool_call))
        assert isinstance(message, ToolMessage)
        assert KEY not in repr(message)
        return message

    return invoke


def sent(api: Api) -> tuple[str, str, dict[str, Any]]:
    """The last request: its method, path and parameters."""
    request = api.requests[-1]
    url = urlsplit(request["path"])
    query = {name: values[0] for name, values in parse_qs(url.query).items()}
    return request["method"], url.path, request["json"] or query


def test_toolkit(api: Api) -> None:
    assert list(tools(api)) == [
        "filmstills_search",
        "filmstills_search_by_image",
        "filmstills_search_dialogue",
        "filmstills_similar",
        "filmstills_get_image",
        "filmstills_get_clip",
    ]


def test_search(api: Api, call: Any) -> None:
    api.answer(FOUND)
    message = call("filmstills_search", {"query": "neon rain", **FILTERS, "limit": 5, "cursor": "c"})
    assert sent(api) == ("GET", "/search", {"q": "neon rain", **FILTERS, "limit": "5", "cursor": "c"})
    assert message.status == "success"
    assert message.content == (
        "1. Blade Runner 2049 (2017), dir. Denis Villeneuve, DP Roger Deakins [blade-runner-2049-2017] 02:26:02"
        " | medium, low_key, 2.39:1, orange/brown, 3 faces\n"
        f"   id: {SHOT_ID} | https://filmstills.io/frame/{SHOT_ID}\n"
        "Next page: the same call with cursor=abc"
    )
    assert message.artifact == FOUND
    headers = api.requests[-1]["headers"]
    assert headers["Authorization"] == f"Bearer {KEY}"
    assert headers["User-Agent"].startswith(f"langchain-filmstills/{__version__} filmstills-py/")
    assert "python" not in headers["User-Agent"].lower()  # the site may refuse it


def test_search_by_image(api: Api, call: Any) -> None:
    api.answer({"data": [shot()]})
    message = call("filmstills_search_by_image", {"url": "https://example.com/a.jpg", **FILTERS})
    assert sent(api) == (
        "POST",
        "/search/image",
        {"url": "https://example.com/a.jpg", **FILTERS, "limit": 10},
    )
    assert SHOT_ID in message.content


def test_similar(api: Api, call: Any) -> None:
    api.answer({"data": [shot()]})
    message = call("filmstills_similar", {"id": SHOT_ID, **FILTERS})
    assert sent(api) == ("GET", f"/frames/{SHOT_ID}/similar", {**FILTERS, "limit": "10"})
    assert SHOT_ID in message.content


def line(**changes: Any) -> dict[str, Any]:
    return {
        "text": "You are special.", "time": 10.5, "end": 12.25, "timecode": "00:00:10", "episode": None,
        "film": shot()["film"], "frame": shot(), **changes,
    }  # fmt: skip


def test_search_dialogue(api: Api, call: Any) -> None:
    placeholder = shot(id="NOTHING", placeholder=True, shot="unknown", light="unknown")
    api.answer(
        {
            "data": [
                line(),
                line(end=None, frame=placeholder, film=None, episode={"season": 1, "episode": 2}),
            ],
            "next_cursor": None,
        }
    )
    message = call("filmstills_search_dialogue", {"query": "you are special", "film": "alien-1979"})
    assert sent(api) == ("GET", "/lines", {"q": "you are special", "film": "alien-1979", "limit": "10"})
    first, second = message.content.split("\n2. ")
    assert '"You are special."' in first and "time: 10.5, end: 12.25" in first and f"id: {SHOT_ID}" in first
    assert second == (
        '"You are special." | S01E02 00:00:10 | time: 10.5\n'
        "   no clean shot at this moment: no image and no clip"
    )


def test_get_image(api: Api, call: Any) -> None:
    link = {
        "id": SHOT_ID,
        "width": 1280,
        "height": 536,
        "format": "webp",
        "url": "https://filmstills.io/d/1",
    }
    api.answer({**link, "expires_at": "2026-12-20T12:00:00Z"})
    message = call("filmstills_get_image", {"id": SHOT_ID, "width": 1280})
    assert sent(api) == ("GET", f"/frames/{SHOT_ID}/image", {"w": "1280"})
    assert message.content == (
        "Image 1280x536, webp, works until 2026-12-20T12:00:00Z, no login needed:\nhttps://filmstills.io/d/1"
    )


def test_get_clip_waits(api: Api, call: Any) -> None:
    api.answer(clip("queued"), status=202)
    api.answer(clip("done"))
    message = call("filmstills_get_clip", {"id": SHOT_ID, "time": 10.5, "end": 12.25})
    assert [request["method"] for request in api.requests] == ["POST", "GET"]
    assert api.requests[0]["json"] == {"format": "mp4", "time": 10.5, "end": 12.25}
    assert message.content == (
        "Clip mp4, 2.1 s, with sound, works until 2026-12-20T12:00:00Z, no login needed:\n"
        "https://filmstills.io/c/clp_1.mp4?signature=1"
    )


def test_get_clip_failed(api: Api, call: Any) -> None:
    api.answer(clip("queued"), status=202)
    api.answer(clip("failed"))
    message = call("filmstills_get_clip", {"id": SHOT_ID})
    assert (message.status, message.content) == ("error", "The clip could not be made: Cut failed.")


@pytest.mark.parametrize("kind", ["sync", "async"])
def test_get_clip_not_ready(api: Api, kind: str) -> None:
    api.answer(clip("running"), status=202)
    tool = tools(api)["filmstills_get_clip"].model_copy(update={"wait_seconds": 0})
    text = tool.invoke({"id": SHOT_ID}) if kind == "sync" else asyncio.run(tool.ainvoke({"id": SHOT_ID}))
    assert "Call again with the same arguments" in text


@pytest.mark.parametrize(
    ("name", "arguments", "words"),
    [
        ("filmstills_search", {"query": "x1"}, "fewer filters"),
        ("filmstills_search_by_image", {"url": "https://example.com/a.jpg"}, "fewer filters"),
        ("filmstills_search_dialogue", {"query": "x1"}, "shorter part"),
        ("filmstills_similar", {"id": SHOT_ID}, "fewer filters"),
    ],
)
def test_nothing_found(api: Api, call: Any, name: str, arguments: dict[str, Any], words: str) -> None:
    api.answer({"data": [], "next_cursor": None})
    message = call(name, arguments)
    assert message.status == "success"
    assert words in message.content


def test_errors_are_text(api: Api, call: Any) -> None:
    message = "You have used all API calls of your plan."
    api.answer(refusal("quota_exceeded", message, resets_at="2026-12-21T00:00:00Z"), 429, Retry_After="3600")
    result = call("filmstills_search", {"query": "neon rain"})
    assert result.status == "error"
    assert result.content == (
        f"quota_exceeded: {message} Resets at 2026-12-21T00:00:00Z."
        " Do not repeat the call before that; tell the user."
    )

    api.answers = []
    api.answer(refusal("rate_limited", "Too many requests."), 429, Retry_After="90")
    result = call("filmstills_search", {"query": "neon rain"})
    assert result.content == "rate_limited: Too many requests. Try again in 90 s."

    api.answers = []
    api.answer(refusal("frame_not_found", "No frame with this id."), 404)
    assert call("filmstills_get_image", {"id": "nope"}).content == "frame_not_found: No frame with this id."
    assert call("filmstills_get_image", {"id": ".."}).content == "not a valid id: '..'"


def test_wrong_arguments_are_text(api: Api, call: Any) -> None:
    message = call("filmstills_search", {"query": "neon rain", "decade": "1985", "limit": "many"})
    assert message.status == "error"
    assert message.content.startswith("Wrong arguments. ")
    assert "decade: " in message.content and "'1980'" in message.content and "limit: " in message.content
    assert api.requests == []


def test_one_string(api: Api) -> None:
    api.answer(FOUND)
    assert SHOT_ID in tools(api)["filmstills_search"].invoke("neon rain")
    assert sent(api)[2] == {"q": "neon rain", "limit": "10"}


def test_no_connection() -> None:
    tool = FilmstillsSearch(api_key=SecretStr(KEY), base_url="http://127.0.0.1:1")
    text = tool.invoke({"query": "neon rain"})
    assert "Could not reach" in text and KEY not in text


def test_the_key_stays_secret(api: Api) -> None:
    api.answer(FOUND)
    for tool in tools(api).values():
        assert KEY not in repr(tool) + str(tool) + tool.model_dump_json(
            exclude={"args_schema", "handle_validation_error"}
        )
    for key in (f"fs_{KEY}\nx", f"{KEY}…"):  # an invalid header: httpx would name it in its error
        tool = FilmstillsSearch(api_key=SecretStr(key), base_url=api.url)
        for text in (tool.invoke({"query": "neon"}), asyncio.run(tool.ainvoke({"query": "neon"}))):
            assert "API key has characters" in text and KEY not in text
    assert api.requests == []


def test_space_around_the_key_is_removed(api: Api) -> None:
    api.answer(FOUND)
    FilmstillsSearch(api_key=SecretStr(f"{KEY}\n"), base_url=api.url).invoke({"query": "neon rain"})
    assert api.requests[0]["headers"]["Authorization"] == f"Bearer {KEY}"


def test_exceptions_on_request(api: Api) -> None:
    api.answer(refusal("unauthenticated", "Wrong key."), 401)
    tool = FilmstillsSearch(api_key=SecretStr(KEY), base_url=api.url, handle_tool_error=False)
    with pytest.raises(ToolException, match="unauthenticated: Wrong key."):
        tool.invoke({"query": "neon rain"})


def test_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FILMSTILLS_API_KEY", raising=False)
    with pytest.raises(ValueError, match="FILMSTILLS_API_KEY"):
        FilmstillsToolkit()


def test_input_schemas(api: Api) -> None:
    for tool in tools(api).values():
        schema = tool.get_input_jsonschema()
        assert schema["required"] == [next(iter(schema["properties"]))]  # what is required comes first
        for name, field in schema["properties"].items():
            assert field.get("description"), f"{tool.name}.{name}"


class FakeChatModel(GenericFakeChatModel):
    """Says what it is told to; accepts tools."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        return self


def agent_messages(*calls: tuple[str, dict[str, Any]]) -> Any:
    for number, (name, arguments) in enumerate(calls):
        yield AIMessage("", tool_calls=[{"name": name, "args": arguments, "id": str(number)}])
    yield AIMessage("Done.")


@pytest.mark.parametrize("kind", ["sync", "async"])
def test_agent(api: Api, kind: str) -> None:
    """A whole agent loop: a good call, wrong arguments, a refusal. None of them stops the agent."""
    api.answer(FOUND)
    api.answer(refusal("frame_not_found", "No frame with this id."), 404)
    model = FakeChatModel(
        messages=agent_messages(
            ("filmstills_search", {"query": "neon rain"}),
            ("filmstills_search", {"query": "neon rain", "shot": "huge"}),
            ("filmstills_get_image", {"id": "nope"}),
        )
    )
    agent: Any = create_agent(model, list(tools(api).values()))
    question = {"messages": [{"role": "user", "content": "Find neon rain"}]}
    state = agent.invoke(question) if kind == "sync" else asyncio.run(agent.ainvoke(question))
    answers = [message for message in state["messages"] if isinstance(message, ToolMessage)]
    assert [message.status for message in answers] == ["success", "error", "error"]
    assert state["messages"][-1].content == "Done."
