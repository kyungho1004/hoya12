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
            self.assertEqual(d["age_entry_saved"],str(fixture(case).get("age_input",("세",fixture(case)["age"]))[1]))
            self.assertEqual(d["p1_weight"],str(fixture(case)["renal"]["weight"]))
            self.assertTrue(drugs)
    def test_production_neutropenia_floor(self):
        from clinical_integration import integrate, severity_of, neutropenia_risk_screen
        from types import SimpleNamespace
        from unittest.mock import patch
        for anc, expected in [(0,2),(180,2),(499,2),(500,1),(None,0),(-1,0)]:
            self.assertEqual(neutropenia_risk_screen({'ANC':anc})[0],expected)
        p=fixture('TEST092')
        state=SimpleNamespace(session_state={'PLT':'25','plt_input_unit_v1':'×10³/µL','p_triage_oncology':'예'})
        with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for base in (1,3):
                level, notes=integrate(f'LEVEL {base}',[],p['labs'],p['temp'],p['hr'],{},state,lambda k:k)
                self.assertEqual(severity_of(level),max(base,2))
                self.assertTrue(any('중증 호중구감소' in n for n in notes))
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
class ButtonRestoreQA(unittest.TestCase):
    def test_old_snapshot(self):
        from test_patient import clear, _ACTION_KEYS
        from types import SimpleNamespace
        original = 'real#1234'
        snapshot = {original+':'+k: False for k in _ACTION_KEYS}
        snapshot.update({original+':stx:chip:coag': True, original+':stx:fav:coag': False,
                         original+':ANC': '180', original+':vital_fever_history': True})
        state = {'__synthetic_profile':'synthetic', '__synthetic_original':original,
                 '__synthetic_snapshot':snapshot, 'synthetic:ANC':'50'}
        clear(SimpleNamespace(session_state=state))
        self.assertEqual(state[original+':ANC'], '180')
        self.assertIs(state[original+':vital_fever_history'], True)
        self.assertNotIn('synthetic:ANC', state)
        for k in snapshot:
            if k not in (original+':ANC', original+':vital_fever_history'):
                self.assertNotIn(k, state)
    def test_snapshot_filter(self):
        from test_patient import _restorable
        self.assertFalse(_restorable('real:btn_fb_save','real'))
        self.assertFalse(_restorable('real:stx:chip:coag','real'))
        self.assertTrue(_restorable('real:p1_stable','real'))
        self.assertFalse(_restorable('other:ANC','real'))

class ExpandedQA(unittest.TestCase):
    def test_expanded_boundaries(self):
        from synthetic_cases import EXTRA, ALL_EXTRA, check
        self.assertEqual(len(CASES),300)
        for case in ALL_EXTRA:
            with self.subTest(case=case):
                p=fixture(case)
                self.assertEqual(check(case,p),ALL_EXTRA[case][3])
    def test_production_integration(self):
        from synthetic_cases import EXTRA, ALL_EXTRA, check
        from clinical_integration import integrate, severity_of
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from unittest.mock import patch
        db={}; ensure_onco_drug_db(db)
        for case in ALL_EXTRA:
            with self.subTest(case=case):
                p=fixture(case); d,_=input_values(case,build_onco_map(),db,display_label)
                with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:p['special'])}):
                    level, notes=integrate('LEVEL 0',[],p['labs'],p['temp'],p['hr'],p['symptoms'],SimpleNamespace(session_state=d),lambda k:k)
                self.assertFalse(any('평가 오류:' in n for n in notes),notes)
                kind=ALL_EXTRA[case][2]; expected=ALL_EXTRA[case][3]
                floor=expected if kind in ('anc','plt','electrolyte','glucose','vital','tls','additional') else (2 if expected>=2 else expected) if kind=='aki' else 2 if kind=='fn' and expected else 2 if kind=='dic' and expected>=5 else 0
                self.assertGreaterEqual(severity_of(level),floor)
    def test_real_special_widget_route(self):
        from special_tests import critical_inputs
        from emergency_engine import coagulation_screen, number
        from clinical_integration import integrate, severity_of
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from synthetic_cases import ALL_EXTRA
        db={}; ensure_onco_drug_db(db)
        cases=['TEST095','TEST098','TEST096']+[c for c in ALL_EXTRA if fixture(c)['special']]
        for case in cases:
            with self.subTest(case=case):
                p=fixture(case); d,_=input_values(case,build_onco_map(),db,display_label)
                state={'key':'synthetic', **{'synthetic:'+k:v for k,v in d.items()}}
                wkey=lambda k:'synthetic:'+k
                actual=critical_inputs(raw=True,state=state)
                if p['special']:
                    for k,v in p['special'].items():
                        self.assertEqual(actual[k] if isinstance(v,(bool,str)) else number(actual[k]),v)
                    self.assertEqual(coagulation_screen(p['labs'],actual),coagulation_screen(p['labs'],p['special']))
                else: self.assertEqual(actual,{})
                level,notes=integrate('LEVEL 0',[],p['labs'],p['temp'],p['hr'],p['symptoms'],SimpleNamespace(session_state=state),wkey)
                self.assertFalse(any('평가 오류:' in n for n in notes),notes)
                flags,_=coagulation_screen(p['labs'],actual)
                for flag in flags: self.assertIn('Hard Stop: '+flag,notes)
                if flags: self.assertGreaterEqual(severity_of(level),2)
                state['key']='other'
                self.assertEqual(critical_inputs(raw=True,state=state),{})
                state['key']='synthetic'; state[wkey('stx_v2_coag_enabled')]=False
                self.assertEqual(critical_inputs(raw=True,state=state),{})
    def test_unique_and_isolated(self):
        import json
        from synthetic_cases import EXTRA
        self.assertEqual(len({json.dumps(fixture(k),sort_keys=True) for k in EXTRA}),len(EXTRA))
        for k in EXTRA:
            p=fixture(k); p['labs']['ANC']=-999
            self.assertNotEqual(fixture(k)['labs']['ANC'],-999)

