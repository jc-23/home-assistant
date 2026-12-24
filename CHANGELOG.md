# Changelog

All notable blueprint changes are documented here. The `main` branch remains
the update channel for Home Assistant imports.

## AWTRIX NG 1.1.0 - 2026-12-24

### Changed

- AWTRIX NG firmware 1.1.0 or newer is now required.
- Use the wind icon for coastal, offshore, and lake wind warnings and the
  thunderstorm icon for warning types `90` to `93`.

### Fixed

- Play the beep through `cmd/audio/play`. Firmware 1.1.0 replaced the former
  `cmd/sounds/play` topic, so beeps were silently ignored.
- Keep the last warnings on the display while a DWD sensor is unavailable, and
  let the display remove each warning at its DWD end time.
- Do not beep again for known warnings when a DWD sensor becomes available.

## AWTRIX 3 2.0.1 - 2026-12-24

### Changed

- Use the wind icon for coastal, offshore, and lake wind warnings and the
  thunderstorm icon for warning types `90` to `93`.

### Fixed

- Keep the last warnings on the display while a DWD sensor is unavailable, and
  let the display remove each warning at its DWD end time.
- Do not beep again for known warnings when a DWD sensor becomes available.
- Exclude warnings whose DWD end time has already passed.

## AWTRIX NG 1.0.1 - 2026-08-09

### Fixed

- Clear an existing pushed-app group before publishing its current frames so
  surplus indexed apps such as `dwd-warnings0` are removed.
- Exclude warnings whose DWD end time has already passed, even if the source
  sensor still exposes them until its next update.

## AWTRIX NG 1.0.0 - 2026-08-05

### Added

- Separate AWTRIX NG DWD weather warning blueprint.
- Pushed-app, sound, availability, and MQTT discovery support.
- Multiple current-warning and optional preliminary-warning sensors.
- Compact region labels when more than one distinct region is selected.
- Recovery after Home Assistant and AWTRIX restarts without recovery beeps.
- Blueprint version displayed at the beginning of the description.

## AWTRIX 3 2.0.0 - 2026-08-05

### Added

- Multiple current-warning and optional preliminary-warning sensors.
- Compact region labels when more than one distinct region is selected.
- Blueprint version displayed at the beginning of the description.

### Changed

- The fixed app name is now `dwd-warnings` instead of `jc-23`.
- Existing blueprint path and input identifiers remain compatible with existing
  automations; legacy scalar sensor inputs are normalized to lists.
- Beeps occur only for a new warning above the configured threshold or a
  severity escalation.
- Startup and periodic updates restore the display app without playing a sound.

### Fixed

- Change-only signatures no longer lose values at Jinja loop scope boundaries.
- No-warning payloads are actually empty instead of containing two apostrophes.
- Optional preliminary-warning sensors trigger their own updates.
- AWTRIX device filters combine integration, manufacturer, and model correctly.
- Missing MQTT topic entities no longer cause an out-of-range template access.

## Repository

### Added

- Automatic AWTRIX 3 and AWTRIX NG icon upload with an explicit firmware
  fallback.
- Payload, change-detection, multi-region, topic, icon, and upload-script tests.

### Changed

- Published repository URLs now use the `main` branch.
- GitHub Actions use `actions/checkout` and `actions/setup-python` v7, and
  Dependabot checks for new versions monthly.
