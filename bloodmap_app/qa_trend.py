import unittest
from lab_trend import analyze, number

def row(t,v): return {'ts':t,'Cr':v}
A='2026-12-01T00:00:00+09:00'; B='2026-12-02T00:00:00+09:00'; C='2026-12-03T00:00:00+09:00'
class TrendQA(unittest.TestCase):
    def test_sorted_rise(self):
        r=analyze([row(C,3),row(A,1),row(B,2)],'Cr','ts'); self.assertEqual(r['direction'],'연속 상승 (최근 3회)'); self.assertEqual(r['pct'],50); self.assertEqual(r['per_day'],1)
    def test_fall(self): self.assertEqual(analyze([row(A,3),row(B,2),row(C,1)],'Cr','ts')['delta'],-1)
    def test_zero(self): self.assertIsNone(analyze([row(A,0),row(B,1)],'Cr','ts')['pct'])
    def test_conflict(self): self.assertIsNone(analyze([row(A,1),row(B,2),row(B,3)],'Cr','ts'))
    def test_duplicate(self): self.assertEqual(analyze([row(A,1),row(B,2),row(B,2)],'Cr','ts')['count'],2)
    def test_invalid(self): self.assertIsNone(analyze([row(A,1),row(B,'NaN'),row('bad',2)],'Cr','ts'))
    def test_timezone(self): self.assertIsNone(analyze([row(A,1),row('2026-11-30T15:00:00Z',2)],'Cr','ts'))
    def test_flat(self): self.assertEqual(analyze([row(A,1),row(B,1)],'Cr','ts')['direction'],'변화 없음')
    def test_parser(self):
        for v in ['1,2','<5','-1','inf',True]: self.assertIsNone(number(v))
        self.assertEqual(number('1,200'),1200)
    def test_unsupported(self): self.assertIsNone(analyze([row(A,1),row(B,2)],'AKI_stage','ts'))
if __name__=='__main__': unittest.main(verbosity=2)
