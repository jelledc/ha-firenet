"""Adding Firenet from Settings -> Devices & services."""

import json
from pathlib import Path

import aiohttp
import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firenet.const import DOMAIN

from .conftest import (
    EMAIL,
    LOGIN_URL,
    PASSWORD,
    STOVE_NAME,
    SUMMARY_URL,
    login_accepted,
    login_rejected,
    summary,
)


async def _start_flow(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_valid_credentials_create_an_entry(hass: HomeAssistant, firenet) -> None:
    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == STOVE_NAME
    assert result["data"] == {CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD}
    assert result["result"].unique_id == EMAIL.lower()


async def test_http_fake_intercepts_the_integrations_own_session(
    hass: HomeAssistant, firenet
) -> None:
    """The integration uses its own cookie session; the fake must still see it."""
    result = await _start_flow(hass)
    await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD}
    )

    login_calls = [call for call in firenet.mock_calls if str(call[1]) == LOGIN_URL]
    assert login_calls, "the login POST did not reach the HTTP fake"
    method, _url, data, _headers = login_calls[0]
    assert method == "POST"
    assert data == {"email": EMAIL, "password": PASSWORD}


async def test_rejected_credentials_show_invalid_auth_and_can_be_corrected(
    hass: HomeAssistant, aioclient_mock
) -> None:
    login_rejected(aioclient_mock)
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: "wrong"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    "firenet_down",
    [
        pytest.param(
            lambda mock: mock.post(LOGIN_URL, exc=aiohttp.ClientConnectionError()),
            id="login unreachable",
        ),
        pytest.param(
            lambda mock: mock.post(LOGIN_URL, exc=TimeoutError()),
            id="login times out",
        ),
        pytest.param(
            lambda mock: mock.post(LOGIN_URL, status=503, text="Application error"),
            id="login answers 503",
        ),
        pytest.param(
            lambda mock: mock.post(
                LOGIN_URL, status=302, headers={"Location": "/maintenance"}
            ),
            id="login redirects somewhere unexpected",
        ),
        pytest.param(
            lambda mock: (
                login_accepted(mock),
                mock.get(SUMMARY_URL, exc=aiohttp.ClientConnectionError()),
            ),
            id="summary unreachable",
        ),
        pytest.param(
            lambda mock: (
                login_accepted(mock),
                mock.get(SUMMARY_URL, status=302, headers={"Location": "/web/"}),
            ),
            id="summary redirects to the login page",
        ),
    ],
)
async def test_unreachable_or_unexpected_cloud_shows_cannot_connect(
    hass: HomeAssistant, aioclient_mock, firenet_down
) -> None:
    firenet_down(aioclient_mock)
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_account_without_a_stove_is_refused(
    hass: HomeAssistant, aioclient_mock
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock, "summary_no_stove.html")
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_stoves"}


async def test_same_account_twice_is_refused(hass: HomeAssistant, firenet) -> None:
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=EMAIL.lower(),
        data={CONF_EMAIL: EMAIL.lower(), CONF_PASSWORD: PASSWORD},
    ).add_to_hass(hass)
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL.upper(), CONF_PASSWORD: PASSWORD}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


def test_every_config_flow_message_is_translated_in_english_and_dutch() -> None:
    translations = (
        Path(__file__).parent.parent / "custom_components" / "firenet" / "translations"
    )
    english = json.loads((translations / "en.json").read_text())["config"]
    dutch = json.loads((translations / "nl.json").read_text())["config"]

    for section, keys in {
        "error": {"invalid_auth", "cannot_connect", "no_stoves"},
        "abort": {"already_configured", "reauth_successful"},
    }.items():
        assert keys <= english[section].keys()
        assert keys <= dutch[section].keys()
    for step in ("user", "reauth_confirm"):
        english_fields = english["step"][step]["data"].keys()
        assert english_fields == dutch["step"][step]["data"].keys()
    assert english["step"]["reauth_confirm"]["data"].keys() == {"password"}
