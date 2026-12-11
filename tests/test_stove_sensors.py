"""The stove's status, pellet consumption, runtime and error code sensors."""

from homeassistant.core import HomeAssistant

from .conftest import setup_entry

STOVE_STATUS = "sensor.living_room_stove_status"


async def test_status_shows_what_the_stove_is_doing(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    # The recording has statusMainState 3, statusSubState 1.
    state = hass.states.get(STOVE_STATUS)
    assert state is not None
    assert state.state == "starting_up"
    assert state.attributes["device_class"] == "enum"
