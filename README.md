# GTFS Pasto

Research and GTFS Static generation for the SETP bus network in Pasto, Colombia.

## Status — 2026-12-12

- [Historical official route register](research/official-routes-2021.csv): 23 families, 25 register variants.
- [Road reconstruction run #5](https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48986213758): all 87 source patterns have geometry candidates, 71 without geometric QA warnings and 16 requiring review.
- [Service window semantics](research/schedule-semantics.md), [operator evidence](research/operator-schedule-evidence-2026-12-12.md), [partial-trip audit](https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48985957439): 36 of 41 marked patterns are exact partial stop sequences, 8 of 20 published early departures have unique candidate mappings.
- [Runtime and frequency scenario](research/runtime-frequency-scenario.md): explicit estimates only, not a verified timetable.
- Internal GTFS builder and MobilityData 8.0.1 validation added. First integrated validation pending.

## Workflows

**Audit Pasto service windows** compares source day windows, operator departures and partial paths. **Reconstruct Pasto road candidates** assembles geometry using historical data and the configured private GraphHopper bus profile, stages estimated timings, generates a temporary research GTFS and runs the pinned canonical validator. It uploads aggregate QA reports only, not raw source geometry, decompiled application code or the test GTFS.

Source Ruti SETP Android app (`com.ruti`), version 2.0.0, Hermes bytecode v96, and historical geometry from version 12.0. Pinned source digests are checked. Do not execute the APK. Online realtime endpoints returned empty results and are out of scope. Road network data © OpenStreetMap contributors (https://www.openstreetmap.org/copyright).

## Release gate

No traveler GTFS has been published. A technical validator pass does not resolve source reuse rights, present-day route and boarding confirmation, MV service assignment, missing or conflicting windows, or the absence of verified all-day headways. Review these separately before release.
