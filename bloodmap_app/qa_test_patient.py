import unittest
from test_patient import CASES, fixture, evaluate_case, authorized, input_values
class SyntheticQA(unittest.TestCase):
    def test_widget_mapping(self):
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        db={}; ensure_onco_drug_db(db)
        for case in CASES:
            d, drugs=input_values(case,build_onco_map(),db,display_label)
            self.assertEqual(d["ANC"],str(fixture(case)["labs"]["ANC"]))
            self.assertEqual(d["age_entry_v2_세"],"12")
            self.assertEqual(d["p1_weight"],"38")
            self.assertTrue(drugs)
    def test_auth(self):
        self.assertFalse(authorized('', '')); self.assertFalse(authorized('wrong','secret')); self.assertTrue(authorized('secret','secret'))
    def test_isolation(self):
        p=fixture('TEST095'); p['labs']['ANC']=999; self.assertEqual(fixture('TEST095')['labs']['ANC'],50); self.assertEqual(fixture('TEST096')['labs']['ANC'],3500)
    def test_all(self):
        for case in CASES: self.assertIn('severity',evaluate_case(fixture(case)))
    def test_anthracycline(self):
        r=evaluate_case(fixture('TEST092')); self.assertEqual(r['severity'],2); self.assertEqual(r['toxicity'][0]['values']['ANC'],180)
    def test_normal(self): self.assertEqual(evaluate_case(fixture('TEST096'))['severity'],0)
    def test_complex(self):
        r=evaluate_case(fixture('TEST095')); self.assertEqual(r['severity'],3); self.assertEqual(r['ISTH'],8)
    def test_aki(self): self.assertEqual(evaluate_case(fixture('TEST099'))['renal']['AKI_stage'],3)
    def test_tls(self): self.assertEqual(evaluate_case(fixture('TEST100'))['severity'],3)
if __name__=='__main__': unittest.main(verbosity=2)
