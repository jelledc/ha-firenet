"""Shared fixtures: Home Assistant is real, only Firenet's HTTP endpoints are faked."""

from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

FIXTURES = Path(__file__).parent / "fixtures"

BASE_URL = "https://www.rika-firenet.com"
LOGIN_URL = f"{BASE_URL}/web/login"
SUMMARY_URL = f"{BASE_URL}/web/summary"

EMAIL = "Owner@Example.com"
PASSWORD = "correct horse"
STOVE_ID = "12345678"
STOVE_NAME = "Living room stove"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/firenet in every test."""


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text()


def login_accepted(aioclient_mock: AiohttpClientMocker) -> None:
    """Firenet accepts the credentials: 302 to the summary page."""
    aioclient_mock.post(LOGIN_URL, status=302, headers={"Location": "/web/summary"})


def login_rejected(aioclient_mock: AiohttpClientMocker) -> None:
    """Firenet rejects the credentials: 302 back to the login page."""
    aioclient_mock.post(LOGIN_URL, status=302, headers={"Location": "/web/login"})


def summary(aioclient_mock: AiohttpClientMocker, fixture: str = "summary.html") -> None:
    aioclient_mock.get(
        SUMMARY_URL,
        text=fixture_text(fixture),
        headers={"Content-Type": "text/html; charset=utf-8"},
    )


@pytest.fixture
def firenet(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """An account with one stove that accepts EMAIL / PASSWORD."""
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    return aioclient_mock
