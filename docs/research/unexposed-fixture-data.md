# What the owner's captures hold that the integration doesn't show yet

Research for issue-sized follow-ups to v1. Written 2026-12-12.

The question: of the fields in the nine `/status` captures from the owner's DOMO II, which could the integration show in Home Assistant that it doesn't today? This note lists every field, says what the integration does with it now, gives its meaning from a primary source, and recommends which to add.

Claims are labelled as in [rika-firenet-cloud-api.md](rika-firenet-cloud-api.md):

- **[confirmed]**: visible in RIKA's own web-app code, in the owner's captures, or in client code people run against the live service.
- **[inferred]**: my reading of that evidence. Nobody has tested it directly.
- **[unverified]**: no primary source gives the meaning.

## TL;DR

- **New primary source: RIKA's own stove page script**, `https://www.rika-firenet.com/assets/stove.js`. It is served without login (fetched 2026-12-12, SHA-256 `7532a519…cd0100`). It shows which fields RIKA's web app displays, and how it treats `lastSeenMinutes`, `lastConfirmedRevision`, `statusWifiStrength`, `parameterRuntimeLogs` and the warning and error codes. Line numbers below refer to it after `js-beautify@1.15.1`. The field *labels* live in the stove page HTML, which needs a login, so they are not covered here.
- **Top candidates, in order:**
  1. **Device info**: model `stoveType` ("DOMO II"), firmware `parameterVersionMainBoard` (230 → "2.30"), and a link to the stove's Firenet page. No new entity needed.
  2. **Online / stale data** from `lastSeenMinutes`. RIKA's page treats the stove as offline at **`>= 2`** minutes (A uses `> 2`). Use it for entity availability, a connectivity binary sensor, or both.
  3. **Flame temperature** (`inputFlameTemperature`): 39–422 °C across the captures, the clearest sign of what the fire is doing. RIKA's page shows it.
  4. **Pellets until service** (`parameterFeedRateService`): RIKA's page shows it. All nine captures confirm the countdown arithmetic: it plus `parameterServiceCountdownKg` always equals `parameterKgTillCleaning` (1500).
  5. **Frost protection** (`frostProtectionActive` switch + `frostProtectionTemperature` number) and **heating schedule on/off** (`heatingTimesActiveForComfort` switch). RIKA's page reads and writes all three. They are already on the v2 list in `docs/decisions.md`.
  6. **Diagnostics, disabled by default:** Wi-Fi strength, board temperature, flue-fan speed, auger drive, ignition count, warning code, and a "change pending" flag from `lastConfirmedRevision`.
- **Skip on this stove:** about 40 fields are constant, sentinel or unused here: MultiAir fans, bake, air flaps, insertion motor, log runtime, eco mode, external-thermostat power request, `debug*`, `parameterDebug*`, tuning values and the language number. A Home Assistant **diagnostics download** (also on the v2 list) is the right home for the rest: firmware sub-versions, error counters and installer parameters.

## 0. Sources

