# RIKA Firenet cloud API: what a client has to handle

Research for the `rika_firenet` Home Assistant integration. Written 2026-12-11.

RIKA publishes no documentation for this API (no developer docs, no OpenAPI, no terms on rate limits were found). Everything below comes from the source code of independent clients, recorded HTTP exchanges in one of them, GitHub issues that contain real responses, and one unauthenticated GET of the public login page. Each claim is labelled:

- **[confirmed]**: visible in client code that people use against the live service, in a recorded HTTP exchange, or in a real response pasted in an issue.
- **[inferred]**: my reading of that evidence. It is plausible, but nobody has tested it directly.

Local control through the Open Firenet ESP32 bridge ([openfirenet/open-firenet](https://github.com/openfirenet/open-firenet)) is out of scope here, because an official Firenet dongle only talks to the cloud.

## TL;DR

- **It is the website's own backend, not a public API.** It runs on Heroku (`server: Heroku`, `via: 2.0 heroku-router` on 2026-12-11; `Server: Cowboy`, `Via: vegur` in 2023). Auth is a browser-style `connect.sid` session cookie that you get from a form POST to `/web/login`. Stove IDs are found by scraping the HTML of `/web/summary`. Only two endpoints return JSON: `GET /api/client/{id}/status` and `POST /api/client/{id}/controls`.
- **Login always answers `302`.** Success redirects to `/web/summary`, failure to `/web/login`. Every client detects success either from the `Location` header or by looking for a `/logout` link in the page it lands on. An expired session gives `401` on `/api/...` and a `302` to `/web/` on HTML pages. A robust client re-logs in once on either signal. Both HA integrations instead guess from the cookie's `Expires`, which is wrong (see §1).
- **Writes are whole-object replacement with optimistic locking.** You POST the full `controls` object with your changes merged in, including `revision`. A stale revision gives `404 "Revision <n> is outdated!"`. Success is `200` with a body that contains `OK`. `revision` is the Unix time in seconds of the last accepted control write [inferred, matched to the second against logs]. Always re-read `/status` right before a write.
- **`200 OK` only means the cloud accepted the write, not that the stove applied it.** Status carries both `controls.revision` and a top-level `lastConfirmedRevision`. After a write they differ until the stove picks the change up [inferred]. That is the only confirmation signal the API offers.
- **Many numbers are strings, and some are scaled or are sentinels.** `targetTemperature`, `setBackTemperature`, `frostProtectionTemperature`, `temperatureOffset`, `bakeTemperature`, `inputRoomTemperature` and `inputBoardTemperature` come as strings. `"1024"` means "no sensor / not set". `inputBoardTemperature` is °C/10. `outputAirFlaps*` is %×10. `parameterRuntimeLogs` is in minutes. Parse defensively: `temperatureOffset` has also come back as a bare number (`-0.5`).
- **The heating schedule is 14 `controls.heatingTime{Mon..Sun}{1,2}` strings, each `"HHMMHHMM"`.** `"00000000"` means the slot is off. `heatingTimesActiveForComfort` switches the schedule on.
- **No rate limit or ban is documented or reported** in any issue tracker I searched. Clients poll anywhere from every 5 s (Flutter app, foreground) to every 60 s or more (Homebridge, ioBroker). The HA integrations use 15 s. A 30–60 s default with a fresh status read before each write is the safe middle.
- **antibill51's unique_id scheme** (stable since 2025-01-27): `f"{stove_id}_{key}".lower()`, where `key` is a human phrase with spaces, e.g. `12345678_stove consumption`. The climate entity uses the bare stove ID. Reusing these exact keys per platform lets a user switching over keep entity history. The full key list is in §8.

## 0. Sources

All links are pinned to a commit.

| Ref | Project | What it is | Commit |
|---|---|---|---|
| **F** | [Fockaert/rika-firenet-custom-component](https://github.com/Fockaert/rika-firenet-custom-component) | Original HA integration, `requests` + executor | [`d2f2cc0`](https://github.com/Fockaert/rika-firenet-custom-component/tree/d2f2cc0495542089adb43b7b2b75a3ee87894ac5) (2026-01-18) |
| **A** | [antibill51/rika-firenet-custom-component](https://github.com/antibill51/rika-firenet-custom-component) | Rewritten fork v2.29.46, also local Open Firenet | [`8addc3e`](https://github.com/antibill51/rika-firenet-custom-component/tree/8addc3e3accae79afc67c8b623634ea4f56a3252) (2026-12-07) |
| **RS** | [jeremiehuchet/rika-firenet-api-rs](https://github.com/jeremiehuchet/rika-firenet-api-rs) | Rust client, hand-written OpenAPI, **recorded HTTP exchanges** (2023) | [`47bb254`](https://github.com/jeremiehuchet/rika-firenet-api-rs/tree/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e) |
| **R2M** | [sebastienvermeille/rika2mqtt](https://github.com/sebastienvermeille/rika2mqtt) | Java/Spring bridge to MQTT | [`e8ecda9`](https://github.com/sebastienvermeille/rika2mqtt/tree/e8ecda94be94d33514aff305cf55d42265a90fc4) |
| **HB** | [davidterranova/homebridge-rika-firenet](https://github.com/davidterranova/homebridge-rika-firenet) | Homebridge plugin, TypeScript | [`9a405cd`](https://github.com/davidterranova/homebridge-rika-firenet/tree/9a405cd5de0527dd453235561278614d3a4e8cb6) |
| **IO** | [iobroker-community-adapters/ioBroker.rika-firenet](https://github.com/iobroker-community-adapters/ioBroker.rika-firenet) | ioBroker adapter, axios | [`3adf4b8`](https://github.com/iobroker-community-adapters/ioBroker.rika-firenet/tree/3adf4b85e5725ed4cced764f198d1b1838a42d48) |
| **YL** | [ylascaux/ha-rika](https://github.com/ylascaux/ha-rika) | New (3-commit) async HA integration, aiohttp | [`c3c384a`](https://github.com/ylascaux/ha-rika/tree/c3c384a40606ce43d600aec9fc380c8cd7818a19) |
| **RG** | [R-Gld/RikaFirenetUnofficialApp](https://github.com/R-Gld/RikaFirenetUnofficialApp) | Flutter mobile app | [`45a5f69`](https://github.com/R-Gld/RikaFirenetUnofficialApp/tree/45a5f69e6d365e8737b5c76173425bf07e754e8d) |
| **HAD** | [developers.home-assistant.io](https://developers.home-assistant.io) | HA developer docs (read from source repo `50b5188`) | — |

HB, YL and RG are recent and partly derived from older clients: R2M even cites A in a comment ([R2M `RikaFirenetServiceImpl.java#L254-L260`][r2m-svc-rev]). I use them to corroborate, not as independent proof. The strongest independent evidence is RS's recorded `.http` files and the raw JSON pasted in A's issues #27, #33 and #42.

## 1. Authentication

### Endpoint and form [confirmed]

- `POST https://www.rika-firenet.com/web/login`, `Content-Type: application/x-www-form-urlencoded`, fields `email` and `password` ([RS `docs/login.http`][rs-login]; [F `core.py#L84-L87`][f-connect]; [A `core.py#L182-L190`][a-connect]).
- The public login page still has `<form id="login" method="POST" action="/web/login">` with inputs `name="email"` and `name="password"` (unauthenticated GET, 2026-12-11).
- IO posts the credentials as a JS object, which axios sends as JSON ([IO `main.js#L146-L151`][io-login]). So the server probably accepts a JSON body too [inferred]. Use form encoding, which everything else uses.

### Response [confirmed]

- **Always `302`**. On success, `Location: /web/summary`. On bad or missing credentials, `Location: /web/login`. Both set a `connect.sid` cookie ([RS `login.http`][rs-login], [RS `login_bad_credentials.http`][rs-login-bad], [RS openapi `#L38-L56`][rs-oapi-login]: "The server replies with the same response whatever the login request was successful or not").
- The cookie is `connect.sid=s%3A…; Path=/; Expires=<now + 14 days>; HttpOnly`. The 14-day lifetime shows in every recorded exchange (2023) and in today's GET (issued 2026-12-11, expires 2026-12-25).
- **A `connect.sid` cookie is issued even to anonymous visitors.** The unauthenticated GET of `/web/login` set one. So "I have a cookie" does not mean "I am logged in" [confirmed by probe].

### How clients detect success

| Client | Method |
|---|---|
| F, A, R2M, YL | Follow the redirect and look for `/logout` (or `/web/logout`) in the resulting HTML ([F `core.py#L96-L99`][f-connect]; [A `core.py#L105-L109`][a-testauth]; [R2M `#L153-L156`][r2m-svc-logout]; [YL `api.py#L43-L57`][yl-login]) |
| HB | `redirect: 'manual'`, then validate by calling `/web/summary` ([HB `client.ts#L69-L103`][hb-login]) |
| RS | No redirects; a later 302 to `/web/` or `/web/login`, or a `401`, triggers re-login ([RS `api_internals.rs#L73-L90`][rs-mw]) |

The most robust check is: don't follow the redirect, and treat `Location` ending in `/web/summary` as success. Checking for `/logout` in the summary page also works, but it breaks if RIKA changes the page markup.

### Session expiry [confirmed for signals, inferred for lifetime]

- `GET /api/client/{id}/status` without a valid session gives **`401`**, body `Authorisation required!` ([RS openapi `#L131-L146`][rs-oapi-status]).
- `GET /web/summary` with an expired or destroyed session gives **`302`** with `Location: /web/` ([RS `summary_session_destroyed.http`][rs-summary-destroyed]).
- The OpenAPI says a successful `/controls` response re-sets the cookie "with extended lifetime" ([RS openapi `#L179-L185`][rs-oapi-controls]). So the session probably rolls forward while in use [inferred].
- RS, HB and YL all **re-login once and retry** on `401` or on a redirect to the login page ([RS `api_internals.rs#L40-L61`][rs-mw]; [HB `client.ts#L170-L184`][hb-retry]; [YL `api.py#L63-L83`][yl-request]).

### Bug in both HA integrations [inferred from code]

F and A decide whether to log in by looking at the cookie jar, not at the server's answer:

- F: `"connect.sid" in cookies` and `list(cookies)[0].expires > now` ([F `core.py#L103-L113`][f-isauth]). It reads the *first* cookie in the jar, whichever that is.
- A: finds `connect.sid` and checks only its `expires` ([A `core.py#L192-L208`][a-isauth]).

The server can destroy the session before the cookie expires: logout elsewhere, a server restart, or session-store eviction. When that happens, both keep sending a dead cookie. In A, the `401` is caught in `get_stove_state`, which returns `None` and never logs in again ([A `core.py#L210-L254`][a-getstate]). Entities go stale until the cookie's 14-day expiry or an HA restart. F issue [#21](https://github.com/Fockaert/rika-firenet-custom-component/issues/21) ("not updating after ISP disconnected", request hung for 2 269 s) is a related robustness failure: F set no timeout until Dec 2025 ([F `const.py#L44`][f-const]).

**Client requirement:** treat `401`, or a `302` to `/web/` or `/web/login`, as "session gone". Re-login once and retry. If the re-login itself lands back on `/web/login`, raise an auth error, which in HA means `ConfigEntryAuthFailed` (§8).

### Logout

`GET /web/logout` returns `302` to `/web/login` whether or not the session was valid ([RS `logout_*.http`][rs-docs]). An integration doesn't need it, except on unload to be polite.

## 2. Stove discovery

- `GET /web/summary` (authenticated) returns HTML. The stoves are in a `<ul id="stoveList">`. Each `<li>` has **two** anchors: `<a href="/web/stove/{id}">{name}</a>` and `<a href="/web/edit/{id}"></a>` ([RS openapi `#L57-L90`][rs-oapi-summary]; [RS `lib.rs` test fixture `#L471-L489`][rs-lib-fixture]). [confirmed]
- F and A: BeautifulSoup `soup.find("ul", {"id": "stoveList"})`, then for each `li` take the **first** `a[href]` and use `href.rsplit("/", 1)[-1]` as the stove ID and the link text as the name ([F `core.py#L135-L163`][f-setup]; [A `core.py#L284-L305`][a-setup]). This relies on the stove link coming before the edit link.
- RS: CSS `ul#stoveList li a`, keeping only hrefs that start with `/web/stove/` ([RS `lib.rs#L277-L289`][rs-extract]). R2M: every `a` whose href starts with `/web/stove/` ([R2M `#L280-L295`][r2m-svc-stoves]). HB and YL: regex `href="/web/stove/(\d+)"[^>]*>([^<]*)<` ([HB `client.ts#L228-L240`][hb-parse]; [YL `api.py#L17`][yl-regex]).
- **Recommendation:** match `href` with `^/web/stove/(\d+)$`, not "the first `<a>`". That also drops the `/web/edit/` anchor and doesn't depend on the `ul` id. The status JSON also returns `name` and `stoveID` (§3), so the name can come from there instead of the HTML. Stove IDs are numeric strings, e.g. `27252457` ([A `info.md#L29`][a-info]).
- `/api/client/{id}/status` for a stove that isn't on the account gives `500` with `"Stove <id> is not registered for user <email>"` ([RS openapi `#L148-L155`][rs-oapi-status]). R2M treats that as an invalid stove ID ([R2M `#L312-L316`][r2m-svc-status]). For `/controls` the same message comes with `404` ([R2M `#L221-L227`][r2m-svc-outdated]). [confirmed in code; status codes not re-verified live]

Multi-stove accounts work at the API level. Two stoves showed up and were polled independently in A issue [#27](https://github.com/antibill51/rika-firenet-custom-component/issues/27) (2025-06). The control bug reported there came from A itself: a coordinator-wide `_NeedSend` flag sent the first stove's controls for every stove. Commit [`11d7cc8`](https://github.com/antibill51/rika-firenet-custom-component/commit/11d7cc8) (2025-06-08) fixed it with a per-stove pending flag.

## 3. Reading state

### Endpoint [confirmed]

`GET /api/client/{stoveId}/status` returns `application/json`. F, A and YL append `?nocache=<unix seconds>` ([F `core.py#L117`][f-getstate]; [A `core.py#L225`][a-getstate]; [YL `api.py#L94-L96`][yl-status]). F added it in [`19d71a0`](https://github.com/Fockaert/rika-firenet-custom-component/commit/19d71a0) ("Correct retrieving state with nocache epoch value as query param"), which suggests an intermediate cache once served stale data [inferred]. RS, HB, R2M and IO don't send it. Keep it; it costs nothing.

### Top-level shape [confirmed]

From the full live responses in [A `info.md#L27-L172`][a-info] (DOMO MultiAir, 2023-11) and [A issue #33](https://github.com/antibill51/rika-firenet-custom-component/issues/33) (REVO II, 2025-11):

```jsonc
{
  "name": "Rika DOMO",            // user's stove name
  "stoveID": "27252457",          // string
  "lastSeenMinutes": 0,           // minutes since the stove last talked to the cloud
  "lastConfirmedRevision": 1700195687,
  "controls": { ... },            // writable settings, see below
  "sensors":  { ... },            // read-only telemetry
  "stoveType": "DOMO MultiAir",   // model name
  "stoveFeatures": { "multiAir1": true, "multiAir2": true, "insertionMotor": false,
                     "airFlaps": false, "logRuntime": false, "bakeMode": false },
  "oem": "RIKA"
}
```

`lastConfirmedRevision`: the RS OpenAPI example uses a 13-digit (millisecond) value `1677701212255` ([RS openapi `#L244-L246`][rs-oapi-schema]), but every live sample has 10-digit seconds. Treat it as an opaque integer and compare it only with `controls.revision`.

### `controls`

Types are as observed in the live JSON. Ranges are what clients enforce; RIKA publishes none.

| Field | Type | Meaning / unit | Range or values | Evidence |
|---|---|---|---|---|
| `revision` | int | Optimistic-lock token = Unix seconds of last accepted write | — | §4 |
| `onOff` | bool | Stove switched on | | [A info][a-info] |
| `operatingMode` | int | 0 manual, 1 automatic, 2 comfort; 3 = bake mode (in RIKA's web JS, per RS's port) | 0–2 (3 rare) | [RS `model.rs#L33-L46`][rs-model-mode], [RS `lib.rs#L347-L352`][rs-lib-status] |
| `heatingPower` | int | Power for manual/auto, % | 30–100 step 5 in A; OpenAPI says 0–100 | [A `number.py#L15`][a-number], [RS openapi `#L303-L306`][rs-oapi-schema] |
| `targetTemperature` | **string** °C | Room setpoint (comfort mode) | 14–28, whole degrees only (seen on the owner's stove, 2026-12-11) | [A `climate.py#L26-L27`][a-climate-minmax], [RS `lib.rs#L197-L222`][rs-lib-comfort] |
| `setBackTemperature` | **string** °C | Setback ("idle") temperature outside schedule | RS 12–20, A 10–25 step 0.5 | [RS `lib.rs#L205-L208`][rs-lib-comfort], [A `number.py#L20`][a-number] |
| `bakeTemperature` | **string** °C | Oven setpoint (bake-capable models) | `"1024"` = not supported/unset | [A issue #33][a33], [RS `lib.rs#L349-L351`][rs-lib-status] |
| `ecoMode` | bool | Log-wood eco mode (combi stoves) | | [A `core.py#L1097-L1098`][a-eco] |
| `heatingTime{Mon..Sun}{1,2}` | **string** | Schedule slot `"HHMMHHMM"` | `"00000000"` = off | §5 |
| `heatingTimesActiveForComfort` | bool | Weekly schedule active | | §5 |
| `convectionFan{1,2}Active` | bool | MultiAir fan on | | [A info][a-info] |
| `convectionFan{1,2}Level` | int | MultiAir fan level | 0–5 | [A `number.py#L16-L19`][a-number], [F `number.py`][f-number] |
| `convectionFan{1,2}Area` | int | MultiAir area offset, % | −30…30 | same |
| `frostProtectionActive` | bool | Frost protection enabled | | |
| `frostProtectionTemperature` | **string** °C | Frost threshold | 4–10 (A); RS rejects 10 (`(4..10)` is exclusive) | [A `number.py#L21`][a-number], [RS `lib.rs#L224-L231`][rs-lib-frost] |
| `temperatureOffset` | **string** °C, sometimes a bare number | Room-sensor offset | −4…4 step 0.1 (A) | [A `number.py#L22`][a-number]; `-0.5` as a JSON number broke R2M's int parser ([R2M #139](https://github.com/sebastienvermeille/rika2mqtt/issues/139)) |
| `RoomPowerRequest` | int | Power level for external-thermostat / room-power mode | 1–4 | [RS openapi `#L269-L272`][rs-oapi-schema] |
| `debug0`…`debug4` | int | Unknown, always 0 in samples; send back unchanged | | [A info][a-info] |

Booleans and numbers are native JSON. The temperatures are strings even though they look numeric. A client must send the same shape back (§4).

### `sensors`

| Field | Type | Meaning / unit / scaling | Evidence |
|---|---|---|---|
| `inputRoomTemperature` | string °C | Room temperature from the stove/remote sensor. **`"1024"` when there is no sensor** (seen on a REVO II driven by an external thermostat contact) | [A info][a-info] `"18.1"`; [A #33][a33] `"1024"` [confirmed values, sentinel meaning inferred] |
| `inputFlameTemperature` | int °C | Combustion-chamber temperature, unscaled (100–610 in samples) | [F `core.py#L277-L278`][f-getters], [A `core.py#L1370-L1378`][a-flame] |
| `inputBakeTemperature` | string °C | Oven temperature, `"1024"` = none | [RS `lib.rs#L349-L364`][rs-lib-status] |
| `inputBoardTemperature` | string, **°C ÷ 10** | Mainboard temperature. `"2.7"` → 27 °C. A multiplies by 10 in cloud mode; the reporter confirmed this gives a plausible 25.0 °C | [A `core.py#L1491-L1503`][a-board], [A #42][a42] [confirmed by user] |
| `statusMainState` | int | Main state (table below) | [RS `lib.rs#L366-L405`][rs-lib-status] |
| `statusSubState` | int | Sub-state | same |
| `statusError` | int | Error code; 0 = none. Seen: `1`, `8`, `32768` (smoke fan) | [A `core.py#L909-L926`][a-rules] |
| `statusSubError` | int | Sub-code. With `statusError=1`: `1` error, `2` pellet tank empty. With `statusError=8`: `16` ignition failed | same; [A #35](https://github.com/antibill51/rika-firenet-custom-component/issues/35) |
| `statusWarning` | int | `2` = pellet lid open (A's maintainer marked this "needs confirmation") | [A `core.py#L913-L914`][a-rules], [A #27][a27] |
| `statusService` | int | Service flag (unused by clients) | |
| `statusFrostStarted` | bool | Frost protection currently running | [F `core.py#L476-L479`][f-status] |
| `statusHeatingTimesNotProgrammed` | bool | No schedule programmed | [A info][a-info] |
| `statusWifiStrength` | int dBm | Dongle RSSI | [A `sensor.py#L148-L155`][a-sensor] |
| `outputDischargeMotor` | int | Auger/discharge motor drive. A shows it as ‰ (`diag motor`) [inferred unit] | [A `sensor.py#L97-L103`][a-sensor] |
| `outputDischargeCurrent` | int | Motor current, unit unknown | |
| `outputIDFan` / `outputIDFanTarget` | int | Induced-draught (flue) fan speed, actual/target. Values 1400–2160 look like rpm; A labels it `l/min`, and its local-mode mapping takes `fan_speed_rpm` → `outputIDFan` [inferred: rpm] | [A `sensor.py#L90-L96`][a-sensor], [A `core.py#L406-L409`][a-of-fan] |
| `outputAirFlaps` / `outputAirFlapsTargetPosition` | int, **% × 10** | Motorised air flaps (combi stoves); A divides by 10 [inferred from code only] | [A `core.py#L1456-L1514`][a-airflaps] |
| `outputInsertionMotor`, `outputInsertionCurrent`, `outputBurnBackFlapMagnet`, `outputGridMotor`, `outputIgnition` | int/bool | Actuator states | [RS openapi `#L386-L407`][rs-oapi-schema] |
| `inputDoor`, `inputCover`, `inputGridContact` | bool | `true` = door closed / pellet lid closed / grate contact OK [inferred from A's naming] | [A `core.py#L1561-L1580`][a-inputs] |
| `inputExternalRequest` | bool | External thermostat contact closed (heat request) | [A `core.py#L1582-L1587`][a-inputs] |
| `inputUpperTemperatureLimiter`, `inputPressureSwitch`, `inputBurnBackFlapSwitch`, `inputFlueGasFlapSwitch` | bool | Safety inputs | |
| `inputPressureSensor` | int | Flue pressure, unit unknown | |
| `inputCurrentStage`, `inputTargetStagePID`, `inputCurrentStagePID` | int | Internal power stage / PID values | |
| `parameterFeedRateTotal` | int kg | Total pellets burned (lifetime) | [F `core.py#L271-L272`][f-getters]; A uses `TOTAL_INCREASING` ([A `sensor.py#L22-L29`][a-sensor]) |
| `parameterFeedRateService` | int kg | **Countdown** of kg until next service. A labels it "pellets before service". See the note below | [A `core.py#L1360-L1368`][a-service] |
| `parameterServiceCountdownKg` | int kg | Despite the name, **kg burned since last service** [confirmed live, see note] | |
| `parameterKgTillCleaning` | int kg | Service interval, kg | |
| `parameterServiceCountdownTime` | int | Time-based service countdown (0 in samples) | |
| `parameterRuntimePellets` | int **hours** | Pellet operating hours | [F `sensor.py`][f-sensor]; A unit `HOURS` |
| `parameterRuntimeLogs` | int **minutes** | Log-wood operating time; A divides by 60 | [A `core.py#L1350-L1358`][a-runtime-logs] [inferred from code] |
| `parameterIgnitionCount`, `parameterOnOffCycleCount` | int | Counters | |
| `parameterErrorCount0..19` | int | Per-error-type counters | |
| `parameterVersionMainBoard`, `…TFT`, `…WiFi` (+ `BootLoader`, `Sub`) | int | Firmware; `228` → `"2.28"` | [A `core.py#L1537-L1549`][a-fw] |
| `parameterStoveTypeNumber`, `parameterFabricationNumber`, `parameterLanguageNumber` | int | Model code, fab no., UI language | |
| `parameterEcoModePossible` | bool | Eco mode available | |
| `parameterFlameSensorOffset`, `parameterSpiralMotorsTuning`, `parameterIDFanTuning`, `parameterCleanIntervalBig` | int | Installer tuning values [inferred from the names; constant in the owner's captures and live burn] | |
| `parameterPressureSensorOffset` | int | **Not** a fixed setting: on the owner's stove it moves with the flue fan while running, is 0 after cleaning and negative in burn-off. Meaning unknown | [unexposed-fixture-data.md §4](unexposed-fixture-data.md#4-a-live-burn) |
| `parameterDebug0..4` | int | Unknown | |

**Service-counter note [inferred]:** two samples from the same REVO II about two hours apart ([A #33][a33]: the issue body log at revision `1762968851`, the comment JSON at `1762976686`) show `parameterFeedRateTotal` 12651 → 12653 (+2 kg), `parameterFeedRateService` 110 → 108 (−2), `parameterServiceCountdownKg` 590 → 592 (+2). In both, `FeedRateService + ServiceCountdownKg = parameterKgTillCleaning` (700). The DOMO sample gives 978 + 22 = 1000 = `KgTillCleaning`. So `parameterFeedRateService` counts **down** and is the value to show as "kg until service". The field names look swapped. The owner's DOMO II confirms it live: during one burn `parameterFeedRateTotal` and `parameterServiceCountdownKg` both went 425 → 426 in the same poll as `parameterFeedRateService` went 1075 → 1074, with `KgTillCleaning` 1500 ([unexposed-fixture-data.md §4](unexposed-fixture-data.md#4-a-live-burn)).

**`statusMainState` / `statusSubState`** come from RIKA's own web-page algorithm, which RS quotes verbatim in a comment ([RS `lib.rs#L366-L405`][rs-lib-status]). F's `get_status` matches it ([F `core.py#L473-L516`][f-status]).

| main | sub | Meaning |
|---|---|---|
| any | — | `statusFrostStarted=true` → "Frost protection" (checked first) |
| 1 | 0 | Stove off |
| 1 | 1, 3 | Standby |
| 1 | 2 | External request |
| 2 | — | Ignition on |
| 3 | — | Starting up |
| 4 | — | Running ("Baking"/"Heating up" when bake mode is active) |
| 5 | 3, 4 | Big clean |
| 5 | other | Clean |
| 6 | — | Burn off |
| 11, 13, 14, 16, 17, 50 | — | Split log check |
| 20, 21 | — | Split log mode |

A adds rules before these ([A `core.py#L909-L959`][a-rules]): **`lastSeenMinutes > 2` → offline** (the stove isn't reaching the cloud, so the data is stale), then error and warning codes, then refinements of state 21 based on flame temperature. A robust client should mark entities unavailable, or at least flag staleness, when `lastSeenMinutes` is high. The cloud keeps serving the last-known values.

### `stoveFeatures` [confirmed fields]

`multiAir1`, `multiAir2`, `insertionMotor`, `airFlaps`, `logRuntime`, `bakeMode`, all bool ([RS openapi `#L623-L644`][rs-oapi-schema]). A uses them to decide which entities to create: fan entities only if `multiAir1/2`, airflap sensors only if `airFlaps`, log runtime only if `logRuntime` ([A `sensor.py#L178-L189`][a-sensor-list]; [A `switch.py#L50-L60`][a-switch]; [A `number.py#L29-L42`][a-number]). Eco mode uses `sensors.parameterEcoModePossible`, which A reads via `stoveFeatures.ecoModePossible` in its local normaliser only.

## 4. Writing controls

### Endpoint and payload [confirmed]

`POST /api/client/{stoveId}/controls`. The body is the **complete `controls` object**: the current values with the changed keys overwritten, including `revision`. Every client does a read-modify-write:

- F mutates the cached `controls` dict and posts it form-encoded (`requests.post(url, data)`) ([F `core.py#L170-L176`][f-setcontrols], e.g. [`#L237-L244`][f-settemp]).
- A re-reads `/status`, copies `controls.revision` into its dict, and posts **JSON** (`json=controls`) ([A `core.py#L765-L780`][a-setcontrols]). A switched from form to JSON in [`11d7cc8`](https://github.com/antibill51/rika-firenet-custom-component/commit/11d7cc8) (2025-06-08) and kept working.
- R2M re-reads status, overrides `revision`, merges, and posts JSON via Gson ([R2M `#L198-L214`][r2m-svc-update]). IO posts `content.controls` with axios, i.e. JSON ([IO `main.js#L235-L253`][io-set]). YL posts JSON ([YL `api.py#L105-L120`][yl-set]).
- RS and HB post `application/x-www-form-urlencoded` ([RS openapi `#L171-L177`][rs-oapi-controls]; [HB `client.ts#L129-L150`][hb-set], booleans as `"true"`/`"false"`).

So **both JSON and form encoding are accepted** [confirmed by working clients of each kind]. JSON is preferable because it keeps the types: form encoding turns Python `True` into `"True"`, and whether the server parses that the same as `true` is unverified (see Open questions). Send the temperature fields back as strings, the way they were received [inferred to be safest].

**Is the full object required?** Every client sends it, and the server's optimistic lock covers the whole document. Nobody has published a test of a partial update. Send the full object.

### Response [confirmed]

- **Success:** `200`, body contains `OK`. F, A, YL, HB and RG all test `"OK" in body` ([F `core.py#L187-L190`][f-setcontrols]; [A `core.py#L780`][a-setcontrols]; [RG `api_constants.dart#L36`][rg-const]).
- **Stale revision:** `404`, body `Revision <n> is outdated!` ([RS openapi `#L186-L192`][rs-oapi-controls]). R2M matches `endsWith(" is outdated!")` ([R2M `#L228-L233`][r2m-svc-outdated]), HB matches `404 || /outdated/i` ([HB `client.ts#L142-L145`][hb-set]). A's maintainer calls it "404 - Revision is outdated" in [#40][a40].
- **Wrong stove:** `404`, body `Stove <id> is not registered for user …` ([R2M `#L221-L227`][r2m-svc-outdated]).
- **No session:** `401` ([HB `client.ts#L138-L140`][hb-set]).

### `revision` semantics [inferred, high confidence]

A's issue #27 includes a debug log with local timestamps (CEST) and the stove status before and after each POST ([A #27][a27]):

| Log time (CEST) | Event | Value |
|---|---|---|
| 15:39:43.730 | POST with `revision` | `1749217168` (= 13:39:28 UTC) |
| 15:39:43.784 | `OK` | |
| 15:39:43.828 | next status | `controls.revision = 1749217183` (= **13:39:43 UTC**), `lastConfirmedRevision = 1749217168` |
| 15:40:13.732 | POST with `revision` | `1749217198` |
| 15:40:13.846 | next status | `controls.revision = 1749217213` (= **13:40:13 UTC**) |

So:

1. `controls.revision` is set by the server to **the Unix time in seconds of the accepted write**.
2. A write must carry the current `controls.revision`, or it is rejected as outdated. Any other writer (the RIKA app, the stove's own panel via the dongle, another integration) bumps it, so a revision cached from the last poll goes stale.
3. Right after a write, `lastConfirmedRevision` still holds the *previous* revision. The likely meaning is "the last revision the stove has acknowledged". When `lastConfirmedRevision == controls.revision`, the stove has applied the latest controls. That makes it the confirmation signal. In every idle sample the two are equal ([A info][a-info], [A #33][a33]).

RS sends `revision = lastConfirmedRevision`, not `controls.revision` ([RS `lib.rs#L333`][rs-lib-rev]). That works when idle (they are equal), but would probably be rejected as outdated while a change is still unconfirmed [inferred]. Use `controls.revision`.

Because the revision has one-second resolution, two writes in the same second could collide [inferred]. Serialise writes per stove.

### How confirmation is (and isn't) done

- **F:** if the POST body has `OK`, it returns. Otherwise it loops 10 × 2 s, re-GETting `/status` and testing `"OK" in` the *status JSON* ([F `core.py#L187-L210`][f-setcontrols]). The status body never contains "OK", so this loop amounts to a fixed 20 s blocking wait before it returns `False`. F then calls `sync_state()` immediately after every write ([F `core.py#L243-L244`][f-settemp]).
- **A:** commands are queued: `_set_control` mutates the cached state and sets a per-stove "pending" flag ([A `core.py#L997-L1014`][a-setcontrol]). The coordinator update sends them: it re-reads status for the revision, POSTs, and on failure sleeps 2 s, refreshes the revision and retries, up to 3 attempts ([A `core.py#L765-L802`][a-setcontrols]). If sending keeps failing, the changes stay pending until `pendingTimeout` (default 300 s), then A fires a `rika_firenet_command_timeout` event and a persistent notification ([A `core.py#L307-L344`][a-update], [A `core.py#L652-L683`][a-timeout]). A never checks `lastConfirmedRevision`.
- **Before v2.29.41**, A sent a cached revision and kept failed changes pending forever. That blocked `sync_state()` and caused "an infinite 20-second 404 retry loop". It was fixed by always fetching a fresh revision and clearing pending changes after 3 failures ([A #40][a40], commit [`6f29429`](https://github.com/antibill51/rika-firenet-custom-component/commit/6f29429)).
- **R2M:** Spring `@Retryable` on outdated revision, 3 attempts, backoff 1 s → 5 s ([R2M `#L185-L195`][r2m-svc-update]). **HB:** debounces and coalesces writes, then retries on `OutdatedRevisionError` ([HB `poller.ts#L130-L205`][hb-poller]).

**Client requirement:** serialise writes per stove. For each write:

1. GET `/status`.
2. Merge the changes into `controls`.
3. POST.
4. On a `404` "outdated" response, repeat up to ~3 times with a short backoff.
5. After `OK`, refresh state.
6. Optionally poll until `lastConfirmedRevision >= revision` to report "applied".

Batch changes made close together (a slider drag, several schedule slots) into one write.

## 5. Heating schedule

- **Encoding [confirmed]:** 14 controls, `heatingTimeMon1`, `heatingTimeMon2`, … `heatingTimeSun2`. Each is an 8-character **string** `"HHMMHHMM"` (start, end), zero-padded, e.g. `"06302250"` = 06:30–22:50. `"00000000"` = slot unused ([A #33][a33]; [A #27][a27] `"05000700"`; [RS openapi `#L307-L334`][rs-oapi-schema] typed `string`; [RS `model.rs#L180-L200`][rs-model-sched] formats `{:0>2}{:0>2}{:0>2}{:0>2}` and parses with `split_at(4)`; [YL `heating_times.py#L1-L60`][yl-sched]).
- **Two slots per day.** RS rejects a slot whose end is before its start ("can't overlap 2 days", [RS `model.rs#L158-L177`][rs-model-sched]). A notes the stove may report `24:00` as an end time ([A `schedule.py#L36-L45`][a-schedule]) [inferred, unverified in cloud samples].
- **Activation [confirmed]:** `heatingTimesActiveForComfort` (bool). RS's `enable_schedule` sets it to `true` together with the 14 slots in one write ([RS `lib.rs#L249-L270`][rs-lib-sched]). How it interacts with `operatingMode` differs between clients:
  - A treats mode 1 (auto) as "schedule on" regardless of the flag, and mode 2 (comfort) as schedule on only when the flag is true ([A `core.py#L1187-L1197`][a-hvac]).
  - A's "heating times" switch sets `onOff=true`, `heatingTimesActiveForComfort` and, unless the mode is comfort, `operatingMode` 1 or 0 ([A `core.py#L1073-L1089`][a-hvac-sw]).
  - F maps HVAC AUTO/HEAT purely to the flag ([F `core.py#L398-L426`][f-hvac]).

  The exact semantics are RIKA firmware behaviour that no source documents (see Open questions).
- `sensors.statusHeatingTimesNotProgrammed` (bool) reports whether any slot is programmed ([A info][a-info]).

**Bug found in A's cloud schedule *write* path [inferred from code]:** A's schedule module was written for Open Firenet. It encodes slots as **integers** under the keys **`heatTimeMon1`…** (`command_key()`, `encode_slot()` returns e.g. `6302250`; [A `schedule.py#L31-L55`][a-schedule]). `schedule_send()` / `schedule_copy_from()` put those keys into the cached cloud `controls` and post the whole object ([A `core.py#L838-L907`][a-schedule-core]). The cloud field is `heatingTimeMon1` and holds a string, so a cloud write will most likely either ignore the unknown keys (leaving the schedule unchanged) or be rejected. The cloud *read* path (`slots_from_cloud`, added in v2.29.45 for [#42][a42]) correctly reads `heatingTime*` ([A `schedule.py#L58-L80`][a-schedule]). The reporter confirmed reading works and explicitly did **not** test writing ([A #42][a42]). A new client should write `heatingTime*` as 8-digit strings, as RS and YL do.

## 6. Operational limits, errors, history

### Polling intervals in the wild [confirmed in code]

| Client | Interval |
|---|---|
| F | fixed 15 s (`SCAN_INTERVAL`) ([F `core.py#L29-L30`][f-scan]) |
| A | default 15 s, user-configurable with no minimum ([A `__init__.py#L49`][a-init], [A `config_flow.py#L241-L252`][a-cf-opts]) |
| YL | 30 s ([YL `const.py#L9`][yl-const]) |
| HB | default and minimum 60 s ("RIKA recommends a minimum of 60 seconds", source of that claim not given) ([HB `poller.ts#L20`][hb-poller], [HB `config.schema.json#L44-L47`][hb-schema]) |
| IO | default and minimum 1 min, "so you do not appear to be a DOS-Attacker" ([IO `README.md#L21`][io-readme]) |
| RG | 5 s in the foreground, 60 s in the background, 5 min continuous ([RG `api_constants.dart#L25-L27`][rg-const]), plus client-side token buckets |

On every read, A also refreshes once more before a write and again after `OK` ([A `core.py#L767`, `#L784`][a-setcontrols]). In the worst case a single change costs 3 status GETs + 1 POST, or up to 3 + 3 + 3 calls with retries.

### Rate limiting and bans

I searched the issue trackers of F, A, IO, R2M and RS for 429, "banned", "blocked", "rate limit", "too many" and "outage", and found **no report of throttling, `429`, or account lockout**. The "RIKA recommends 60 s" claim in HB has no citation, and nothing from RIKA was found to back it. A has run at 15 s for years with no such reports. That is the best evidence available that the cloud tolerates 15 s polling. Be aware that this is an undocumented Heroku app that RIKA could rate-limit at any time [inferred].

### Error and status-code summary

| Call | Code | Body / meaning | Source |
|---|---|---|---|
| `POST /web/login` | 302 | `Location: /web/summary` = success; `/web/login` = bad credentials | [RS docs][rs-docs] |
| `GET /web/summary` | 200 / 302 | HTML / `Location: /web/` = not logged in | [RS docs][rs-docs] |
| `GET /api/client/{id}/status` | 200 | JSON | all |
| | 401 | `Authorisation required!` | [RS openapi][rs-oapi-status] |
| | 500 | `Stove {id} is not registered for user {email}` | [RS openapi][rs-oapi-status], [R2M][r2m-svc-status] |
| `POST /api/client/{id}/controls` | 200 | contains `OK` | all |
| | 404 | `Revision {n} is outdated!` | [RS openapi][rs-oapi-controls], [R2M][r2m-svc-outdated] |
| | 404 | `Stove {id} is not registered for user …` | [R2M][r2m-svc-outdated] |
| | 401 | not logged in | [HB][hb-set] |
| any | timeout / hang | F #21: a request hung for 38 min without a client timeout | [F #21](https://github.com/Fockaert/rika-firenet-custom-component/issues/21) |

### Changes over time

- **The API contract has been stable since at least 2020.** F's first commit (2020-11) uses the same four URLs, the same form login and the same `ul#stoveList` scrape as clients written in 2026 ([F `const.py#L53-L57`][f-const]). RS's 2023 recordings match today's login page and cookie behaviour. No issue in any tracker reports a breaking change to the cloud API.
- **The infrastructure changed:** the 2023 recordings show `Server: Cowboy`, `Via: 1.1 vegur` (old Heroku router). Today it is `server: Heroku`, `via: 2.0 heroku-router`, served over HTTP/2.
- **RIKA "Firenet Gen 2" dongles:** [R2M #288](https://github.com/sebastienvermeille/rika2mqtt/issues/288) mentions moving to "Rika Firenet Gen 2". The failure there was a client-side library conflict (`okhttp` `NoSuchMethodError`), not an API change, and it was fixed in R2M. Nothing indicates Gen 2 uses a different cloud API [inferred].
- **Almost every reported HA breakage came from HA core deprecations**, not RIKA: `HVAC_MODE_*` constants (F [#23](https://github.com/Fockaert/rika-firenet-custom-component/issues/23)), `async_forward_entry_setup` (F [#28](https://github.com/Fockaert/rika-firenet-custom-component/issues/28)), blocking I/O in the event loop (F [#13](https://github.com/Fockaert/rika-firenet-custom-component/issues/13)), `CONN_CLASS_CLOUD_POLL` and climate temperature properties (A [#41](https://github.com/antibill51/rika-firenet-custom-component/issues/41)).

## 7. How the two integrations differ (and what their bugs reveal)

| Aspect | F (Fockaert) | A (antibill51) |
|---|---|---|
| HTTP | sync `requests` in executor, one session | same (`requests.session()` per coordinator) |
| Timeouts | 10 s since 2025-12 ([F `const.py#L44`][f-const]); none before (cause of F #21) | 10 s GET / 15 s POST |
| Auth check | cookie present and first cookie not expired | `connect.sid` present and not expired |
| Re-login on 401 | no (only once the cookie expires) | no |
| Read | `/status?nocache=`, no retries | `/status?nocache=`, 3 tries × 2 s sleep; on failure keeps the last state |
| Write encoding | form (`data=`) | JSON (`json=`) |
| Revision | whatever was in the last poll (can be ~15 s stale) | fresh `/status` read before POST and before each retry |
| Write timing | immediately, blocking, then a 20 s pseudo-confirmation loop | queued; sent on the next coordinator refresh (entities call `async_request_refresh`) |
| Failure handling | log a warning, return `False` | 3 attempts, keep pending up to `pendingTimeout` (300 s), then event + notification |
| Multi-stove | yes | yes (per-stove pending flag since 2025-06) |
| Entity gating | none (all entities for all stoves) | by `stoveFeatures` and presence of values |
| Status mapping | RIKA web algorithm | same + error/warning/offline (`lastSeenMinutes > 2`) rules |
| unique_id | `f"{suffix} {stove name}"`: depends on the user-editable name ([F `entity.py#L23-L28`][f-entity]) | `f"{stove_id}_{suffix}".lower()` (§8) |

What the bugs and workarounds reveal about the API:

1. **Outdated revision is common in practice.** It was A's main write failure until v2.29.41 ([#40][a40]). It confirms the lock is enforced and that the revision moves whenever *anything* writes.
2. **Removed "burn-off restart" hack.** Until v2.29.41, A toggled `onOff` off/on whenever `statusMainState == 6` while on. This switched stoves off during normal burn-off and when an external thermostat contact opened ([#33][a33], [#36](https://github.com/antibill51/rika-firenet-custom-component/issues/36), [#40][a40]). Lesson: never auto-write based on state. `mainState 6` is a normal phase, including when `inputExternalRequest` drops.
3. **Turning the stove on before setting a temperature.** A's climate turns the stove on if it is off, sleeps 2 s, then sets the temperature ([A `climate.py#L124-L147`][a-climate-set]). With A's queued model, both changes go out in one POST anyway.
4. **Mode-change rate limit in the client.** A ignores HVAC mode changes less than 5 s apart ([A `climate.py#L52`, `#L149-L155`][a-climate-hvac]). This was added because a thermostat helper spammed mode changes, not because of any server limit ([#40][a40]).
5. **Manual mode has no setpoint.** A hides the target temperature when `operatingMode == 0` ([A `climate.py#L80-L112`][a-climate-target], v2.29.42). `targetTemperature` still holds a value, but the stove ignores it in manual mode.
6. **Scaled and sentinel values** were found one by one through user reports (`inputBoardTemperature` ÷10 in [#42][a42]; `"1024"` room temperature in [#33][a33]). Expect more of these on models nobody has tested.

## 8. Home Assistant guidance for a cloud-polling integration

These points come from developers.home-assistant.io only (read from the docs repo at `50b5188`).

- **Async HTTP via HA's aiohttp session.** Pass HA's session into the client ([inject-websession rule](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/inject-websession)). The same page says: *"There are cases where you might not want a shared session, for example when cookies are used. In that case, you can create a new session using `async_create_clientsession`."* Firenet auth is a `connect.sid` cookie, so use **`async_create_clientsession(hass)` per config entry**, not the shared `async_get_clientsession`. Otherwise two accounts, or another integration, would share one cookie jar. Both existing integrations run sync `requests` in the executor. A new one should use aiohttp, as YL already does.
- **DataUpdateCoordinator** ([Fetching data](https://developers.home-assistant.io/docs/integration_fetching_data)): one coordinator per config entry that polls all of the account's stoves. Call `async_config_entry_first_refresh()` during setup. Raise `UpdateFailed` on transient errors (the doc also shows `UpdateFailed(retry_after=…)` for honouring backoff) and `ConfigEntryAuthFailed` when re-login is refused. After a write, call `coordinator.async_request_refresh()`. Consider `always_update=False`, since status often doesn't change between polls.
- **Polling interval** ([appropriate-polling](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/appropriate-polling)): pick an interval that serves most users. Users who want something different can set their own. That argues for a fixed 30–60 s rather than A's free-form option.
- **Parallel updates** ([parallel-updates](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/parallel-updates)): with a coordinator, set `PARALLEL_UPDATES = 0` for read-only platforms. For writable platforms, set it to 1 (or serialise in the client) so writes don't race on `revision`.
- **Config flow + test before configure/setup + reauth.**
  - Validate credentials in the flow.
  - In `async_setup_entry`, raise `ConfigEntryNotReady` for transient failures and `ConfigEntryAuthFailed` for bad credentials ([test-before-setup](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/test-before-setup)).
  - Implement `async_step_reauth` / `reauth_confirm` ([reauthentication-flow](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/reauthentication-flow); [Config flow → Reauthentication](https://developers.home-assistant.io/docs/core/integration/config_flow#reauthentication)). `ConfigEntryAuthFailed` only triggers reauth when raised from `async_setup_entry` or a coordinator ([Handling setup failures](https://developers.home-assistant.io/docs/integration_setup_failures)).
- **Config entry unique_id** ([unique-config-entry](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/unique-config-entry)). For cloud services, an e-mail address is an acceptable source "normalized to lowercase" ([Config flow → Unique ID requirements](https://developers.home-assistant.io/docs/core/integration/config_flow#unique-id-requirements)). A already does `async_set_unique_id(username.lower())` ([A `config_flow.py#L49-L50`][a-cf]).
- **Entity unique_id stability** ([Entity registry → Unique ID](https://developers.home-assistant.io/docs/entity_registry_index#unique-id); [entity-unique-id rule](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-unique-id)). The unique ID must not be user-changeable. It must not include the domain or platform. For multiple entities on one device, combine the device ID with a per-entity key. A serial number is an acceptable source; a device name, e-mail address or username is not. The Firenet stove ID qualifies. F's name-based IDs do not.
- **has_entity_name / translation_key** are mandatory for new integrations ([Entity → has_entity_name](https://developers.home-assistant.io/docs/core/entity#has_entity_name-true-mandatory-for-new-integrations)). These change entity *names*, not unique IDs, so they don't conflict with keeping A's unique-ID strings.

### antibill51's unique_id scheme (to keep entity history on switch-over)

Defined in [A `entity.py#L28-L33`][a-entity]. It has been unchanged since commit [`678b0c0`](https://github.com/antibill51/rika-firenet-custom-component/commit/678b0c0) (2025-01-27). An attempt to replace spaces with `_` was reverted on 2025-07-03 specifically "to prevent breaking change" ([`f3d4cea`](https://github.com/antibill51/rika-firenet-custom-component/commit/f3d4cea)). A's earlier change from HA-generated IDs to these broke users, who had to delete and re-add the entry ([A #23](https://github.com/antibill51/rika-firenet-custom-component/issues/23)).

```python
unique_id = f"{stove_id}_{key}".lower() if key else str(stove_id).lower()
```

`stove_id` is the numeric ID from `/web/summary`. In local mode it is the fab number, which A's README calls "the stove serial number" ([A `core.py#L262-L273`][a-local-id]). Note that `.lower()` folds camelCase keys. The config entry unique_id is `email.lower()`. The `(domain, unique_id)` pair is scoped per platform, so the same key on two platforms doesn't collide.

| Platform | Keys (`key` → unique_id `"<stove_id>_<key>"`, lower-cased) | Source |
|---|---|---|
| climate | *(no key)* → `"<stove_id>"` | [A `climate.py#L49`][a-climate-init] |
| sensor | `stove consumption`, `stove runtime`, `stove runtime logs`, `stove temperature`, `board temperature`, `room temperature`, `stove thermostat`, `stove burning`, `stove status`, `pellets before service`, `fan velocity`, `diag motor`, `airflaps`, `airflaps target`, `number fail`, `main state`, `sub state`, `statusError`→`statuserror`, `statusWarning`→`statuswarning`, `statusSubError`→`statussuberror`, `wifi strength` | [A `sensor.py#L21-L156`][a-sensor] |
| binary_sensor | `door`, `pellet lid`, `grid contact`, `external request`, `schedule pending` | [A `binary_sensor.py#L15-L39`][a-binary] |
| switch | `on off`, `heating times`, `frost protection`, `eco mode`, `convection fan1`, `convection fan2` | [A `switch.py#L10-L45`][a-switch] |
| number | `room power request`, `heating power`, `convection fan1 level`, `convection fan1 area`, `convection fan2 level`, `convection fan2 area`, `set back temperature`, `set frost protection temperature`, `temperature offset` | [A `number.py#L14-L22`][a-number] |
| button | `schedule_copy`, `schedule_send`, `schedule_discard` | [A `button.py#L18-L31`][a-button] |
| time | `schedule_{mon..sun}_{1,2}_{start,end}` (28 entities, disabled by default) | [A `time.py#L60`][a-time] |

Examples: `sensor` → `27252457_stove consumption`, `switch` → `27252457_on off`, `number` → `27252457_heating power`, `climate` → `27252457`.

To inherit history, a user would remove A's config entry *without* deleting its entities (or edit the registry), then add the new integration under the **same domain `rika_firenet`**. Entity registry entries are keyed by `(platform, domain, unique_id)` ([Entity registry](https://developers.home-assistant.io/docs/entity_registry_index#unique-id)). Using the same domain is what makes this possible, which the planned domain already does. Device identifiers in A are `{(DOMAIN, stove_id)}` ([A `entity.py#L45-L59`][a-entity]). Reusing those keeps the device too [inferred]. The orphan clean-up A runs on setup ([A `__init__.py#L152-L180`][a-init-orphan]) does not exist in a new integration, so nothing would delete those entries.

## Settled by the owner's stove

Ten `/status` captures from the owner's **DOMO II** on 2026-12-11 and 2026-12-12, checked against what the Firenet app showed at the time. They're kept, scrubbed, as `tests/fixtures/status_domo_ii_<operating mode>_<stove state>.json`.

- **Stove status mapping** matches RIKA's algorithm for the states seen. Main/sub `1/3` is "standby", seen both in Comfort with the room at target and in Automatic outside the heating times. `1/0` is "off". `4/3` is "running" (Comfort, flame 422 °C). `5/1` is "clean", seen in Manual and Automatic while burning (flame 422 °C). `2/2` is "ignition" (Comfort, flame 39 °C) and `3/1` is "starting up" (flame 95 °C, flue fan running). Oddly, `outputIgnition` was `false` in the ignition capture and `true` in the starting-up one, so the igniter isn't on for the whole ignition phase and can still be on during start-up. Don't read `outputIgnition` as "the stove is igniting". `6/1` is "burn off" (Comfort, room 23 °C above its 22 °C target, flame 327 °C). Every state the owner's stove passes through in a normal Comfort cycle is now captured.
- **Switching off keeps the operating mode**: `onOff=false` with `operatingMode` still 0 or 1.
- **`targetTemperature` takes whole degrees only**, seen when setting it. Every captured temperature control is a whole-degree string (`"22"`, `"17"`, `"10"`). `temperatureOffset` came as the string `"-0.5"` here.
- **`stoveFeatures.multiAir1` / `multiAir2` don't mean fans are fitted.** The owner's DOMO II reports both as `true`, and the Firenet app shows MultiAir controls, but no fans are connected (`convectionFan*Active=false`). Don't use these flags to decide whether to offer fan controls.
- **`1024`** also appears as `inputBakeTemperature` on a stove without bake mode (`stoveFeatures.bakeMode=false`).
- **Mode labels**: the owner keeps our own Dutch labels over the app's (see `docs/decisions.md`).

## Open questions

These need a live session with a real stove (and ideally the RIKA app watching at the same time):

1. **`lastConfirmedRevision`**: does it reach `controls.revision` once the stove applies a change? How long does that take? Does it ever stay behind, e.g. when the stove is offline (`lastSeenMinutes` > 0)?
2. **Partial writes**: does `POST /controls` with only `revision` plus the changed keys work, or does the server reset missing keys? (Every client sends the full object, so nobody knows.)
3. **Form vs JSON types**: when sent form-encoded, are `"True"`/`"False"` (Python's `str(bool)`) parsed the same as `true`/`false`? Are numeric temperatures accepted, or must they be strings?
4. **Revision collisions**: are two writes in the same second (same epoch revision) handled, or does the second one get "outdated"?
5. **Session lifetime**: is the 14-day `Expires` rolling, i.e. refreshed by every authenticated response? Is there a server-side idle timeout shorter than 14 days? Does a login from the RIKA app invalidate other sessions?
6. **Rate limits**: is there any throttling at the Heroku/router level (e.g. `429`/`503`) at 5–15 s intervals, or for repeated failed logins?
7. **Schedule semantics**: exactly how do `operatingMode` (0/1/2), `heatingTimesActiveForComfort` and the 14 slots interact? Is `24:00` (`…2400`) a valid end time in the cloud? Does writing `heatingTime*` require `heatingTimesActiveForComfort=true` in the same write?
8. **Sentinels and scaling on other models**: is `1024` used for any other field? Do `outputAirFlaps*` really need ÷10, and is `parameterRuntimeLogs` really in minutes, on combi stoves (no cloud sample from an INDUO/PARO has been published)?
9. **`statusWarning` / `statusError` code list**: only a few codes are known (warning 2 = lid open, unconfirmed; error 1/1, 1/2, 8/16, 32768). The full bitmask meaning is unknown.
10. **`operatingMode = 3`** (bake) is mentioned only in RIKA's web JS as quoted by RS. Which models expose it, and is it writable?
11. **Error bodies today**: re-verify the `401` / `500` / `404` status codes and bodies. They come from 2023 recordings and from client code, not a 2026 capture.

<!-- link references, all pinned -->
[f-const]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/const.py#L43-L57
[f-scan]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L29-L30
[f-connect]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L80-L101
[f-isauth]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L103-L113
[f-getstate]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L115-L133
[f-setup]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L135-L163
[f-setcontrols]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L170-L210
[f-settemp]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L237-L247
[f-getters]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L271-L278
[f-hvac]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L398-L426
[f-status]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L473-L516
[f-entity]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/entity.py#L23-L28
[f-number]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/number.py#L55-L85
[f-sensor]: https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/sensor.py#L84-L94

[a-info]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/info.md#L25-L173
[a-init]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/__init__.py#L44-L56
[a-init-orphan]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/__init__.py#L152-L180
[a-cf]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/config_flow.py#L49-L50
[a-cf-opts]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/config_flow.py#L241-L252
[a-testauth]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L96-L112
[a-connect]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L182-L190
[a-isauth]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L192-L208
[a-getstate]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L210-L254
[a-local-id]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L256-L282
[a-setup]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L284-L305
[a-update]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L307-L344
[a-of-fan]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L405-L419
[a-timeout]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L652-L683
[a-setcontrols]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L765-L802
[a-schedule-core]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L838-L907
[a-rules]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L909-L959
[a-setcontrol]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L997-L1014
[a-hvac-sw]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1073-L1089
[a-eco]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1097-L1101
[a-hvac]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1187-L1197
[a-runtime-logs]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1350-L1358
[a-service]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1360-L1368
[a-flame]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1370-L1378
[a-airflaps]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1456-L1514
[a-board]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1491-L1503
[a-fw]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1537-L1549
[a-inputs]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1561-L1587
[a-schedule]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/schedule.py#L1-L80
[a-entity]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/entity.py#L12-L59
[a-sensor]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/sensor.py#L21-L156
[a-sensor-list]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/sensor.py#L178-L189
[a-switch]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/switch.py#L10-L60
[a-number]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/number.py#L14-L42
[a-binary]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/binary_sensor.py#L15-L39
[a-button]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/button.py#L18-L31
[a-time]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/time.py#L51-L66
[a-climate-minmax]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/climate.py#L26-L27
[a-climate-init]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/climate.py#L46-L52
[a-climate-target]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/climate.py#L80-L112
[a-climate-set]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/climate.py#L124-L147
[a-climate-hvac]: https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/climate.py#L149-L171
[a27]: https://github.com/antibill51/rika-firenet-custom-component/issues/27
[a33]: https://github.com/antibill51/rika-firenet-custom-component/issues/33
[a40]: https://github.com/antibill51/rika-firenet-custom-component/issues/40
[a42]: https://github.com/antibill51/rika-firenet-custom-component/issues/42

[rs-docs]: https://github.com/jeremiehuchet/rika-firenet-api-rs/tree/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/docs
[rs-login]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/docs/login.http
[rs-login-bad]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/docs/login_bad_credentials.http
[rs-summary-destroyed]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/docs/summary_session_destroyed.http
[rs-oapi-login]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-openapi/rika-firenet-openapi.yml#L15-L56
[rs-oapi-summary]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-openapi/rika-firenet-openapi.yml#L57-L107
[rs-oapi-status]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-openapi/rika-firenet-openapi.yml#L109-L155
[rs-oapi-controls]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-openapi/rika-firenet-openapi.yml#L156-L192
[rs-oapi-schema]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-openapi/rika-firenet-openapi.yml#L226-L644
[rs-mw]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/api_internals.rs#L33-L90
[rs-lib-comfort]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L197-L222
[rs-lib-frost]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L224-L239
[rs-lib-sched]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L249-L270
[rs-extract]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L277-L289
[rs-lib-rev]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L296-L339
[rs-lib-status]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L346-L452
[rs-lib-fixture]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/lib.rs#L471-L489
[rs-model-mode]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/model.rs#L33-L60
[rs-model-sched]: https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-client/src/model.rs#L130-L232

[r2m-svc-logout]: https://github.com/sebastienvermeille/rika2mqtt/blob/e8ecda94be94d33514aff305cf55d42265a90fc4/rika-firenet/src/main/java/dev/cookiecode/rika2mqtt/rika/firenet/RikaFirenetServiceImpl.java#L152-L182
[r2m-svc-update]: https://github.com/sebastienvermeille/rika2mqtt/blob/e8ecda94be94d33514aff305cf55d42265a90fc4/rika-firenet/src/main/java/dev/cookiecode/rika2mqtt/rika/firenet/RikaFirenetServiceImpl.java#L184-L214
[r2m-svc-outdated]: https://github.com/sebastienvermeille/rika2mqtt/blob/e8ecda94be94d33514aff305cf55d42265a90fc4/rika-firenet/src/main/java/dev/cookiecode/rika2mqtt/rika/firenet/RikaFirenetServiceImpl.java#L215-L245
[r2m-svc-rev]: https://github.com/sebastienvermeille/rika2mqtt/blob/e8ecda94be94d33514aff305cf55d42265a90fc4/rika-firenet/src/main/java/dev/cookiecode/rika2mqtt/rika/firenet/RikaFirenetServiceImpl.java#L253-L268
[r2m-svc-stoves]: https://github.com/sebastienvermeille/rika2mqtt/blob/e8ecda94be94d33514aff305cf55d42265a90fc4/rika-firenet/src/main/java/dev/cookiecode/rika2mqtt/rika/firenet/RikaFirenetServiceImpl.java#L270-L296
[r2m-svc-status]: https://github.com/sebastienvermeille/rika2mqtt/blob/e8ecda94be94d33514aff305cf55d42265a90fc4/rika-firenet/src/main/java/dev/cookiecode/rika2mqtt/rika/firenet/RikaFirenetServiceImpl.java#L298-L335

[hb-login]: https://github.com/davidterranova/homebridge-rika-firenet/blob/9a405cd5de0527dd453235561278614d3a4e8cb6/src/api/client.ts#L65-L103
[hb-set]: https://github.com/davidterranova/homebridge-rika-firenet/blob/9a405cd5de0527dd453235561278614d3a4e8cb6/src/api/client.ts#L124-L150
[hb-retry]: https://github.com/davidterranova/homebridge-rika-firenet/blob/9a405cd5de0527dd453235561278614d3a4e8cb6/src/api/client.ts#L166-L214
[hb-parse]: https://github.com/davidterranova/homebridge-rika-firenet/blob/9a405cd5de0527dd453235561278614d3a4e8cb6/src/api/client.ts#L227-L252
[hb-poller]: https://github.com/davidterranova/homebridge-rika-firenet/blob/9a405cd5de0527dd453235561278614d3a4e8cb6/src/poller.ts#L11-L205
[hb-schema]: https://github.com/davidterranova/homebridge-rika-firenet/blob/9a405cd5de0527dd453235561278614d3a4e8cb6/config.schema.json#L40-L48

[io-login]: https://github.com/iobroker-community-adapters/ioBroker.rika-firenet/blob/3adf4b85e5725ed4cced764f198d1b1838a42d48/main.js#L143-L166
[io-set]: https://github.com/iobroker-community-adapters/ioBroker.rika-firenet/blob/3adf4b85e5725ed4cced764f198d1b1838a42d48/main.js#L228-L262
[io-readme]: https://github.com/iobroker-community-adapters/ioBroker.rika-firenet/blob/3adf4b85e5725ed4cced764f198d1b1838a42d48/README.md#L21

[yl-regex]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/api.py#L17
[yl-login]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/api.py#L43-L57
[yl-request]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/api.py#L59-L83
[yl-status]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/api.py#L92-L103
[yl-set]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/api.py#L105-L120
[yl-const]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/const.py#L9
[yl-sched]: https://github.com/ylascaux/ha-rika/blob/c3c384a40606ce43d600aec9fc380c8cd7818a19/custom_components/rika/heating_times.py#L1-L60

[rg-const]: https://github.com/R-Gld/RikaFirenetUnofficialApp/blob/45a5f69e6d365e8737b5c76173425bf07e754e8d/firenet_unofficial/lib/core/constants/api_constants.dart#L1-L37
