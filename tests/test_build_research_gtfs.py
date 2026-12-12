import sys
import unittest
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from build_research_gtfs import frequency_rows,gtfs_time,calendar_rows,timing_period,export_stop_distances,allocate_group

class GTFSResearchTests(unittest.TestCase):
    def test_frequency_stagger(self):
        block={"active_pattern_ids":["a","b"],"start_s":21600,"end_s":24000,"group_headway_s":600}
        self.assertEqual(list(frequency_rows(block)),[("a",21600,24000,1200),("b",22200,24000,1200)])
        block["end_s"]=22000
        self.assertEqual(list(frequency_rows(block)),[("a",21600,22000,1200)])
    def test_short_window_coverage(self):
        blocks=[{"active_pattern_ids":["a"],"start_s":0,"end_s":900,"group_headway_s":600},
                {"active_pattern_ids":["a","z"],"start_s":900,"end_s":1500,"group_headway_s":600},
                {"active_pattern_ids":["a"],"start_s":1500,"end_s":2400,"group_headway_s":600}]
        rows=list(allocate_group(blocks))
        self.assertIn(("z",900,1500,1200),rows)
        self.assertEqual(sum(len(range(s,e,h)) for _,s,e,h in rows),5)
    def test_times(self):
        self.assertEqual(gtfs_time(90061),"25:01:01")
        self.assertEqual(timing_period("weekday",21600),"peak")
        self.assertEqual(timing_period("saturday",21600),"offpeak")
    def test_duplicate_chainage(self):
        self.assertEqual(export_stop_distances([0,10,10,20,20]),([0,10,"","",20],[3,4]))
        self.assertEqual(export_stop_distances([0,10,20]),([0,10,20],[]))
        self.assertEqual(export_stop_distances([0,0.0001,10]),([0,"",10],[2]))
        with self.assertRaises(ValueError):export_stop_distances([0,10,9])
    def test_calendar_exceptions(self):
        start=date(2026,12,24);end=date(2027,1,1)
        cal,exc=calendar_rows(start,end,{"weekday","saturday","sunday"},[date(2026,12,25),date(2026,12,27),date(2027,1,1)])
        self.assertEqual(len(cal),3)
        self.assertEqual(len(exc),4)
        self.assertEqual({(r["service_id"],r["exception_type"]) for r in exc},{("weekday",2),("sunday",1)})

if __name__=="__main__":unittest.main()
