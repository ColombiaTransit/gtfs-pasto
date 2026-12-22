"""Build the GTFS feed for Pasto from the tables in data/.

Headways and run times are estimates; see README.md.
"""
import argparse
import calendar
import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import holidays

ROOT = Path(__file__).resolve().parents[1]
SPEED_KMH = 16.4  # historical average, including stops
MONTHS = 3
NOTE = "Frecuencias y tiempos de recorrido estimados, sin confirmar por el operador."
DAY_NAMES = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SERVICES = {"weekday": (1, 1, 1, 1, 1, 0, 0), "saturday": (0, 0, 0, 0, 0, 1, 0), "sunday": (0, 0, 0, 0, 0, 0, 1)}
# Terminals whose stop name says little about the destination
TERMINALS = {"Atención Integral Obonuco": "Obonuco", "Mocondino Alto": "Mocondino", "San Martín Carrera 4": "San Martín",
             "San Martín Calle 13": "San Martín", "Vía perimetral": "Variante Daza", "Jamondino Alto": "Jamondino"}


def read(name):
    with (ROOT / "data" / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def clock(seconds):
    s = int(seconds)
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def seconds(text):
    h, m, s = map(int, text.split(":"))
    return h * 3600 + m * 60 + s


def end_date(start, months):
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    return date(year, month + 1, min(start.day, calendar.monthrange(year, month + 1)[1])) - timedelta(days=1)


def headsigns(stop_ids, names, waypoints):
    """Trip headsign, and the headsign at each stop when the trip passes a turning point.

    Most trips are circuits. Until the turning point the bus shows that point,
    and after it the final destination.
    """
    final = TERMINALS.get(names[stop_ids[-1]], names[stop_ids[-1]])
    turns, position = [], 0
    for stop, text in waypoints:
        if stop in stop_ids[position + 1:-1]:
            position = stop_ids.index(stop, position + 1)
            if text != final:
                turns.append((position, text))
    if not turns:
        return final, None
    per_stop = [next((text for at, text in turns if i < at), final) for i in range(len(stop_ids))]
    return " - ".join([turns[0][1], final]), per_stop


def build(start):
    end = end_date(start, MONTHS)
    code = lambda d: d.strftime("%Y%m%d")
    routes = {r["route_id"]: r for r in read("routes")}
    names = {r["stop_id"]: r["stop_name"] for r in read("stops")}
    patterns, service = defaultdict(list), defaultdict(list)
    for r in read("patterns"):
        patterns[r["pattern_id"]].append(r)
    for r in read("service"):
        service[r["pattern_id"]].append(r)
    if set(patterns) != set(service):
        raise ValueError("Every pattern needs service, and the other way round")

    t = defaultdict(list)
    t["agency"].append(dict(agency_id="SETP", agency_name="Avante - SETP Pasto", agency_url="https://avante.gov.co/",
                            agency_timezone="America/Bogota", agency_lang="es"))
    for rid, r in routes.items():
        t["routes"].append(dict(route_id=rid, agency_id="SETP", route_short_name=r["short_name"], route_long_name=r["name"],
                                route_desc=NOTE, route_type=3))
    for r in read("stops"):
        t["stops"].append(dict(stop_id=r["stop_id"], stop_code=r["stop_id"], stop_name=r["stop_name"], stop_lat=r["lat"], stop_lon=r["lon"]))
    for r in read("shapes"):
        t["shapes"].append(dict(shape_id=r["pattern_id"], shape_pt_lat=r["lat"], shape_pt_lon=r["lon"],
                                shape_pt_sequence=r["sequence"], shape_dist_traveled=r["shape_dist_traveled"]))
    for name, days in SERVICES.items():
        t["calendar"].append(dict(service_id=name, **dict(zip(DAY_NAMES, days)), start_date=code(start), end_date=code(end)))
    for day in sorted(holidays.country_holidays("CO", years=range(start.year, end.year + 1))):
        if start <= day <= end and day.weekday() != 6:
            t["calendar_dates"].append(dict(service_id="saturday" if day.weekday() == 5 else "weekday", date=code(day), exception_type=2))
            t["calendar_dates"].append(dict(service_id="sunday", date=code(day), exception_type=1))

    for pid, stops in patterns.items():
        rid = stops[0]["route_id"]
        ids = [r["stop_id"] for r in stops]
        waypoints = [w.split("=") for w in routes[rid]["waypoints"].split(";")]
        headsign, per_stop = headsigns(ids, names, waypoints)
        offsets = []
        for r in stops:
            seconds_run = round(float(r["shape_dist_traveled"]) / SPEED_KMH * 3.6)
            offsets.append(max(seconds_run, offsets[-1] + 1) if offsets else 0)

        def add_trip(trip_id, day, first):
            t["trips"].append(dict(route_id=rid, service_id=day, trip_id=trip_id, trip_headsign=headsign, shape_id=pid))
            for i, (r, offset) in enumerate(zip(stops, offsets)):
                time = clock(first + offset)
                t["stop_times"].append(dict(trip_id=trip_id, arrival_time=time, departure_time=time, stop_id=r["stop_id"], stop_sequence=i + 1,
                                            stop_headsign=per_stop[i] if per_stop else "",
                                            shape_dist_traveled=r["shape_dist_traveled"], timepoint=0))

        for day in SERVICES:
            rows = [r for r in service[pid] if r["service_id"] == day]
            bands = [r for r in rows if r["headway_secs"]]
            if bands:
                add_trip(f"{pid}-{day}", day, 0)
            for r in bands:
                t["frequencies"].append(dict(trip_id=f"{pid}-{day}", start_time=r["start_time"], end_time=r["end_time"],
                                             headway_secs=r["headway_secs"], exact_times=0))
            for r in rows:
                if not r["headway_secs"]:
                    add_trip(f"{pid}-{day}-{r['start_time'][:5].replace(':', '')}", day, seconds(r["start_time"]))
    t["feed_info"].append(dict(feed_publisher_name="ColombiaTransit", feed_publisher_url="https://colombiatransit.co", feed_lang="es",
                               feed_start_date=code(start), feed_end_date=code(end), feed_version=code(start),
                               feed_contact_url="https://github.com/ColombiaTransit/gtfs-pasto/issues"))
    t["attributions"] += [
        dict(attribution_id="avante", organization_name="Avante SETP / RUTI", is_producer=1, attribution_url="https://avante.gov.co/rutisetp/"),
        dict(attribution_id="cootranur", organization_name="Cootranur", is_producer=1, attribution_url="https://www.cootranur.com/rutas-y-horarios"),
        dict(attribution_id="osm", organization_name="OpenStreetMap contributors (ODbL)", is_producer=1,
             attribution_url="https://www.openstreetmap.org/copyright")]
    return t


def write(tables, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, rows in sorted(tables.items()):
            f = io.StringIO(newline="")
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            z.writestr(f"{name}.txt", f.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, default=datetime.now(ZoneInfo("America/Bogota")).date())
    parser.add_argument("--output", type=Path, default=ROOT / "build/gtfs-pasto.zip")
    args = parser.parse_args()
    tables = build(args.start)
    write(tables, args.output)
    print(json.dumps({k: len(v) for k, v in tables.items()}))


if __name__ == "__main__":
    main()
