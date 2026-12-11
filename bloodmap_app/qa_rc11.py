import unittest
from types import SimpleNamespace
from clinical_integration import assess_patient, persistent_safety_lock, release_persistent_safety_lock, severity_of
from chaos_clinical import run_suite

class RC11(unittest.TestCase):
    def test_stale_release_and_recurrence(self):
        key=lambda k:'A:'+k
        state={key(k):v for k,v in dict(is_peds=False,vital_sbp=120,vital_dbp=80,vital_rr=18,vital_spo2=85,vital_avpu='A',vital_oxygen='실내공기').items()}
        state['key']='A'
        def run():
            level,notes,_=assess_patient({},37.6,80,{},st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
            return severity_of(persistent_safety_lock(state,key,level,notes,{},37.6,80,{})[0])
        def release(): return release_persistent_safety_lock(state,key,confirmed=True,reason='synthetic review')
        self.assertEqual(run(),3)
        state[key('vital_spo2')]=99; self.assertEqual(run(),3)
        self.assertTrue(state[key('persistent_safety_lock_v1')]['ready'])
        for k,v in [('vital_spo2',85),('sym_chest',True),('K','6.5'),('stx_v2_lactate',8),('cur_temp',39),('age_entry_saved',12)]:
            with self.subTest(k=k):
                old=state.get(key(k)); exists=key(k) in state
                state[key(k)]=v; self.assertFalse(release())
                if exists: state[key(k)]=old
                else: state.pop(key(k))
        state['key']='B'; self.assertFalse(release()); state['key']='A'
        state['onco_disease']='AML'; self.assertFalse(release()); state.pop('onco_disease')
        self.assertTrue(release()); self.assertEqual(run(),0)
        state[key('vital_spo2')]=85; self.assertEqual(run(),3); self.assertFalse(release())
        self.assertEqual(len(state[key('persistent_safety_lock_audit_v1')]),1)
    def test_special_reference_display(self):
        from special_tests import reference_caption, value_note, _valid_value
        self.assertIn('음성',reference_caption('urine_protein'))
        self.assertIn('99백분위',reference_caption('troponin'))
        self.assertIn('FEU/DDU',reference_caption('dd'))
        self.assertIn('동맥혈',reference_caption('gas_ph'))
        self.assertIn('검체 종류',value_note('gas_ph',7.4))
        self.assertFalse(_valid_value('base_excess',True))
        self.assertTrue(_valid_value('base_excess',-5))
    def test_1000_seeded_cases(self):
        result=run_suite(42,1000)
        self.assertEqual(result['passed'],1000,result['failures'][:3])

if __name__=='__main__': unittest.main()
