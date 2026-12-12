import ast
import unittest
from safety_precision import display_triage
from pathlib import Path
from renal_guard import evaluate as renal_evaluate, summary as renal_summary
from bloodmap_vital_p0 import vital_screen

# Exercise actual app helpers without starting Streamlit or touching patient state.
source = ast.parse(Path(__file__).with_name('app.py').read_text())
helpers = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in {'_report_present','_report_vitals','_report_renal','_report_reasons','_released_lock_history'}]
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
    def test_rc10_history_readability(self):
        prefix = '이전 평가 기록(현재 소견과 다를 수 있음): '
        bp = '혈압 건강관리 참고(성인 모드): 연령 확인 및 반복 측정 (응급도 상승 근거 아님)'
        bt = '체온 37.5~37.9℃: 측정 부위·동반 증상 확인 및 안정 상태 재측정; 체온만으로 해열제 투여 결정 금지'
        pain = '통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음'
        severe = 'SpO₂ <90%: 중증 저산소혈증 위험'
        unknown = '새로운 응급 원인'
        raw = prefix + ' / '.join([severe,bp,bt,pain,unknown,severe])
        original = [raw,bp,bt,pain,'Safety Lock: LEVEL 3']
        self.assertEqual(_report_reasons(original),[prefix+severe+' / '+unknown,*original[1:]])
        self.assertEqual(original[0],raw)
        self.assertEqual(_report_reasons([prefix+bp]),[prefix+'기존 경보 기록 보존 — 잠금 유지'])
    def test_released_history_profile(self):
        a=lambda k:'A:'+k; b=lambda k:'B:'+k
        record={'severity':3,'started':'t1','released':'t2','reason':'review','reasons':['SpO₂ <90%: 중증 저산소혈증 위험']}
        state={a('persistent_safety_lock_audit_v1'):[record]}
        self.assertIn('SpO₂ <90%',_released_lock_history(state,a)[0])
        self.assertIn('review',_released_lock_history(state,a)[0])
        self.assertEqual(_released_lock_history(state,b),[])
        self.assertEqual(state[a('persistent_safety_lock_audit_v1')],[record])
if __name__=='__main__': unittest.main()
