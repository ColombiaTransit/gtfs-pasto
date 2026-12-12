import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_scenario_fleet import peak,seconds

class FleetTests(unittest.TestCase):
    def test_overlap(self):
        r=peak([(0,60),(30,90),(60,120)])
        self.assertEqual(r["peak_simultaneous"],2)
        self.assertEqual(r["peak_time_seconds"],30)
        self.assertEqual(r["departures"],3)
    def test_gtfs_time(self):
        self.assertEqual(seconds("25:10:00"),90600)
        with self.assertRaises(ValueError):peak([(20,20)])

if __name__=="__main__":unittest.main()
