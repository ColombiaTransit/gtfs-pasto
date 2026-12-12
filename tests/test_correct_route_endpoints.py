import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from correct_route_endpoints import SCALE, clip, cumulative, validate_projection

class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.origin=np.array([-77.28,1.21])
        self.line=self.origin+np.array([[0,0],[100,0],[100,0],[100,100],[200,100]])/SCALE
    def test_clip_preserves_turn(self):
        result=clip(self.line,25,175)
        np.testing.assert_allclose((result-self.origin)*SCALE,[[25,0],[100,0],[100,75]],atol=1e-6)
        self.assertAlmostEqual(cumulative(result)[-1],150,places=5)
    def test_full_line(self):
        self.assertAlmostEqual(cumulative(clip(self.line,0,300))[-1],300,places=5)
    def test_invalid_bounds(self):
        for a,b in [(100,99),(-1,200),(0,301),(0,float("nan"))]:
            with self.assertRaises(ValueError): clip(self.line,a,b)
    def test_projection(self):
        coords=self.origin+np.array([[25,5],[105,75]])/SCALE
        rows=[{"X_COORD":x,"Y_COORD":y} for x,y in coords]
        np.testing.assert_allclose(validate_projection(self.line,rows,[25,175],[5,5]),[5,5],atol=1e-6)
        trimmed=clip(self.line,25,175)
        np.testing.assert_allclose(validate_projection(trimmed,rows,[0,150],[5,5]),[5,5],atol=1e-6)
        with self.assertRaises(ValueError): validate_projection(self.line,rows,[175,25],[5,5])
        with self.assertRaises(ValueError): validate_projection(self.line,rows,[25,175],[4,5])

if __name__=="__main__":
    unittest.main()
