import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from assemble_mv_geometry import slice_parent,INDEPENDENT
from correct_route_endpoints import SCALE,cumulative

class MVGeometryTests(unittest.TestCase):
    def line(self,coords):
        return np.array([-77.28,1.21])+np.asarray(coords)/SCALE
    def test_partial_clip(self):
        line=self.line([[0,0],[100,0],[200,0],[300,0]])
        np.testing.assert_allclose(slice_parent(line,cumulative(line),2,3),line[1:],atol=1e-8)
    def test_wrap(self):
        line=self.line([[0,0],[100,0],[100,100],[0,100],[0,0]])
        result=slice_parent(line,cumulative(line),4,3)
        np.testing.assert_allclose(result,line[[3,4,1]],atol=1e-8)
    def test_unclosed_wrap(self):
        line=self.line([[0,0],[100,0],[200,0],[300,0]])
        with self.assertRaises(ValueError):slice_parent(line,cumulative(line),3,3)
    def test_independent_inventory(self):
        self.assertEqual(len(INDEPENDENT),5)

if __name__=="__main__":unittest.main()
