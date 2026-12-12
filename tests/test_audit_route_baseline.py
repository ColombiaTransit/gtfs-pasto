import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_route_baseline import norm,aliases,mv,clock,window_status,stop_audit,route_family,family_audit,review_queue

class BaselineTests(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(norm("C02"),"C2")
        self.assertEqual(norm("C16 - Á"),"C16 A")
        a=aliases([{"official_code":"C05","apk_names_candidates":"C5 VARIANTE;PUENTE TABLA"}])
        self.assertEqual(a["PUENTE TABLA"],{"C05"})
    def test_family_variants(self):
        official=[{"official_code":c} for c in ("C02","C12a","C12b","C16","C16b","E01")]
        patterns=[{"pattern_id":"7","official_2021_candidates":["C12a"],"mv_state":"unmarked"},
                  {"pattern_id":"8","official_2021_candidates":["C16b"],"mv_state":"mixed"}]
        families=family_audit(official,patterns)
        self.assertEqual(len(families),4)
        self.assertEqual(route_family("C02"),"C2")
        self.assertEqual(families["C12"]["missing_register_codes"],["C12b"])
        self.assertEqual(families["C16"]["unmarked_candidate_ids"],[])
        self.assertIsNone(route_family("GUALMATAN"))
    def test_review_queue(self):
        pattern={"pattern_id":"7","route_names":["C12 A"],"official_2021_candidates":["C12a"],
                 "mv_state":"unmarked","all_stops":stop_audit([]),
                 "historical_shape_status":"candidate_pass","numbered_schedule_records":1,"window_status":{}}
        self.assertEqual(review_queue([pattern]),[])
        pattern.update(mv_state="mixed",historical_shape_status="unmatched",numbered_schedule_records=0)
        self.assertEqual(review_queue([pattern])[0]["reasons"],["mv_status","geometry","schedule_join"])
    def test_mv(self):
        self.assertEqual(mv({"JRNYPATTRN_NM":"C1 MV","ADDR":""}),(True,True))
        self.assertEqual(mv({"JRNYPATTRN_NM":"MVA","ADDR":""}),(True,False))
        self.assertEqual(mv({"JRNYPATTRN_NM":"C1"}),(False,False))
    def test_windows(self):
        self.assertEqual(clock("05:55"),21300)
        self.assertIsNone(clock("05:60"))
        self.assertEqual(window_status({"Horario1":7,"Desde1":"05:00","Hasta1":"21:00"},1),"ordered")
        self.assertEqual(window_status({"Horario1":"null"},1),"not_displayed")
        self.assertEqual(window_status({"Horario1":7,"Desde1":"21:00","Hasta1":"05:00"},1),"overnight_or_invalid")
    def test_stop_audit(self):
        r={"DISP_STOPPOINT_ID":42,"X_COORD":-77.28,"Y_COORD":1.21,"VEH_VIA_SEQ":1}
        self.assertEqual(stop_audit([r])["invalid_coordinates"],0)
        self.assertEqual(stop_audit([r,r])["duplicate_sequences"],1)
        self.assertEqual(stop_audit([r,r])["repeated_stop_visits"],1)
        self.assertEqual(stop_audit([{**r,"Y_COORD":None}])["invalid_coordinates"],1)
if __name__=="__main__":unittest.main()
