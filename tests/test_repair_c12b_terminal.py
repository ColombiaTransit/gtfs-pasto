import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from repair_c12b_terminal import duplicates

class TerminalRepairTests(unittest.TestCase):
    def test_duplicates(self):
        self.assertEqual(duplicates([0,5,5,10]),1)
        self.assertEqual(duplicates([0,5,5.0001,10]),1)
        self.assertEqual(duplicates([0,5,10]),0)

if __name__=="__main__":unittest.main()
