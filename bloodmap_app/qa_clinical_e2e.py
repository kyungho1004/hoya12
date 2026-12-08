"""BloodMap P0 independent policy QA, additive and non-production.
python qa_clinical_e2e.py               # offline real report function, no UI
python qa_clinical_e2e.py --apptest     # also actual Streamlit runtime/widget QA
Run in a disposable checkout, with production credentials/data NOT mounted.
AppTest is not browser automation. Expected levels are provisional BloodMap
policy assertions, not independent clinician adjudication or clinical validation.
"""
import ast
import copy
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
BASE_LABS = dict(WBC=6, Hb=13, PLT=220, ANC=3500, Na=138, K=4.1,
    Ca=9.1, iCa=1.18, P=4.2, Mg=1.9, Cl=103, HCO3=24, Glu=95,
    Cr=.6, BUN=15, UA=4.2, LDH=280, AST=32, ALT=35, Alb=3.8,
    CRP=2.1, **{'T.P':6.4,'T.B':.8})
BASE_FIELDS = dict(age_entry_saved='12', age_unit_saved='세', age_years=12,
    p1_age_confirm=True, p1_weight='38', p1_height='150', p1_sex='male',
    p1_baseline_weight='38', p1_baseline_cr='.6', p1_cr_hours='48',
    p1_urine='1200', p1_urine_hours='24', p1_stable=True, p1_same_interval=True,
    cur_temp='36.8', cur_hr='105', vital_sbp='105', vital_dbp='65',
    vital_spo2='98', vital_rr='22', vital_crt='2', vital_avpu='A',
    vital_oxygen='실내공기', vital_fever_history=False, p_triage_oncology='아니오',
    plt_input_unit_v1='×10³/µL')
# Independently enumerated expected outcomes: not calculated by tested engine.
# Tuple: case id, raw lab overrides, widget overrides, symptoms, exact policy level, reason marker.
CASES = (
    ('control', {}, {}, {}, 0, None),
    ('K-warning', {'K':5.5}, {}, {}, 1, '고칼륨혈증'),
    ('K-emergency', {'K':6}, {}, {}, 2, '고칼륨혈증'),
    ('K-critical', {'K':6.5}, {}, {}, 3, '고칼륨혈증'),
    ('Na-critical', {'Na':110}, {}, {}, 3, '나트륨'),
    ('ANC-low', {'ANC':499}, {}, {}, 2, '호중구'),
    ('FN-after-antipyretic', {'ANC':180}, {'vital_fever_history':True,'p_triage_oncology':'예'}, {}, 2, '발열'),
    ('PLT-per-uL', {'PLT':8000}, {'plt_input_unit_v1':'/µL'}, {}, 2, '혈소판'),
    ('PLT-unknown', {'PLT':8000}, {'plt_input_unit_v1':'미확인'}, {}, 2, '단위 미확인'),
    ('low-glucose-confusion', {'Glu':45}, {'vital_avpu':'V'}, {'confusion':True}, 3, '저혈당'),
    ('conflicting-WBC-ANC', {'WBC':1,'ANC':5000}, {}, {}, 1, 'ANC/WBC'),
    ('conflict-with-critical', {'WBC':1,'ANC':5000,'K':6.8}, {}, {}, 3, 'ANC/WBC'),
    ('missing-K', {'K':None}, {}, {}, 0, '핵심 검사 미평가'),
    ('invalid-K', {'K':'nan'}, {}, {}, 1, 'K'),
    ('shock', {}, {'vital_sbp':'65','vital_dbp':'35','vital_spo2':'85','vital_crt':'5'}, {}, 3, None),
    ('special-lactate', {}, {'stx_v2_coag_enabled':True,'stx_v2_lactate':'5.2'}, {}, 2, 'Lactate'),
)


