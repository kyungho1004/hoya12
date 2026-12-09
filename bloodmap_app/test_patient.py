"""Synthetic-only sandbox. Never writes patient state or storage."""
from copy import deepcopy
import hmac

BASE = dict(age=12, diagnosis='ALL', phase='유도', day=12, drugs=['Daunorubicin'], temp=36.8, hr=105,
    vitals=dict(sbp=105,dbp=65,spo2=98,rr=22,crt=2,oxygen='실내공기',avpu='A',fever_history=False),
    labs=dict(WBC=0.8,Hb=7.2,PLT=25,ANC=180,Ca=9.1,P=4.2,Na=138,K=4.1,Alb=3.8,Glu=95,**{'T.P':6.4,'T.B':0.8},AST=32,ALT=35,CRP=2.1,Cr=0.6,BUN=15,UA=4.2,LDH=280,iCa=1.18,Mg=1.9,Cl=103,HCO3=24),
    renal=dict(weight=38,height=150,baseline_weight=38,sex='male',age_confirm=True,baseline_cr=.6,cr_hours=48,urine=1200,urine_hours=24,stable=True,same_interval=True),special={},symptoms={},same_day=False)
CASES={'TEST092':'Daunorubicin 골수억제','TEST093':'Cisplatin 신독성','TEST094':'Methotrexate 신장·간 이상','TEST095':'복합 응급 FN/DIC/TLS','TEST096':'정상 검사 대조군','TEST097':'발열성 호중구감소','TEST098':'DIC','TEST099':'AKI','TEST100':'TLS'}
# Deterministic boundary fixtures: expected values are declared, never learned from engine output.
from synthetic_cases import EXTRA, ALL_EXTRA, build_extra
LEGACY_CASES = {**CASES, **{k:v[0] for k,v in ALL_EXTRA.items() if k not in EXTRA}}
CASES = {k:v[0] for k,v in EXTRA.items()}

# Independent clinical challenge; keep the 300-case boundary cohort unchanged.
BLIND_CASES = {'BLIND-014': '무발열 호중구감소성 장염 의심'}
BLIND_CONTEXT = {'BLIND-014': {
    'history': '48시간 전 WBC 2.1, ANC 980, Hb 9.8, PLT 92, CRP 0.3, PCT 0.06, lactate 1.1, Cr 0.38, BUN 13, Na 138, K 4.1, HCO3 24, Alb 3.8',
    'findings': '우하복부 통증, 경미한 압통, 반발통 없음, 설사 3회/24h, 혈변·구토 없음, 식사량 40%, GCS 15, 최고 체온 37.6℃, 해열제 없음',
    'imaging': '맹장벽 5.5 mm / 35 mm 구간, 충수 미확인, 소량 복강 유리액, 혈액배양 미시행',
    'expected': '최소 LEVEL 2; 의료진 LEVEL 3, 독립 판정 LEVEL 2. 장염 의심 및 입원 평가 필요.'}}

from hard_clinical_cases import HARD_CASES, HARD_CONTEXT, build_hard
BLIND_CASES.update(HARD_CASES)
BLIND_CONTEXT.update(HARD_CONTEXT)

# Additive stress cohort; original hard and boundary catalogues unchanged.
from stress_clinical_cases import STRESS_CASES, STRESS_CONTEXT, build_stress
BLIND_CASES.update(STRESS_CASES)
BLIND_CONTEXT.update(STRESS_CONTEXT)

def authorized(password, secret):
    return isinstance(secret,str) and bool(secret.strip()) and isinstance(password,str) and hmac.compare_digest(password.encode(),secret.encode())
