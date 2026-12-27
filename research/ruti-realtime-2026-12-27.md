# Pasto RUTI: four-version GTFS-Realtime follow-up

Date: 2026-12-27. Scope: passenger-facing RUTI SETP Android app, Avante,
static ColombiaTransit feed. Result: **same public JSON API confirmed, still
no populated services; the static pattern crosswalk is complete. Native
GTFS-RT and operational telemetry remain unverified.** Research only.

## 1. Sources and application version comparison

The [earlier investigation](realtime-api.md) decompiled RUTI 2.0.0 (Hermes
96) and confirmed the actual GET wrapper, JRNYPATTRN_ID in the line-map
caller and a 10-second refresh while the map is focused. On 25 November
2026 the server responded with an empty services array during a weekday
service window. See the historical analysis for call sites and details.
This follow-up does not re-decompile the four bundles, execute the application,
or treat raw strings as proof that a feature is invoked.

The [aggregate audit](ruti-realtime-audit-2026-12-27.json) inventories exact,
allowlisted strings in four user-supplied APK/XAPK archives, with SHA-256
source/bundle digests and manifest versions where available.

| Supplied archive version | Android version code | Hermes | String table entries |
| --- | ---: | ---: | ---: |
| 12.0 APK | not parsed from binary manifest | 90 | 30,932 |
| 15.0 XAPK | 15 | 90 | 30,977 |
| 34.0.0 XAPK | 34 | 96 | 23,780 |
| 2.0.0 XAPK | 39 | 96 | 23,477 |

All XAPK manifests identify com.ruti. The highest verified Android version
code among the supplied archives is 39 (2.0.0), even though its displayed
version number is lower than 34.0.0. This does not establish that it is the
current Play Store build.

All four contain evidence of the same host and paths below, as well as
getLineInfo, getDataParaderos, getInfoVehicle, CURRENT_STOP_ID, VEH_ID,
JRNYPATTRN_ID, services, getAlert and the CMS host/path. For version 2.0.0
the base and individual paths are stored as separate strings. It also
contains configuration-property names busApiUrl and busApiToken; the prior
decompilation determined the bundled bus API token was empty. No tokens,
credentials, private socket addresses, raw application bytecode, or personal
records are included here. The other versions are static string evidence,
not independently confirmed fetch implementations.

| Endpoint candidate | Evidence |
| --- | --- |
| `http://181.49.177.91:8086/if/rs/pasto/line/{pattern_id}` | All four; actual prior 2.0.0 GET caller |
| `http://181.49.177.91:8086/if/rs/pasto/stop/{id}` | All four; wrapper, exact ID namespace unconfirmed |
| `http://181.49.177.91:8086/if/rs/pasto/loc/{id}` | All four; presumed vehicle ID, unconfirmed |
| `https://cms-ruti-set.onrender.com/api/app-rutis` | All four contain host and path; relationship to alerts unverified |

No alternate public fleet host was identified by this targeted inventory.
A socket-related property and generic notification functions are not proof
of active fleet streaming. No private addresses, auth endpoints, tokens,
registration/user APIs or socket connections were tested.

## 2. Bounded HTTP follow-up

[Aggregate HTTP test results](ruti-realtime-http-2026-12-27.json).
Unauthenticated, read-only GET requests; no cookies retained, no continuous
polling. Tests completed around 03:50 COT on Sunday, before service on
the checked patterns. Times in this report are UTC where noted.

| Request | Result |
| --- | --- |
| line/1000000388 (C1) | Timeout, no response obtained |
| line/1000000385 (C2) | HTTP 200, 15 bytes, services=[] |
| line/1000000375 (E4) | HTTP 200, 15 bytes, services=[] |
| stop/1650 (GTFS stop ID candidate) | HTTP 200, 15 bytes, services=[] |
| CMS /api/app-rutis | HTTP 404, no public content confirmed |

The C2 and E4 responses demonstrate the legacy server remains reachable
from this environment; the empty list does not prove service availability
during the day, nor prove that realtime has been discontinued. The first
timeout is not an HTTP response. The prior 25 November operating-window
empty response is more informative than Sunday's overnight tests. Stop
1650 is a published GTFS stop on C2, but the empty response does not establish
the API's underlying identifier namespace. No loc query was made because
there is no verified observed vehicle ID. The CMS 404 does not establish
why the endpoint returned that status. Do not attempt to bypass access
controls or use embedded credentials.

## 3. Static GTFS association

