"""Offline BloodMap regression tests; no patient data or production writes.
Run from source directory: python qa_regression.py
"""
import ast
import hashlib
import math
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parent
REQUIRED = 'acid_base anthropometric_guard app alerts antipyretic_guard bloodmap_vital_p0 branding care_log_ui clinical_integration core_utils drug_db emergency_engine graph_io guards_smoke lab_diet onco_map pages_peds peds_guide qa_precheck renal_guard special_tests ui_results'.split()

class Regression(unittest.TestCase):
    def test_precision_release_and_history(self):
        from safety_precision import verify_release, capture_episode
        import shutil
        self.assertTrue(verify_release(ROOT)['ok'])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in verify_release(ROOT)['modules']:
                shutil.copy(ROOT / name, target / name)
            shutil.copy(ROOT / 'clinical_release.json', target)
            self.assertTrue(verify_release(target)['ok'])
            (target / 'clinical_integration.py').write_text('# stale')
            self.assertFalse(verify_release(target)['ok'])
        record = {}
        capture_episode(record, 2, {'Ca':6.5,'AST':120}, ['warning'])
        capture_episode(record, 2, {'Ca':6.5,'AST':120}, ['warning'])
        self.assertEqual(len(record['episodes']),1)
        capture_episode(record, 2, {'Ca':6.5}, ['warning'])
        self.assertEqual(len(record['episodes']),2)
        self.assertIsNone(record['episodes'][0]['specimen_time'])
        self.assertNotIn('AST',record['episodes'][-1]['labs'])

    def test_pediatric_observation_integration(self):
        from clinical_integration import assess_patient, severity_of, pediatric_observation_screen
        from types import SimpleNamespace
        def run(state, labs=None, temp=None):
            return assess_patient(labs or {},temp,None,{},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
        for key, expected in [('p_obs_cyanosis',3),('p_obs_seizing',3),('p_obs_bile',2),('p_obs_drink',2),('p_obs_cry',1),('p_red_seizure',2)]:
            with self.subTest(key=key):
                level, notes, _ = run({'age_years':2,key:True})
                self.assertGreaterEqual(severity_of(level),expected)
                self.assertTrue(any('소아' in n for n in notes))
        self.assertEqual(pediatric_observation_screen({'age_years':35,'p_obs_cyanosis':True},lambda k:k,{},None),(0,[]))
        self.assertEqual(pediatric_observation_screen({'age_years':2},lambda k:k,{},None),(0,[]))
        self.assertGreaterEqual(severity_of(run({'age_years':0.1,'p_max_temp':38})[0]),2)
        self.assertGreaterEqual(severity_of(run({'age_years':2,'p_obs_cry':True},{'K':6.5})[0]),3)
        self.assertEqual(pediatric_observation_screen({'is_peds':True,'p_obs_cyanosis':True},lambda k:'other_'+k,{},None),(0,[]))

    def test_pediatric_category_tristate(self):
        from clinical_integration import pediatric_observation_screen, pediatric_observation_status
        key = lambda k:k
        state = {'age_years':2, 'p_obs_cyanosis':True}
        self.assertEqual(pediatric_observation_status(state,key,'p_obs_cyanosis'),'있음')
        self.assertEqual(pediatric_observation_screen(state,key,{},None)[0],3)
        state['p_obs_cyanosis_status_v2'] = '없음'
        self.assertEqual(pediatric_observation_screen(state,key,{},None)[0],0)
        state['p_obs_cyanosis_status_v2'] = '미확인'
        self.assertEqual(pediatric_observation_screen(state,key,{},None)[0],0)
        state['p_obs_cyanosis_status_v2'] = '있음'
        self.assertEqual(pediatric_observation_screen(state,key,{},None)[0],3)
        self.assertEqual(pediatric_observation_status({'p_obs_cyanosis':False},key,'p_obs_cyanosis'),'미확인')
        self.assertEqual(pediatric_observation_status(state,lambda k:'other:'+k,'p_obs_cyanosis'),'미확인')

    def test_partial_input_independent(self):
        from clinical_integration import assess_patient, severity_of
        from types import SimpleNamespace
        def run(labs, symptoms=None, state=None, temp=None):
            return assess_patient(labs,temp,None,symptoms,st=SimpleNamespace(session_state={'age_years':35, **(state or {})}),wkey=lambda k:k,get_weights=lambda:{})
        cases = [({},0), ({'Ca':6.5},2), ({'Ca':15},2), ({'K':6.5},3),
                 ({'Na':110},3), ({'Cr':1.3},1), ({'ANC':100},2),
                 ({'Hb':6},2), ({'HCO3':5},2), ({'iCa':0.8},2), ({'Ca':9},0)]
        for labs, expected in cases:
            with self.subTest(labs=labs):
                level, notes, _ = run(labs)
                self.assertEqual(severity_of(level),expected)
                self.assertFalse(any('통합 평가 오류' in n or '독립 안전 평가 오류' in n or n.startswith('평가 오류:') for n in notes))
        level, notes, _ = run({'Ca':6.5,'iCa':1.3,'Alb':3.7})
        self.assertEqual(severity_of(level),2)
        self.assertTrue(any('Ca/iCa 해석 불일치' in n for n in notes))
        self.assertTrue(any('iCa 미평가: 총칼슘 독립 평가 유지' in n for n in run({'Ca':6.5})[1]))
        self.assertFalse(any('iCa 미평가:' in n for n in run({'Ca':9})[1]))
        self.assertGreaterEqual(severity_of(run({}, {'pain_score':7})[0]),2)
        self.assertGreaterEqual(severity_of(run({'ANC':100},temp=38)[0]),2)
        self.assertGreaterEqual(severity_of(run({},state={'vital_spo2':85})[0]),3)
        self.assertTrue(any('AKI 미평가' in n for n in run({'Cr':1.3})[1]))

    def test_p1_summary_and_trends(self):
        from patient_summary import summarize
        from lab_trend import compare_records
        import pandas as pd
        g = summarize({'K':4.6,'Na':134,'LDH':None}, {'LDH':'bad'}, ['K','Na','LDH','Hb'],
                      lambda k,v: '간이 범위 내 — 정상 확정 아님' if k=='K' else '⬇️ 간이 기준보다 낮음')
        self.assertEqual(g, {'범위 내':['K'],'확인 필요':['Na'],'판정 보류':['LDH'],'미입력':['Hb']})
        df = pd.DataFrame({'ts':['2026-12-03','2026-12-01','2026-12-02','2026-12-04'], 'K':[5,4,4.5,float('inf')]})
        before = df.copy(deep=True)
        r = compare_records(df,['K'],'ts')
        self.assertEqual(r[0]['변화량'],0.5)
        self.assertEqual(r[0]['기록 간격(시간)'],24)
        pd.testing.assert_frame_equal(df,before)
        self.assertEqual(compare_records(pd.DataFrame({'ts':[0,1],'K':[4,5]}),['K'],'ts'),[])
        self.assertEqual(compare_records(pd.DataFrame({'ts':['2026-12-01']*2,'K':[4,5]}),['K'],'ts'),[])

    def test_acid_base_additive(self):
        from acid_base import evaluate
        from special_tests import acid_base_result, risk_screen
        labs = dict(Na=140, Cl=104, HCO3=10, Alb=2)
        gas = dict(gas_type='동맥', gas_ph=7.30, pco2=21, gas_hco3=10)
        level, notes, alerts = evaluate(labs, gas, age=35, confirmed=True)
        self.assertEqual(level, 2)
        self.assertTrue(any('31.00' in n for n in notes))
        self.assertTrue(any('21.0–25.0' in n for n in notes))
        self.assertTrue(any('Delta ratio' in n for n in notes))
        self.assertFalse(any('31.00' in n for n in evaluate(labs,gas,age=35)[1]))
        self.assertFalse(any('31.00' in n for n in evaluate(labs,gas,age=12,confirmed=True)[1]))
        self.assertEqual(evaluate({}, {'gas_ph':7.05})[0],3)
        self.assertEqual(evaluate({'HCO3':5}, {})[0],2)
        state={'key':'A','A:stx_v2_blood_gas_enabled':False,'A:stx_v2_gas_ph':7.05}
        self.assertEqual(risk_screen(state,{})[0],0)
        state['A:stx_v2_blood_gas_enabled']=True
        self.assertEqual(risk_screen(state,{})[0],3)
        self.assertEqual(acid_base_result({'key':'B', **{k:v for k,v in state.items() if k!='key'}}, {})[0],0)

    def test_urine_grade_selection(self):
        from special_tests import (URINE_GRADE_FIELDS, URINE_GRADE_OPTIONS, urine_grade_options,
                                   urine_grade_label, special_tests_ui, report_parts)
        class FakeUI:
            def __init__(self):
                self.session_state = {'key':'A', 'A:stx_v2_urine_enabled':True}
                self.selects = {}
            def caption(self, *args): pass
            def toggle(self, label, key): return self.session_state.get(key, False)
            def text_input(self, label, key): self.fail = key
            def selectbox(self, label, options, index, key, format_func):
                self.selects[key] = list(options)
                self.session_state[key] = options[index]
        ui = FakeUI()
        self.assertEqual(special_tests_ui(ui), [])
        self.assertEqual(len(ui.selects), 3)
        self.assertFalse(hasattr(ui, 'fail'))
        for field in URINE_GRADE_FIELDS:
            key = 'A:stx_v2_'+field
            self.assertEqual(ui.selects[key], list(URINE_GRADE_OPTIONS))
            for grade in URINE_GRADE_OPTIONS[1:]:
                ui.session_state[key] = grade
                self.assertTrue(any(grade in line for line in special_tests_ui(ui)))
                self.assertTrue(any(x.endswith(':'+grade) for x in report_parts(ui.session_state)))
            ui.session_state[key] = 'legacy 2+'
            special_tests_ui(ui)
            self.assertEqual(ui.session_state[key], 'legacy 2+')
        ui.session_state['key']='B'
        self.assertEqual(report_parts(ui.session_state), [])
        self.assertEqual(urine_grade_label(''), '미입력')
        self.assertIn('legacy 2+', urine_grade_options('legacy 2+'))

    def test_reference_display(self):
        from special_tests import reference_caption, BANDS, GROUPS, COAG
        for k, _ in COAG + [f for _, fields in GROUPS.values() for f in fields]:
            self.assertIn('참고범위', reference_caption(k))
        self.assertIn('150 ~ 400', reference_caption('fib'))
        self.assertIn('고정 범위 미설정', reference_caption('troponin'))
        tree = ast.parse((ROOT / 'app.py').read_text())
        wanted = {'LAB_REF_ADULT','LAB_REF_PEDS','LAB_UNITS','LAB_DISPLAY_EXTRA','lab_ref','lab_display_range','lab_reference_caption','lab_display_status'}
        nodes = [n for n in tree.body if (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in wanted for t in n.targets)) or (isinstance(n, ast.FunctionDef) and n.name in wanted)]
        env = {}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'reference-only','exec'),env)
        f=env['lab_reference_caption']
        self.assertIn('8.8 ~ 10.8',f('Ca',True,12))
        self.assertIn('8.6 ~ 10.2',f('Ca',False,40))
        self.assertIn('mg/L',f('CRP',True,12))
        self.assertIn('< 5.5',f('K',True,12))
        self.assertIn('보류',f('Ca',True,.1))
        self.assertIn('보류',f('Ca',False,None))

        status=env['lab_display_status']
        for k in env['LAB_UNITS']:
            self.assertTrue(status(k,1,False,35),k)
        for k,v,expected in [('K',4.6,'범위 내'),('K',5.5,'높음'),('HCO3',5,'낮음'),('LDH',6,'낮음'),('UA',5,'보류'),('Na',134,'낮음'),('Hb',16,'범위 내')]:
            self.assertIn(expected,status(k,v,False,35))
        self.assertIn('보류',status('K',4.6,True,.1))
        self.assertIn('범위 내',status('UA',7,False,35,'남성'))
        self.assertIn('높음',status('UA',7,False,35,'여성'))
        self.assertIn('낮음',status('UA',2,True,8,'여성'))
        self.assertIn('범위 내',status('LDH',230,True,17))
        self.assertIn('높음',status('LDH',230,False,18))
        self.assertIn('보류',status('LDH',230,True,18))
        self.assertIn('보류',status('K',float('nan'),False,35))
        from special_tests import interpret
        state={'key':'A','A:stx_v2_coag_enabled':True,'A:stx_v2_fib':'80'}
        self.assertTrue(any('150 ~ 400' in x for x in interpret(state)))

    def test_report_path_reproduction(self):
        from types import SimpleNamespace
        from clinical_integration import assess_patient, severity_of, persistent_safety_lock
        from special_tests import report_parts
        state={'key':'A'}; key=lambda k:'A:'+k
        values={'age_years':12,'vital_sbp':110,'vital_dbp':60,'vital_spo2':99,'vital_rr':18,'vital_crt':1.5,'vital_avpu':'A','stx_v2_coag_enabled':True,'stx_v2_inr':'12','stx_v2_fib':'80','stx_v2_lactate':'8','stx_v2_pt':'24','stx_v2_control':'24','stx_v2_dd':'80','stx_v2_uln':'24','stx_v2_unit':'미확인'}
        state.update({key(k):v for k,v in values.items()})
        labs={'K':5.8,'iCa':.9,'Cr':.2,'LDH':90,'Na':140,'Ca':8.8,'Hb':12,'PLT':160,'ANC':2400,'Glu':100,'WBC':14,'Alb':5.4,'T.P':8,'Cl':90}
        def run():
            return assess_patient(labs,36.8,80,{'pain_score':0},st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
        level,notes,_=run()
        self.assertEqual(severity_of(level),3)
        for phrase in ('중증 응고 이상','고젖산혈증','INR/PT 대조 불일치','칼륨 상승·이온화 칼슘 감소','소아 Cr 낮은 값','LDH 감소 가능'):
            self.assertTrue(any(phrase in n for n in notes),phrase)
        persistent_safety_lock(state,key,level,notes,labs,36.8,80,{'pain_score':0})
        state[key('stx_v2_coag_enabled')]=False
        level,notes,_=run()
        self.assertEqual(severity_of(level),2)
        self.assertFalse(any('고젖산혈증' in n for n in notes))
        self.assertEqual(severity_of(persistent_safety_lock(state,key,level,notes,labs,36.8,80,{'pain_score':0})[0]),3)
        self.assertEqual(report_parts(state),[])

    def test_special_dynamic_and_export(self):
        from special_tests import interpret, report_parts, risk_screen, GROUPS, COAG
        state={'key':'A'}
        for group, fields in [('coag',COAG)]+[(g,f) for g,(_,f) in GROUPS.items()]:
            state['A:stx_v2_'+group+'_enabled']=True
            for k,label in fields: state['A:stx_v2_'+k]='1'
        self.assertEqual(len(report_parts(state)), 65)
        state={'key':'A','A:stx_v2_hemolysis_enabled':True,'A:stx_v2_ldh':'1.2','A:stx_v2_haptoglobin':'1.2'}
        self.assertTrue(any('불일치' in x for x in risk_screen(state,{'LDH':90})[1]))
        self.assertTrue(any('Haptoglobin 감소' in x for x in interpret(state)))
        state['A:stx_v2_ldh']='90'; state['A:stx_v2_haptoglobin']='120'
        self.assertFalse(any('불일치' in x or 'Haptoglobin 감소' in x for x in interpret(state,{'LDH':90})))
        state['key']='B'; self.assertEqual(report_parts(state),[])
        state={'key':'A','A:stx_v2_coag_enabled':True,'A:stx_v2_lactate':'8','A:stx_v2_inr':'12','A:stx_v2_fib':'80'}
        self.assertEqual(risk_screen(state,{})[0],3)
        from emergency_engine import validate_coag_inputs
        self.assertIsNone(validate_coag_inputs({'inr':12,'pt':24,'control':24})[0]['control'])

    def test_universal_integrity_and_chaos(self):
        from data_integrity_guard import validate_labs, normalize_crp
        from chaos_clinical import run_suite
        for raw in (65,120,680):
            clean, errors = validate_labs({'K':raw,'Na':138})
            self.assertIsNone(clean['K']); self.assertEqual(clean['Na'],138); self.assertTrue(errors)
        for raw in (6.5,12,30):
            self.assertEqual(validate_labs({'K':raw})[0]['K'],raw)
        self.assertEqual(normalize_crp(2.1,'mg/dL'),(21,None))
        self.assertEqual(normalize_crp(2.1,'mg/L'),(2.1,None))
        self.assertIsNone(normalize_crp(2.1,'미확인')[0])
        for seed in (42,20261209,73):
            result=run_suite(seed,100)
            self.assertEqual(result['failures'],[])

    def test_clinical_flexibility(self):
        from drug_db import ensure_onco_drug_db, display_label
        from onco_map import all_drug_options, build_onco_map, auto_recs_by_dx
        from drug_toxicity import assess
        db = {}; ensure_onco_drug_db(db)
        onco = build_onco_map(); options = all_drug_options(db, onco)
        self.assertTrue(set(db).issubset(options))
        for group, diseases in onco.items():
            for dx in diseases:
                recs = auto_recs_by_dx(group, dx, db)
                self.assertTrue(set(recs['chemo'] + recs['targeted']).issubset(options))
                self.assertIn('ATRA', options)
        for key in ('ATRA', 'atra', 'ATO', 'ato', 'Arsenic Trioxide'):
            self.assertIn(key, options)
            row = assess([key], db, {})[0]
            self.assertIn('분화증후군 증상', row['monitors'])
            if key.lower() in ('ato', 'arsenic trioxide'):
                self.assertIn('ECG/QT', row['monitors'])
        self.assertIn('ATRA', display_label('ATRA', db))

    def test_scoped_drugs(self):
        from drug_db import ensure_onco_drug_db, display_label
        from onco_map import build_onco_map, scoped_drug_options, normalized_drug_options
        db={}; ensure_onco_drug_db(db); onco=build_onco_map()
        full=normalized_drug_options(db,onco)
        for group, diseases in onco.items():
            for dx in diseases:
                basic=scoped_drug_options(db,onco,group,dx)
                self.assertTrue(set(basic)<=set(full))
                self.assertEqual(scoped_drug_options(db,onco,group,dx,show_all=True),full)
                self.assertIn('ATRA',scoped_drug_options(db,onco,group,dx,['atra']))
        aml=scoped_drug_options(db,onco,'혈액암','AML')
        self.assertIn('ATRA',aml); self.assertIn('Arsenic Trioxide',aml)
        self.assertNotIn('Paclitaxel',aml)
        self.assertIn('Paclitaxel',scoped_drug_options(db,onco,'혈액암','AML',[display_label('Paclitaxel',db)]))

    def test_drug_identity(self):
        from drug_db import ensure_onco_drug_db, display_label
        from onco_map import build_onco_map, drug_identity_index, normalized_drug_options, reconcile_drug_labels
        from drug_toxicity import assess
        db={}; ensure_onco_drug_db(db); onco=build_onco_map()
        before=set(db); index,_=drug_identity_index(db,onco); options=normalized_drug_options(db,onco)
        self.assertEqual(set(db),before)
        self.assertTrue(before.issubset(index))
        self.assertEqual(len(options),len({display_label(k,db).casefold() for k in options}))
        for key in db:
            if 'atra' in key.casefold(): self.assertEqual(index[key],'ATRA')
            if 'arsenic trioxide' in key.casefold() or 'ato' in key.casefold() and '비소' in key or key.casefold()=='ato':
                self.assertEqual(index[key],'Arsenic Trioxide')
        for key in ('Cytarabine','Cytarabine IV','Cytarabine SC','Cytarabine HDAC','Paclitaxel','Nab-Paclitaxel'):
            self.assertIn(key,options)
        for key in ('ATRA','Arsenic Trioxide'):
            old=[display_label(k,db) for k,t in index.items() if t==key]
            self.assertEqual(reconcile_drug_labels(old,db,onco),([display_label(key,db)],[]))
            self.assertIn('분화증후군 증상',assess([key],db,{})[0]['monitors'])
        self.assertEqual(reconcile_drug_labels(['unknown drug'],db,onco),([],['unknown drug']))
        self.assertFalse(any(' (' in k for k in options))

    def test_anthropometric_integrity(self):
        from renal_guard import evaluate
        from anthropometric_guard import screen
        cases = [(2,87,12,True), (2,87.7,24,False), (2,86.5,20,False),
                 (2,170,12,False), (12,70,38,False), (40,1.75,70,False),
                 (40,175,0,False), (40,175,70000,False), (12,150,38,True),
                 (40,175,70,True), (None,175,70,False)]
        for age,h,w,ok in cases:
            with self.subTest(age=age,h=h,w=w):
                p=dict(age_confirm=age is not None,height=h,weight=w,sex='male',stable=True)
                valid,notes=screen(p,age)
                r=evaluate(p,age,.6)
                self.assertEqual(not notes,ok)
                self.assertEqual(r['BSA_m2'] is not None,ok)
                self.assertEqual(r['BMI'] is not None,ok)
                if valid['height'] is None and age is not None and age<18:
                    self.assertIsNone(r['eGFR'])
        p=dict(age_confirm=True,height=87.7,weight=24,baseline_cr=.2,cr_hours=24,
               urine=0,urine_hours=24,same_interval=True,stable=True)
        r=evaluate(p,2,.8)
        self.assertEqual(r['AKI_cr_stage'],3)
        self.assertIsNone(r['AKI_urine_stage'])
        self.assertIsNone(r['urine_ml_kg_h'])

    def test_integrity_independent_emergency(self):
        from clinical_integration import assess_patient,severity_of
        from types import SimpleNamespace
        state={'age_years':2,'p1_height':'87.7','p1_weight':'24'}
        labs={'K':6.5,'Ca':8.8,'iCa':4.5,'Na':136,'Hb':10,'ANC':2100,'PLT':150,'Glu':80}
        level,reasons,_=assess_patient(labs,36.8,100,{},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
        self.assertEqual(severity_of(level),3)
        self.assertTrue(any('Ca/iCa 조합' in x for x in reasons))
        self.assertTrue(any('신체정보 입력 확인 필요' in x for x in reasons))
        labs['K']=4.5
        level,reasons,_=assess_patient(labs,36.8,100,{},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
        self.assertGreaterEqual(severity_of(level),2)

    def test_infant_perfusion_and_hr(self):
        from bloodmap_vital_p0 import vital_screen
        from clinical_integration import assess_patient
        from types import SimpleNamespace
        from unittest.mock import patch
        v = dict(sbp=85,dbp=50,spo2=98,rr=42,crt=2,avpu='A',oxygen='실내공기')
        age = 45/365.25
        for crt, expected in [(2,0),(2.9,1),(3,2),(5,2)]:
            self.assertEqual(vital_screen(dict(v,crt=crt),age,155,36.5,{})['severity'],expected)
        self.assertEqual(vital_screen(dict(v,crt=5,sbp=60),age,155,38.1,{})['severity'],3)
        with patch('renal_guard.confirmed_age',return_value=age):
            _, reasons, contrib = assess_patient({},36.5,155,{},st=SimpleNamespace(session_state={}),wkey=lambda k:k,get_weights=lambda:{})
            self.assertFalse(any(x['factor']=='빈맥(HR>130)' for x in contrib))

    def test_special_inventory_and_isolation(self):
        from special_tests import GROUPS, COAG, NOTES, interpret, critical_inputs
        fields = [k for k, _ in COAG] + [k for _, fields in GROUPS.values() for k, _ in fields]
        self.assertEqual(len(fields), len(set(fields)))
        self.assertTrue({'pct','troponin','urine_protein','retic','acr','gas_ph','igg','lipase','ck'} <= set(fields))
        for group, (_, entries) in GROUPS.items():
            for k, label in entries:
                state = {'key':'A', f'A:stx_v2_{group}_enabled':True, f'A:stx_v2_{k}':'1'}
                self.assertTrue(any(label in line for line in interpret(state)))
                state['key']='B'
                self.assertEqual(interpret(state), [])
                state['key']='A'; state[f'A:stx_v2_{group}_enabled']=False
                self.assertEqual(interpret(state), [])
        state={'key':'A','A:stx_v2_blood_gas_enabled':True,'A:stx_v2_base_excess':'-5'}
        self.assertTrue(any('-5' in x and '오류' not in x for x in interpret(state)))
        self.assertEqual(critical_inputs(state=state), {})

    def test_pain_duration_guard(self):
        from clinical_integration import pain_duration_screen
        cases = [
            (0, {}, {'duration':'계속 지속','trend':'악화'}, {}, None, None, 0, 0),
            (None, {}, {'location':'가슴','duration':'계속 지속'}, {}, None, None, 0, 0),
            (4, {}, {'duration':'30분 미만','trend':'악화'}, {}, None, None, 0, 1),
            (4, {}, {'duration':'30분~1시간','trend':'악화'}, {}, None, None, 0, 2),
            (3, {}, {'duration':'1시간 이상','trend':'비슷함'}, {}, None, None, 0, 1),
            (4, {}, {'duration':'1시간 이상','location':'복부'}, {}, None, None, 0, 2),
            (1, {}, {'location':'가슴','duration':'수초'}, {}, None, None, 0, 2),
            (7, {}, {'duration':'수초'}, {}, None, None, 0, 2),
            (4, {}, {'duration':'계속 지속'}, {'ANC':499}, None, None, 0, 2),
            (4, {}, {'duration':'계속 지속'}, {'ANC':500}, None, None, 0, 1),
            (1, {}, {'trend':'악화'}, {}, None, True, 0, 2),
            (1, {}, {}, {}, None, None, 3, 3),
            (0, {'chest_pain':True}, {}, {}, None, None, 0, 2),
            (None, {'abdominal_pain':True}, {}, {'ANC':499}, None, None, 0, 2),
            (4, {}, {'pattern':'계속 아픔','trend':'악화'}, {}, None, None, 0, 2),
            (4, {}, {'duration':'invalid'}, {}, None, None, 0, 0),
        ]
        for score, symptoms, history, labs, temp, oncology, vital, expected in cases:
            with self.subTest(score=score, history=history, symptoms=symptoms, labs=labs):
                n, notes = pain_duration_screen(labs, dict(symptoms, pain_score=score), history, temp, oncology, vital)
                self.assertEqual(n, expected)
                if n: self.assertTrue(notes)

    def test_persistent_safety_lock(self):
        from clinical_integration import persistent_safety_lock as lock, release_persistent_safety_lock as release, severity_of
        from unittest.mock import patch
        state = {}; a = lambda k: 'A:'+k; b = lambda k: 'B:'+k
        def run(n, key=a, labs=None, pain=0):
            return severity_of(lock(state,key,f'LEVEL {n}', ['test'], labs or {},36.8,80,{'pain_score':pain})[0])
        with patch('bloodmap_vital_p0.vital_screen', return_value={'severity':0,'missing':[]}), patch('renal_guard.confirmed_age',return_value=55):
            self.assertEqual(run(2,labs={'K':6}),2)
            self.assertEqual(run(3,labs={'K':6}),3)
            self.assertEqual(run(0),3)
            self.assertFalse(release(state,a,confirmed=True,reason='review'))
            self.assertEqual(run(0,b),0)
            self.assertEqual(run(0,labs={'K':4},pain=None),3)
            self.assertFalse(release(state,a,confirmed=True,reason='review'))
            self.assertEqual(run(0,labs={'K':4}),3)
            self.assertFalse(release(state,a,confirmed=False,reason='review'))
            self.assertFalse(release(state,a,confirmed=True,reason=' '))
            self.assertTrue(release(state,a,confirmed=True,reason='review'))
            self.assertEqual(run(0),0)
            self.assertEqual(len(state[a('persistent_safety_lock_audit_v1')]),1)
            self.assertEqual(run(2),2)
            self.assertFalse(release(state,a,confirmed=True,reason='review'))
        with patch('bloodmap_vital_p0.vital_screen', return_value={'severity':0,'missing':['sbp']}):
            self.assertEqual(run(0),2)
            self.assertFalse(release(state,a,confirmed=True,reason='review'))

    def test_source_inventory(self):
        hashes = {}
        for name in REQUIRED:
            with self.subTest(module=name):
                p = ROOT / (name + '.py')
                data = p.read_bytes()
                ast.parse(data, filename=str(p))
                digest = hashlib.sha256(data).hexdigest()
                self.assertNotIn(digest, hashes)
                hashes[digest] = name

    def test_vitals(self):
        import bloodmap_vital_p0 as v
        import emergency_engine as e
        base = dict(sbp=115, dbp=75, spo2=98, rr=18, crt=2, avpu='A', oxygen='실내공기')
        cases = [
            ('normal',{},80,36.8,{},0,88.333333),
            ('MAP65',dict(sbp=105,dbp=45),80,36.8,{},0,65),
            ('MAP64.7',dict(sbp=104,dbp=45),80,36.8,{},2,64.666667),
            ('hypotension',dict(sbp=75,dbp=40),80,36.8,{},3,51.666667),
            ('shock',dict(rr=28,crt=5),135,36.8,{},3,88.333333),
            ('hypertension',dict(sbp=220,dbp=135),80,36.8,{},2,163.333333),
            ('hypertension symptomatic',dict(sbp=220,dbp=135),80,36.8,{'thunderclap':True},3,163.333333),
            ('oxygen89',dict(spo2=89),80,36.8,{},3,88.333333),
            ('oxygen90',dict(spo2=90),80,36.8,{},2,88.333333),
            ('oxygen94',dict(spo2=94),80,36.8,{},0,88.333333),
            ('oxygen therapy',dict(spo2=92,oxygen='산소 공급 중'),80,36.8,{},3,88.333333),
            ('AVPU',dict(avpu='V'),80,36.8,{},3,88.333333),
            ('RR6',dict(rr=6),80,36.8,{},3,88.333333),
            ('HR32',{},32,36.8,{},3,88.333333),
            ('cold',{},80,31.5,{},3,88.333333),
            ('cold moderate alert',{},80,34.5,{},2,88.333333),
            ('invalid BP',dict(sbp=75,dbp=120),80,36.8,{},3,None),
            ('invalid BP without low SBP',dict(sbp=115,dbp=120),80,36.8,{},1,None),
        ]
        for name,changes,hr,temp,sym,expected,mapv in cases:
            for engine in (v,e):
                with self.subTest(case=name,engine=engine.__name__):
                    result=engine.vital_screen(dict(base,**changes),55,hr,temp,sym)
                    self.assertEqual(result['severity'],expected)
                    if mapv is None: self.assertIsNone(result['map'])
                    else: self.assertAlmostEqual(result['map'],mapv,places=5)
        for age,temp,history,expected in [(14/365.25,38,False,2),(2/12,36.8,True,2),(2/12,35.5,False,2),(2/12,36.8,False,0)]:
            with self.subTest(age=age,temp=temp,history=history):
                result=v.vital_screen(dict(base,sbp=85,dbp=45,rr=40,spo2=99,term=True,fever_history=history),age,145,temp,{})
                self.assertEqual(result['severity'],expected)
        self.assertIn('LEVEL 3',v.merge_vital_level('LEVEL 3',[],v.vital_screen(base,55,80,36.8,{}))[0])

    def test_temperature_integrity(self):
        from bloodmap_vital_p0 import vital_screen
        from emergency_engine import assess
        from antipyretic_guard import temperature_guidance
        from clinical_integration import assess_patient, severity_of, persistent_safety_lock
        from types import SimpleNamespace
        from unittest.mock import patch
        v = dict(sbp=115,dbp=75,spo2=99,rr=18,crt=1.5,avpu='A',oxygen='실내공기')
        for t in (3.65,3.68,365,368,46,-1,'abc'):
            r = vital_screen(v,55,80,t,{})
            self.assertEqual(r['severity'],1)
            self.assertIn('temp',r['missing'])
            self.assertEqual(assess({'ANC':100},t,{},True),[])
            self.assertEqual(vital_screen(dict(v,spo2=85),55,80,t,{})['severity'],3)
        for t,n in [(28,3),(34,2),(36.5,0),(36.9,0),(37.5,0),(40,2)]:
            self.assertEqual(vital_screen(v,55,80,t,{})['severity'],n)
        self.assertIn('고려 가능',temperature_guidance(37.5))
        self.assertNotIn('고려 가능',temperature_guidance(37.49))
        self.assertTrue(assess({'ANC':100},38,{},True))
        state = {'vital_'+k:x for k,x in v.items()}
        labs = {'K':4,'Na':140,'Ca':9.5,'iCa':1.2,'ANC':3000,'Glu':90,'Hb':13,'PLT':200}
        with patch('renal_guard.confirmed_age',return_value=55):
            for t in (3.65,365):
                level, reasons, _ = assess_patient(labs,t,80,{'pain_score':0},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
                self.assertLess(severity_of(level),2)
                persistent_safety_lock(state,lambda k:k,level,reasons,labs,t,80,{'pain_score':0})
                self.assertNotIn('persistent_safety_lock_v1',state)
            level, _, _ = assess_patient(dict(labs,K=6.5),3.65,80,{},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
            self.assertEqual(severity_of(level),3)

    def test_fever(self):
        from clinical_integration import fever_context
        for anc,temp,history,expected in [(120,36.8,True,True),(120,36.8,False,False),(120,38,False,True),(500,36.8,True,False)]:
            with self.subTest(anc=anc,temp=temp,history=history):
                fn,notes=fever_context({'ANC':anc},temp,history,True)
                self.assertEqual(fn,expected)
                if history and expected: self.assertTrue(any('ANC<500' in n for n in notes))

    def test_coagulation(self):
        from emergency_engine import coagulation_screen
        special=dict(inr=2.4,aptt=75,fib=65,dd=15,pt=28,control=12,uln=.5,unit='FEU',category='strong',context=True,lactate=8.5)
        flags,score=coagulation_screen({'PLT':7},special)
        self.assertEqual(score,8)
        for marker in ('DIC','ISTH','Lactate'): self.assertTrue(any(marker in f for f in flags))
        self.assertIsNone(coagulation_screen({'PLT':7},dict(special,control=None))[1])
        self.assertIsNone(coagulation_screen({},special)[1])
        self.assertEqual(coagulation_screen({'PLT':200},dict(special,inr=1,aptt=30,fib=300,dd=.3,pt=12,category='none',lactate=1)),([],0))

    def test_metabolic(self):
        from clinical_integration import critical_electrolytes,glucose_risk_screen,tls_risk_screen,platelet_risk_screen
        for k,expected in [(5.49,0),(5.5,1),(5.51,1),(5.9,1),(5.99,1),(6,2),(6.01,2),(6.49,2),(6.5,3),(6.51,3)]:
            with self.subTest(k=k): self.assertEqual(critical_electrolytes({'K':k})[0],expected)
        self.assertEqual(critical_electrolytes({'K':6.1},3,True)[0],3)
        self.assertEqual(glucose_risk_screen({'Glu':58},{},'V')[0],3)
        self.assertEqual(glucose_risk_screen({'Glu':70},{},'A')[0],0)
        self.assertEqual(tls_risk_screen({'K':6.4,'UA':12.8},12)[0],2)
        self.assertEqual(platelet_risk_screen({'PLT':8},8,'×10³/µL')[0],2)

    def test_renal_age(self):
        from renal_guard import parse_age,confirmed_age,evaluate,egfr
        self.assertEqual(parse_age(0,'일'),0)
        self.assertIsNone(parse_age('', '일'))
        self.assertIsNone(parse_age(1.5,'개월'))
        self.assertAlmostEqual(parse_age(2,'개월'),2/12)
        self.assertIsNone(confirmed_age({'age_entry_saved':'','age_unit_saved':'세','age_years':8},lambda k:k))
        self.assertAlmostEqual(egfr(8,.5,height=125),103.25)
        p=dict(weight=32,height=138,baseline_weight=30,baseline_cr=.5,cr_hours=48,urine=80,urine_hours=24,age_confirm=True,same_interval=True,stable=True)
        r=evaluate(p,10,2.5)
        self.assertEqual(r['AKI_stage'],3)
        self.assertEqual(r['AKI_urine_stage'],3)
        self.assertIsNone(r['eGFR'])
        self.assertAlmostEqual(r['BSA_m2'],math.sqrt(32*138/3600))
        self.assertAlmostEqual(r['urine_ml_kg_h'],80/32/24)

    def test_action_priority_phase2(self):
        from safety_precision import action_priority, symptom_summary, crp_held_text
        from clinical_integration import LABELS
        raw = ['통증 안전 경보: 지속 또는 악화되는 통증: 오늘 중 치료팀 상담·재평가', '복통: 치료팀에 신속히 문의; 위치 확인', '자가 교정 금지', '이전 평가 기록: 오늘 중 치료팀 상담·재평가']
        self.assertEqual(action_priority(LABELS[1], raw), raw)
        out = action_priority(LABELS[2], raw)
        self.assertIn('즉시', out[0]); self.assertNotIn('오늘 중', out[1]); self.assertIn('복통', out[2]); self.assertIn(raw[2], out); self.assertIn(raw[3], out)
        self.assertEqual(action_priority(LABELS[2], out), out)
        self.assertIn('119', action_priority(LABELS[3], raw)[0])
        self.assertEqual(symptom_summary([],5,'복부'),'복통 (통증 문진)')
        self.assertEqual(symptom_summary(['복통'],5,'복부'),'복통')
        self.assertNotIn('복통',symptom_summary([],0,'복부'))
        self.assertNotIn('복통',symptom_summary([],None,'복부'))
        self.assertIn('2.1',crp_held_text('2.1','미확인'))
        self.assertIn('0',crp_held_text('0','미확인'))
        self.assertIsNone(crp_held_text('2.1','mg/dL'))
        self.assertIsNone(crp_held_text('bad','미확인'))

    def test_reason_priority_phase3a(self):
        from safety_precision import action_priority
        from clinical_integration import LABELS, plain_reasons
        raw = ['CRP: 원본 수치 2.1 (단위 미확인) — 해석 보류; 임상 판정 제외', '핵심 검사 미평가/미확인: Na — 정상 여부 확정 불가', 'SpO₂ <90%: 중증 저산소혈증 위험', '미평가/미확인: 소아 혈압 95백분위 참고치', '현재 독립 평가: LEVEL 3', 'Safety Lock: LEVEL 3 응급 경보 유지', '자가 교정 금지', '이전 평가 기록: SpO₂ <90%']
        before = raw.copy()
        out = action_priority(LABELS[3], raw)
        self.assertEqual(raw, before)
        self.assertEqual(out[1], raw[2])
        self.assertEqual(set(out[1:]), set(raw[:5] + [raw[5].replace("LEVEL 3", "1등급")] + raw[6:]))
        self.assertEqual(out[-1], raw[-1])
        self.assertEqual(action_priority(LABELS[3], out), out)
        self.assertEqual(action_priority(LABELS[3], plain_reasons(out))[1], raw[2])
        self.assertEqual(action_priority(LABELS[1], raw), out)
        self.assertIn('자가 교정 금지', out)

    def test_location_action_phase3b(self):
        from safety_precision import action_priority, location_action, LOCATION_OPTIONS
        from clinical_integration import LABELS
        unknown, outside, inside = LOCATION_OPTIONS
        for n in range(4):
            for loc in (*LOCATION_OPTIONS, None):
                self.assertEqual(location_action(n, loc), location_action(LABELS[n], loc))
                self.assertEqual(action_priority(n, [], loc, show_low=True), action_priority(LABELS[n], [], loc, show_low=True))
        self.assertIn('지금 바로 응급실', location_action(LABELS[2], outside))
        self.assertIn('가까운 병·의원', location_action(LABELS[1], outside))
        self.assertIn('즉시 119', location_action(LABELS[3], outside))
        self.assertNotIn('119', location_action(LABELS[3], inside))
        self.assertIn('의료진', location_action(LABELS[2], inside))
        self.assertIn('병원 밖', location_action(LABELS[2], unknown))
        self.assertEqual(location_action(LABELS[3], None), location_action(LABELS[3], unknown))
        raw = ['CRP: 원본 수치 2.1', 'SpO₂ <90%: 중증 저산소혈증 위험', 'Safety Lock: LEVEL 3 응급 경보 유지', '즉시 의료진 연락 및 응급 평가; 심한 증상 또는 이동 곤란 시 119']
        for n in (1,2,3):
            for loc in (*LOCATION_OPTIONS, None):
                out = action_priority(LABELS[n], raw, loc, show_low=True)
                self.assertEqual(out[0], '최종 행동 지침: ' + location_action(LABELS[3], loc))
                self.assertEqual(out, action_priority(LABELS[n], out, loc, show_low=True))
                self.assertIn(raw[1], out)
                self.assertIn(raw[2].replace("LEVEL 3", "1등급"), out)
                self.assertEqual(sum(r.startswith('최종 행동 지침:') for r in out), 1)
        old = action_priority(LABELS[3], raw, outside)
        self.assertIn('의료진을 호출', action_priority(LABELS[3], old, inside)[0])
        self.assertNotIn('119', action_priority(LABELS[3], old, inside)[0])

    def test_calcium_validation_contract(self):
        from data_integrity_guard import calcium_normalize, calcium_pair_status
        from patient_summary import summarize
        self.assertAlmostEqual(calcium_normalize(1.18,'mmol/L',analyte='Ca')['value'],4.729204)
        self.assertAlmostEqual(calcium_normalize(5.5,'mg/dL',analyte='iCa')['value'],5.5/4.0078)
        self.assertEqual(calcium_normalize(2.36,'mEq/L',analyte='iCa')['value'],1.18)
        self.assertEqual(calcium_normalize(5.5,None,analyte='iCa')['status'],'HOLD_UNIT')
        for raw in (True, -1, 'NaN', 'Inf', '<5'):
            self.assertEqual(calcium_normalize(raw,'mg/dL',analyte='Ca')['status'],'INVALID')
        self.assertEqual(calcium_normalize(0,'mg/dL',analyte='Ca')['value'],0)
        self.assertEqual(calcium_normalize(None,'mg/dL',analyte='Ca')['status'],'MISSING')
        self.assertEqual(calcium_pair_status(8.7,3),'POSSIBLE_DISCORDANCE')
        self.assertEqual(calcium_pair_status(8.7,3,comparable=True),'DISCORDANCE_CANDIDATE')
        self.assertEqual(calcium_pair_status(8.7,3,comparable=False),'NOT_COMPARABLE')
        self.assertEqual(calcium_pair_status(9.1,1.18),'NO_EXCESS_DETECTED')
        self.assertEqual(calcium_pair_status(4.0078,1),'NO_EXCESS_DETECTED')
        self.assertEqual(calcium_pair_status(6.5,None),'MISSING')
        self.assertEqual(summarize({}, {'Ca':0}, ['Ca'], lambda *_:'')['판정 보류'], ['Ca'])

    def test_beta_calcium_and_independent_floor(self):
        from safety_precision import calcium_held_text
        from data_integrity_guard import calcium_normalize
        from clinical_integration import assess_patient, severity_of
        from types import SimpleNamespace
        self.assertIn('5.5', calcium_held_text('5.5','미확인','iCa'))
        self.assertIsNone(calcium_held_text('5.5','mg/dL','iCa'))
        for raw, unit in [('6.5','mg/dL'), ('1.6','mmol/L'), ('3.2','mEq/L')]:
            ca = calcium_normalize(raw,unit,analyte='Ca')['value']
            level, _, _ = assess_patient({'Ca':ca},None,None,{},st=SimpleNamespace(session_state={'age_years':35}),wkey=lambda k:k,get_weights=lambda:{})
            self.assertGreaterEqual(severity_of(level),2)
        for raw in (None,'', '5.5'):
            ca = calcium_normalize(raw,'미확인',analyte='Ca')['value']
            level, _, _ = assess_patient({'Ca':ca,'K':6.5},None,None,{},st=SimpleNamespace(session_state={'age_years':35}),wkey=lambda k:k,get_weights=lambda:{})
            self.assertEqual(severity_of(level),3)

    def test_rc2_report_advisories(self):
        from clinical_integration import assess_patient, severity_of, plain_reasons
        from safety_precision import action_priority, independent_reason, oncology_action_context, display_triage
        from types import SimpleNamespace
        state = dict(age_years=45, vital_sbp=140, vital_dbp=90, vital_spo2=97, vital_rr=23, vital_crt=2.5, vital_avpu='A', vital_oxygen='실내공기')
        def evaluate(labs, temp, state):
            return assess_patient(labs,temp,80,{'pain_score':4},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
        level, reasons, _ = evaluate({},37.5,state)
        self.assertEqual(severity_of(level),1)
        self.assertTrue(any(r.startswith('복합 활력징후 재평가:') for r in reasons))
        self.assertTrue(any(r.startswith('체온 37.5~37.9℃:') for r in reasons))
        for temp in (37.49,38,365,None):
            _, notes, _ = evaluate({},temp,state)
            self.assertFalse(any(r.startswith('체온 37.5~37.9℃:') for r in notes))
        for change in ({'age_years':12},{'age_years':None},{'vital_rr':18},{'vital_crt':None}):
            _, notes, _ = evaluate({},37.5,dict(state,**change))
            self.assertFalse(any(r.startswith('복합 활력징후 재평가:') for r in notes))
        self.assertEqual(severity_of(evaluate({'K':6.5},37.5,state)[0]),3)
        for n in range(4):
            notes = independent_reason(['현재 독립 평가: LEVEL 3 (기존 잠금 적용 전)'],n)
            out = action_priority(n,plain_reasons(notes),show_low=True,oncology=False)
            self.assertEqual(sum(r.startswith('현재 독립 평가:') for r in out),1)
            self.assertIn(f'현재 독립 평가: {display_triage(n)} (기존 잠금 적용 전)',out)
        self.assertFalse(oncology_action_context(state,lambda k:k))
        self.assertTrue(oncology_action_context(dict(state,chemo_keys=['MTX']),lambda k:k))
        self.assertIn('가까운 병·의원에 상담',action_priority(1,[],show_low=True,oncology=False)[0])
        self.assertIn('치료팀에 상담',action_priority(1,[],show_low=True,oncology=True)[0])

    def test_rc3_unknown_age_vital_guard(self):
        from bloodmap_vital_p0 import vital_screen
        from clinical_integration import assess_patient, severity_of
        from types import SimpleNamespace
        v = dict(adult_mode=True, sbp=160, dbp=120, rr=23, spo2=99, avpu='A', oxygen='실내공기')
        def screen(**changes):
            return vital_screen(dict(v, **changes), None, 120, 37.5, {})
        result = screen()
        self.assertEqual(result['severity'], 2)
        self.assertAlmostEqual(result['map'], 133.3333333)
        self.assertIn('확인된 연령', result['missing'])
        for text in ('현저한 혈압 상승', '빈맥 가능', '빈호흡 가능', '복합 활력징후 이상'):
            self.assertTrue(any(text in n for n in result['notes']), text)
        for changes, expected in [({'dbp':119},1), ({'sbp':180,'dbp':80},2), ({'sbp':None},2), ({'dbp':None,'sbp':180},2), ({'adult_mode':False},0), ({'spo2':85},3), ({'dbp':170},1)]:
            self.assertEqual(screen(**changes)['severity'],expected,changes)
        self.assertEqual(vital_screen(v, None, 120, 37.5, {'chest_pain':True})['severity'],3)
        self.assertFalse(any('성인 모드 조건부' in n for n in vital_screen(v, 12, 120, 37.5, {})['notes']))
        state = dict(age_years=None,is_peds=False,vital_sbp=160,vital_dbp=120,vital_rr=23,vital_spo2=99,vital_avpu='A',vital_oxygen='실내공기')
        for labs, expected in [({},2), ({'K':6.5},3)]:
            level, notes, _ = assess_patient(labs,37.5,120,{'pain_score':3},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
            self.assertEqual(severity_of(level),expected)
            self.assertTrue(any('현저한 혈압 상승' in n for n in notes))
            self.assertTrue(any('eGFR 산출 보류' in n for n in notes))

    def test_rc6_adult_bp_triage(self):
        from bloodmap_vital_p0 import vital_screen
        from emergency_engine import vital_screen as legacy
        from clinical_integration import assess_patient, severity_of
        from types import SimpleNamespace
        for age in (45, None):
            for sbp, dbp, expected in ((110,70,0),(120,70,0),(110,80,0),(120,80,0),(139,89,0),(140,89,1),(139,90,1),(160,119,1),(160,120,2),(160,121,2),(180,70,2)):
                v=dict(adult_mode=True,sbp=sbp,dbp=dbp,rr=18,crt=1.5,spo2=99,avpu='A',oxygen='실내공기')
                with self.subTest(age=age,sbp=sbp,dbp=dbp):
                    self.assertEqual(vital_screen(v,age,80,36.8,{})['severity'],expected)
                    if age is not None: self.assertEqual(legacy(v,age,80,36.8,{})['severity'],expected)
                    state=dict(age_years=age,is_peds=False,**{'vital_'+k:x for k,x in v.items() if k!='adult_mode'})
                    level,notes,_=assess_patient({},36.8,80,{},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
                    self.assertEqual(severity_of(level),expected,notes)
            v.update(sbp=120,dbp=70,spo2=85)
            self.assertEqual(vital_screen(v,age,80,36.8,{})['severity'],3)
            v.update(spo2=99,sbp=180)
            self.assertEqual(vital_screen(v,age,80,36.8,{'chest_pain':True})['severity'],3)
        self.assertGreaterEqual(vital_screen(dict(v,sbp=120,dbp=70),12,80,36.8,{})['severity'],1)

    def test_rc7_report_reproduction(self):
        from clinical_integration import assess_patient, severity_of, persistent_safety_lock
        from safety_precision import action_priority
        from types import SimpleNamespace
        key = lambda k:k
        for age in (None,45):
            for score in (0,1,2,3,4,6,7,10):
                state=dict(age_years=age,is_peds=False,vital_sbp=120,vital_dbp=70,vital_rr=18,vital_crt=1.5,vital_spo2=99,vital_avpu='A',vital_oxygen='실내공기')
                def run(symptoms, labs=None):
                    return assess_patient(labs or {},37.2,80,symptoms,st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
                sym={'pain_score':score}
                level,notes,_=run(sym)
                expected=0 if score<=3 else 1 if score<=6 else 2
                self.assertEqual(severity_of(level),expected,notes)
                self.assertFalse(any('수축기 혈압 상승' in n for n in notes))
                if score<=3:
                    self.assertFalse(any('최종 행동 지침:' in n for n in action_priority(level,notes,show_low=True)))
                if score==2:
                    self.assertGreaterEqual(severity_of(run(dict(sym,chest_pain=True))[0]),2)
                    self.assertGreaterEqual(severity_of(run(dict(sym,abdominal_pain=True),{'ANC':120})[0]),2)
                    state['vital_spo2']=85
                    high,why,_=run(sym)
                    self.assertEqual(severity_of(high),3)
                    persistent_safety_lock(state,key,high,why,{},37.2,80,sym)
                    state['vital_spo2']=99
                    low,why,_=run(sym)
                    self.assertEqual(severity_of(low),0)
                    self.assertEqual(severity_of(persistent_safety_lock(state,key,low,why,{},37.2,80,sym)[0]),3)

    def test_rc8_runtime_and_exact_report(self):
        import bloodmap_vital_p0 as v, clinical_integration as c
        from types import SimpleNamespace
        self.assertEqual(v.TRIAGE_RUNTIME_REVISION, "RC8")
        self.assertEqual(c.TRIAGE_RUNTIME_REVISION, "RC8")
        state={"guest#PIN:is_peds":False}
        key=lambda k:"guest#PIN:"+k
        for k,x in dict(sbp="120",dbp="70",rr="18",crt="1.5",spo2="99",avpu="A",oxygen="실내공기").items(): state[key("vital_"+k)]=x
        level,notes,_=c.assess_patient({},37.2,80,{"pain_score":2},st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
        self.assertEqual(c.severity_of(level),0,notes)
        self.assertFalse(any("수축기 혈압 상승" in n for n in notes))

    def test_rc9_shared_final_display(self):
        tree = ast.parse((ROOT / "app.py").read_text())
        blocks = [n for n in ast.walk(tree) if isinstance(n, ast.For) and "최종 응급도 · 1등급이 가장 위급" in ast.unparse(n)]
        self.assertEqual(len(blocks), 1)
        src = ast.unparse(blocks[0])
        self.assertIn("display_triage(level, reasons)", src)
        self.assertIn("_home_final_slot", src)
        self.assertIn("_vital_final_slot", src)
        self.assertIn("in reasons", src)
        self.assertIn("render_safety_lock_release(_route, _report_recheck)", src)
        self.assertNotIn("emergency_level(", src)
        self.assertNotIn("persistent_safety_lock(", src)

    def test_rc16_lock_action_floor(self):
        from safety_precision import action_priority, display_triage, LOCATION_OPTIONS
        self.assertEqual([display_triage(n)[0] for n in range(4)], ['5','4','2','1'])
        self.assertTrue(display_triage(1, ['병력·증상 통합: test']).startswith('3등급'))
        for old, new in [(2,2),(3,1)]:
            for loc in LOCATION_OPTIONS:
                for n in range(4):
                    out = action_priority(n, [f'Safety Lock: LEVEL {old} 응급 경보 유지'], loc, show_low=True)
                    self.assertIn('즉시' if loc == LOCATION_OPTIONS[2] else ('즉시' if old == 3 or n == 3 else '지금 바로'), out[0])
                    self.assertIn(f'Safety Lock: {new}등급 응급 경보 유지', out)
                    self.assertEqual(out, action_priority(n, out, loc, show_low=True))

    def test_weight_only_review(self):
        from clinical_integration import assess_patient
        from safety_precision import display_triage
        from types import SimpleNamespace
        for symptoms, grade in [({},3), ({"chest_pain":True},2), ({"confusion":True},1)]:
            level, notes, _ = assess_patient({"CRP":11},38.6,80,symptoms,
                st=SimpleNamespace(session_state={"age_years":35}), wkey=str,
                get_weights=lambda:{"w_temp_ge_38_5":2,"w_crp_ge10":1.5})
            self.assertTrue(display_triage(level,notes).startswith(f"{grade}등급"))

    def test_rc10_cause_specific_lock(self):
        from clinical_integration import assess_patient, persistent_safety_lock, release_persistent_safety_lock, severity_of
        from types import SimpleNamespace
        key=lambda k:k
        def make():
            return dict(is_peds=False,vital_sbp=120,vital_dbp=70,vital_rr=18,vital_spo2=85,vital_avpu='A',vital_oxygen='실내공기')
        def run(state, labs=None):
            sym={'pain_score':2}; labs=labs or {}
            level, notes, _=assess_patient(labs,37.2,80,sym,st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
            final, notes=persistent_safety_lock(state,key,level,notes,labs,37.2,80,sym)
            return severity_of(level),severity_of(final),notes
        def release(state, confirmed=True):
            return release_persistent_safety_lock(state,key,confirmed=confirmed,reason='clinician review')
        name='persistent_safety_lock_v1'
        state=make(); self.assertEqual(run(state)[:2],(3,3)); self.assertFalse(release(state))
        state['vital_spo2']=99; self.assertEqual(run(state)[:2],(0,3)); self.assertTrue(state[name]['ready'])
        self.assertFalse(release(state,False)); self.assertTrue(release(state)); self.assertEqual(run(state)[:2],(0,0))
        self.assertEqual(state['persistent_safety_lock_audit_v1'][0]['episodes'][0]['vitals']['spo2'],85)
        for change in ({'vital_spo2':None},{'vital_oxygen':'산소 공급 중'},{'vital_rr':None},{'is_peds':True}):
            state=make(); run(state); state['vital_spo2']=99; state.update(change); run(state); self.assertFalse(release(state),change)
        state=make(); state['vital_sbp']=50; state['vital_dbp']=30; state['vital_spo2']=99; run(state)
        state['vital_sbp']=120; state['vital_dbp']=70; state['vital_spo2']=85; run(state)
        state['vital_spo2']=99; _,_,notes=run(state)
        history=next(n for n in notes if n.startswith('이전 평가 기록'))
        self.assertIn('SpO₂ <90%',history); self.assertIn('수축기 혈압이 매우 낮습니다',history)
        self.assertFalse(release(state)); self.assertFalse(state[name]['isolated_hypoxemia'])
        state=make(); run(state,{'K':6.5}); state['vital_spo2']=99; run(state); self.assertFalse(release(state))
        state=make(); state[name]={'severity':3,'reasons':['legacy'],'required_labs':[]}; state['vital_spo2']=99; run(state); self.assertFalse(release(state))

    def test_rc102_missing_pain_exact_report(self):
        from clinical_integration import assess_patient, persistent_safety_lock, release_persistent_safety_lock, severity_of
        from types import SimpleNamespace
        key=lambda k:k
        name='persistent_safety_lock_v1'
        def make():
            return dict(is_peds=False,vital_sbp=120,vital_dbp=80,vital_rr=18,vital_spo2=85,vital_avpu='A',vital_oxygen='실내공기')
        def run(state, sym=None):
            sym={} if sym is None else sym
            level, notes, _=assess_patient({},37.6,80,sym,st=SimpleNamespace(session_state=state),wkey=key,get_weights=lambda:{})
            final, notes=persistent_safety_lock(state,key,level,notes,{},37.6,80,sym)
            return severity_of(level),severity_of(final),notes
        def release(state, confirmed=True, reason='clinician review'):
            return release_persistent_safety_lock(state,key,confirmed=confirmed,reason=reason)
        state=make(); self.assertEqual(run(state)[:2],(3,3)); self.assertTrue(state[name]['isolated_hypoxemia']); self.assertFalse(release(state))
        state['vital_spo2']=99; self.assertEqual(run(state)[:2],(0,3)); self.assertTrue(state[name]['ready']); self.assertIn('통증 정도',state[name]['release_optional_missing'])
        self.assertFalse(release(state,False)); self.assertFalse(release(state,reason='')); self.assertTrue(release(state)); self.assertEqual(run(state)[:2],(0,0))
        self.assertIn('통증 정도',state['persistent_safety_lock_audit_v1'][0]['release_optional_missing'])
        for bad in (-1,11,2.5,True,'bad',float('nan')):
            state=make(); run(state); state['vital_spo2']=99; run(state,{'pain_score':bad}); self.assertFalse(release(state),bad)
        for change in ({'vital_rr':None},{'vital_spo2':None},{'vital_oxygen':'산소 공급 중'},{'is_peds':True}):
            state=make(); run(state); state['vital_spo2']=99; state.update(change); run(state); self.assertFalse(release(state),change)
        state=make(); run(state,{'chest_pain':True}); state['vital_spo2']=99; run(state); self.assertFalse(release(state))
        state=make(); run(state); state['vital_spo2']=99; run(state,{'pain_score':7}); self.assertFalse(release(state))

    def test_antipyretic(self):
        from antipyretic_guard import review,interval_end
        self.assertIn('최소 간격 미충족',review(20,160,5,0,3,'APAP')[1])
        self.assertIn('최소 간격 미충족',review(20,100,5,0,5,'IBU')[1])
        self.assertIn('1회 검토 상한 초과',review(20,160,10,0,4,'APAP')[1])
        now=datetime(2026,1,1,12,tzinfo=timezone.utc)
        self.assertEqual(interval_end('IBU',now,now),now+timedelta(hours=6))
        with self.assertRaises(ValueError): interval_end('APAP',now+timedelta(hours=1),now)

    def test_graph_isolation(self):
        from graph_io import save,load
        with tempfile.TemporaryDirectory() as d:
            _,path=save('QA-only-A',df=[{'ANC':120}],base_dir=d)
            self.assertIsNotNone(path)
            self.assertEqual(load('QA-only-A',base_dir=d)[1],path)
            self.assertEqual(load('QA-only-B',base_dir=d),(None,None))
            self.assertIn('120',Path(path).read_text(encoding='utf-8-sig'))

if __name__ == '__main__':
    unittest.main(verbosity=2)
