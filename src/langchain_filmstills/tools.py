"""LangChain tools over the filmstills client."""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Callable
from typing import Any, Literal

from filmstills import AsyncFilmstills, ClipError, Filmstills, FilmstillsError, types
from filmstills import __version__ as client_version
from langchain_core.tools import ArgsSchema, BaseTool, ToolException
from langchain_core.utils import secret_from_env
from pydantic import BaseModel, Field, SecretStr, ValidationError

from langchain_filmstills import _format
from langchain_filmstills._version import __version__

BASE_URL = "https://filmstills.io/api/v1"
USER_AGENT = f"langchain-filmstills/{__version__} filmstills-py/{client_version}"
NOTHING = "No shots found. Describe one frame in simpler words, or use fewer filters."

api_key_from_env = secret_from_env(
    "FILMSTILLS_API_KEY",
    error_message="No API key: pass api_key or set FILMSTILLS_API_KEY. "
    "Get a key at https://filmstills.io/account/api",
)


def _explain_arguments(error: Any) -> str:
    """Wrong arguments, in words: the model can correct them and call again."""
    if not isinstance(error, ValidationError):
        return "Wrong arguments."
    problems = (f"{'.'.join(map(str, item['loc'][:1]))}: {item['msg']}" for item in error.errors())
    return "Wrong arguments. " + "; ".join(dict.fromkeys(problems))


class FilmstillsTool(BaseTool):
    """Base of the filmstills tools: short text for the model, the whole answer of the API in the artifact."""

    api_key: SecretStr = Field(default_factory=api_key_from_env)
    """Defaults to the FILMSTILLS_API_KEY environment variable."""

    base_url: str = BASE_URL

    response_format: Literal["content", "content_and_artifact"] = "content_and_artifact"
    handle_tool_error: bool | str | Callable[[ToolException], str] | None = True
    handle_validation_error: Any = _explain_arguments

    @abstractmethod
    def _request(self, client: Any, *args: Any, **arguments: Any) -> Any:
        """Calls the client: the sync one gives the answer, the async one something to await."""

    async def _arequest(self, client: Any, *args: Any, **arguments: Any) -> Any:
        return await self._request(client, **arguments)

    @abstractmethod
    def _text(self, answer: Any) -> str:
        """The answer for the model."""

    def _run(self, first: str | None = None, /, **arguments: Any) -> tuple[str, Any]:
        try:
            # A client per call: nothing to close, and async calls do not depend on one event loop.
            with Filmstills(self._key(), base_url=self.base_url) as client:
                client._http.headers["User-Agent"] = USER_AGENT
                answer = self._request(client, **self._arguments(first, arguments))
            return self._text(answer), answer
        except (FilmstillsError, ValueError) as error:
            raise self._refusal(error) from error

    async def _arun(self, first: str | None = None, /, **arguments: Any) -> tuple[str, Any]:
        try:
            async with AsyncFilmstills(self._key(), base_url=self.base_url) as client:
                client._http.headers["User-Agent"] = USER_AGENT
                answer = await self._arequest(client, **self._arguments(first, arguments))
            return self._text(answer), answer
        except (FilmstillsError, ValueError) as error:
            raise self._refusal(error) from error

    def _key(self) -> str:
        """The key, fit for a header: the error about a bad header would show it to the model."""
        key = self.api_key.get_secret_value().strip()
        if not (key.isascii() and key.isprintable()):
            raise ToolException(
                "The filmstills API key has characters that no key has. Check FILMSTILLS_API_KEY."
            )
        return key

    def _arguments(self, first: str | None, arguments: dict[str, Any]) -> dict[str, Any]:
        """tool.invoke("text") comes as one string without a name: it is the first argument."""
        if first is None:
            return arguments
        schema: Any = self.args_schema
        return dict(schema.model_validate({next(iter(schema.model_fields)): first}))

    @staticmethod
    def _refusal(error: Exception) -> ToolException:
        return ToolException(_format.error(error) if isinstance(error, FilmstillsError) else str(error))


