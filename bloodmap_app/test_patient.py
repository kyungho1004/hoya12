"""Synthetic-only sandbox. Never writes patient state or storage."""
from copy import deepcopy
import hmac

BASE = dict(age=12, diagnosis='ALL', phase='유도', day=12, drugs=['Daunorubicin'], temp=36.8, hr=105,
    vitals=dict(sbp=105,dbp=65,spo2=98,rr=22,crt=2,oxygen='실내공기',avpu='A',fever_history=False),
    labs=dict(WBC=0.8,Hb=7.2,PLT=25,ANC=180,Ca=9.1,P=4.2,Na=138,K=4.1,Alb=3.8,Glu=95,**{'T.P':6.4,'T.B':0.8},AST=32,ALT=35,CRP=2.1,Cr=0.6,BUN=15,UA=4.2,LDH=280,iCa=1.18,Mg=1.9,Cl=103,HCO3=24),
    renal=dict(weight=38,height=150,baseline_weight=38,sex='male',age_confirm=True,baseline_cr=.6,cr_hours=48,urine=1200,urine_hours=24,stable=True,same_interval=True),special={},symptoms={},same_day=False)
CASES={'TEST092':'Daunorubicin 골수억제','TEST093':'Cisplatin 신독성','TEST094':'Methotrexate 신장·간 이상','TEST095':'복합 응급 FN/DIC/TLS','TEST096':'정상 검사 대조군','TEST097':'발열성 호중구감소','TEST098':'DIC','TEST099':'AKI','TEST100':'TLS'}
def authorized(password, secret):
    return isinstance(secret,str) and bool(secret.strip()) and isinstance(password,str) and hmac.compare_digest(password.encode(),secret.encode())
def fixture(case):
    if case not in CASES: raise ValueError('Unknown synthetic case')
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
    return p

def evaluate_case(p):
    from renal_guard import evaluate
    from emergency_engine import coagulation_screen, assess
    from bloodmap_vital_p0 import vital_screen
    from clinical_integration import fever_context, platelet_risk_screen, renal_risk_screen, glucose_risk_screen, tls_risk_screen, critical_electrolytes, LABELS
    from drug_db import ensure_onco_drug_db
    from drug_toxicity import assess as toxicity
    l=p['labs']; a=p['age']; s=p['symptoms']; v=p['vitals']; r=evaluate(p['renal'],a,l.get('Cr')); aki=r['AKI_stage']
    cf,score=coagulation_screen(l,p['special']); fn,fn_notes=fever_context(l,p['temp'],v.get('fever_history'),True)
    hard=assess(l,p['temp'],s,True)+cf+fn_notes
    vital=vital_screen(v,a,p['hr'],p['temp'],s,p['special'].get('lactate'),aki,any('DIC' in x for x in cf),fn)
    tls=tls_risk_screen(l,a,aki,p['same_day'])
    checks=[platelet_risk_screen(l,l.get('PLT'),'×10³/µL'),renal_risk_screen(l,a,s),glucose_risk_screen(l,s,v.get('avpu')),tls,critical_electrolytes(l,aki,tls[0]>=2)]
    severity=max([vital['severity'],2 if hard or l.get('ANC',9999)<500 else 0,2 if aki in (2,3) else 1 if aki==1 else 0]+[x[0] for x in checks])
    db={}; ensure_onco_drug_db(db)
    return dict(level=LABELS[severity],severity=severity,notes=list(dict.fromkeys(hard+vital['notes']+r['flags']+[n for _,ns in checks for n in ns])),renal=r,vital=vital,ISTH=score,toxicity=toxicity(p['drugs'],db,l,r))

def render(st):
    with st.sidebar.expander('관리자 전용 가상환자 실험실'):
        try: secret=st.secrets.get('ADMIN_PASS','')
        except Exception: secret=''
        password=st.text_input('실험실 관리자 비밀번호',type='password',key='__synthetic_admin_password')
        if not authorized(password,secret):
            st.session_state.pop('__synthetic_loaded',None)
            if password:
                st.warning('비밀번호 불일치 또는 관리자 설정 미확인')
            else:
                st.caption('관리자 비밀번호를 입력하세요.')
            return
        st.success('입력 확인 — 관리자 인증 완료')
        case=st.selectbox('가상환자 선택',list(CASES),format_func=lambda k:k+' — '+CASES[k],key='__synthetic_case')
        if st.button('가상환자 자동 불러오기',key='__synthetic_load'): st.session_state['__synthetic_loaded']=case
        if st.button('가상환자 지우기',key='__synthetic_clear'): st.session_state.pop('__synthetic_loaded',None)
        loaded=st.session_state.get('__synthetic_loaded')
    if not loaded: return
    p=fixture(loaded)
    st.subheader('🧪 가상환자 전용 실험실 — '+loaded)
    st.warning('합성 데이터 전용. 실제 환자 입력·보고서·QR·그래프·케어로그와 분리된 엔진 미리보기입니다. 전체 앱 UI 검증을 대체하지 않습니다.')
    with st.expander('자동 입력된 가상환자 데이터',expanded=True): st.json(p)
    result=evaluate_case(p)
    st.write('가상환자 엔진 선별 결과: '+result['level'])
    st.json(result)
