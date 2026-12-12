import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_service_windows import parse_window,compare_operator,published_intervals,mv_candidate

class WindowTests(unittest.TestCase):
    def test_flag_is_not_headway(self):
        r={"Horario1":1,"Desde1":"05:45","Hasta1":"19:40"}
        self.assertEqual(parse_window(r,1)["duration_min"],835)
        self.assertNotIn("headway",parse_window(r,1))
        self.assertEqual(parse_window(r,2)["status"],"not_displayed")
        self.assertEqual(parse_window(None,1)["status"],"missing")
    def test_inverted(self):
        self.assertEqual(parse_window({"Horario1":1,"Desde1":"20:00","Hasta1":"05:00"},1)["status"],"overnight_or_invalid")
    def test_operator_compare(self):
        w=parse_window({"Horario1":1,"Desde1":"06:00","Hasta1":"18:00"},1)
        source={"first_departure":"05:50","last_departure":"18:00"}
        self.assertEqual(compare_operator(w,source)["start_delta_min"],10)
        self.assertEqual(compare_operator(w,None)["status"],"not_published")
    def test_early_intervals_and_terminal(self):
        times,intervals=published_intervals({"departures":"06:00;06:07;06:14;06:21"})
        self.assertEqual(intervals,[7,7,7])
        r={"Horario1":1,"Desde1":"06:00","Hasta1":"06:21"}
        self.assertEqual(mv_candidate(r,"C15",times,[{"STOPPOINT_NM":"Obonuco"}])["status"],"strong_candidate")
        self.assertEqual(mv_candidate(r,"C15",times,[{"STOPPOINT_NM":"Villanueva"}])["status"],"requires_review")

if __name__=="__main__":unittest.main()