class Filters(BaseModel):
    shot: types.ShotSize | None = Field(
        None,
        description="Shot size, guessed from faces: wide means no large face, so it can be a detail shot.",
    )
    light: types.Light | None = Field(None, description="low_key is dark, high_key is bright.")
    color: str | None = Field(
        None,
        description="Color in the shot: red, orange, yellow, green, teal, blue, purple, pink or brown, or two "
        'joined by a comma ("teal,orange") that are both in it. bw, alone, is black and white.',
    )
    faces: types.Faces | None = Field(
        None,
        description="Exactly this many faces in the frame (3+ is three or more). Strict: set it only when the "
        "user asks how many people are in the shot.",
    )
    aspect: types.Aspect | None = Field(None, description="Aspect ratio of the frame.")
    kind: types.Kind | None = Field(
        None, description="film is live action, animation is animated, series is TV series of both kinds."
    )
    decade: types.Decade | None = Field(None, description="Decade of release.")
    film: str | None = Field(
        None, description='Search inside one film: its slug from a result, like "blade-runner-2049-2017".'
    )


class ShotId(BaseModel):
    id: str = Field(description="Shot id from a result, 26 characters.")


class Description(BaseModel):
    query: str = Field(
        description="What one frame of the shot shows, in English, 2-200 characters: people, objects, place, "
        'light, framing. Example: "low-angle close-up of a man in neon light, rain".'
    )


class ImageUrl(BaseModel):
    url: str = Field(description="Public http(s) link to a JPEG, PNG or WebP image, up to 5 MB.")


# The fields of the last base come first: what is required, then the filters.
class SearchInput(Filters, Description):
    limit: int = Field(10, description="How many shots, 1-60.")
    cursor: str | None = Field(None, description="Cursor of the next page, from the previous answer.")


class ImageSearchInput(Filters, ImageUrl):
    limit: int = Field(10, description="How many shots, 1-120.")


class SimilarInput(Filters, ShotId):
    limit: int = Field(10, description="How many shots, 1-60.")


class DialogueSearchInput(BaseModel):
    query: str = Field(description="The line or a part of it, in English, 2-200 characters.")
    film: str | None = Field(
        None, description='Search inside one film: its slug from a result, like "blade-runner-2049-2017".'
    )
    limit: int = Field(10, description="How many lines, 1-50.")
    cursor: str | None = Field(None, description="Cursor of the next page, from the previous answer.")


class GetImageInput(ShotId):
    width: int = Field(960, description="Width in pixels: 480, 960, 1280 or 1920.")


class GetClipInput(ShotId):
    format: types.ClipFormat = Field("mp4", description="mp4 is best for editing; gif has no sound.")
    time: float | None = Field(
        None,
        description="Only for a line of dialogue: its time from the result. The clip covers the whole line.",
    )
    end: float | None = Field(None, description="Only for a line of dialogue: its end from the result.")


class FilmstillsSearch(FilmstillsTool):
    """Finds shots by a description of what one frame shows.

    ```python
    from langchain_filmstills import FilmstillsSearch

    tool = FilmstillsSearch()  # reads FILMSTILLS_API_KEY, or pass api_key="fs_…"
    print(tool.invoke({"query": "neon rain at night", "shot": "wide", "limit": 5}))
    ```
    """

    name: str = "filmstills_search"
    description: str = (
        "Search shots from real films by what is in the picture. The search sees one still frame of each shot: "
        "describe in English what that ONE frame shows (people, objects, place, light, framing). Motion, sound, "
        "plot and what happens next do not help, so leave them out. Use filters only for what the user asked for. "
        "Returns shots with their film, timecode, look, id and page link. If they do not fit, rephrase or take "
        "the next page."
    )
    args_schema: ArgsSchema | None = SearchInput

    def _request(self, client: Any, *, query: str, **filters: Any) -> Any:
        return client.search(query, **filters)

    def _text(self, answer: Any) -> str:
        return _format.shots(answer, NOTHING)


