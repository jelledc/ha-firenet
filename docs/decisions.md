# Design decisions

Outcome of the design grilling on 2026-12-11. Background facts about the Firenet cloud API are in [research/rika-firenet-cloud-api.md](research/rika-firenet-cloud-api.md).

## Why and for whom

- **Build our own integration** for RIKA's official Firenet cloud, rather than contributing to [antibill51's fork](https://github.com/antibill51/rika-firenet-custom-component). The goal is reliability and a cleaner design. The main improvement is logging in again whenever the session expires (on a `401`), where the existing integrations keep sending a dead cookie.
- **Personal use, installed through HACS.** It's installed in the owner's Home Assistant through HACS as a custom repository. There's no commitment to support other people's stoves.
  - The repo ([jelledc/ha-firenet](https://github.com/jelledc/ha-firenet)) is **private for now**. HACS only installs from public GitHub repos, so it must be made public (or the files copied by hand) before the first install in the real Home Assistant.
- **Native Python integration**, not an MQTT bridge. A HACS install and a UI login (config flow with reauth) require it.
- Local control through Open Firenet (ESP32) is out of scope. The owner has RIKA's official Firenet module, which only talks to the cloud.

## Naming

| What | Name |
|---|---|
| Repo | `ha-firenet` |
| Domain | `firenet` |
| Display name | Firenet |

The domain deliberately differs from the fork's `rika_firenet`, so both can be installed at the same time (see [Switching over](#switching-over)).

**Icon** ([#11](https://github.com/jelledc/ha-firenet/issues/11))**:** the flame from RIKA Firenet's own favicon, shipped in `custom_components/firenet/brand/` and never submitted to home-assistant/brands, so the integration stays out of public listings (see [research/home-assistant-custom-integration-brand-icons.md](research/home-assistant-custom-integration-brand-icons.md)). It's RIKA's image: it is used only so the integration is recognisable in Home Assistant, never to suggest the integration is RIKA's own.

## v1 scope

Single stove.

- **Climate entity**
  - HVAC modes: only **Off** and **Heat**, mapped to `onOff`.
  - Presets: Firenet's own modes **Manual**, **Automatic** and **Comfort** (`operatingMode` 0/1/2), labelled in English and Dutch. The Dutch labels for presets and stove states are our own, not the Firenet app's: the owner compared them on 2026-12-11 and found ours clearer. HVAC "Auto" is not used, because in Home Assistant it means something other than Firenet's Automatic.
  - Target temperature only in Comfort. The stove ignores it in Manual.
  - HVAC action ([#22](https://github.com/jelledc/ha-firenet/issues/22)): **Heating** only while the stove is **burning** (see `GLOSSARY.md`), so the history graph shades the fire, not the on/off switch. Otherwise **Idle**, or **Off** when the stove isn't switched on or its own state says off. A clean counts as burning (it blows more air through the fire), though the fork calls it idle. A frost-protection run is judged from the state underneath it, because no run has been captured to show what the flag covers; it only stops a switched-off stove from reading Off. An unknown state is Idle, logged at debug level so it can be captured.
- **Heating power %**: a number entity, used by Manual and Automatic.
- **Setback temperature**: a number entity, 12–20 °C in whole degrees as the owner's Firenet app allows (`setBackTemperature`). Comfort keeps it outside the heating times; it's shown in every mode, so it can be set ahead of time. Added after v1 ([#14](https://github.com/jelledc/ha-firenet/issues/14)).
- **Sensors**: room temperature, stove status, consumption, runtime, error code.

**Not in v1:**
- MultiAir convection fans. The owner's stove has none.

**Deferred to v2:**
- heating schedule
- frost protection
- eco mode
- binary sensors
- diagnostics
- command confirmation through `lastConfirmedRevision`

## Architecture

- **API client**: a plain package at `custom_components/firenet/api/` with no Home Assistant imports. It's the single seam between Firenet's quirks and Home Assistant, and could later be extracted to PyPI. It:
  - uses aiohttp with its own cookie session (`async_create_clientsession`), not HA's shared session
  - logs in again once on `401` and retries
  - re-reads the status right before each write, to send a fresh `revision`
  - parses stove IDs from `/web/summary` without bs4
  - returns clean parsed values: no string temperatures, no `"1024"` sentinels, no ×10 scaling leaking out
- **Home Assistant side**:
  - one DataUpdateCoordinator per config entry
  - config flow with credential validation and reauth
  - `has_entity_name` with translation keys
  - `PARALLEL_UPDATES = 1` on writable platforms
- **Unique IDs**: clean `{stove_id}_{key}`. The code contains nothing about the fork.
- **Polling**: fixed by the `SCAN_INTERVAL` constant (30 s) in `const.py`, with no user option. Request a refresh right after each write.

## Development and testing

- **Dev instance**: a local Home Assistant (`hass -c ./config` from the project's uv venv, with `custom_components/firenet` linked in) against the real stove. Writes from dev really change the stove. The owner's real Home Assistant only gets released versions.
- **Tests** (pytest): **one seam, at Firenet's HTTP boundary.**
  - Tests drive Home Assistant through its public surface (config entries, service calls, entity states) with `pytest-homeassistant-custom-component`.
  - Only rika-firenet.com is faked, from recorded responses: samples from the fork's issues plus a capture from the owner's stove. Tests can also assert the exact `controls` body that was POSTed.
  - The `api/` package gets no fake of its own. Edge cases hard to reach through Home Assistant are tested directly against the same HTTP fake.
  - No automated tests against the live cloud; real-stove checks happen by hand in dev.
  - This replaces the two-seam plan from the grilling (client against fixtures, Home Assistant against a fake client): a fake client could drift from the real one on `401`s, stale revisions and sentinel values.
- **Tooling**:
  - `uv` for the venv and dependencies
  - `ruff` for linting and formatting
  - GitHub Actions running hassfest, HACS validation and pytest on every push
  - no devcontainer or Docker

## Switching over

1. The fork keeps controlling the stove until the owner chooses to switch.
2. Once released, both integrations run side by side in the real Home Assistant. Where an entity_id is taken, Home Assistant gives the new entity a `_2` suffix, so nothing mixes. Point automations at only one integration at a time: the `revision` lock prevents corrupted writes, but the last write wins.
3. To switch: remove the fork, then rename the ~10 new entities to the old entity_ids. Recorded history follows the entity_id, so it continues.
4. Update automations and cards that use entities v1 dropped, or that call `climate.set_hvac_mode` with `auto`. Mode changes are now presets.
