"""All filmstills tools at once."""

from __future__ import annotations

from langchain_core.tools import BaseTool, BaseToolkit
from pydantic import Field, SecretStr

from langchain_filmstills.tools import (
    BASE_URL,
    FilmstillsDialogueSearch,
    FilmstillsGetClip,
    FilmstillsGetImage,
    FilmstillsImageSearch,
    FilmstillsSearch,
    FilmstillsSimilar,
    api_key_from_env,
)


class FilmstillsToolkit(BaseToolkit):
    """Every filmstills tool, with one API key.

    ```python
    from langchain.agents import create_agent
    from langchain_filmstills import FilmstillsToolkit

    agent = create_agent("anthropic:claude-sonnet-5-5", FilmstillsToolkit().get_tools())
    ```
    """

    api_key: SecretStr = Field(default_factory=api_key_from_env)
    """Defaults to the FILMSTILLS_API_KEY environment variable."""

    base_url: str = BASE_URL

    def get_tools(self) -> list[BaseTool]:
        """The tools, ready for an agent."""
        return [
            FilmstillsSearch(api_key=self.api_key, base_url=self.base_url),
            FilmstillsImageSearch(api_key=self.api_key, base_url=self.base_url),
            FilmstillsDialogueSearch(api_key=self.api_key, base_url=self.base_url),
            FilmstillsSimilar(api_key=self.api_key, base_url=self.base_url),
            FilmstillsGetImage(api_key=self.api_key, base_url=self.base_url),
            FilmstillsGetClip(api_key=self.api_key, base_url=self.base_url),
        ]
