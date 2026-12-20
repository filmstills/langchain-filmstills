"""Answers of the API as short text for a model: what it needs to choose a shot, not the whole JSON."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from filmstills import APIError, FilmstillsError, QuotaExceededError

Data = Mapping[str, Any]


def shots(answer: Data, nothing: str) -> str:
    found = [_shot(shot) for shot in answer["data"]]
    return _list(found, answer, nothing)


def lines(answer: Data, nothing: str) -> str:
    found = [_line(line) for line in answer["data"]]
    return _list(found, answer, nothing)


def image(link: Data) -> str:
    life = f"works until {link['expires_at']}" if link["expires_at"] else "works for about a month"
    return (
        f"Image {link['width']}x{link['height']}, {link['format']}, {life}, no login needed:\n{link['url']}"
    )


def clip(clip: Data) -> str:
    sound = {True: ", with sound", False: ", no sound"}.get(clip["has_audio"], "")
    length = f", {clip['duration']:g} s" if clip["duration"] else ""
    life = f", works until {clip['expires_at']}" if clip["expires_at"] else ""
    return f"Clip {clip['format']}{length}{sound}{life}, no login needed:\n{clip['url']}"


def error(error: FilmstillsError) -> str:
    if not isinstance(error, APIError):
        return str(error)
    text = f"{error.code}: {error.message}"
    if isinstance(error, QuotaExceededError):
        if error.details.get("resets_at"):
            text += f" Resets at {error.details['resets_at']}."
        return text + " Do not repeat the call before that; tell the user."
    if error.retry_after is not None:
        text += f" Try again in {error.retry_after:g} s."
    return text


def _list(found: list[str], answer: Data, nothing: str) -> str:
    if not found:
        return nothing
    text = "\n".join(f"{number}. {item}" for number, item in enumerate(found, 1))
    if answer.get("next_cursor"):
        text += f"\nNext page: the same call with cursor={answer['next_cursor']}"
    return text


def _shot(shot: Data) -> str:
    look = [shot["shot"], shot["light"], f"{shot['aspect']:g}:1", "/".join(shot["colors"] or [])]
    look.append("1 face" if shot["faces"] == 1 else f"{shot['faces']} faces")
    if not shot["has_preview"]:
        look.append("no clip")
    return f"{_place(shot)} | {', '.join(part for part in look if part)}\n   id: {shot['id']} | {shot['url']}"


def _line(line: Data) -> str:
    end = "" if line["end"] is None else f", end: {line['end']:g}"
    text = f'"{line["text"]}" | {_place(line)} | time: {line["time"]:g}{end}\n   '
    frame = line["frame"]
    if not frame or frame.get("placeholder"):
        return text + "no clean shot at this moment: no image and no clip"
    return text + f"id: {frame['id']} | {frame['url']}"


def _place(item: Data) -> str:
    """The film and the moment: Alien (1979), dir. Ridley Scott, DP Derek Vanlint [alien-1979] 00:35:10."""
    text = ""
    if film := item["film"]:
        text = film["title"] or film["original_title"] or film["slug"]
        if film["year"]:
            text += f" ({film['year']})"
        if film["directors"]:
            text += f", dir. {', '.join(film['directors'])}"
        if film["cinematographers"]:
            text += f", DP {', '.join(film['cinematographers'])}"
        text += f" [{film['slug']}] "
    if episode := item["episode"]:
        text += f"S{episode['season']:02}E{episode['episode']:02} "
    return text + str(item["timecode"])