def source_functions(state):
    """Execute only named production functions and constant assignments, no UI."""
    tree = ast.parse((ROOT/'app.py').read_bytes(), filename='app.py')
    names = {'wkey','_try_float','get_weights','normalize_platelet','emergency_level'}
    nodes = [n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name in names)
             or (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DEFAULT_WEIGHTS' for t in n.targets))]
    assert {n.name for n in nodes if isinstance(n,ast.FunctionDef)} == names, 'Production route changed; QA adapter needs review'
    env = dict(st=SimpleNamespace(session_state=state))
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'app.py','exec'),env)
    return env


def raw_case(lab_changes, fields, profile='QA#0001'):
    labs = dict(BASE_LABS, **lab_changes)
    widgets = dict(BASE_FIELDS, **fields)
    widgets.update({k: '' if v is None else str(v) for k,v in labs.items()})
    return labs, {'key':profile, **{profile+':'+k:v for k,v in widgets.items()}}


def assess(lab_changes, fields, symptoms, state=None):
    labs, initial = raw_case(lab_changes,fields)
    if state is None: state=initial
    else:
        prefix=state['key']+':'
        for k,v in initial.items():
            if k!='key': state[prefix+k.split(':',1)[1]]=v
    env=source_functions(state)
    key=env['wkey']
    raw=state[key('PLT')]
    labs['PLT'],err=env['normalize_platelet'](raw,state[key('plt_input_unit_v1')])
    # Same invalid-PLT policy as the widget path. Other raw errors are sanitized by emergency_level.
    state[key('lab_input_errors')]=[err] if raw and err else []
    level, notes, _ = env['emergency_level'](labs,state[key('cur_temp')],state[key('cur_hr')],symptoms)
    match=re.search(r'LEVEL\s+([0-3])\b',level)
    assert match, level
    return int(match.group(1)), notes


