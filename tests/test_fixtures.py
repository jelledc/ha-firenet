"""Guardrails for the recorded /status fixtures.

Every fixture is a real capture, scrubbed of anything identifying, and named
status_<model>_<operating mode>_<stove state>.json after what it contains.
"""

import json
import re

import pytest

from custom_components.firenet.api.status import StoveStatus

from .conftest import FIXTURES, STOVE_ID, STOVE_NAME

STATUS_FIXTURES = sorted(FIXTURES.glob("status_*.json"))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def test_there_are_status_fixtures() -> None:
    assert STATUS_FIXTURES


@pytest.mark.parametrize("path", STATUS_FIXTURES, ids=lambda path: path.name)
def test_fixture_is_scrubbed(path) -> None:
    body = json.loads(path.read_text())

    assert body["name"] == STOVE_NAME
    assert body["stoveID"] == STOVE_ID


@pytest.mark.parametrize("path", STATUS_FIXTURES, ids=lambda path: path.name)
def test_fixture_is_named_after_what_it_contains(path) -> None:
    body = json.loads(path.read_text())
    status = StoveStatus.from_json(body)
    mode = status.operating_mode
    state = status.state

    # MANUAL is 0, so compare with None rather than relying on truthiness.
    mode = "unknown" if mode is None else mode.name.lower()
    state = "unknown" if state is None else state.value

    expected = f"status_{_slug(body['stoveType'])}_{mode}_{state}.json"
    assert path.name == expected
