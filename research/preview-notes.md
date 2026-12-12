# Pasto GTFS editor preview

**Experimental planning data — not a confirmed timetable.**

The project maintainer confirmed on 12 December 2026 that reuse of the source transit data is permitted for this project. This is recorded as the maintainer's confirmation, not an independently verified blanket license. Original source packages and decompiled application code are not included. Retain the source attribution and applicable OpenStreetMap ODbL obligations.

- Avante SETP / RUTI: stop sequences, locations, historical geometry and operating windows: https://avante.gov.co/rutisetp/
- Cootranur: published terminal times and early partial departures: https://www.cootranur.com/rutas-y-horarios
- OpenStreetMap contributors: road network used in GraphHopper reconstruction: https://www.openstreetmap.org/copyright
- ColombiaTransit: reconstruction, validation and estimated scheduling.

The editor preview contains only patterns for which the provisional generator has a service assignment. All 87 source patterns have geometry candidates, but many partial patterns have not yet been assigned a confirmed timetable. Do not equate geometry coverage with service coverage.

The default assumed intervals are 10/15/15/20 minutes (weekday peak/offpeak, Saturday, Sunday/holiday). Americana peak is provisionally 12 minutes and Tesa peak/offpeak/Saturday 15/20/20 minutes. Related regular circuits and partial patterns share a provisional dispatch budget; an individual variant can run less often. Marked patterns with ordered source windows are included as estimated service, not confirmed passenger departures. Mapped operator departure candidates supersede estimated service for their three weekday pattern windows. The E01 06:05 candidate is a documented five-minute conflict with the RUTI source window; see the generated report for actual mapping counts. Other unmatched departures remain excluded. See the frequency scenario document for the grouping rules. Stop times use historical average commercial speed. The uniquely matched operator departures are candidates, and the two 05:00 departures are unverified interpretations of equal start/end source values. Missing or conflicting windows remain unresolved. See the accompanying aggregate reports.

The 2022 Avante management report (PDF pages 39–40) describes 377 vehicles operating/available in one table and a separate 343-vehicle availability scenario, against authorized capacity of 501; the design required at least 382 excluding reserves. The fleet audit compares the estimated simultaneous in-service vehicle count with these historical values, by historical operator, and is not a current fleet inventory. It excludes layover, deadhead, reserves and blocking. On 12 December 2026 the maintainer accepted the existing Tesa 15/20/20/20-minute scenario (51 modeled simultaneous vehicles on weekdays in run #11). Historical fleet availability is not a release gate. The alternative sensitivity profile is not used in the default build.
Source: https://avante.gov.co/wp-content/uploads/2023/02/7.1-Informe-de-Gestion.pdf#page=39

This package is an Actions artifact for editing and QA, generated only after MobilityData validation passes with zero errors. Warnings must still be reviewed. It is not a production feed, and technical validation is not confirmation of current passenger operations. No GitHub release is created automatically.
