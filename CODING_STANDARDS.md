# Coding standards

Judgement calls for review. The mechanical rules are tests (`tests/test_architecture.py`, `tests/test_fixtures.py`) and ruff, so they aren't repeated here. The reasoning behind these is in `docs/decisions.md` (Architecture; Development and testing).

## Firenet's quirks stay in `api/`

Everything about Firenet's wire format lives in `custom_components/firenet/api/`. That covers its control and sensor names (`onOff`, `setBackTemperature`), temperatures sent as strings, the `"1024"` placeholder, scaled values and whole-degree setpoints. Platforms read parsed fields from `StoveStatus` and write through `ControlChanges`. A new control is a `ControlChanges` field plus one `to_wire()` line, never a raw name in a platform.

## Tests go through the HTTP seam

Tests drive Home Assistant's public surface: config entries, flows, service calls, entity states and attributes. They fake only Firenet's endpoints with `aioclient_mock`, and assert what Home Assistant shows and what was posted to Firenet (`posted_controls`). They test the client directly only for edge cases Home Assistant can't reach.

Status bodies start from a recorded fixture in `tests/fixtures/`, varied with `status_json(controls=..., sensors=...)`, so they keep the cloud's real shape.

## Every user-facing string in English and Dutch

Entity names, states, preset labels, errors and flow text go in `strings.json`, `translations/en.json` and `translations/nl.json` together.
