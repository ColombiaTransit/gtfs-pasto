import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from reconstruct_graphhopper import (FULL,LOCAL,FULL_FALLBACK,EXPECTED_WINDOWS,RoutingError,chunk_ranges,
    distance,ordered_positions,detours,parse_path,endpoint)
from correct_route_endpoints import SCALE

class GraphHopperTests(unittest.TestCase):
    def line(self, points):
        return np.array([-77.28,1.21])+np.array(points)/SCALE
    def test_scope_and_chunks(self):
        self.assertEqual(len(FULL),8)
        self.assertEqual(set(FULL_FALLBACK),{"1000000385","1000000397"})
        self.assertEqual(EXPECTED_WINDOWS,15)
        self.assertEqual(sum(len(s[2]) for s in LOCAL.values()),5)
        self.assertEqual(chunk_ranges(16),[(0,8),(7,15),(14,16)])
    def test_shifted_seam_keeps_all_stops(self):
        chunks=chunk_ranges(16,seam_avoid=(8,))
        self.assertEqual(chunks,[(0,7),(6,15),(14,16)])
        self.assertTrue(any(start<7<end-1 for start,end in chunks))
        self.assertEqual(set(i for start,end in chunks for i in range(start,end)),set(range(16)))
        with self.assertRaises(ValueError):
            chunk_ranges(16,seam_avoid=(9,))
    def test_ordered_repeated_point(self):
        line=self.line([[0,0],[100,0],[100,100],[0,0],[0,100]])
        points=line[[0,2,3,4]]
        pos=ordered_positions(line,points)
        self.assertAlmostEqual(pos[1],200,places=4)
        self.assertAlmostEqual(pos[2],200+2**.5*100,places=4)
    def test_reverse_order(self):
        line=self.line([[0,0],[100,0],[200,0],[300,0]])
        with self.assertRaises(RoutingError):
            ordered_positions(line,line[[0,2,1,3]])
    def test_parse_path(self):
        line=self.line([[0,0],[100,0],[200,0]])
        path={"points":{"coordinates":line.tolist()},
              "snapped_waypoints":{"coordinates":line.tolist()},
              "distance":200,"time":30000}
        result,report=parse_path(path,line)
        self.assertAlmostEqual(report["length_m"],200,places=2)
        self.assertEqual(report["stops_over_50m"],[])
        points=line.copy();points[1]+=np.array([0,60])/SCALE
        self.assertEqual(parse_path(path,points)[1]["stops_over_50m"],[2])
    def test_detour_and_endpoint(self):
        p=self.line([[0,0],[10,0]])
        self.assertEqual(len(detours(p,[0,1000])),1)
        self.assertEqual(endpoint("https://example.test/graphhopper/info"),"https://example.test/graphhopper/route")
        with self.assertRaises(RoutingError):endpoint("")

if __name__=="__main__":
    unittest.main()
