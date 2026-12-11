import ast, io, unittest
from pathlib import Path
from clinical_integration import pediatric_report_summary, pediatric_observation_screen
from safety_precision import verify_release
class QA(unittest.TestCase):
 def test_summary(self):
  s={'age_years':2,'p_wheeze':'보통','p_petechiae':True,'p_obs_cyanosis_status_v2':'없음','p_obs_drink_status_v2':'있음'}
  t=pediatric_report_summary(s,lambda k:k)
  for x in ('쌕쌕거림:보통','점상출혈','입술 또는 혀가 파래짐:없음','수유 또는 물을 거의 못 먹음:있음','미확인'): self.assertIn(x,t)
  self.assertGreaterEqual(pediatric_observation_screen(s,lambda k:k,{},None)[0],2)
 def test_isolation(self):
  s={'a:age_years':2,'a:p_wheeze':'심함','b:age_years':35,'b:p_wheeze':'심함'}
  self.assertEqual(pediatric_report_summary(s,lambda k:'b:'+k),'')
  self.assertEqual(pediatric_report_summary(s,lambda k:'c:'+k),'')
 def test_missing(self):
  t=pediatric_report_summary({'is_peds':True},lambda k:k)
  self.assertEqual(t.count(':미확인'),8)
  self.assertIn('부재 확정 아님',t)
 def test_qr(self):
  tree=ast.parse(Path('app.py').read_text()); ns={'io':io}
  nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('_qr_payloads','_qr_image_bytes')]
  exec(compile(ast.Module(body=nodes,type_ignores=[]),'app.py','exec'),ns)
  short='응급도:LEVEL 4 — 응급 평가'
  long=short+' · 최종 행동 지침: 즉시 응급 평가 · Safety Lock: LEVEL 4 유지 | Labs:K:6.5, Na:110 | Sx:'+('상세 병력; '*500)
  self.assertEqual(ns['_qr_payloads'](short),[short])
  parts=ns['_qr_payloads'](long)
  self.assertEqual(len(parts),1)
  for marker in (short,'최종 행동 지침:', 'Safety Lock:', '전체 보고서 반드시 확인','K:6.5'):
   self.assertIn(marker,parts[0])
  self.assertLessEqual(len(parts[0].encode('utf-8')),1800)
  self.assertTrue(ns['_qr_image_bytes'](parts[0]).startswith(b'\x89PNG'))
  self.assertEqual(ns['_qr_payloads']('응급도:'+('가'*1000)),[])
  self.assertEqual(ns['_qr_payloads']('가'*1000),[])
 def test_report_wiring(self):
  s=Path('app.py').read_text(); self.assertIn('("소아 증상", ped_summary)',s); self.assertIn('"- 소아 증상 및 보호자 관찰: " + _ped_report',s); self.assertIn('width=320',s)
 def test_release(self): self.assertTrue(verify_release('.')['ok'])
if __name__=='__main__': unittest.main()