class OfflineClinicalQA(unittest.TestCase):
    def test_exact_policy_levels(self):
        for name,labs,fields,sym,expected,marker in CASES:
            with self.subTest(case=name):
                actual,notes=assess(labs,fields,sym)
                self.assertEqual(actual,expected,f'{name}: under-triage' if actual<expected else f'{name}: over-triage; {notes}')
                self.assertFalse(any('평가 오류' in n for n in notes),notes)
                if marker: self.assertTrue(any(marker in n for n in notes),notes)

    def test_blind_014(self):
        from test_patient import fixture, input_values, evaluate_case, BLIND_CONTEXT
        from onco_map import build_onco_map
        from drug_db import ensure_onco_drug_db, display_label
        from special_tests import critical_inputs
        p=fixture('BLIND-014'); db={}; ensure_onco_drug_db(db)
        fields, drugs=input_values('BLIND-014',build_onco_map(),db,display_label)
        profile='QA#BLIND014'
        state={'key':profile, **{profile+':'+k:v for k,v in fields.items()}}
        self.assertEqual(len(drugs),2)
        self.assertEqual(critical_inputs(state=state)['lactate'],2.3)
        self.assertEqual(state[profile+':stx_v2_pct'],'0.18')
        self.assertNotIn('pct',critical_inputs(state=state))  # not a critical-engine input
        env=source_functions(state)
        labs=dict(p['labs']); labs['PLT'],err=env['normalize_platelet'](fields['PLT'],fields['plt_input_unit_v1'])
        self.assertFalse(err)
        level,notes,_=env['emergency_level'](labs,fields['cur_temp'],fields['cur_hr'],p['symptoms'])
        actual=int(re.search(r'LEVEL\s+([0-3])\b',level).group(1))
        print('BLIND-014 production report:',level,notes)
        print('BLIND-014 synthetic:',evaluate_case(p)['severity'])
        self.assertGreaterEqual(actual,2)
        self.assertFalse(any('평가 오류' in n for n in notes),notes)
        self.assertTrue(any('호중구' in n for n in notes),notes)
        self.assertIn('맹장벽',BLIND_CONTEXT['BLIND-014']['imaging'])
        print('BLIND-014 imaging and abdominal symptoms: reference only; not integrated in report engine')

    def test_sequence(self):
        _,state=raw_case({}, {})
        for labs,fields,expected in [({}, {},0),({'ANC':780},{},1),
            ({'ANC':420},{'cur_temp':'38.5','p_triage_oncology':'예'},2),
            ({'ANC':180},{'cur_temp':'36.8','vital_fever_history':True,'p_triage_oncology':'예'},2),
            ({'ANC':180},{'vital_sbp':'65','vital_dbp':'35','vital_spo2':'85'},3),
            ({'K':6.8},{},3), ({},{},0)]:
            with self.subTest(labs=labs,fields=fields):
                self.assertEqual(assess(labs,fields,{},state)[0],expected)
        # Recovery above is a new fully replaced assessment, not a claim of patient recovery.

    def test_fail_closed(self):
        with patch('clinical_integration.integrate',side_effect=RuntimeError('QA injection')):
            for labs,expected in [({},2),({'K':6.8},3),({'Na':110},3)]:
                with self.subTest(labs=labs):
                    actual,notes=assess(labs,{}, {})
                    self.assertEqual(actual,expected,notes)
                    self.assertTrue(any('통합 평가 오류' in n for n in notes),notes)

    def test_independent_safety_contract(self):
        for labs, fields, sym, expected in [
            ({}, {'vital_spo2':'85'}, {'pain_score':0}, 3),
            ({'ANC':120}, {'cur_temp':'38.2'}, {'pain_score':0}, 2),
            ({}, {'pain_history_location':'가슴'}, {'pain_score':1}, 2),
            ({'ANC':120}, {'pain_history_location':'복부'}, {'pain_score':1}, 2),
        ]:
            with self.subTest(fields=fields):
                with patch('clinical_integration.integrate', return_value=('⚪ LEVEL 0', [])):
                    self.assertEqual(assess(labs,fields,sym)[0],expected)
        level, notes = assess({}, {}, {})
        self.assertEqual(level,0)
        self.assertTrue(any('통증 정도 미평가' in n for n in notes))
        self.assertFalse(any('통증 정도 미평가' in n for n in assess({}, {}, {'pain_score':0})[1]))
        self.assertTrue(any('통증 상세 문진 미확인' in n for n in assess({}, {}, {'pain_score':1})[1]))
        self.assertEqual(assess({}, {'pain_history_location':'가슴'}, {'pain_score':0})[0],0)

    def test_profile_isolation(self):
        from test_patient import clear
        from special_tests import critical_inputs
        state={'key':'QA#0001','QA#0001:K':'4.1','QA#0001:stx_v2_coag_enabled':False}
        saved=copy.deepcopy(state)
        fake='__synthetic_qa'
        state.update(key=fake,__synthetic_profile=fake,__synthetic_original='QA#0001',
                     __synthetic_snapshot={k:v for k,v in saved.items() if ':' in k})
        state.update({fake+':K':'6.8',fake+':stx_v2_coag_enabled':True,fake+':stx_v2_lactate':'5.2'})
        self.assertEqual(critical_inputs(raw=True,state=state)['lactate'],'5.2')
        clear(SimpleNamespace(session_state=state))
        self.assertEqual(state,saved)
        self.assertEqual(critical_inputs(raw=True,state=state),{})


