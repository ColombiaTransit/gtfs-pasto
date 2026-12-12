import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from allocate_service_scenario import group_patterns,blocks_for_day,full_compatible

def pattern(pid,ids,marked=False):
    return {"pattern_id":pid,"route_code":"C08","marked":marked,"stop_ids":ids,
            "windows":{"weekday":{"status":"ordered","start_s":21600,"end_s":25200}}}

class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.stops={x:{"stop_lat":1.2+i*.001,"stop_lon":-77.28} for i,x in enumerate("abcdef")}
    def test_pool_rotated_loop_and_partial(self):
        a=pattern("a",list("abcdea"))
        b=pattern("b",list("cdeabc"))
        c=pattern("c",list("cde"),True)
        groups,links=group_patterns({p["pattern_id"]:p for p in (a,b,c)},self.stops)
        self.assertEqual(len(groups),1)
        self.assertEqual(len(groups[0]["patterns"]),3)
        self.assertEqual(links[0]["allocation_reason"],"unique_parent_group")
    def test_opposite_directions_not_grouped(self):
        a=pattern("a",list("abcdef"))
        b=pattern("b",list("fedcba"))
        self.assertFalse(full_compatible(a,b,self.stops))
    def test_operator_override(self):
        a=pattern("a",list("abcdea"))
        b=pattern("b",list("bcd"),True)
        blocks=blocks_for_day([a,b],"weekday","Tesa",{("b","weekday")})
        self.assertEqual(len(blocks),1)
        self.assertEqual(blocks[0]["active_pattern_ids"],["a"])
        self.assertEqual(blocks[0]["group_headway_s"],900)

if __name__=="__main__":unittest.main()