class HypokalemiaQA(unittest.TestCase):
    def test_boundaries(self):
        from clinical_integration import critical_electrolytes
        for k, expected in [(None,0),('',0),(-1,0),(2.49,2),(2.5,2),(2.51,2),(2.79,2),(2.8,1),(2.81,1),(3,1),(3.49,1),(3.5,0),(3.51,0),(6,2),(6.5,3)]:
            with self.subTest(k=k):
                level, notes=critical_electrolytes({'K':k})
                self.assertEqual(level,expected)
                self.assertEqual(any('저칼륨혈증' in n for n in notes), expected>0 and isinstance(k,(int,float)) and k<3.5)
    def test_combined_electrolytes(self):
        from clinical_integration import critical_electrolytes
        self.assertEqual(critical_electrolytes({'K':3,'iCa':.8})[0],2)
        self.assertEqual(critical_electrolytes({'K':3,'Na':119})[0],2)
    def test_production_lock_and_recovery(self):
        from clinical_integration import integrate, severity_of
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from unittest.mock import patch
        db={}; ensure_onco_drug_db(db)
        p=fixture('TEST096'); d,_=input_values('TEST096',build_onco_map(),db,display_label)
        with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for k,base,expected in [(3,0,1),(3,2,2),(3,3,3),(2.49,0,2),(3.5,0,0)]:
                p['labs']['K']=k; d['K']=str(k)
                level,notes=integrate(f'LEVEL {base}',[],p['labs'],p['temp'],p['hr'],p['symptoms'],SimpleNamespace(session_state=d),lambda k:k)
                self.assertEqual(severity_of(level),expected,notes)
                self.assertEqual(any('저칼륨혈증' in n for n in notes),k<3.5)

