import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_partial_trips import compare,contiguous_matches,select_departure,reconcile_operator_departure

class PartialTripTests(unittest.TestCase):
    def test_exact_and_reversed(self):
        self.assertEqual(contiguous_matches(["b","c"],["a","b","c","d"]),[2])
        self.assertEqual(contiguous_matches(["c","b"],["a","b","c","d"]),[])
    def test_proven_loop(self):
        self.assertEqual(contiguous_matches(["c","a","b"],["a","b","c","a"]),[3])
        self.assertEqual(contiguous_matches(["c","a","b"],["a","b","c"]),[])
    def test_missing_stop_not_exact(self):
        r=compare(["a","c"],["a","b","c"])
        self.assertEqual(r["ordered_partial_share"],1)
        self.assertEqual(r["exact_contiguous_starts"],[])
    def test_pinned_operator_override(self):
        candidate={"pattern_id":"1000000380","origin_match":True,"exact_partial_path":True,
                   "first_stop_id":"1265","last_stop_id":"4370",
                   "window":{"status":"ordered","start_s":22200,"end_s":23400}}
        source={"terminal_label":"Udenar"}
        result=reconcile_operator_departure("E01",source,21900,[candidate])
        self.assertEqual(result["status"],"unique_candidate")
        self.assertEqual(result["source_window_delta_seconds"],-300)
        self.assertEqual(reconcile_operator_departure("E05",source,21900,[candidate])["status"],"unmatched")
        self.assertEqual(reconcile_operator_departure("E01",source,21900,[{**candidate,"last_stop_id":"3915"}])["status"],"unmatched")
    def test_departure_requires_unique_candidate(self):
        a={"pattern_id":"a","origin_match":True,"exact_partial_path":True,
           "window":{"status":"ordered","start_s":360,"end_s":720}}
        self.assertEqual(select_departure([a],480)["status"],"unique_candidate")
        self.assertEqual(select_departure([a,{**a,"pattern_id":"b"}],480)["status"],"ambiguous")
        self.assertEqual(select_departure([a],721)["status"],"unmatched")
        self.assertEqual(select_departure([{**a,"origin_match":False}],480)["status"],"unmatched")

if __name__=="__main__":unittest.main()
