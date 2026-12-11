import ast
import unittest
from pathlib import Path
from renal_guard import evaluate as renal_evaluate, summary as renal_summary
from bloodmap_vital_p0 import vital_screen

# Exercise actual app helpers without starting Streamlit or touching patient state.
source = ast.parse(Path(__file__).with_name('app.py').read_text())
helpers = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in {'_report_present','_report_vitals','_report_renal','_report_reasons'}]
exec(compile(ast.Module(body=helpers,type_ignores=[]), 'app.py', 'exec'))

class ReportQA(unittest.TestCase):
    def test_zero(self):
        self.assertTrue(_report_present(0))
        self.assertFalse(_report_present(None))
        self.assertFalse(_report_present('미확인'))
    def test_empty_vitals(self):
        self.assertEqual(_report_vitals(vital_screen({},None,None,None,{})),[])
    def test_partial_vitals(self):
        lines = _report_vitals(vital_screen({'rr':23},None,120,None,{}))
        self.assertIn('HR(bpm): 120',lines)
        self.assertTrue(any('23' in x for x in lines))
        self.assertFalse(any('미확인' in x for x in lines))
    def test_renal(self):
        self.assertEqual(_report_renal({},None,None),[])
        self.assertTrue(any('소변량(mL): 0' in x for x in _report_renal({'urine':0},None,None)))
        self.assertTrue(any('eGFR 산출 보류' in x for x in _report_renal({},None,1.2)))
    def test_history(self):
        prefix='이전 평가 기록(현재 소견과 다를 수 있음): '
        reason=prefix+'미평가/미확인: 연령 / 현저한 혈압 상승 / 현저한 혈압 상승'
        original=[reason,'현재 독립 평가: LEVEL 0','Safety Lock: LEVEL 2','핵심 검사 미평가/미확인: K']
        self.assertEqual(_report_reasons(original),[prefix+'현저한 혈압 상승',*original[1:]])
        self.assertEqual(original[0],reason)
if __name__=='__main__': unittest.main()
