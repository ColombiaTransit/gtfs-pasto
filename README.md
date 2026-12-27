# GTFS Pasto

GTFS feed for the city buses (SETP) of Pasto, Nariño, Colombia.

**Download:** https://github.com/ColombiaTransit/gtfs-pasto/releases/latest/download/gtfs-pasto.zip

This feed is unofficial. It has 25 routes, 85 route variants and 759 stops. Routes, stops and service hours come from Avante's RUTI app. **Headways and run times are estimates.** The [release notes](https://github.com/ColombiaTransit/gtfs-pasto/releases/latest) list all assumptions.

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
```

This writes `build/gtfs-pasto.zip` from the tables in `data/`. The calendar covers three months from the build date; use `--start` for another date. To change a headway or service hours, edit `data/service.csv`. [PROVENANCE.md](data/PROVENANCE.md) describes every table.

*Build and validate GTFS* does the same with tests and the MobilityData validator. *Release GTFS* publishes the feed when the data or scripts change on `main`, and every month to extend the calendar. The download address stays the same.

## Research

- [RUTI GTFS-Realtime follow-up (27 December 2026)](research/ruti-realtime-2026-12-27.md) and [original API research](research/realtime-api.md)

- [Operators and fleet, December 2026](research/operators-2026-12-22.md): the Tesa routes
- [Headway and run time scenario](research/runtime-frequency-scenario.md)
- [Cootranur's published departures](research/operator-schedule-evidence-2026-12-12.md)
- [Service hours in RUTI](research/schedule-semantics.md)
- [Route register of 2021](research/official-routes-2021.csv)

The older research notes describe workflows and scripts that are no longer in the repository. They are in the history, up to commit `1a05dd2`.

## Next steps

- Ask Avante who operates C6, C8, C14, E6 and E7, and for the current headways per route.
- Add the fare when the 2027 decree is published.
- Match the eleven remaining early departures of Cootranur.