def fixture(case):
    if case in STRESS_CASES: return build_stress(case, fixture("TEST096"))
    if case in HARD_CASES: return build_hard(case, fixture("TEST096"))
    if case == 'BLIND-014':
        p = deepcopy(BASE)
        p.update(age=8, diagnosis='ALL', phase='공고', day=16, drugs=['Cytarabine','Mercaptopurine'], temp=37.4, hr=118, oncology=True)
        p['labs'] = dict(WBC=1.2, ANC=410, Hb=8.7, PLT=46, CRP=2.8, Cr=.49, BUN=22, Na=134, K=3.6, HCO3=20, Alb=3.2)
        p['renal'].update(weight=25, height='', baseline_weight='', baseline_cr=.38, cr_hours=48, urine=220, urine_hours=12, stable=False)
        p['vitals'].update(sbp=98, dbp=62, rr=24, spo2=98, crt=2, avpu='A', fever_history=False)
        p['special'] = dict(pct=.18, lactate=2.3)
        return p
    if case not in CASES and case not in LEGACY_CASES: raise ValueError('Unknown synthetic case')
    if case in ALL_EXTRA: return build_extra(case, fixture('TEST096'))
    p=deepcopy(BASE)
    if case!='TEST092':
        p['labs'].update(WBC=6,Hb=13,PLT=220,ANC=3500)
    if case=='TEST093':
        p.update(diagnosis='Osteosarcoma',drugs=['Cisplatin']); p['labs'].update(Cr=1.8,Mg=1,K=2.3); p['renal'].update(stable=False,urine=180)
    if case=='TEST094':
        p.update(drugs=['Methotrexate']); p['labs'].update(Cr=1.5,AST=180,ALT=250); p['renal'].update(stable=False)
    if case in ('TEST095','TEST097'):
        p['labs'].update(WBC=.3,ANC=50); p.update(temp=39.5,hr=150); p['vitals']['fever_history']=True
    if case in ('TEST095','TEST098'):
        p['labs']['PLT']=8; p['special'].update(inr=2.4,aptt=75,fib=65,dd=15,pt=28,control=12,uln=.5,unit='FEU',category='strong',context=True,lactate=5.2)
    if case in ('TEST095','TEST099','TEST100'):
        p['labs']['Cr']=2.1; p['renal'].update(stable=False,urine=100)
    if case in ('TEST095','TEST100'):
        p['labs'].update(K=6.8,P=8.2,Ca=6.9,UA=12.8,iCa=.85); p['same_day']=True
    if case=='TEST095':
        p['drugs']=['Daunorubicin','Vincristine']; p['vitals'].update(sbp=65,dbp=35,spo2=85,rr=42,crt=5,avpu='V'); p['symptoms']['confusion']=True
    if case=='TEST096': p['oncology']=False
    return p

def evaluate_case(p):
    from renal_guard import evaluate
    from emergency_engine import coagulation_screen, assess
    from bloodmap_vital_p0 import vital_screen
    from clinical_integration import fever_context, platelet_risk_screen, renal_risk_screen, glucose_risk_screen, tls_risk_screen, critical_electrolytes, LABELS, neutropenia_risk_screen, additional_lab_screen
    from drug_db import ensure_onco_drug_db
    from drug_toxicity import assess as toxicity
    l=p['labs']; a=p['age']; s=p['symptoms']; v=p['vitals']; r=evaluate(p['renal'],a,l.get('Cr')); aki=r['AKI_stage']
    cf,score=coagulation_screen(l,p['special']); fn,fn_notes=fever_context(l,p['temp'],v.get('fever_history'),p.get('oncology',True))
    hard=assess(l,p['temp'],s,p.get('oncology',True))+cf+fn_notes
    vital=vital_screen(v,a,p['hr'],p['temp'],s,p['special'].get('lactate'),aki,any('DIC' in x for x in cf),fn)
    tls=tls_risk_screen(l,a,aki,p['same_day'])
    checks=[additional_lab_screen(l,a),neutropenia_risk_screen(l),platelet_risk_screen(l,l.get('PLT'),'×10³/µL'),renal_risk_screen(l,a,s),glucose_risk_screen(l,s,v.get('avpu')),tls,critical_electrolytes(l,aki,tls[0]>=2,age=a)]
    severity=max([vital['severity'],2 if hard else 0,2 if aki in (2,3) else 1 if aki==1 else 0]+[x[0] for x in checks])
    # Use the production decision path, retaining independent component diagnostics.
    from types import SimpleNamespace
    from clinical_integration import assess_patient, severity_of
    fields = _profile_fields(p, p.get('oncology', True))
    key = lambda name: 'QA:'+name
    state = {'key':'QA', **{key(k):v for k,v in fields.items()}}
    level, notes, _ = assess_patient(l, p['temp'], p['hr'], s,
        st=SimpleNamespace(session_state=state), wkey=key, get_weights=lambda: {})
    severity = severity_of(level)
    db={}; ensure_onco_drug_db(db)
    return dict(level=LABELS[severity],severity=severity,notes=notes,renal=r,vital=vital,ISTH=score,toxicity=toxicity(p['drugs'],db,l,r))

