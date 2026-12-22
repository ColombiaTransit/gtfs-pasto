import math
import sys
import unittest
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_gtfs as b


def dist(a, c):
    return math.hypot((a[0] - c[0]) * 110577, (a[1] - c[1]) * 111296)


class FeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = b.build(date(2026, 12, 22))
        cls.stops = {s["stop_id"]: (float(s["stop_lat"]), float(s["stop_lon"])) for s in cls.t["stops"]}
        cls.lines = defaultdict(list)
        for p in cls.t["shapes"]:
            cls.lines[p["shape_id"]].append((float(p["shape_dist_traveled"]), float(p["shape_pt_lat"]), float(p["shape_pt_lon"])))
        cls.patterns = defaultdict(list)
        for r in b.read("patterns"):
            cls.patterns[r["pattern_id"]].append((r["stop_id"], float(r["shape_dist_traveled"])))

    def test_counts(self):
        self.assertEqual((len(self.t["routes"]), len(self.patterns), len(self.t["stops"])), (25, 85, 759))
        self.assertEqual({s["stop_id"] for s in self.t["stop_times"]}, set(self.stops))

    def test_stops_lie_on_their_line(self):
        for pid, stops in self.patterns.items():
            line = self.lines[pid]
            for sid, s in stops:
                i = max(1, next((i for i, p in enumerate(line) if p[0] >= s), len(line) - 1))
                p, q = line[i - 1], line[i]
                f = (s - p[0]) / ((q[0] - p[0]) or 1)
                self.assertLess(dist((p[1] + f * (q[1] - p[1]), p[2] + f * (q[2] - p[2])), self.stops[sid]), 40, (pid, sid))

    def test_lines_have_no_gaps_or_false_detours(self):
        for pid, line in self.lines.items():
            for p, q in zip(line, line[1:]):
                self.assertLess(abs(dist(p[1:], q[1:]) - (q[0] - p[0])), 2, pid)
            for (u, x), (v, y) in zip(self.patterns[pid], self.patterns[pid][1:]):
                self.assertGreater(y, x)
                self.assertLess(y - x, 4 * dist(self.stops[u], self.stops[v]) + 700, (pid, u, v))

    def test_headsigns(self):
        first = {}
        for s in self.t["stop_times"]:
            first.setdefault(s["trip_id"], []).append(s["stop_headsign"])
        self.assertEqual(first["1000000381-weekday"][0], "Universidad de Nariño")
        self.assertEqual(first["1000000381-weekday"][-1], "Dolores")
        for trip in self.t["trips"]:
            self.assertNotRegex(trip["trip_headsign"], r" - M?V$|\d{4}")

    def test_frequencies_do_not_overlap(self):
        last = {}
        for f in self.t["frequencies"]:
            self.assertLess(f["start_time"], f["end_time"])
            self.assertGreaterEqual(f["start_time"], last.get(f["trip_id"], ""))
            last[f["trip_id"]] = f["end_time"]

    def test_calendar(self):
        self.assertEqual({c["end_date"] for c in self.t["calendar"]}, {"20270321"})
        added = {r["date"] for r in self.t["calendar_dates"] if r["exception_type"] == 1}
        self.assertEqual(added, {"20261225", "20270101", "20270111"})


if __name__ == "__main__":
    unittest.main()
