import unittest
from drug_toxicity import assess, numeric
from drug_db import ensure_onco_drug_db

class ToxicityQA(unittest.TestCase):
    def setUp(self):
        self.db={}; ensure_onco_drug_db(self.db)
    def test_cisplatin(self):
        r=assess(["Cisplatin"],self.db,{"Mg":1,"K":6.2},{"AKI_stage":2})[0]
        self.assertEqual(r["values"]["Mg"],1); self.assertEqual(len(r["flags"]),3)
    def test_anthracycline(self):
        r=assess(["Daunorubicin"],self.db,{"ANC":50})[0]
        self.assertIn("Echo/LVEF",r["other"]); self.assertTrue(r["flags"])
    def test_missing(self):
        r=assess(["Cisplatin"],self.db,{})[0]
        self.assertIsNone(r["values"]["Mg"]); self.assertFalse(r["flags"])
    def test_unknown(self):
        self.assertEqual(assess(["unknown"],self.db,{})[0]["monitors"],[])
    def test_invalid(self):
        for v in (True,-1,"nan","inf","abc",None): self.assertIsNone(numeric(v))
    def test_zero(self): self.assertEqual(numeric(0),0)
    def test_duplicate(self): self.assertEqual(len(assess(["Cisplatin"]*2,self.db,{})),1)
    def test_no_drug(self): self.assertEqual(assess([],self.db,{"ANC":0}),[])
    def test_isolation(self):
        assess(["Cisplatin"],self.db,{"Mg":1})
        self.assertIsNone(assess(["Cisplatin"],self.db,{})[0]["values"]["Mg"])
    def test_no_mutation(self):
        import copy
        db=copy.deepcopy(self.db); labs={"ANC":50}; assess(["Daunorubicin"],self.db,labs)
        self.assertEqual(db,self.db); self.assertEqual(labs,{"ANC":50})
if __name__=="__main__": unittest.main(verbosity=2)
