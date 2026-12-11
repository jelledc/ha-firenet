# Firenet for Home Assistant

A Home Assistant integration (domain `firenet`) for a RIKA pellet stove through RIKA's official Firenet cloud. Design decisions are in [docs/decisions.md](docs/decisions.md); facts about the cloud API are in [docs/research/](docs/research/).

## Development

Everything runs from one [uv](https://docs.astral.sh/uv/) virtual environment, which also holds the Home Assistant version the tests use.

```sh
uv sync                    # create .venv with Home Assistant, pytest and ruff
uv run pytest              # run the tests
uv run ruff check .        # lint
uv run ruff format .       # format
```

### Tests

The tests drive Home Assistant through its public surface (config flows, config entries, devices) and fake only Firenet's HTTP endpoints with `pytest-homeassistant-custom-component`'s `aioclient_mock`. They never touch the network or need Firenet credentials. Recorded Firenet responses live in `tests/fixtures/`; the helpers in `tests/conftest.py` register them.

### Dev Home Assistant

A local Home Assistant runs from the same venv against the real stove. Its config lives in `config/`; `config/custom_components` is a symlink to this repo's `custom_components`, so code changes show up after a restart.

```sh
uv run hass -c config
```

Open <http://localhost:8123>, create a user, then go to Settings → Devices & services → Add integration → **Firenet** and sign in with your Firenet email and password. The first start takes a minute while Home Assistant installs its own dependencies. Everything Home Assistant writes into `config/` is git-ignored.

Writes from the dev instance really change the stove.

### CI

GitHub Actions runs hassfest, HACS validation, ruff and pytest on every push (`.github/workflows/ci.yml`).
