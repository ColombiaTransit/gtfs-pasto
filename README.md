# GTFS Pasto

Research and GTFS Static generation for the SETP bus network in Pasto, Colombia.

## Status — 2026-12-12

- [Historical official route register](research/official-routes-2021.csv): 23 families, 25 register variants.
- [Road reconstruction run #5](https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48986213758): all 87 source patterns have geometry candidates, 71 without geometric QA warnings and 16 requiring review.
- [Service window semantics](research/schedule-semantics.md), [operator evidence](research/operator-schedule-evidence-2026-12-12.md), [partial-trip audit](https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48985957439): 36 of 41 marked patterns are exact partial stop sequences, 8 of 20 published early departures have unique candidate mappings.
- [Runtime and frequency scenario](research/runtime-frequency-scenario.md): explicit estimates only, not a verified timetable.
- [Validated editor preview, run #11](https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48988548488): 25 route variants, 85 of 87 patterns (40 of 41 marked), 759 stops, 438 trip templates, 428 frequency rows; zero MobilityData 8.0.1 errors, 451 mixed-case and four stop-order warnings. [Download editor artifact](https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48988548488/artifacts/16622543812).
- Tesa's existing 15/20/20/20-minute scenario retained by maintainer decision; the 2022 fleet is a diagnostic only. The two missing-window patterns (E01 1000000382 and E06 1000000310) and C12-B stop-order warnings remain under review.

## Workflows

**Audit Pasto service windows** compares source day windows, operator departures and partial paths. **Reconstruct Pasto road candidates** assembles geometry using historical data and the configured private GraphHopper bus profile, stages estimated timings, generates a temporary research GTFS and runs the pinned canonical validator. It uploads aggregate QA reports. Following the maintainer's reuse confirmation on 12 December 2026, a successful canonical validation also makes a downloadable editor preview available as an Actions artifact, with source attribution, assumptions, fleet diagnostics and a checksum. No original APK or decompiled code is included.

Source Ruti SETP Android app (`com.ruti`), version 2.0.0, Hermes bytecode v96, and historical geometry from version 12.0. Pinned source digests are checked. Do not execute the APK. Online realtime endpoints returned empty results and are out of scope. Road network data © OpenStreetMap contributors (https://www.openstreetmap.org/copyright).

## Release gate

No traveler GTFS has been published. The maintainer confirmed source-data reuse on 12 December 2026. Preserve source attribution and applicable licensing obligations. A technical validator pass does not resolve present-day route and boarding confirmation, MV service assignment, missing or conflicting windows, or the absence of verified all-day headways. See [editor preview notes](research/preview-notes.md). Review these separately before production release.
