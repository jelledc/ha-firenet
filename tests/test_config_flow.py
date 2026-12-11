"""Adding Firenet from Settings -> Devices & services."""

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.firenet.const import DOMAIN

from .conftest import EMAIL, LOGIN_URL, PASSWORD, STOVE_NAME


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
