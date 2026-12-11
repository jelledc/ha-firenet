"""Firenet's icon ships with the integration, not through home-assistant/brands."""

import struct

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.firenet.const import DOMAIN

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_size(data: bytes) -> tuple[int, int]:
    """Width and height from a PNG's IHDR chunk."""
    assert data[:8] == PNG_SIGNATURE
    return struct.unpack(">II", data[16:24])


@pytest.mark.parametrize(
    ("image", "size"),
    [("icon.png", (256, 256)), ("icon@2x.png", (512, 512))],
)
async def test_home_assistant_serves_firenets_own_icon(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    image: str,
    size: tuple[int, int],
) -> None:
    assert await async_setup_component(hass, "brands", {})
    client = await hass_client()

    response = await client.get(
        f"/api/brands/integration/{DOMAIN}/{image}", params={"placeholder": "no"}
    )

    assert response.status == 200
    assert response.content_type == "image/png"
    assert png_size(await response.read()) == size
    assert aioclient_mock.call_count == 0  # never fetched from brands.home-assistant.io
