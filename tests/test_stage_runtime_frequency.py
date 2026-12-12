import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from stage_runtime_frequency import timing_offsets,scenario_blocks

class RuntimeTests(unittest.TestCase):
    def test_timing(self):
        self.assertEqual(timing_offsets([0,100,100,1000],18),[0,20,21,200])
        with self.assertRaises(ValueError):timing_offsets([0,100,50],18)
    def test_shared_budget(self):
        patterns=[{"pattern_id":"a","start_s":21600,"end_s":32400},
                  {"pattern_id":"b","start_s":25200,"end_s":28800}]
        blocks=scenario_blocks(patterns,"weekday")
        self.assertEqual(len(blocks),3)
        self.assertEqual(blocks[1]["active_pattern_ids"],["a","b"])
        self.assertEqual(blocks[1]["group_headway_s"],600)
        self.assertEqual(blocks[1]["per_pattern_nominal_headway_s"],1200)
    def test_peak_boundary(self):
        blocks=scenario_blocks([{"pattern_id":"a","start_s":21000,"end_s":22200}],"weekday")
        self.assertEqual([r["group_headway_s"] for r in blocks],[900,600])

if __name__=="__main__":unittest.main()
