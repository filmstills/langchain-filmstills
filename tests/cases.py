"""Every tool with arguments that work, for LangChain's standard tests."""

from __future__ import annotations

from typing import Any

from langchain_filmstills import (
    FilmstillsDialogueSearch,
    FilmstillsGetClip,
    FilmstillsGetImage,
    FilmstillsImageSearch,
    FilmstillsSearch,
    FilmstillsSimilar,
)
from langchain_filmstills.tools import FilmstillsTool

SHOT_ID = "1RNJ47E65GH2BH8VGS9ZM5H3BV"
CASES: list[tuple[type[FilmstillsTool], dict[str, Any]]] = [
    (FilmstillsSearch, {"query": "neon rain at night", "limit": 3}),
    (FilmstillsImageSearch, {"url": f"https://filmstills.io/frame/{SHOT_ID}", "limit": 3}),
    (FilmstillsDialogueSearch, {"query": "you are special", "limit": 3}),
    (FilmstillsSimilar, {"id": SHOT_ID, "limit": 3}),
    (FilmstillsGetImage, {"id": SHOT_ID}),
    (FilmstillsGetClip, {"id": SHOT_ID}),
]