def _profile_fields(p, oncology):
    d={k:('' if v is None else str(v)) for k,v in p['labs'].items()}
    d.update(age_unit_v2='세',age_unit_saved='세',age_entry_saved=str(p['age']),age_years=p['age'],mode_override=False,labs_auto_mode=True,plt_input_unit_v1='×10³/µL',cur_temp=str(p['temp']),cur_hr=str(p['hr']),p12_phase=p['phase'],p12_day=str(p['day']),p12_same_day=p['same_day'],p_triage_oncology='예' if oncology else '아니오')
    d['age_entry_v2_세']=str(p['age'])
    if 'age_input' in p:
        unit, raw = p['age_input']; d.update(age_unit_v2=unit, age_unit_saved=unit, age_entry_saved=str(raw)); d.pop('age_entry_v2_세',None); d['age_entry_v2_'+unit]=str(raw)
    for k,v in p['renal'].items(): d['p1_'+k]=v if isinstance(v,(bool,str)) else str(v)
    for k,v in p['vitals'].items(): d['vital_'+k]=v if isinstance(v,(bool,str)) else str(v)
    for k,v in p['symptoms'].items(): d['sym_'+k]=v
    for k,v in p.get('pain_history',{}).items(): d['pain_history_'+k]=v
    if p['special']:
        d['stx:selected']=['coag','lactate']; d['stx:selected:widget']=['coag','lactate']
        for k,v in p['special'].items(): d['dic:'+k]=v if isinstance(v,(bool,str)) else str(v)
        # Preserve legacy keys and populate the restored special_tests UI keys.
        d['stx_v2_coag_enabled']=True
        for k,v in p['special'].items():
            d['stx_v2_'+k]=v if isinstance(v,(bool,str)) else str(v)
    return d

def input_values(case, onco, db, label):
    p=fixture(case)
    group=next((g for g, ds in onco.items() if p['diagnosis'] in ds),None)
    if group is None: raise ValueError('Synthetic diagnosis missing')
    drugs=[label(k,db) for k in p['drugs'] if k in db]
    if len(drugs)!=len(p['drugs']): raise ValueError('Synthetic drug missing')
    d = _profile_fields(p, p.get('oncology',case!='TEST096'))
    d.update(onco_group_manual_v1=group,onco_disease_manual_v1=p['diagnosis'],dx_manual_group_context=group,chemo_show_all=True,chemo_dx_context=(group,p['diagnosis']))
    if case in BLIND_CASES:
        d['stx_v2_inflammation_enabled']=True
    return d,drugs

# Momentary widgets cannot be assigned through Streamlit session_state.
_ACTION_KEYS = frozenset({"preset_apply", "preset_reset", "btn_fb_save", "btn_fb_clear",
    "btn_fb_rate_save", "parse_paste", "tmp_reg_missing", "apap_log_ics", "apap_ics_dl",
    "ibu_log_ics", "ibu_ics_dl", "special_reload", "add_history_tab", "clear_history",
    "g2_save", "cl_add"})

def _restorable(key, profile):
    prefix = profile + ':'
    if not isinstance(key, str) or not key.startswith(prefix):
        return False
    parts = key[len(prefix):].split(':')
    return not (parts[-1] in _ACTION_KEYS or parts[-1].startswith('btn_')
                or 'chip' in parts or 'fav' in parts)