def run_apptest():
    """Actual Streamlit widgets, rerun and rendered report; no network/browser."""
    from streamlit.testing.v1 import AppTest
    from streamlit import __version__
    print('Streamlit runtime:',__version__,flush=True)
    at=AppTest.from_file(str(ROOT/'app.py'),default_timeout=90)
    at.secrets['ADMIN_PASS']='qa-only-not-production'
    at.secrets['EMERGENCY_EXPERT_PASS']='qa-only-not-production'
    def rerun():
        at.run()
        assert not at.exception, [(e.message) for e in at.exception]
        errors=[str(e.value) for e in at.error]
        assert not any('UI 실행 중 오류' in x or '실험실 오류' in x or '평가 오류' in x for x in errors),errors
    def widget(kind,key):
        return getattr(at,kind)(key=key)
    def key(k): return at.session_state['key']+':'+k
    def code_values():
        # Code blocks may be UnknownElement in Streamlit AppTest versions.
        return [str(getattr(c.proto,'code_text',getattr(c.proto,'body',''))) for c in at.get('code')]
    def report(expected, marker=None, synthetic=False):
        codes=code_values()
        reports=[c for c in codes if c.startswith('# Bloodmap Report (Full)')]
        qr=[c for c in codes if ' | 응급도:' in c and not c.startswith('# Bloodmap Report')]
        assert len(reports)==1 and len(qr)==1,'Report/QR summary missing or duplicated'
        md,summary=reports[0],qr[0]
        assert re.search(r'^- 판정: .*?LEVEL '+str(expected)+r'\b',md,re.M),md[:1200]
        assert re.search(r'응급도: .*?LEVEL '+str(expected)+r'\b',summary),summary[-1200:]
        home=[str(e.value) for kind in ('error','warning','info') for e in getattr(at,kind)
              if str(e.value).startswith(('현재 상태:','응급도:'))]
        assert home and all(re.search(r'LEVEL '+str(expected)+r'\b',x) for x in home),home
        if marker: assert marker in md and marker in summary,marker
        assert ('가상환자 테스트 — 실제 진료 사용 금지' in md)==synthetic
        assert ('가상환자 테스트 — 실제 진료 사용 금지' in summary)==synthetic
        print('PASS UI report/home/QR summary LEVEL',expected,marker or '',flush=True)
    rerun()
    widget('text_input','user_key_raw').set_value('QA#1234'); rerun()
    widget('text_input',key('age_entry_v2_세')).set_value('12')
    for k,v in BASE_LABS.items(): widget('text_input',key(k)).set_value(str(v))
    for k in ('cur_temp','cur_hr','vital_sbp','vital_dbp','vital_spo2','vital_rr','vital_crt'):
        widget('text_input',key(k)).set_value(BASE_FIELDS[k])
    for k in ('vital_avpu','vital_oxygen','plt_input_unit_v1','p_triage_oncology'):
        widget('selectbox',key(k)).select(BASE_FIELDS[k])
    for k in ('p1_weight','p1_height','p1_baseline_weight','p1_baseline_cr','p1_cr_hours','p1_urine','p1_urine_hours'):
        widget('text_input',key(k)).set_value(BASE_FIELDS[k])
    widget('selectbox',key('p1_sex')).select('male')
    for k in ('p1_same_interval','p1_stable'): widget('checkbox',key(k)).set_value(True)
    rerun(); report(0)
    for k,expected in [('5.5',1),('6',2),('6.8',3),('4.1',0)]:
        widget('text_input',key('K')).set_value(k); rerun(); report(expected,'고칼륨혈증' if expected else None)
    widget('selectbox',key('plt_input_unit_v1')).select('/µL')
    widget('text_input',key('PLT')).set_value('8000'); rerun(); report(2,'혈소판')
    assert at.session_state[key('labs_dict')]['PLT']==8
    widget('text_input',key('PLT')).set_value('220000'); rerun(); report(0)
    widget('toggle',key('stx_v2_coag_enabled')).set_value(True); rerun()
    widget('text_input',key('stx_v2_lactate')).set_value('5.2'); rerun(); report(2,'Lactate')
    widget('toggle',key('stx_v2_coag_enabled')).set_value(False); rerun(); report(0)
    original=at.session_state['key']
    widget('checkbox','__synthetic_enabled_recovery_v1').set_value(True); rerun()
    widget('text_input','__synthetic_admin_password').set_value('wrong'); rerun()
    assert not any(b.key=='__synthetic_load' for b in at.button),'Unauthenticated load available'
    widget('text_input','__synthetic_admin_password').set_value('qa-only-not-production'); rerun()
    # V2 catalogue may change: choose first registered case without guessing its severity.
    select=next(s for s in at.selectbox if s.label=='가상환자 선택')
    assert len(select.options)==300, len(select.options)
    widget('button','__synthetic_load').click(); rerun()
    fake=at.session_state['key']; assert fake.startswith('__synthetic_') and fake!=original
    for action in ('g2_save','add_history_tab'):
        b=widget('button',key(action)); assert b.disabled,action
    for action in ('apap_log_ics','ibu_log_ics'):
        for b in at.button:
            if b.key==key(action): assert b.disabled,action
    assert any('가상환자 테스트 — 실제 진료 사용 금지' in c for c in code_values() if c.startswith('# Bloodmap Report'))
    widget('button','__synthetic_clear').click(); rerun()
    assert at.session_state['key']==original
    assert at.session_state[key('K')]=='4.1'
    assert not any(str(k).startswith(fake+':') for k in at.session_state.filtered_state)
    report(0)
    for _ in range(5): rerun(); report(0)