The maintained static tables at audited main commit `42834257e0eae4f6d411c9d461eee6f7a0ba5e35` have 25 routes,
85 distinct pattern IDs, 759 stops. All 85 pattern IDs map to exactly one
existing route, and every stop reference exists. The build script reuses
pattern_id as shape_id, and stop_id as stop_code. A JRNYPATTRN_ID, if
present in a populated API response or the known queried pattern, is thus
a useful direct join to the corresponding static shape and route. This is
a static crosswalk, not proof all patterns return live data.

| Known query pattern | Static route |
| --- | --- |
| 1000000386, 1000000387, 1000000388 | C01 |
| 1000000385 | C02 |
| 1000000362 | C03 |
| 1000000381 | E01 |
| 1000000379 | E02 |
| 1000000377 | E03 |
| 1000000375 | E04 |

The generated audit includes all 85 associations. Trip IDs for frequency
templates are pattern/day-based, not verified realtime trip instances.
Single-departure records are also supported by the generator. Frequency
rows have exact_times=0. Static headways and running times are estimates,
so do not infer a delay or arrival prediction from them alone.

## 4. GTFS-RT assessment

- **VehiclePositions:** endpoint and client field names exist; no nonempty
  response, actual vehicle coordinates, measurement timestamp, quality,
  operational assignment, bearing or speed have been verified. X_COORD
  and Y_COORD occur among the static source strings and cannot be assumed
  to describe a live vehicle. Resolve the vehicle key and permissible public
  pseudonym, timestamp/timezone, coordinate reference system, route and
  freshness before converting any data.
- **TripUpdates:** stop and line APIs exist but provide no arrivals in the
  observed responses. CURRENT_STOP_ID exists in the app; its semantics and
  join to static stops require populated evidence. Obtain reliable trip
  identity, service date, start time for frequency instances, stop sequence
  and predicted arrivals. Do not manufacture predictions or delays.
- **ServiceAlerts:** the official store listing advertises operational
  alerts; all four APKs contain getAlert and a CMS reference. The unauthenticated
  CMS candidate returned 404. Push notification functions do not establish
  a public alerts API. Obtain authoritative alert data with active interval,
  affected route/stop and text before publishing.
- No native GTFS-Realtime protobuf feed located in the examined sources.

## 5. Official sources and next steps

The [Avante RUTI page](https://avante.gov.co/rutisetp/) explains the rider
app's trip planning, routes and stops. The [Avante third-quarter 2025
report, page 51](https://web.avante.gov.co/wp-content/uploads/2026/01/Informe-Trimestral-III-2025-AVANTE.pdf#page=51)
describes real-time bus location in the app and a modernization project
expected in December 2025. The [municipal 2025 management report,
page 187](https://www.pasto.gov.co/index.php/component/phocadownload/category/1001-documentos-2025/1008-rendicion-de-cuentas-2025?Itemid=101&download=31761%3Ainforme-de-gestion-2025#page=187)
describes the web geospatial map modernization. The [Play Store
listing](https://play.google.com/store/apps/details?id=com.ruti) describes
operational alerts. Those sources establish intended functions, not a
public machine-readable or licensed API; no public replacement map endpoint
was located in this search.

1. Ask Avante whether the legacy interface is still the production service,
   whether the new geographic map has a public rider-facing API or GTFS-RT,
   and whether it can be reused with permitted polling rates and redistribution.
2. With authorized access, make a small operating-hours sample (weekday or
   Sunday after the documented start of the chosen routes); validate populated
   response schema and freshness. Test on C1, C2 and E4 before broadening.
3. If populated, match JRNYPATTRN_ID along with stopping sequence and live
   position; test trip identity, direction, service-date/start-time and
   stop identifier semantics.
4. Request alerts and predictions from Avante instead of relying on the
   404 CMS. Do not deploy a GTFS-RT adapter until actual payloads and
   permissions have been verified.

## Reproduce the offline audit

The standard-library [audit script](tools/audit_ruti_realtime.py) only
reads authentic local user-supplied archives and the static CSV data.
It supports the Hermes v90/v96 string table layouts used by the supplied
archives; it deliberately emits only exact allowlisted strings and aggregate
metadata rather than the whole string table. It cannot prove invocation,
HTTP headers or payload schema. Run against the same source versions:

```sh
python research/tools/audit_ruti_realtime.py /path/to/private/apks data
python -m unittest discover -s research/tools -p test_ruti_realtime.py -v
```

All three unit tests passed. No static GTFS tables, production releases,
or scheduled workflows were changed.