class FilmstillsImageSearch(FilmstillsTool):
    """Finds shots that look like the image behind a public link."""

    name: str = "filmstills_search_by_image"
    description: str = (
        "Find shots from real films that look like an image at a public link: the same composition, light and "
        "color. For a shot you already found, use filmstills_similar. Returns shots with their film, timecode, "
        "look, id and page link."
    )
    args_schema: ArgsSchema | None = ImageSearchInput

    def _request(self, client: Any, **arguments: Any) -> Any:
        return client.search_by_image(**arguments)

    def _text(self, answer: Any) -> str:
        return _format.shots(answer, "No shots found. Use fewer filters.")


class FilmstillsDialogueSearch(FilmstillsTool):
    """Finds where a line of dialogue is spoken."""

    name: str = "filmstills_search_dialogue"
    description: str = (
        "Find where a line of dialogue is spoken in real films, by the line or a part of it, in English. Lines "
        "are transcribed from the audio, so the wording can differ a little or a line can be missing; without an "
        "exact match, lines with most of the words come back. Returns the line with its time and end, the film "
        "and the id of the shot on screen at that moment."
    )
    args_schema: ArgsSchema | None = DialogueSearchInput

    def _request(self, client: Any, *, query: str, **arguments: Any) -> Any:
        return client.lines(query, **arguments)

    def _text(self, answer: Any) -> str:
        return _format.lines(answer, "No lines found. Try a shorter part of the line.")


class FilmstillsSimilar(FilmstillsTool):
    """Finds shots that look like a shot from another result."""

    name: str = "filmstills_similar"
    description: str = (
        "Find more shots from real films that look like a shot you already found, by its id. Returns shots with "
        "their film, timecode, look, id and page link."
    )
    args_schema: ArgsSchema | None = SimilarInput

    def _request(self, client: Any, *, id: str, **arguments: Any) -> Any:
        return client.similar(id, **arguments)

    def _text(self, answer: Any) -> str:
        return _format.shots(answer, "No similar shots found. Use fewer filters.")


class FilmstillsGetImage(FilmstillsTool):
    """Gives a link to the image of a shot."""

    name: str = "filmstills_get_image"
    description: str = (
        "Get a link to the image file of a shot, by its id. For shots the user wants to keep or open: above "
        "480 px each link counts as a download in the user's plan and works for 1 hour."
    )
    args_schema: ArgsSchema | None = GetImageInput

    def _request(self, client: Any, *, id: str, width: int) -> Any:
        return client.image(id, width=width)

    def _text(self, answer: Any) -> str:
        return _format.image(answer)


class FilmstillsGetClip(FilmstillsTool):
    """Orders a video clip of a shot, waits for it and gives a link to the file."""

    name: str = "filmstills_get_clip"
    description: str = (
        "Get a link to a short video clip of a shot, by its id: the whole shot from cut to cut, or the whole "
        "line of dialogue if you pass its time and end. Only for shots the user wants to keep: clips are limited "
        "by the user's plan. Making a clip can take a minute; the link works for 1 hour."
    )
    args_schema: ArgsSchema | None = GetClipInput

    wait_seconds: float = 120.0
    """How long to wait for the clip. When it is not ready, the model is told to call again."""

    def _request(self, client: Any, *, id: str, **arguments: Any) -> Any:
        clip = client.order_clip(id, **arguments)
        if clip["status"] == "done":
            return clip
        try:
            return client.wait_for_clip(clip["id"], timeout=self.wait_seconds)
        except ClipError:  # failed, or not ready in time: the clip itself says which
            return client.clip(clip["id"])

    async def _arequest(self, client: Any, *, id: str, **arguments: Any) -> Any:
        clip = await client.order_clip(id, **arguments)
        if clip["status"] == "done":
            return clip
        try:
            return await client.wait_for_clip(clip["id"], timeout=self.wait_seconds)
        except ClipError:
            return await client.clip(clip["id"])

    def _text(self, answer: Any) -> str:
        if answer["status"] == "failed":
            raise ToolException(f"The clip could not be made: {answer['error'] or 'unknown reason'}")
        if answer["status"] != "done":
            return "The clip is still being made. Call again with the same arguments in a minute: it is the same clip."
        return _format.clip(answer)
