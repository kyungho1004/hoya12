import unittest
from types import SimpleNamespace
from clinical_integration import assess_patient,severity_of,_lock_input_digest
from safety_precision import action_priority
class RC12(unittest.TestCase):
 def run_case(self, hx=None,pain=None,score=None,temp=None,labs=None):
  key=lambda k:'A:'+k
  state={key('is_peds'):False,key('age_entry_saved'):40}
  state.update({key('hx_'+k):v for k,v in (hx or {}).items()})
  state.update({key('pain_history_'+k):v for k,v in (pain or {}).items()})
  level,notes,_=assess_patient(labs or {},temp,None,{'pain_score':score},st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
  return severity_of(level),notes
 def test_age_only(self): self.assertEqual(self.run_case()[0],0)
 def test_history_only(self):
  self.assertEqual(self.run_case({'major_trauma':'있음'})[0],3)
  self.assertEqual(self.run_case({'breath':'있음'})[0],3)
  self.assertEqual(self.run_case({'trauma':'없음'})[0],0)
 def test_head_injury(self): self.assertGreaterEqual(self.run_case({'trauma':'있음','site':'머리·목','anticoag':'있음'})[0],2)
 def test_postop_fever(self): self.assertGreaterEqual(self.run_case({'surgery':'있음'},temp=38.1)[0],2)
 def test_case003(self):
  n,r=self.run_case(pain={'location':'복부','radiation':'예 — 등','worse':'호흡·기침'},score=5)
  self.assertEqual(n,1);self.assertIn('신속히 대면',action_priority(n,r,'자택·병원 외부',show_low=True)[0])
 def test_case004(self):
  n,r=self.run_case(pain={'location':'등·허리','onset':'방금','duration':'1시간 이상','start':'갑자기'},score=7,temp=39.5)
  self.assertEqual(n,2);self.assertTrue(any('감염성 척추' in x for x in r));self.assertTrue(any('상충' in x for x in r))
 def test_chest(self): self.assertGreaterEqual(self.run_case(pain={'location':'가슴','start':'갑자기','radiation':'예 — 등'},score=4)[0],2)
 def test_resolved(self): self.assertEqual(self.run_case(pain={'location':'가슴','start':'갑자기','radiation':'예 — 등'},score=0)[0],0)
 def test_hard_stop(self): self.assertEqual(self.run_case({'trauma':'없음'},labs={'K':6.5})[0],3)
 def test_digest(self):
  key=lambda k:'A:'+k; state={}; old=_lock_input_digest(state,key);state['B:hx_breath']='있음';self.assertEqual(old,_lock_input_digest(state,key));state['A:hx_breath']='있음';self.assertNotEqual(old,_lock_input_digest(state,key))
if __name__=='__main__': unittest.main()
