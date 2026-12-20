"""LangChain's standard integration tests, for every tool, with the real API.

They need FILMSTILLS_API_KEY and spend calls of its plan. FILMSTILLS_BASE_URL points them at another server.
"""

from __future__ import annotations

import os
from typing import Any

import pytest
from langchain_core.tools import BaseTool
from langchain_tests.integration_tests import ToolsIntegrationTests

from langchain_filmstills.tools import BASE_URL
from tests.cases import CASES

pytestmark = pytest.mark.skipif("FILMSTILLS_API_KEY" not in os.environ, reason="no FILMSTILLS_API_KEY")


@pytest.mark.parametrize("case", CASES, ids=lambda case: case[0].__name__)
class TestStandard(ToolsIntegrationTests):
    case: Any

    @pytest.fixture(autouse=True)
    def choose(self, case: Any) -> None:
        self.case = case

    @property
    def tool_constructor(self) -> type[BaseTool]:
        tool: type[BaseTool] = self.case[0]
        return tool

    @property
    def tool_constructor_params(self) -> dict[str, Any]:
        return {"base_url": os.environ.get("FILMSTILLS_BASE_URL", BASE_URL)}

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        params: dict[str, Any] = self.case[1]
        return params

    def test_answer_is_not_an_error(self, tool: BaseTool) -> None:
        """The tests above accept errors too: the tools give them to the model as text."""
        message = tool.invoke(
            {"name": tool.name, "args": self.tool_invoke_params_example, "id": "1", "type": "tool_call"}
        )
        assert message.status == "success", message.content
        assert "http" in message.content