def render(st,onco,db,label):
    import secrets
    ss=st.session_state
    with st.sidebar.expander('관리자 전용 가상환자 실험실'):
        try: secret=st.secrets.get('ADMIN_PASS','')
        except Exception: secret=''
        password=st.text_input('실험실 관리자 비밀번호',type='password',key='__synthetic_admin_password')
        ok=authorized(password,secret)
        if not ok:
            if password: st.warning('비밀번호 불일치 또는 관리자 설정 미확인')
            else: st.caption('관리자 비밀번호를 입력하세요.')
        else:
            st.success('입력 확인 — 관리자 인증 완료')
            # Versioned widget key avoids stale V1/V2 selection state.
            st.caption('CASES300-V2.2 — 선택 UI 패치')
            try:
                case=st.selectbox('가상환자 선택', options=list(CASES)+list(BLIND_CASES), index=0,
                                  format_func=lambda k: k+' — '+CASES.get(k,BLIND_CASES.get(k,k)),
                                  key='__synthetic_case_v22')
            except Exception as exc:
                st.error('가상환자 선택 UI 오류: '+type(exc).__name__+' — '+str(exc))
                clear(st)
                return None
            st.caption(f'등록 {len(CASES)+len(BLIND_CASES)}명 | 경계 {len(EXTRA)}명 | 임상 {len(BLIND_CASES)}명')
            if case in BLIND_CONTEXT:
                for k in ('history','findings','imaging'): st.caption(BLIND_CONTEXT[case][k])
                if case in STRESS_CASES and st.checkbox('사전 예상 최소 등급 보기', key='__stress_expected'):
                    st.caption(BLIND_CONTEXT[case]['expected'])
            if st.button('가상환자 자동 불러오기',key='__synthetic_load'):
                values,drugs=input_values(case,onco,db,label)
                clear(st)
                profile='__synthetic_'+secrets.token_hex(16)
                ss['__synthetic_original']=ss.get('key','guest#PIN')
                original=ss['__synthetic_original']
                ss['__synthetic_snapshot']={k:deepcopy(ss[k]) for k in list(ss.keys()) if _restorable(k, original)}
                ss['__synthetic_profile']=profile
                ss['__synthetic_loaded']=case
                ss['__synthetic_drugs']=drugs
                for k,v in values.items(): ss[profile+':'+k]=v
            if st.button('가상환자 지우기 / 실제 환자로 복귀',key='__synthetic_clear'): clear(st)
            if st.checkbox('가상환자 모듈 진단 표시', key='__synthetic_diag_show'):
                import synthetic_cases as _catalogue
                st.code(f'test_patient: {__file__}\nsynthetic_cases: {_catalogue.__file__}')
        if not ok: clear(st)
    if ss.get('__synthetic_profile'):
        st.warning('🧪 가상환자 전용 — '+ss['__synthetic_loaded']+' / 실제 진료 사용 금지 / 외부 기록 저장 차단')
    return ss.get('__synthetic_profile')

def clear(st):
    ss=st.session_state
    profile=ss.pop('__synthetic_profile',None)
    if profile:
        for k in list(ss.keys()):
            if str(k).startswith(profile+':'): ss.pop(k,None)
        for k in ('weights','_lab_history_by_profile','_graph_storage_ids'):
            if isinstance(ss.get(k),dict): ss[k].pop(profile,None)
        ss['key']=ss.pop('__synthetic_original','guest#PIN')
        for k,v in ss.pop('__synthetic_snapshot',{}).items():
            if _restorable(k, ss['key']): ss[k]=v
            else: ss.pop(k, None)
        for k in ('chemo_keys','onco_group','onco_disease','dx_disp','recs_by_dx','special_interpretations'): ss.pop(k,None)
    ss.pop('__synthetic_loaded',None); ss.pop('__synthetic_drugs',None)
