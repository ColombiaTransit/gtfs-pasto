import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from assemble_geometry_candidates import project_ordered,splice,join,seam_position,corridor_metrics
from correct_route_endpoints import SCALE,cumulative

class AssemblyTests(unittest.TestCase):
    def line(self, points):
        return np.array([-77.28,1.21])+np.asarray(points)/SCALE
    def test_interior_splice(self):
        base=self.line([[0,0],[100,0],[200,0],[300,0],[400,0]])
        road=self.line([[100,0],[150,40],[250,40],[300,0]])
        result,details,seams=splice(base,cumulative(base),[(2,4,road)])
        expected=self.line([[0,0],[100,0],[150,40],[250,40],[300,0],[400,0]])
        np.testing.assert_allclose(result,expected,atol=1e-8)
        self.assertEqual(len(seams),2)
        pos,err=project_ordered(result,self.line([[0,0],[100,0],[200,40],[300,0],[400,0]]))
        self.assertTrue(np.all(np.diff(pos)>0))
        self.assertLess(float(err.max()),0.001)
    def test_endpoint_splice(self):
        base=self.line([[0,0],[100,0],[200,0],[300,0]])
        road=self.line([[0,40],[50,40],[100,0]])
        result,_,_=splice(base,cumulative(base),[(1,2,road)])
        np.testing.assert_allclose(result,self.line([[0,40],[50,40],[100,0],[200,0],[300,0]]),atol=1e-8)
    def test_reject_gap_and_reverse(self):
        base=self.line([[0,0],[100,0],[200,0]])
        with self.assertRaises(ValueError):
            seam_position(base,self.line([[100,5]])[0],100,0,200)
        with self.assertRaises(ValueError):
            join([base,self.line([[200,0],[100,0]])])
    def test_corridor_comparison(self):
        base=self.line([[0,0],[100,0],[200,0]])
        same=corridor_metrics(base,base)
        self.assertEqual(same["reference_to_candidate"]["max_m"],0)
        self.assertEqual(same["candidate_to_reference"]["share_within_50m"],1)
        shifted=base+np.array([0,75])/SCALE
        result=corridor_metrics(base,shifted)
        self.assertAlmostEqual(result["reference_to_candidate"]["max_m"],75,places=1)
        self.assertEqual(result["candidate_to_reference"]["share_within_50m"],0)
    def test_bad_order(self):
        base=self.line([[0,0],[100,0],[200,0],[300,0]])
        with self.assertRaises(ValueError):
            project_ordered(base,self.line([[0,0],[200,0],[50,0],[300,0]]),tolerance=10)

if __name__=="__main__":
    unittest.main()