def isolated_apptest():
    # Run only on a copied checkout with private temporary data paths and no real secrets.
    # This relocates literal paths in QA copies only; it is not an OS security sandbox.
    with tempfile.TemporaryDirectory(prefix='bloodmap-qa-') as tmp:
        root=Path(tmp); src=root/'src'; src.mkdir(); data=root/'data'; data.mkdir()
        for p in ROOT.glob('*.py'):
            if p.name==Path(__file__).name:
                shutil.copy2(p,src/p.name); continue
            text=p.read_text(encoding='utf-8'); ast.parse(text,filename=str(p))
            # Replace original strings simultaneously, without replacing parts of new paths.
            mapping={'/mnt/data':str(data),'/mount/data':str(data),'/tmp':str(root/'tmp')}
            text=re.sub(r'/mnt/data|/mount/data|/tmp',lambda m:mapping[m.group()],text)
            ast.parse(text,filename=p.name); (src/p.name).write_text(text,encoding='utf-8')
        for name in ('tmp','home'): (root/name).mkdir()
        env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','SYSTEMROOT','WINDIR')}
        env.update(HOME=str(root/'home'),USERPROFILE=str(root/'home'),TMPDIR=str(root/'tmp'),
                   TEMP=str(root/'tmp'),TMP=str(root/'tmp'),BLOODMAP_DATA_DIR=str(data/'feedback'),
                   PYTHONNOUSERSITE='1',STREAMLIT_BROWSER_GATHER_USAGE_STATS='false')
        subprocess.run([sys.executable,str(src/Path(__file__).name),'--_apptest-child'],cwd=src,env=env,check=True,timeout=900)


def main():
    if sys.argv[1:]==['--_apptest-child']:
        run_apptest(); return 0
    if sys.argv[1:] not in ([],['--apptest']):
        print(__doc__); return 2
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')}
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(OfflineClinicalQA))
    status=0 if result.wasSuccessful() else 1
    if '--apptest' in sys.argv:
        try:
            import streamlit.testing.v1
        except ImportError:
            print('BLOCKED: Streamlit AppTest unavailable; UI NOT VERIFIED',file=sys.stderr); status=2 if status==0 else status
        else:
            try: isolated_apptest()
            except (subprocess.SubprocessError, OSError, AssertionError) as exc:
                print('FAIL/BLOCKED: AppTest:',exc,file=sys.stderr); status=1
    else: print('NOT RUN: Streamlit AppTest / real browser / clinical validation')
    after={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')}
    if before!=after: print('FAIL: source changed during QA',file=sys.stderr); return 1
    return status

if __name__=='__main__': raise SystemExit(main())
