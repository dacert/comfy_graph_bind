from __future__ import annotations

import pathlib

import pytest

from comfy_graph_bind.workflow_parser import parse_workflow_json

FIXTURES_DIR = pathlib.Path(__file__).parent / "fixtures"


@pytest.fixture()
def sample_graph():
    return parse_workflow_json(str(FIXTURES_DIR / "sample_workflow.json"))
