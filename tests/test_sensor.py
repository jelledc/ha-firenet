"""The room temperature sensor and the 30 s status poll behind it."""

from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant

from .conftest import setup_entry

ROOM_TEMPERATURE = "sensor.living_room_stove_room_temperature"


async def test_room_temperature_shows_the_stoves_reading(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    state = hass.states.get(ROOM_TEMPERATURE)
    assert state is not None
    assert state.state == "18.1"
    assert state.attributes["unit_of_measurement"] == UnitOfTemperature.CELSIUS
    assert state.attributes["device_class"] == "temperature"
    assert state.attributes["state_class"] == "measurement"
