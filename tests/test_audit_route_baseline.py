import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_route_baseline import norm,aliases,mv,clock,window_status,stop_audit

class BaselineTests(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(norm("C02"),"C2")
        self.assertEqual(norm("C16 - Á"),"C16 A")
        a=aliases([{"official_code":"C05","apk_names_candidates":"C5 VARIANTE;PUENTE TABLA"}])
        self.assertEqual(a["PUENTE TABLA"],{"C05"})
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
