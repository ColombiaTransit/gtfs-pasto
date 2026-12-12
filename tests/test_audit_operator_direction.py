import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_operator_direction import name,evidence
class DirectionTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(name("1020  San Agustín"),"SAN AGUSTIN")
        self.assertEqual(name("Cra 32"),"CARRERA 32")
    def test_direction(self):
        a=["A","B","C"]
        self.assertEqual(evidence(a,["A","X","B","C"])["ordered_anchor_matches"],3)
        self.assertEqual(evidence(a,["C","B","A"])["ordered_anchor_matches"],1)
if __name__=="__main__":unittest.main()
