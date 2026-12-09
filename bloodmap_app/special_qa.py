"""Synthetic-only QA; expected values are independent fixtures, not clinical rules."""
import random
from types import SimpleNamespace

NORMAL = dict(inr=1.0, aptt=30, fib=300, dd=.25, pt=12, control=12, uln=.5, lactate=1.0, unit='FEU', category='none', context=True, reference_confirm=False)
EXAMPLES = {
 'HLH': dict(ferritin=12000, fib=90, ldh=900),
 '심근손상': dict(troponin=150, bnp=800, ntprobnp=3000),
 '용혈': dict(ldh=900, haptoglobin=8, retic=8, dat='positive'),
 '철결핍': dict(ferritin=5, iron=20, tibc=450, tsat=4.4),
 '사구체신염': dict(c3=40,c4=8,acr=500,urine_protein='2+',urine_blood='3+'),
 'DKA': dict(bhb=5,gas_type='동맥',gas_ph=7.18,pco2=22,gas_hco3=8,base_excess=-19,urine_ketone='3+'),
 '췌장염': dict(amylase=500,lipase=900),
 '횡문근융해': dict(ck=15000,ldh=900,urine_blood='3+'),
 '갑상선': dict(tsh=25,ft4=.4),
 '패혈증 의심': dict(pct=24,crp=210,lactate=5.8),
}
MODES = ['정상','정상 경계','Lactate 직전','Lactate 임계','Lactate 직후','DIC','복합','미입력','단위 미확인','잘못된 숫자','소아 정상','Severity Lock'] + list(EXAMPLES)

def generate(seed,index,mode=None):
    rng=random.Random(f'{seed}:{index}')
    mode=mode or MODES[index%len(MODES)]
    values=dict(NORMAL); values['lactate']=round(rng.uniform(.7,1.5),2)
    labs=dict(K=4.1,Na=138,Ca=9.2,iCa=1.2,ANC=3500,Glu=95,Hb=13,PLT=220,WBC=7,Alb=4,**{'T.P':7})
    age=8 if mode=='소아 정상' else 45
    expected=(0,0); score=0; check='level'
    if mode=='정상 경계': values.update(dd=.5, fib=150, inr=1.2)
    elif mode.startswith('Lactate'):
        values['lactate']={'Lactate 직전':3.99,'Lactate 임계':4,'Lactate 직후':4.01}[mode]; expected=(1,1) if mode.endswith('직전') else (2,3)
    elif mode in ('DIC','복합'):
        values.update(inr=2.4,aptt=68,fib=75,dd=18,pt=20,category='strong'); labs['PLT']=35; score=8; expected=(2,3)
        if mode=='복합': values.update(EXAMPLES['패혈증 의심'])
    elif mode=='미입력': values={}; score=None; check='missing'
    elif mode=='단위 미확인': values.update(unit='미확인',dd=18); score=None; check='unit'
    elif mode=='잘못된 숫자': values.update(inr='NaN',lactate='-1'); check='invalid'
    elif mode=='Severity Lock': labs['K']=6.8; expected=(3,3)
    elif mode in EXAMPLES:
        values.update(EXAMPLES[mode]); check='coverage'; expected=None
        if mode=='패혈증 의심': check='level'; expected=(2,3)
        if mode=='HLH': score=1
    return dict(seed=seed,index=index,mode=mode,values=values,labs=labs,age=age,expected=expected,score=score,check=check)

def evaluate(case):
    from special_tests import _key, GROUPS, critical_inputs, interpret
    from emergency_engine import coagulation_screen
    from clinical_integration import assess_patient,severity_of,persistent_safety_lock
    v=case['values']; age=case['age']; labs=dict(case['labs'])
    state={'key':'synthetic_qa','age_years':age,'p_triage_oncology':'아니오','vital_sbp':105 if age<18 else 115,'vital_dbp':65 if age<18 else 75,'vital_spo2':98,'vital_rr':20 if age<18 else 18,'vital_crt':1.5,'vital_avpu':'A','vital_oxygen':'실내공기'}
    state[_key(state,'coag_enabled')]=True
    for k,x in v.items(): state[_key(state,k)]=str(x) if k not in ('context','reference_confirm') else x
    for group,(_,fields) in GROUPS.items(): state[_key(state,group+'_enabled')]=any(k in v for k,_ in fields)
    lines=interpret(state,labs); flags,score=coagulation_screen(labs,critical_inputs(raw=True,state=state))
    hr=85 if age<18 else 80
    def assess():
        level,notes,_=assess_patient(labs,36.8,hr,{'pain_score':0},st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
        return level,notes
    level,notes=assess(); actual=severity_of(level); check=case['check']; issues=[]
    if score!=case['score']: issues.append(f'ISTH expected {case["score"]}, actual {score}')
    if check=='level' and not case['expected'][0]<=actual<=case['expected'][1]: issues.append('통합 Level 불일치')
    if check=='missing' and not any('계산 보류' in x for x in lines): issues.append('미입력 보류 누락')
    if check=='unit' and not any('단위 미확인' in x for x in lines): issues.append('단위 경고 누락')
    if check=='invalid' and sum('입력 오류' in x for x in lines)<2: issues.append('잘못된 입력 경고 누락')
    if case['mode']=='Severity Lock':
        persistent_safety_lock(state,lambda k:k,level,notes,labs,36.8,hr,{'pain_score':0})
        labs['K']=4.1; level2,notes2=assess()
        locked=persistent_safety_lock(state,lambda k:k,level2,notes2,labs,36.8,hr,{'pain_score':0})
        if severity_of(locked[0])!=3: issues.append('Severity Lock 하향')
        if actual!=3: issues.append('초기 응급 경보 누락')
    return dict(case,actual=actual,actual_score=score,status='FAIL' if issues else 'UNVERIFIED' if check=='coverage' else 'PASS',issues=issues,interpretation=lines,notes=notes)

def run_suite(seed=42,count=100,mode=None):
    results=[]
    for i in range(count):
        case=generate(seed,i,mode)
        try: results.append(evaluate(case))
        except Exception as exc: results.append(dict(case,status='ERROR',issues=[f'{type(exc).__name__}: {exc}']))
    return results

def render(st,key):
    import json
    with st.expander('🧪 특수검사 가상 환자 QA (실제 환자와 분리)'):
        st.caption('가상 검사값만 사용. 실제 입력·저장·보고서 변경 없음. 미검증은 합격이 아닙니다.')
        mode=st.selectbox('모델',['전체 순환']+MODES,key=key('qa_special_mode'))
        seed=st.number_input('Seed',min_value=0,max_value=2147483647,value=42,key=key('qa_special_seed'))
        count=st.selectbox('생성 수',[1,100,1000],index=1,key=key('qa_special_count'))
        if st.button('가상 환자 생성 및 검증',key=key('qa_special_run')):
            results=run_suite(seed,count,None if mode=='전체 순환' else mode)
            st.session_state[key('qa_special_results')]=results
        results=st.session_state.get(key('qa_special_results'),[])
        if results:
            st.write({s:sum(r['status']==s for r in results) for s in ('PASS','FAIL','UNVERIFIED','ERROR')})
            idx=st.selectbox('가상 환자 상세',range(len(results)),format_func=lambda i:f'{i+1}: {results[i]["mode"]} — {results[i]["status"]}',key=key('qa_special_detail'))
            st.json(results[idx]); st.download_button('QA 결과 JSON',json.dumps(results,ensure_ascii=False,indent=2),'special_qa.json',key=key('qa_special_download'))
