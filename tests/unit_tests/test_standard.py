"""LangChain's standard unit tests, for every tool."""

from __future__ import annotations

from typing import Any

import pytest
from langchain_core.tools import BaseTool
from langchain_tests.unit_tests import ToolsUnitTests

from tests.cases import CASES


@pytest.mark.parametrize("case", CASES, ids=lambda case: case[0].__name__)
class TestStandard(ToolsUnitTests):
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
        return {"api_key": "fs_test"}

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        params: dict[str, Any] = self.case[1]
        return params

    @property
    def init_from_env_params(self) -> tuple[dict[str, str], dict[str, Any], dict[str, Any]]:
        return {"FILMSTILLS_API_KEY": "fs_env"}, {}, {"api_key": "fs_env"}
