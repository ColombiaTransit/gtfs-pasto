import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from refine_terminal_projection import refine_terminal
from correct_route_endpoints import SCALE,cumulative

class TerminalProjectionTests(unittest.TestCase):
    def line(self,coords):return np.array([-77.28,1.21])+np.asarray(coords)/SCALE
    def test_existing_segment(self):
        line=self.line([[0,0],[100,0],[198,0],[200,0]])
        points=self.line([[0,0],[200,1],[200,0]])
        pos=np.array([0.,200.,200.]);err=np.array([0.,1.,0.])
        new,e,report=refine_terminal(line,points,pos,err)
        self.assertEqual(report["status"],"measured_alternative")
        self.assertAlmostEqual(new[-2],198,places=3)
        self.assertEqual(new[-1],200)
    def test_no_invented_spacing(self):
        line=self.line([[0,0],[100,0],[200,0]])
        points=self.line([[0,0],[200,1],[200,0]])
        pos=np.array([0.,200.,200.]);err=np.array([0.,1.,0.])
        new,e,report=refine_terminal(line,points,pos,err)
        self.assertEqual(report["status"],"no_measured_alternative")
        np.testing.assert_array_equal(new,pos)

if __name__=="__main__":unittest.main()
