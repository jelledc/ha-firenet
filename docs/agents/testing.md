# Testing

How to write and debug tests here. The rules are in `CODING_STANDARDS.md`; this is the know-how behind them.

## Commands

```sh
uv run pytest -q                       # all tests
uv run ruff check . && uv run ruff format --check .
```

hassfest and HACS validation only run in CI (`.github/workflows/ci.yml`).

## The harness (`tests/conftest.py`)

- **Account:** `firenet` is the happy account (login, summary, status). `login_accepted`, `login_rejected` and `summary(mock, fixture)` build it piece by piece. `setup_entry(hass)` adds the config entry and sets it up.
- **Status:** `status_json(controls=..., sensors=..., fixture=...)` returns a recorded `/status` body with fields overridden, and `status(mock, body)` registers it. The default is `status_domo_ii_comfort_running.json`, from the owner's stove.
- **Failures:** `status_unreachable(mock)` simulates an unreachable cloud. `status_session_expired(mock, recovers=...)` answers `401` until the next login, and `login_calls(mock)` counts logins.
- **Writes:** `controls_accepted(mock)` answers the controls POST with `OK`. `posted_controls(mock)` returns the bodies posted, in order. `responses(*kwargs)` scripts a sequence, such as `404` "outdated" followed by `OK`.
- **Polling:** `await next_poll(hass, freezer)` moves time on to the next poll.

A typical write test: set up, call `aioclient_mock.clear_requests()`, register a fresh status with a new `revision`, call the service, then assert `posted_controls(mock) == [{**fresh["controls"], "field": value}]`.

## `aioclient_mock` behaviour

- It intercepts the integration's own session from `async_create_clientsession`, not only Home Assistant's shared one.
- The first registered mock matching the method and URL wins. To change a response mid-test, call `clear_requests()` and register again. That also drops the login and summary mocks, so re-add them if the test expects a re-login.
- Extra query parameters in the request are ignored, so `/status?nocache=…` matches the plain URL.
- It ignores `allow_redirects` and returns the mock as is: a `302` with a `Location` header is what the client sees. The real cookie jar is bypassed.
- `exc=aiohttp.ClientConnectionError()` or `exc=TimeoutError()` on a mock simulates an unreachable cloud.

## Poll timing

The coordinator schedules each poll 29–31 s after the last one, because Home Assistant adds random jitter. To check that something has *not* polled yet, move time on by at most 28 s; to make sure it *has* polled, use `next_poll`, which moves on 31 s. Before trusting a timing test, run it about 20 times.

## Fixtures

Status fixtures are real captures, scrubbed to the placeholder name and stove ID, and named `status_<model>_<operating mode>_<stove state>.json` after what the integration reads from them. `tests/test_fixtures.py` enforces both. To add one, replace `name` and `stoveID`, name the file after its mode and state, and add a row to `tests/test_owner_stove.py`.

## Gotchas

- `OperatingMode.MANUAL` is `0`, which is falsy. Always compare with `is None`.
- Home Assistant refuses out-of-range values and unsupported features before the entity runs, so those tests assert that nothing was posted.
- When a feature isn't supported, Home Assistant leaves its attribute out entirely: assert `"temperature" not in attributes`.
- Translation tests read `translation.async_get_translations(hass, lang, "entity", {DOMAIN})`, with keys such as `component.firenet.entity.sensor.<key>.state.<option>`.