| Ref | What | Version |
|---|---|---|
| **Fx** | The owner's captures `tests/fixtures/status_domo_ii_*.json` (nine files, 2026-12-11/12) | this repo |
| **RJS** | RIKA's stove page script [`/assets/stove.js`](https://www.rika-firenet.com/assets/stove.js), served without login | fetched 2026-12-12, SHA-256 `7532a519787728c1c0226c913cbf44026288d2afe97bfa2fce3e39f640cd0100` |
| **A** | [antibill51/rika-firenet-custom-component](https://github.com/antibill51/rika-firenet-custom-component) | [`8addc3e`](https://github.com/antibill51/rika-firenet-custom-component/tree/8addc3e3accae79afc67c8b623634ea4f56a3252) |
| **F** | [Fockaert/rika-firenet-custom-component](https://github.com/Fockaert/rika-firenet-custom-component) | [`d2f2cc0`](https://github.com/Fockaert/rika-firenet-custom-component/tree/d2f2cc0495542089adb43b7b2b75a3ee87894ac5) |
| **RS** | [jeremiehuchet/rika-firenet-api-rs](https://github.com/jeremiehuchet/rika-firenet-api-rs) | [`47bb254`](https://github.com/jeremiehuchet/rika-firenet-api-rs/tree/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e) |

RJS outranks the others: it is RIKA's own client for this API. The public bundle `/assets/rika-firenet-en.js` (jQuery plus helpers) has none of the status field names, so the status texts, `getStatusDetails` and the error pages are rendered server-side behind the login.

### What RJS shows

- **Fields RIKA's web page displays** ([RJS `updateControls`, L40-L57](https://www.rika-firenet.com/assets/stove.js)): `inputFlameTemperature`, `inputRoomTemperature`, `inputBakeTemperature` (`"---"` for 1024), `inputExternalRequest`, `outputDischargeMotor`, `outputInsertionMotor`, `outputIDFan`, `outputAirFlaps`, `outputIgnition`, `stoveType`, `parameterVersionMainBoard`, `parameterVersionTFT`, `parameterRuntimePellets`, `parameterRuntimeLogs` **÷ 60** (L53), `parameterFeedRateTotal`, `parameterFeedRateService`, `parameterOnOffCycleCount`. [confirmed]
- **Controls RIKA's web page writes** ([RJS `getControlsJSON`, L104-L123](https://www.rika-firenet.com/assets/stove.js)): `operatingMode`, `heatingPower`, `targetTemperature`, `bakeTemperature`, `onOff`, `heatingTimesActiveForComfort`, `setBackTemperature`, `convectionFan{1,2}{Active,Level,Area}`, `frostProtectionActive`, `frostProtectionTemperature`, `revision`. It does **not** write `ecoMode`, `temperatureOffset`, `RoomPowerRequest`, `heatingTime*` or `debug*`. [confirmed]
- **Offline:** `var ONLINE_LIMIT=2` (L1). The status becomes "offline" when `lastSeenMinutes >= ONLINE_LIMIT` (L76), and the Wi-Fi icon turns inactive (L84). [confirmed]
- **Wi-Fi bars:** `statusWifiStrength > -50` full, `> -60` three, `> -70` two, otherwise one (L84-L85). So it is dBm RSSI. [confirmed]
- **Change pending:** the page shows an "outdated" overlay until `controls.revision == lastConfirmedRevision` (L174-L175), and also while its own write is in flight (L145). This confirms the meaning inferred in [rika-firenet-cloud-api.md §4](rika-firenet-cloud-api.md#revision-semantics-inferred-high-confidence). [confirmed]
- **Warnings and errors:** if `statusWarning` or `statusError` is non-zero, the page reloads itself (L173). The server then renders the problem, so any non-zero value is a problem RIKA shows the user [inferred: the reloaded page isn't visible without a login].
- **Frost protection** settings are hidden when `inputRoomTemperature == 1024`, i.e. without a room sensor (L14). The schedule editor is hidden unless `parameterFabricationNumber > 0` (L15). [confirmed]
- **Side finding for the open questions in rika-firenet-cloud-api.md:** RIKA's own page POSTs only the controls listed above, form-encoded by jQuery's `$.post` with JS booleans (L136-L138). So the server accepts a **partial** controls object, and form `true`/`false`, from RIKA's own client [confirmed in code; whether omitted keys are kept was not tested]. It doesn't change our full-object JSON write.

## 1. What the integration exposes today

| Fixture field | Used as | Code |
|---|---|---|
| `sensors.inputRoomTemperature` | sensor `room_temperature`; climate current temperature | `custom_components/firenet/api/status.py:183`, `sensor.py:35-42`, `climate.py:71-72` |
| `controls.onOff` | climate HVAC mode Heat/Off | `status.py:184`, `climate.py:74-76` |
| `controls.operatingMode` | climate presets; target temperature only in Comfort | `status.py:185`, `climate.py:54-93` |
| `controls.targetTemperature` | climate target | `status.py:186`, `climate.py:66-68` |
| `controls.heatingPower` | number `heating_power` | `status.py:192`, `number.py:22-30` |
| `controls.setBackTemperature` | number `setback_temperature` | `status.py:193`, `number.py:32-41` |
| `sensors.statusMainState`, `statusSubState`, `statusFrostStarted`; `controls.bakeTemperature`, `sensors.inputBakeTemperature` | sensor `status` (enum); climate HVAC action | `status.py:113-149`, `status.py:181`, `status.py:199-203`, `sensor.py:43-49`, `climate.py:78-87` |
| `sensors.parameterFeedRateTotal` | sensor `pellet_consumption` | `status.py:189`, `sensor.py:50-57` |
| `sensors.parameterRuntimePellets` | sensor `runtime` | `status.py:190`, `sensor.py:58-65` |
| `sensors.statusError` | sensor `error_code` | `status.py:191`, `sensor.py:66-70` |
| `controls.revision` and every other control | sent back unchanged on each write | `api/client.py:178-189` |

The stove ID and name come from `/web/summary`, not from `/status` (`api/client.py:139-140`). The device has only a manufacturer and a name (`entity.py:25-29`): no model, firmware or link.

**Everything else is "kept but not exposed":** `StoveStatus` keeps the raw `controls` and `sensors` so new fields can be parsed without changing the client (`status.py:156-160`). `lastSeenMinutes`, `lastConfirmedRevision`, `stoveType` and `stoveFeatures` are top-level and are **not** kept (`status.py:177-196`). Exposing them means adding them to `StoveStatus`.

## 2. Every other field in the captures

"Captures" lists what the nine fixtures show. A field that is the same in all nine is marked *constant*.

### Top level

| Field | Captures | Meaning (source) | Recommendation |
|---|---|---|---|
| `lastSeenMinutes` | constant `0` | Minutes since the stove last reached the cloud. RIKA shows "offline" at `>= 2` ([RJS L1, L76](https://www.rika-firenet.com/assets/stove.js)) [confirmed] | **Expose.** Mark entities unavailable at `>= 2`, or add a `binary_sensor` `online` (device_class `connectivity`, diagnostic). Availability is the bigger win: the cloud keeps serving the last values of an offline stove. |
| `lastConfirmedRevision` | always equals `controls.revision` | Last revision the stove applied; RIKA shows "outdated" while it differs ([RJS L174-L175](https://www.rika-firenet.com/assets/stove.js)) [confirmed] | **Expose later**, with the v2 "command confirmation" item: `binary_sensor` `change_pending` (diagnostic, disabled by default). Two captures share a revision (`status_domo_ii_comfort_ignition.json`, `status_domo_ii_comfort_starting_up.json`), so it is stable between writes. |
| `stoveType` | constant `"DOMO II"` | Model name, shown on RIKA's page ([RJS L49, L65](https://www.rika-firenet.com/assets/stove.js)) [confirmed] | **DeviceInfo `model`.** A does this ([A `entity.py#L45-L59`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/entity.py#L45-L59)). |
| `stoveFeatures.*` | `multiAir1/2` true, the rest false | Which optional controls RIKA's page shows ([RJS L7-L17](https://www.rika-firenet.com/assets/stove.js)) | **Don't expose.** Use `bakeMode`, `airFlaps`, `logRuntime` and `insertionMotor` to decide which entities to create. Don't use `multiAir*`: true here with no fans fitted ([rika-firenet-cloud-api.md, Settled by the owner's stove](rika-firenet-cloud-api.md#settled-by-the-owners-stove)). |
| `name`, `stoveID` | scrubbed placeholders | Already known from `/web/summary` | Nothing to add. |

### `controls`

| Field | Captures | Meaning (source) | Recommendation |
|---|---|---|---|
| `frostProtectionActive` | constant `true` | Frost protection on/off. RIKA's page reads and writes it ([RJS L37, L119](https://www.rika-firenet.com/assets/stove.js)) [confirmed] | **Expose** (v2 list): `switch` `frost_protection`, entity_category `config`. Create it only when `inputRoomTemperature` isn't 1024, as RIKA's page does (L14). |
| `frostProtectionTemperature` | constant `"10"` | Frost threshold °C, string. RIKA's page reads and writes it (L38, L120) [confirmed]. Range: A 4–10 ([A `number.py#L21`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/number.py#L21)); RIKA's slider bounds are in the HTML [unverified] | **Expose** with it: `number`, device_class `temperature`, °C, step 1, config. Write whole degrees as a string, like the setback temperature. Read the bounds from the owner's Firenet app before choosing them. |
| `heatingTimesActiveForComfort` | `true` in eight, `false` in `status_domo_ii_comfort_standby.json` | Weekly schedule on/off. RIKA's page reads and writes it (L28, L111) and only shows it in Comfort (L91-L92) [confirmed] | **Expose** with the schedule work (v2): `switch` `heating_schedule`, config. It's the one schedule control that actually varies on this stove. |
| `heatingTime{Mon..Sun}{1,2}` | constant; owner's schedule e.g. `"08002359"` | Schedule slots `HHMMHHMM` ([rika-firenet-cloud-api.md §5](rika-firenet-cloud-api.md#5-heating-schedule)). RIKA's `stove.js` doesn't write them (the schedule editor is a separate page) | **Defer** (v2 schedule). Read-only is easy; 28 `time` entities (A's approach) are heavy. A sensor attribute or a service is likely better. |
| `temperatureOffset` | constant `"-0.5"` | Room-sensor offset °C. Only A says so ([A `number.py#L22`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/number.py#L22)); RIKA's page neither shows nor writes it [meaning unverified by RIKA] | **Maybe**, read-only: diagnostic `sensor`, °C, disabled by default. Don't make it writable until a write is tested. |
| `ecoMode` | constant `false` | Log-wood eco mode ([A `core.py#L1097-L1101`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1097-L1101)); `sensors.parameterEcoModePossible` is `false` here | **Skip** on this stove. |
| `RoomPowerRequest` | constant `2` | Power level in external-thermostat mode, 1–4 ([RS openapi `#L269-L272`](https://github.com/jeremiehuchet/rika-firenet-api-rs/blob/47bb254c38c6dc13b7bb9ab2cc7f2c9246e4592e/rika-firenet-openapi/rika-firenet-openapi.yml#L226-L644)); RIKA's page doesn't touch it [unverified by RIKA] | **Skip.** The owner has no external thermostat. |
| `convectionFan{1,2}{Active,Level,Area}` | constant off/0 | MultiAir fans (RJS L31-L36) | **Skip.** No fans fitted (v1 decision). |
| `bakeTemperature` | constant `"180"` | Oven setpoint; `stoveFeatures.bakeMode=false` | **Skip.** |
| `debug0`…`debug4` | constant `0` | Unknown [unverified] | **Skip.** |

### `sensors`

| Field | Captures | Meaning (source) | Recommendation |
|---|---|---|---|
| `inputFlameTemperature` | 39 (ignition), 58–66 (off/standby), 95 (starting up), 422 (running/clean) | Combustion-chamber temperature. Shown on RIKA's page (L40) [confirmed]. Unit °C per F and A ([F `core.py#L277-L278`](https://github.com/Fockaert/rika-firenet-custom-component/blob/d2f2cc0495542089adb43b7b2b75a3ee87894ac5/custom_components/rika_firenet/core.py#L271-L278), [A `sensor.py#L46-L53`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/sensor.py#L46-L53)) and plausible against the states [inferred] | **Expose.** `sensor` `flame_temperature`, device_class `temperature`, °C, `measurement`, enabled by default. |
| `parameterFeedRateService` | 1084 → 1080 → 1076 as consumption rises 416 → 420 → 424 | Kg until the next service. Shown on RIKA's page (L56) [confirmed]. Counts down: in all nine captures `parameterFeedRateService + parameterServiceCountdownKg = parameterKgTillCleaning = 1500` [confirmed in Fx] | **Expose.** `sensor` `pellets_until_service`, device_class `weight`, kg, `measurement`. Good for a service-reminder automation. |
| `statusWarning` | constant `0` | Warning code; any non-zero makes RIKA's page reload to show it (L173) [confirmed]. `2` = pellet lid open per A, marked "needs confirmation" by its maintainer ([A `core.py#L909-L914`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L909-L959)) | **Expose** next to `error_code`: `sensor` `warning_code`, diagnostic. Or one `binary_sensor` `problem` (device_class `problem`) for `statusError != 0 or statusWarning != 0`, which is exactly RIKA's own reload test. |
| `statusSubError` | constant `0` | Detail for `statusError` (1/2 = pellets empty, 8/16 = ignition failed) per A (same lines) [unverified by RIKA] | **Maybe** as an attribute of `error_code`, or in diagnostics. |
| `statusWifiStrength` | −37 to −44 | Dongle RSSI in dBm (RJS L84-L85) [confirmed] | **Expose**, diagnostic, disabled by default: device_class `signal_strength`, dBm, `measurement`. |
| `inputBoardTemperature` | `"2.4"`–`"2.7"` | Mainboard temperature in °C ÷ 10, so 24–27 °C. Not on RIKA's page. The ÷ 10 is confirmed by a user in [A #42](https://github.com/antibill51/rika-firenet-custom-component/issues/42) | **Maybe**: diagnostic, disabled by default, °C, `measurement`, value × 10. |
| `outputIDFan` / `outputIDFanTarget` | 0 when not burning; 1842/1854 starting up; 1465/1461 running | Flue (induced-draught) fan speed, actual/target. `outputIDFan` is shown on RIKA's page (L46). Unit rpm [inferred]: A labels it `l/min` ([A `sensor.py#L90-L96`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/sensor.py#L90-L96)) but maps a local `fan_speed_rpm` to it | **Maybe**: diagnostic, disabled by default, unit `rpm` (`REVOLUTIONS_PER_MINUTE`), `measurement`. Target not needed. |
| `outputDischargeMotor` | 0 when not burning; 451 running | Pellet auger drive. Shown on RIKA's page (L44). A shows it as ‰ ([A `sensor.py#L97-L103`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/sensor.py#L97-L103)) [unit unverified] | **Maybe**: diagnostic, disabled by default, no unit. |
| `outputDischargeCurrent` | 0 / 21 | Auger motor current, unit unknown [unverified] | **Skip** (diagnostics download). |
| `parameterIgnitionCount` | 177 → 183, rises with each ignition | Ignition counter [inferred from the name and the rise between captures]; not on RIKA's page | **Maybe**: diagnostic, disabled by default, `total_increasing`, no unit. |
| `parameterOnOffCycleCount` | constant `3` | Shown on RIKA's page (L57); its label is in the HTML [unverified]. It stayed 3 while `onOff` was switched off and on between captures (`status_domo_ii_manual_off.json` → `status_domo_ii_comfort_running.json`), so it doesn't count those on/off switches [confirmed in Fx] | **Skip** until its meaning is known. |
| `parameterKgTillCleaning` | constant `1500` | Service interval in kg [inferred from the sum above] | **Skip** as an entity; maybe an attribute of `pellets_until_service`. |
| `parameterServiceCountdownKg` | equals `parameterFeedRateTotal` here | Kg burned since the last service: it counted up with `parameterFeedRateTotal` during a live burn while `parameterFeedRateService` counted down ([§4](#4-a-live-burn)) [confirmed live]. Equal to the lifetime total, so this stove has not been serviced since new | **Skip**: redundant with `pellets_until_service`. |
| `parameterServiceCountdownTime`, `statusService` | constant `0` | Unknown [unverified] | **Skip.** |
| `parameterVersionMainBoard` | constant `230` | Main-board firmware; RIKA's page shows it (L50); A formats 230 as "2.30" ([A `core.py#L1537-L1549`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1525-L1549)) | **DeviceInfo `sw_version`.** |
| `parameterVersionTFT`, `…WiFi`, `…BootLoader`, `…Sub` | constant | Other firmware versions; RIKA's page shows TFT (L51) and uses WiFi + WiFiSub for a firmware warning (L58-L59) | **Diagnostics download**; optionally `hw_version` for the TFT version. |
| `outputIgnition` | `true` only in `status_domo_ii_comfort_starting_up.json` | Igniter on. Shown on RIKA's page (L48). It doesn't cover the whole ignition phase ([rika-firenet-cloud-api.md, Settled by the owner's stove](rika-firenet-cloud-api.md#settled-by-the-owners-stove)) | **Skip.** The `status` sensor says it better. |
| `inputPressureSwitch` | `true` exactly when the flue fan runs | Safety pressure switch [inferred from Fx] | **Skip.** |
| `inputPressureSensor` | 0–1 idle, 16 running, 34 starting up | Flue pressure, unit unknown [unverified] | **Skip** (diagnostics download). |
| `parameterPressureSensorOffset` | 0 idle, 126 running, 354 starting up | Moves with the flue fan while running, 0 while cleaning and negative in burn-off ([§4](#4-a-live-burn)), so it is **not** a fixed installer offset as the name and [rika-firenet-cloud-api.md §3](rika-firenet-cloud-api.md#sensors) suggest [confirmed in Fx and live; meaning unverified] | **Skip.** |
| `inputCurrentStage`, `inputTargetStagePID`, `inputCurrentStagePID` | 51 (ignition, starting up), 53 (off, standby), 63 (running, clean); all three always equal | Internal stage / PID values [unverified] | **Skip.** |
| `inputDoor`, `inputCover`, `inputGridContact` | constant `true`, also while running | `true` = closed / OK per A's naming only ([A `core.py#L1561-L1580`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/custom_components/rika_firenet/core.py#L1561-L1587)) [polarity unverified]; not on RIKA's page | **Not yet.** Door open and pellet lid open would make good `binary_sensor`s (device_class `door` / `opening`), but a capture with the door or lid open must confirm the polarity first. |
| `inputExternalRequest` | constant `true`, even with the stove off | External thermostat contact. RIKA's page shows it (L43) | **Skip.** No external thermostat here, and `true` while off shows it means nothing on this stove (probably a bridged contact) [inferred]. |
| `inputUpperTemperatureLimiter`, `inputBurnBackFlapSwitch`, `inputFlueGasFlapSwitch` | constant `true` | Safety inputs [unverified] | **Skip.** |
| `outputInsertionMotor`, `outputInsertionCurrent`, `outputAirFlaps`, `outputAirFlapsTargetPosition`, `outputBurnBackFlapMagnet`, `outputGridMotor` | constant 0 / false | Hardware this stove lacks (`stoveFeatures.insertionMotor=false`, `airFlaps=false`) | **Skip.** |
| `inputBakeTemperature` | constant `"1024"` | No oven | **Skip** (already used by the status algorithm). |
| `parameterRuntimeLogs` | constant `0` | Log-wood runtime in **minutes**; RIKA's page divides by 60 (L53) [confirmed]. `stoveFeatures.logRuntime=false` | **Skip** on this stove. |
| `parameterEcoModePossible` | constant `false` | Eco mode available | **Skip**; would gate an `ecoMode` switch. |
| `statusHeatingTimesNotProgrammed` | constant `false` | No schedule slots programmed; RIKA's page blinks the schedule icon (L80-L82, L190-L191) | **Skip** for now; useful with the schedule work. |
| `parameterErrorCount0`…`19` | 0 / 6 / 6 constant; `parameterErrorCount3` 1 → 2 between captures | Per-error-type counters; which index is which error is unknown [unverified] | **Diagnostics download** only. |
| `parameterStoveTypeNumber` (27), `parameterFabricationNumber` (1), `parameterLanguageNumber` (2) | constant | Model code, fabrication number, panel language. A uses the fabrication number as the serial in local mode only. RIKA's page enables the schedule editor when it is `> 0` (L15) | **Skip.** The fabrication number `1` doesn't look like a real serial, so don't use it as `serial_number`. |
| `parameterFlameSensorOffset`, `parameterSpiralMotorsTuning`, `parameterIDFanTuning`, `parameterCleanIntervalBig` | constant 52 / 0 / 0 / 300 | Installer tuning [unverified] | **Diagnostics download.** |
| `parameterDebug0`…`4` | constant `0` | Unknown | **Skip.** |

## 3. Recommendations

In suggested build order. Keys follow the existing `{stove_id}_{key}` scheme (`entity.py:24`).

| # | What | Entity | Default | Writes | Notes |
|---|---|---|---|---|---|
| 1 | Model, firmware, Firenet link | DeviceInfo `model=stoveType`, `sw_version` from `parameterVersionMainBoard` ("2.30"), `configuration_url=https://www.rika-firenet.com/web/stove/{id}` | — | no | Needs `stoveType` kept in `StoveStatus`. |
| 2 | Stove online | entity availability when `lastSeenMinutes >= 2`, and/or `binary_sensor` `online`, `connectivity`, diagnostic | enabled | no | RIKA's own threshold (RJS L1, L76). Needs `lastSeenMinutes` kept. |
| 3 | Flame temperature | `sensor` `flame_temperature`, `temperature`, °C, `measurement` | enabled | no | Most informative live value. |
| 4 | Pellets until service | `sensor` `pellets_until_service`, `weight`, kg, `measurement` | enabled | no | Owner's captures confirm the countdown. |
| 5 | Problem / warning | `binary_sensor` `problem` (`statusError` or `statusWarning` ≠ 0), and/or `sensor` `warning_code`, diagnostic | enabled | no | Same test RIKA's page uses (RJS L173). |
| 6 | Frost protection | `switch` `frost_protection` + `number` `frost_protection_temperature` (°C, step 1), config | enabled | **yes** | Already on the v2 list. Bounds: check the Firenet app. |
| 7 | Heating schedule on/off | `switch` `heating_schedule`, config | enabled | **yes** | v2 schedule work; only meaningful in Comfort (RJS L91-L92). |
| 8 | Wi-Fi strength | `sensor`, `signal_strength`, dBm, `measurement`, diagnostic | disabled | no | |
| 9 | Change pending | `binary_sensor` `change_pending` (`revision != lastConfirmedRevision`), diagnostic | disabled | no | Goes with v2 command confirmation. |
| 10 | Board temp, flue-fan speed, auger drive, ignition count | `sensor`s, diagnostic | disabled | no | Units: °C (× 10), rpm [inferred], none, none (`total_increasing`). |
| 11 | Everything else | Home Assistant diagnostics download of the full status (redact `name`, `stoveID`) | — | no | Already on the v2 list. Covers firmware sub-versions, error counters, tuning values. |

Not recommended for this stove: anything MultiAir, bake, air flaps, insertion motor, log runtime, eco mode, `RoomPowerRequest`, `inputExternalRequest`, `debug*`, `parameterDebug*`. Gate them on `stoveFeatures` / `parameterEcoModePossible` if the integration ever supports other stoves.

## 4. A live burn

The captures are snapshots. To see how the fields move, a throwaway prototype exposed every `/status` field as a sensor and logged each change between polls: branch [`prototype/all-fields`](https://github.com/jelledc/ha-firenet/tree/prototype/all-fields), commit [`fd2c957`](https://github.com/jelledc/ha-firenet/commit/fd2c957007dfd15fa58b23b020f4eeb8cfa88210). It ran in the dev Home Assistant against the owner's DOMO II on 2026-12-12 from 01:13 to 03:27, polling every 30 s, and logged 121 changes. The stove was already running in Comfort when it started. Everything below is [confirmed live] for that burn unless marked otherwise.

**Two refresh rates.** The fields arrive at two speeds [confirmed live, on both days]:

- **Fast:** `statusMainState`, `statusSubState` and `inputRoomTemperature` changed whenever the stove did. Room temperature moved every 1–3 minutes as the room warmed.
- **Slow, in one batch:** `inputCurrentStage` (always equal to `inputTargetStagePID` and `inputCurrentStagePID`), `outputIDFan` and `outputIDFanTarget`, `outputDischargeMotor`, `outputDischargeCurrent`, `inputFlameTemperature`, `inputPressureSensor` and `parameterPressureSensorOffset` changed together, in the same poll, about every 10 minutes, and `inputBoardTemperature` and `statusWifiStrength` only ever changed in those polls: 01:15:27, 01:24:58, 01:34:57 and 01:44:57 on 2026-12-12, and 12:18:15 and 12:28:15 on 2026-12-14. Two extra batches came right after a state change (01:53:59, 01:56:28).

So the slow fields are a snapshot up to ~10 minutes old, and a step between two snapshots is not necessarily one power step by the stove [inferred]. The batches on 2026-12-12:

| Batch | State when it arrived (main/sub) | Stage | Flue fan | Feed | Flame °C | Pressure | Pressure offset |
|---|---|---|---|---|---|---|---|
| 01:15 | running (4/3) | 87 | 1892 | 619 | 627 | 22 | 383 |
| 01:25 | running | 80 | 1808 | 570 | 629 | 20 | 349 |
| 01:35 | running | 75 | 1730 | 535 | 604 | 19 | 309 |
| 01:45 | running | 67 | 1608 | 479 | 579 | 17 | 242 |
| 01:54 | running (4/2), one poll after clean (5/1, 01:53–01:54) ended | 62 | 2501 | 255 | 540 | 36 | 0 |
| 01:56 | running (4/3) | 63 | 1511 | 451 | 573 | 16 | 182 |
| 02:26 | burn-off (6/1) | 53 | 1499 | 0 | 327 | 18 | −694 |

- **`parameterPressureSensorOffset`** moves with the flue fan from batch to batch while running, but isn't a function of fan speed alone: 0 in the 2501 batch and −694 in burn-off at nearly the speed that gave 182. Its meaning is still [unverified]. A published sample from another stove, a DOMO MultiAir on firmware 2.29, shows `0` while starting up with the fan at 1400 ([A `info.md`](https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/info.md)), so it may also differ by model or firmware.
- **`inputFlameTemperature`** stayed between 540 and 629 °C while running, higher than any capture (422). It's still the most informative value to add, but it can be up to ~10 minutes old.
- **Cleaning** (5/1) lasted about a minute inside the burn, then the stove went back to running. The batch right after it had the flue fan at 2501, the feed reduced to 255 and the flame still at 540 °C, so the fire doesn't go out [inferred: the batch arrived after the state had already changed back].
- **Burn-off** (6/1) arrived together with a batch showing the feed stopped (`outputDischargeMotor` and `outputDischargeCurrent` 0). No capture has it yet.
- **`statusSubState`** flipped from 3 to 2 and back five times while running, each time for 30–60 s, with nothing else changing. The status algorithm ignores the sub-state in state 4, so this doesn't affect the `status` sensor. What 2 means there is [unverified].
- **Service counters:** in the 01:35 batch `parameterFeedRateTotal` and `parameterServiceCountdownKg` both went 425 → 426 while `parameterFeedRateService` went 1075 → 1074, keeping the sum at 1500. `parameterRuntimePellets` went 429 → 430 at 01:54.
- **Never changed:** `lastSeenMinutes` stayed `0` the whole time, `statusError` and `statusWarning` stayed `0`, and `inputDoor` and `inputCover` stayed `true`.
- **Two silences.** From 01:57 to 02:26 nothing changed at all, not even room temperature, which had been moving every few minutes. At 02:26 room temperature jumped 22.0 → 22.9 °C together with the burn-off state and a batch, so the stove had been out of touch for about half an hour. After 02:27 nothing changed again until the prototype stopped at 03:27, with flame temperature at 327 °C in burn-off. `lastSeenMinutes` read `0` through both. So the cloud can serve values up to half an hour old while reporting the stove as just seen [inferred from both silences; the stove's own display wasn't checked]. If that holds, `lastSeenMinutes` alone can't tell when data is stale, which matters for recommendation 2.

A second run on 2026-12-14 tried the pellet lid: it was opened and closed again within one poll, and no field changed. Opening it longer while burning wasn't wanted, so polarity is still open.

## Open questions

1. **Labels and ranges in RIKA's stove page HTML.** The labels for `parameterOnOffCycleCount`, `outputDischargeMotor` and `outputIDFan`, and the frost-temperature slider bounds, are in `/web/stove/{id}`, which needs a login. One authenticated look (or the owner reading the Firenet app's info screen) would settle their meaning and units.
2. **Door / lid / grate polarity.** Both read `true` with door and lid closed, during captures and the live burn. Open each for about two minutes (at least three polls) while the stove is off or in standby, before exposing `inputDoor` / `inputCover`.
3. **What `statusWarning` values this stove produces**, e.g. with the lid open or the tank empty. A capture during a warning would show what the `problem` sensor will report.
4. **`temperatureOffset` writability.** RIKA's web page doesn't write it. Test a write before making it a `number`.
5. **`parameterOnOffCycleCount`** didn't move when the stove was switched off and on between captures. What does it count?
6. **Stale data and what follows burn-off.** The live data went silent twice with `lastSeenMinutes` at 0, the second time in burn-off ([§4](#4-a-live-burn)). Watching a burn through to off or standby, and comparing the stove's own display with Firenet during a silence, would show the state after burn-off and whether `lastSeenMinutes` can be trusted.
7. **States never seen on this stove:** standby 1/1, external request 1/2, big clean (5/3, 5/4), frost protection, and any non-zero `statusError` or `statusWarning`. Burn-off and running with sub-state 2 have been seen live but have no capture.