class ElectrolyteSafetyQA(unittest.TestCase):
    def test_high_k_boundaries(self):
        from clinical_integration import critical_electrolytes, plain_reason
        for k, expected in [(5.49,0),(5.5,1),(5.51,1),(5.9,1),(5.99,1),(6,2),(6.01,2),(6.49,2),(6.5,3),(6.51,3)]:
            with self.subTest(k=k):
                level, notes = critical_electrolytes({'K':k})
                self.assertEqual(level,expected)
                if expected==1:
                    self.assertTrue(any('신속히 연락' in plain_reason(n) for n in notes))
    def test_na_banner_wording(self):
        from alerts import _calc_banners
        from clinical_integration import plain_reason, critical_electrolytes
        for na in (110,119.9,120,124.9,155.1,159.9,160,170):
            flags = _calc_banners({'Na':na})
            self.assertTrue(flags)
            for title, detail in flags:
                self.assertIn('자가 교정 금지',detail)
                self.assertIn('자가 교정 금지',plain_reason(title+': '+detail))
            for note in critical_electrolytes({'Na':na})[1]:
                self.assertIn('자가 교정 금지',note)
        for na in (125,138,155):
            self.assertFalse(_calc_banners({'Na':na}))
    def test_integrated_exact_and_lock(self):
        from clinical_integration import integrate, severity_of, plain_reason
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from unittest.mock import patch
        db={}; ensure_onco_drug_db(db)
        p=fixture('TEST096'); d,_=input_values('TEST096',build_onco_map(),db,display_label)
        with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for k,na,base,expected in [(5.49,138,0,0),(5.5,138,0,1),(5.99,138,0,1),(5.9,138,2,2),(5.9,138,3,3),(6,138,0,2),(6.5,138,0,3),(4.1,159.9,0,2),(4.1,120,0,2),(4.1,138,0,0)]:
                with self.subTest(k=k,na=na,base=base):
                    p['labs'].update(K=k,Na=na); d.update(K=str(k),Na=str(na))
                    level,notes=integrate(f'LEVEL {base}',[],p['labs'],p['temp'],p['hr'],p['symptoms'],SimpleNamespace(session_state=d),lambda k:k)
                    self.assertEqual(severity_of(level),expected,notes)
                    self.assertFalse(any('평가 오류:' in n for n in notes))
                    if na!=138:
                        self.assertTrue(any('자가 교정 금지' in plain_reason(n) for n in notes if '나트륨' in n))

class SodiumQA(unittest.TestCase):
    def test_sodium_boundaries_and_integration(self):
        from clinical_integration import critical_electrolytes, integrate, severity_of, plain_reason
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from unittest.mock import patch
        db={}; ensure_onco_drug_db(db)
        p=fixture('TEST096'); d,_=input_values('TEST096',build_onco_map(),db,display_label)
        with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for na,expected in [(75, 3), (109.9, 3), (110, 3), (110.1, 2), (119.9, 2), (120, 2), (124.9, 2), (125, 2), (129.9, 2), (130, 1), (130.1, 1), (134.9, 1), (135, 0), (135.1, 0), (138, 0), (144.9, 0), (145, 0), (145.1, 1), (147, 1), (149.9, 1), (150, 2), (150.1, 2), (155, 2), (155.1, 2), (159.9, 2), (160, 2), (169.9, 2), (170, 3), (170.1, 3)] + [(None,0),('',0),(-1,0)]:
                with self.subTest(na=na):
                    s,notes=critical_electrolytes({'Na':na})
                    self.assertEqual(s,expected)
                    if expected: self.assertTrue(any('자가 교정 금지' in plain_reason(n) for n in notes))
                    if na is None or na=='' or na==-1: continue
                    p['labs'].update(K=4.1,Na=na); d.update(K='4.1',Na=str(na))
                    for base in (0,2,3):
                        level,notes=integrate(f'LEVEL {base}',[],p['labs'],p['temp'],p['hr'],p['symptoms'],SimpleNamespace(session_state=d),lambda k:k)
                        self.assertEqual(severity_of(level),max(base,expected),notes)
                        self.assertFalse(any('평가 오류:' in n for n in notes))
                        if expected: self.assertTrue(any('자가 교정 금지' in plain_reason(n) for n in notes))
                        else: self.assertFalse(any('나트륨 이상' in n for n in notes))
        self.assertEqual(critical_electrolytes({'Na':147,'K':6.5})[0],3)
        self.assertEqual(critical_electrolytes({'Na':75,'K':3})[0],3)

class IonizedCalciumQA(unittest.TestCase):
    def test_boundaries_and_integration(self):
        from clinical_integration import critical_electrolytes, integrate, severity_of
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from unittest.mock import patch
        db={}; ensure_onco_drug_db(db)
        p=fixture('TEST096'); d,_=input_values('TEST096',build_onco_map(),db,display_label)
        with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for ica,expected in [(0.89, 2), (0.9, 1), (0.91, 1), (1.119, 1), (1.12, 0), (1.121, 0), (1.3, 0), (1.319, 0), (1.32, 0), (1.321, 1), (1.59, 1), (1.599, 1), (1.6, 2), (1.601, 2)] + [(1.18,0)]:
                with self.subTest(ica=ica):
                    self.assertEqual(critical_electrolytes({'iCa':ica})[0],expected)
                    p['labs']['iCa']=ica; d['iCa']=str(ica)
                    for base in (0,2,3):
                        level,notes=integrate(f'LEVEL {base}',[],p['labs'],p['temp'],p['hr'],p['symptoms'],SimpleNamespace(session_state=d),lambda k:k)
                        self.assertEqual(severity_of(level),max(base,expected),notes)
                        self.assertFalse(any('평가 오류:' in n for n in notes))
                        self.assertEqual(any('이온화 칼슘 이상 주의' in n for n in notes),expected==1)
        self.assertEqual(critical_electrolytes({'iCa':1.4,'K':6.5})[0],3)
        self.assertEqual(critical_electrolytes({'iCa':1.0,'Na':75})[0],3)

