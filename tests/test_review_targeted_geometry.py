import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_targeted_geometry import loop_evidence,local_evidence

class TargetedTests(unittest.TestCase):
    def test_inserted_stop_free_loop(self):
        r=loop_evidence([0,100,200,300],[0,100,26400,26500],[10,11],[10,28,11])
        self.assertTrue(r["reject"])
        self.assertEqual(r["between_stop_ordinals"],[2,3])
    def test_distributed_extra_not_rejected(self):
        self.assertFalse(loop_evidence([0,100,200],[0,13200,26400],[10,11],[10,28,11])["reject"])
    def test_other_segment_not_rejected(self):
        self.assertFalse(loop_evidence([0,100,200],[0,100,26400],[10,11],[10,27,11])["reject"])
    def test_local_offsets(self):
        r=local_evidence([0,3,51,87])
        self.assertEqual(r["outlier_ordinals"],[3,4])
        self.assertEqual(r["stops_over_100m"],0)
        with self.assertRaises(ValueError): local_evidence([0,float("nan")])

if __name__=="__main__":
    unittest.main()
