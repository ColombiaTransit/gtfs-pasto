"""Check the built feed and print the release notes in Markdown."""
import csv
import io
import json
import sys
import zipfile
from pathlib import Path


def main(directory):
    notices = json.loads((directory / "validation/report.json").read_text())["notices"]
    count = lambda level: sum(n.get("totalNotices", 0) for n in notices if n.get("severity") == level)
    if count("ERROR"):
        raise SystemExit("Validator errors; refusing release")
    with zipfile.ZipFile(directory / "gtfs-pasto.zip") as z:
        rows = lambda name: list(csv.DictReader(io.StringIO(z.read(name + ".txt").decode())))
        routes, stops, info = rows("routes"), rows("stops"), rows("feed_info")[0]
    day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
    print("""GTFS feed for the city buses (SETP) in Pasto, Nariño. Unofficial: made by ColombiaTransit, not by Avante or the bus companies.

**Download:** https://github.com/ColombiaTransit/gtfs-pasto/releases/latest/download/gtfs-pasto.zip

| Route | Course |
|---|---|""")
    for r in routes:
        print(f"| {r['route_short_name']} | {r['route_long_name']} |")
    print(f"""
Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

## From published sources

- **Routes, stops and stop codes:** Avante's RUTI app, version 2.0.0. Lines come from an older version of the app, with gaps filled along OpenStreetMap roads.
- **Service hours:** the hours per route and day type in RUTI.
- **Early trips:** nine weekday departures between 06:00 and 06:25 on C15, E1 and E5, from Cootranur's website.

## Assumptions

- **Headways:** not published, so estimated. Mostly 10 minutes in the weekday peak (06:00–09:00 and 16:00–19:00), 15 minutes at other times and on Saturdays, and 20 minutes on Sundays. Some routes use longer intervals. Variants of a route share these buses, so one variant can run less often.
- **Run times:** not measured. All trips use 16.4 km/h including stops, the historical average for the city.
- **Public holidays:** Sunday service.
- **Routes C6, C8, C14, E6 and E7:** check these first. Their operator Tesa was reported to be going into liquidation in November 2024. No report was found that the routes stopped, so they are included.
- **Single trips at 05:00 on C6 and C7:** RUTI gives 05:00 as both the start and the end time. The feed has one departure for each.
- **Headsigns:** most trips are circuits. The headsign shows the turning point first and the final destination after it.

**Not included:**
- **Two short variants** without service hours in RUTI: E1 to Vía la Laguna, and one variant of E6.
- **Eleven early departures** on Cootranur's website that could not be matched to a route variant.
- **Fares:** COP 2,700 in 2026; the 2027 fare is not known yet.
- **Suburban routes.**

Corrections are welcome as an [issue](https://github.com/ColombiaTransit/gtfs-pasto/issues), in Spanish or English. The sources are documented in [research](https://github.com/ColombiaTransit/gtfs-pasto/tree/main/research).

Data: Avante SETP / RUTI and Cootranur. Lines contain data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial. Los recorridos, paraderos y horarios de servicio provienen de la aplicación RUTI de Avante. Las frecuencias y los tiempos de recorrido son estimados y no están confirmados por Avante ni por las empresas.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
