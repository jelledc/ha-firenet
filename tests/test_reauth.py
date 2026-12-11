"""Re-entering the Firenet password after Firenet rejected the stored one."""

import aiohttp
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import (
    EMAIL,
    LOGIN_URL,
    login_accepted,
    login_rejected,
    setup_entry,
    status,
    summary,
)

NEW_PASSWORD = "battery staple"


async def _entry_with_a_rejected_password(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
):
    login_rejected(aioclient_mock)
    entry = await setup_entry(hass)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    aioclient_mock.clear_requests()
    return entry


async def _reauth_form(hass: HomeAssistant, entry):
    flows = hass.config_entries.flow.async_progress_by_handler(entry.domain)
    assert len(flows) == 1
    result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"])
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["email"] == EMAIL
    return result


async def test_new_password_is_checked_saved_and_the_entry_reloaded(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = await _entry_with_a_rejected_password(hass, aioclient_mock)
    result = await _reauth_form(hass, entry)
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: NEW_PASSWORD}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {CONF_EMAIL: EMAIL, CONF_PASSWORD: NEW_PASSWORD}
    assert entry.state is ConfigEntryState.LOADED
    _method, _url, data, _headers = next(
        call for call in aioclient_mock.mock_calls if str(call[1]) == LOGIN_URL
    )
    assert data == {"email": EMAIL, "password": NEW_PASSWORD}


async def test_wrong_new_password_shows_invalid_auth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = await _entry_with_a_rejected_password(hass, aioclient_mock)
    result = await _reauth_form(hass, entry)
    login_rejected(aioclient_mock)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "still wrong"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data[CONF_PASSWORD] != "still wrong"


@pytest.mark.parametrize(
    "outage", [{"exc": aiohttp.ClientConnectionError()}, {"exc": TimeoutError()}]
)
async def test_unreachable_cloud_during_reauth_shows_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, outage
) -> None:
    entry = await _entry_with_a_rejected_password(hass, aioclient_mock)
    result = await _reauth_form(hass, entry)
    aioclient_mock.post(LOGIN_URL, **outage)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: NEW_PASSWORD}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