class FullElectrolyteQA(unittest.TestCase):
    def test_full_boundaries(self):
        from clinical_integration import critical_electrolytes, integrate, severity_of
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from types import SimpleNamespace
        from unittest.mock import patch
        db={}; ensure_onco_drug_db(db)
        bands={'Ca':(7,8.8,10.8,12.5),'Mg':(1.2,1.7,2.4,4.8),'P':(1,4,6.5,10),'Cl':(80,98,107,120),'HCO3':(10,22,29,40)}
        with patch.dict('sys.modules', {'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for key,(a,b,c,d) in bands.items():
                for value,expected in [(a-.01,2),(a,2),(a+.01,1),(b-.01,1),(b,0),(b+.01,0),(c-.01,0),(c,0),(c+.01,1),(d-.01,1),(d,2),(d+.01,2)]:
                    with self.subTest(key=key,value=value):
                        p=fixture('TEST096'); state,_=input_values('TEST096',build_onco_map(),db,display_label)
                        p['labs'][key]=value; state[key]=str(value)
                        self.assertEqual(critical_electrolytes({key:value},age=12)[0],expected)
                        for base in (0,2,3):
                            level,notes=integrate(f'LEVEL {base}',[],p['labs'],p['temp'],p['hr'],{},SimpleNamespace(session_state=state),lambda k:k)
                            self.assertEqual(severity_of(level),max(base,expected),notes)
                            self.assertFalse(any('평가 오류:' in n for n in notes))
                            if expected: self.assertTrue(any(key+' ' in n and '자가 교정 금지' in n for n in notes))
            for k,expected in [(2.79,2),(2.8,1),(2.81,1),(3.5,0)]:
                p=fixture('TEST096'); state,_=input_values('TEST096',build_onco_map(),db,display_label)
                p['labs']['K']=k; state['K']=str(k)
                level,notes=integrate('LEVEL 0',[],p['labs'],p['temp'],p['hr'],{},SimpleNamespace(session_state=state),lambda k:k)
                self.assertEqual(severity_of(level),expected,notes)
        for key in bands:
            for bad in (None,'',-1,'nan','inf',True):
                self.assertEqual(critical_electrolytes({key:bad},age=12)[0],0)
        self.assertEqual(critical_electrolytes({'Mg':.5,'K':6.5},age=12)[0],3)
        self.assertEqual(critical_electrolytes({'P':5},age=12)[0],0)
        self.assertEqual(critical_electrolytes({'P':5},age=40)[0],1)

class ClinicalSafety08QA(unittest.TestCase):
    def test_report_route_exact_levels(self):
        import ast
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from clinical_integration import severity_of, plain_reasons
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        db={}; ensure_onco_drug_db(db)
        d,_=input_values('TEST096',build_onco_map(),db,display_label)
        tree=ast.parse(Path(__file__).with_name('app.py').read_text())
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('emergency_level','_try_float')]
        env=dict(st=SimpleNamespace(session_state=d),wkey=lambda k:k,get_weights=lambda:{})
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'app.py','exec'),env)
        cases=[('Hb',3,2,'빈혈'),('Hb',6.99,2,'빈혈'),('Hb',7,1,'빈혈'),('Hb',8,1,'빈혈'),('Hb',11,0,None),('Glu',140,0,None),('Glu',140.1,1,'고혈당'),('Glu',249.9,1,'고혈당'),('Glu',250,2,'고혈당'),('Glu',600,2,'고혈당'),('ANC',499,2,'호중구'),('ANC',500,1,'호중구'),('ANC',999,1,'호중구'),('ANC',1000,1,'호중구'),('ANC',1499,1,'호중구'),('ANC',1500,0,None),('WBC',.1,2,'백혈구'),('WBC',200,2,'백혈구'),('PLT',1000,1,'혈소판 상승'),('AST',1000,2,'AST'),('ALT',1000,2,'ALT'),('T.B',20,2,'빌리루빈'),('Alb',1,1,'알부민'),('CRP',100,1,'염증수치'),('UA',15,1,'요산'),('LDH',5000,1,'LDH'),('K',6.8,3,'칼륨'),('iCa',1.59,1,'칼슘')]
        with patch.dict('sys.modules',{'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for key,value,expected,warning in cases:
                with self.subTest(key=key,value=value):
                    labs=fixture('TEST096')['labs']; labs[key]=value
                    level,notes,_=env['emergency_level'](labs,36.8,105,{})
                    self.assertEqual(severity_of(level),expected,notes)
                    if warning:
                        self.assertTrue(any(warning in n for n in notes),notes)
                        self.assertTrue(any(warning in n for n in plain_reasons(notes)),notes)
            level,notes,_=env['emergency_level'](fixture('TEST096')['labs'],36.8,105,{})
            self.assertEqual(severity_of(level),0)
    def test_failure_and_wording(self):
        from unittest.mock import patch
        from emergency_engine import enforce_electrolyte_floor
        from clinical_integration import severity_of, critical_electrolytes, plain_reasons
        for k,expected in [(4.1,2),(6,2),(6.8,3)]:
            with patch('clinical_integration.critical_electrolytes',side_effect=RuntimeError):
                level,notes=enforce_electrolyte_floor('LEVEL 0',[],{'K':k},12)
                self.assertEqual(severity_of(level),expected)
        for base in range(4):
            level,_=enforce_electrolyte_floor(f'LEVEL {base}',[],{'K':4.1},12)
            self.assertEqual(severity_of(level),base)
        self.assertTrue(any('자가 교정 금지' in n for n in plain_reasons(critical_electrolytes({'K':6.8})[1])))

class ResidualSafety09QA(unittest.TestCase):
    def test_reference_boundaries(self):
        from clinical_integration import additional_lab_screen
        for age, bands in [(12, {'Hb':(11,15),'Alb':(3.8,5.4),'T.P':(6,8)}),(40,{'Hb':(12,16),'Alb':(3.5,5),'T.P':(6.4,8.3)})]:
            for key,(lo,hi) in bands.items():
                for value,expected in [(lo-.01,1),(lo,0),(lo+.01,0),(hi-.01,0),(hi,0),(hi+.01,1)]:
                    with self.subTest(age=age,key=key,value=value):
                        self.assertEqual(additional_lab_screen({key:value},age)[0],expected)
    def test_actual_route_and_lock(self):
        import ast
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from clinical_integration import severity_of, integrate, plain_reasons
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        db={}; ensure_onco_drug_db(db)
        state,_=input_values('TEST096',build_onco_map(),db,display_label)
        st=SimpleNamespace(session_state=state)
        tree=ast.parse(Path(__file__).with_name('app.py').read_text())
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('emergency_level','_try_float')]
        env=dict(st=st,wkey=lambda k:k,get_weights=lambda:{})
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'app.py','exec'),env)
        cases=[('Hb',20,1,'혈색소 상승'),('Alb',7,1,'알부민 상승'),('T.P',2,1,'총단백'),('T.P',9,1,'총단백'),('LDH',999.9,0,None),('LDH',1000,1,'LDH'),('LDH',1000.1,1,'LDH'),('CRP',4.99,0,None),('CRP',5,0,None),('CRP',5.01,1,'염증수치')]
        with patch.dict('sys.modules',{'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for key,value,expected,warning in cases:
                with self.subTest(key=key,value=value):
                    labs=fixture('TEST096')['labs']; labs[key]=value
                    level,notes,_=env['emergency_level'](labs,36.8,105,{})
                    self.assertEqual(severity_of(level),expected,notes)
                    if warning: self.assertTrue(any(warning in n for n in plain_reasons(notes)),notes)
                    for base in range(4):
                        level,notes=integrate(f'LEVEL {base}',[],labs,36.8,105,{},st,lambda k:k)
                        self.assertEqual(severity_of(level),max(base,expected),notes)
                        self.assertFalse(any('평가 오류:' in n for n in notes))
            level,notes,_=env['emergency_level'](fixture('TEST096')['labs'],36.8,105,{})
            self.assertEqual(severity_of(level),0)

class DataIntegrity10QA(unittest.TestCase):
    def test_stale_engine_critical_floor(self):
        from unittest.mock import patch
        from emergency_engine import enforce_electrolyte_floor
        from clinical_integration import severity_of
        for labs in ({'K':6.5},{'Na':110},{'Na':170}):
            for base in range(4):
                with patch('clinical_integration.critical_electrolytes',return_value=(0,[])):
                    level,notes=enforce_electrolyte_floor(f'LEVEL {base}',[],labs,12)
                    self.assertEqual(severity_of(level),3)
                    self.assertTrue(any('독립 응급 안전장치' in n for n in notes))
    def test_integrity_and_missing(self):
        from clinical_integration import integrate,severity_of
        from types import SimpleNamespace
        from unittest.mock import patch
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db,display_label
        db={}; ensure_onco_drug_db(db)
        state,_=input_values('TEST096',build_onco_map(),db,display_label)
        with patch.dict('sys.modules',{'special_tests':SimpleNamespace(critical_inputs=lambda **kw:{})}):
            for changes,sym,expected,word in [({'ANC':100000},{},1,'ANC/WBC'),({'ANC':6000},{},0,None),({'K':None},{},0,'핵심 검사 미평가'),({'Alb':0},{},1,'Alb 0'),({}, {'hematuria':True},1,'혈뇨'),({}, {'swallowing_difficulty':True},1,'경구 섭취 금지'),({'ANC':100000,'K':6.8},{},3,'ANC/WBC')]:
                labs=fixture('TEST096')['labs']; labs.update(changes)
                level,notes=integrate('LEVEL 0',[],labs,36.8,105,sym,SimpleNamespace(session_state=state),lambda k:k)
                self.assertEqual(severity_of(level),expected,notes)
                if word: self.assertTrue(any(word in n for n in notes),notes)
    def test_temperature(self):
        from bloodmap_vital_p0 import vital_screen
        p=fixture('TEST096')
        for t,expected in [(39.99,0),(40,2),(45,2),(46,2)]:
            r=vital_screen(p['vitals'],12,105,t,{})
            self.assertEqual(r['severity'],expected,r)

class VitalSafety11QA(unittest.TestCase):
    def test_extreme_inputs_and_engine_parity(self):
        from bloodmap_vital_p0 import vital_screen
        from emergency_engine import vital_screen as legacy
        p=fixture('TEST096')
        for changes,hr,temp,expected in [({},105,19,3),({},105,20,3),({},351,36.8,3),({'rr':201},105,36.8,3),({'sbp':0},105,36.8,3),({'spo2':101},105,36.8,1),({},105,40,2),({},105,46,2),({},105,36.8,0)]:
            with self.subTest(changes=changes,hr=hr,temp=temp):
                v=dict(p['vitals'],**changes)
                r=vital_screen(v,12,hr,temp,{})
                self.assertEqual(r['severity'],expected,r)
                self.assertEqual(r,legacy(v,12,hr,temp,{}))
                if expected: self.assertTrue(r['notes'])

class VitalSafety12QA(unittest.TestCase):
    def test_invalid_pairs_and_extremes(self):
        from bloodmap_vital_p0 import vital_screen, merge_vital_level
        from emergency_engine import vital_screen as legacy
        from clinical_integration import severity_of
        p=fixture('TEST096')
        for changes,expected in [({'sbp':50,'dbp':65},3),({'sbp':89,'dbp':90},3),({'sbp':105,'dbp':105},1),({'sbp':351},3),({'dbp':251},3),({'crt':121},3),({'spo2':101},1),({},0)]:
            with self.subTest(changes=changes):
                v=dict(p['vitals'],**changes)
                r=vital_screen(v,12,105,36.8,{})
                self.assertEqual(r['severity'],expected,r)
                self.assertEqual(r,legacy(v,12,105,36.8,{}))
                if v['sbp']<=v['dbp'] and v['dbp']<=250:
                    self.assertIsNone(r['map'])
                    self.assertNotIn('sbp',r['values'])
                for base in range(4):
                    self.assertEqual(severity_of(merge_vital_level(f'LEVEL {base}',[],r)[0]),max(base,expected))
    def test_independent_symptoms(self):
        from bloodmap_vital_p0 import independent_triage
        from clinical_integration import severity_of
        p=fixture('TEST096')
        for sym,expected in [({'chest_pain':True},2),({'dyspnea':True},2),({'dyspnea':True,'confusion':True},3),({},0)]:
            level,notes,r=independent_triage(p['vitals'],12,105,36.8,sym)
            self.assertEqual(severity_of(level),expected,notes)
        level,notes,r=independent_triage(dict(p['vitals'],spo2=92),12,105,36.8,{'dyspnea':True})
        self.assertEqual(severity_of(level),3)

if __name__=='__main__': unittest.main(verbosity=2)
