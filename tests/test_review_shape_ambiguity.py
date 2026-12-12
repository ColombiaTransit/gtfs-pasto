import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_shape_ambiguity import compare
from correct_route_endpoints import SCALE

class AmbiguityTests(unittest.TestCase):
    def line(self, points):
        return np.array([-77.28,1.21])+np.array(points)/SCALE
    def test_equivalent_vertices(self):
        a=self.line([[0,0],[100,0],[100,100]])
        b=self.line([[0,0],[50,0],[100,0],[100,50],[100,100]])
        delta,separation=compare(a,b)
        self.assertAlmostEqual(delta,0,places=5)
        self.assertAlmostEqual(separation,0,places=5)
    def test_distinct_path(self):
        a=self.line([[0,0],[100,0],[100,100]])
        b=self.line([[0,0],[0,100],[100,100]])
        delta,separation=compare(a,b)
        self.assertAlmostEqual(delta,0,places=5)
        self.assertGreater(separation,100)
    def test_direction(self):
        a=self.line([[0,0],[100,0]])
        self.assertGreater(compare(a,a[::-1])[1],99)

if __name__=="__main__":
    unittest.main()
