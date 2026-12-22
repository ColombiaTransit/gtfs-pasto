# Where the data comes from

These tables were made on 22 December 2026 from the prerelease [v0.1.0-alpha.1](https://github.com/ColombiaTransit/gtfs-pasto/releases/tag/v0.1.0-alpha.1). That feed was built from Avante's RUTI app, versions 2.0.0 and 12.0, and routing on OpenStreetMap roads. The scripts for that work are in the repository history, up to commit `1a05dd2`.

| File | Contents |
|---|---|
| `routes.csv` | Route names. `waypoints` lists the turning points used for the headsigns, as `stop_id=text` |
| `stops.csv` | RUTI stops. The code in front of the name moved to `stop_id` and `stop_code` |
| `patterns.csv` | Stop order per pattern, with the distance along the line in metres |
| `shapes.csv` | Route lines |
| `service.csv` | Hours and headways per pattern and day type. Rows without an end time are single departures |
| `geometry_repairs.csv` | Line sections replaced in this version |

## Changes from the prerelease

- 36 line sections had a false detour, of up to 42 km between two stops 367 m apart. Each was replaced by the line another pattern uses between the same two stops, if that line was much shorter.
- Patterns 1000000393, 1000000395 and 1000000397 now end at stop 1025 (Briceño). They listed stop 1020 as well, 16 m away, which caused wrong stop order.
- Run times are recalculated from the repaired lines.

Reuse of the source data for this project was confirmed by the maintainer on 12 December 2026. Keep the attribution to Avante / RUTI, Cootranur and OpenStreetMap contributors (ODbL).
