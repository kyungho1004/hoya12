"""BloodMap special-test compatibility reconstruction; screening, not diagnosis."""
from emergency_engine import number, coagulation_screen, validate_coag_inputs

COAG = [('inr','INR'),('aptt','aPTT (초)'),('fib','Fibrinogen (mg/dL)'),('dd','D-dimer (mg/L)'),('pt','PT (초)'),('control','PT 대조 (초)'),('uln','D-dimer 검사실 상한 (mg/L)'),('lactate','Lactate (mmol/L)')]
GROUPS = {'inflammation':('염증·감염',[('pct','Procalcitonin (ng/mL)'),('crp','CRP (mg/L)'),('esr','ESR (mm/h)'),('ferritin','Ferritin (ng/mL)')]),'cardiac':('심장',[('troponin','Troponin (검사실 단위 확인)'),('bnp','BNP (pg/mL)'),('ntprobnp','NT-proBNP (pg/mL)')]),'hemolysis':('용혈·조직손상',[('ldh','LDH (U/L)'),('haptoglobin','Haptoglobin (mg/dL)')]),'urine':('소변검사',[('urine_protein','요단백 (검사 결과)'),('urine_blood','요잠혈 (검사 결과)'),('urine_wbc','요백혈구 (검사 결과)')])}
NOTES = {'pct':'감염 선별 보조; 단독으로 감염 배제 불가','crp':'염증 지표; 추세와 임상 증상 확인','esr':'비특이적 염증 지표','ferritin':'염증 및 철대사 지표; 단독 HLH 진단 불가','troponin':'검사법별 99백분위 및 연속 측정 확인; 흉통 시 즉시 평가','bnp':'연령·신기능 및 검사실 참고치 확인','ntprobnp':'연령·신기능 및 검사실 참고치 확인','ldh':'조직 손상·용혈 등 비특이적 지표','haptoglobin':'용혈 평가 보조; 간기능과 염증 고려','urine_protein':'지속 양성 시 정량검사 및 신기능 평가 고려','urine_blood':'현미경 검사와 증상 확인; 잠혈만으로 혈뇨 확정 불가','urine_wbc':'증상 및 배양 결과와 함께 평가'}

def _key(state, name):
    return f"{state.get('key','guest#PIN')}:stx_v2_{name}"

def critical_inputs(raw=False, *, state=None):
    if state is None:
        import streamlit as st
        state = st.session_state
    if not state.get(_key(state,'coag_enabled'),False):
        return {}
    result = {k:state.get(_key(state,k)) for k,_ in COAG}
    if not raw:
        result = {k:number(v) for k,v in result.items()}
    for k in ('unit','category','context','reference_confirm'):
        result[k] = state.get(_key(state,k))
    if result['unit'] not in ('FEU','DDU'):
        result['dd'] = result['uln'] = None
    return result

def interpret(state, labs=None):
    lines=[]
    critical=critical_inputs(raw=True,state=state)
    for k,label in COAG:
        value=state.get(_key(state,k)) if critical else None
        if value is None or not str(value).strip(): continue
        n=number(value)
        if n is None or (k in ('inr','aptt','pt','control','uln') and n==0):
            lines.append(f'입력 오류: {label} — 숫자 및 단위 확인')
        else: lines.append(f'검사값: {label} = {n:g} — 검사실 참고범위 확인')
    if critical:
        if critical['unit'] not in ('FEU','DDU') and state.get(_key(state,'dd')):
            lines.append('D-dimer 단위 미확인 — 응고 점수 계산 제외')
        _,errors=validate_coag_inputs(critical)
        flags,score=coagulation_screen(labs if isinstance(labs,dict) else {},critical)
        lines.extend(errors+flags)
        lines.append('ISTH 참고 점수: '+(str(score) if score is not None else '필수 입력 또는 임상 맥락 미확인 — 계산 보류'))
    for group,(_,fields) in GROUPS.items():
        if not state.get(_key(state,group+'_enabled'),False): continue
        for k,label in fields:
            value=state.get(_key(state,k))
            if value is None or not str(value).strip(): continue
            if group!='urine' and number(value) is None:
                lines.append(f'입력 오류: {label} — 숫자 확인'); continue
            lines.append(f'{label}: {value} — {NOTES[k]}')
    return lines

def special_tests_ui(st=None, ctx=None):
    if st is None:
        import streamlit as st
    state=st.session_state
    key=lambda name:_key(state,name)
    st.caption('검사실 단위와 참고범위를 확인하세요. 미입력은 정상으로 간주하지 않습니다.')
    if st.toggle('응고검사·Lactate',key=key('coag_enabled')):
        for k,label in COAG: st.text_input(label,key=key(k))
        st.selectbox('D-dimer 단위 (실측과 상한 동일)', ['미확인','FEU','DDU'],key=key('unit'))
        st.selectbox('검사실 D-dimer 상승 분류',['미확인','none','moderate','strong'],key=key('category'))
        st.checkbox('DIC 관련 기저질환/임상 맥락 의료진 확인',key=key('context'))
        st.checkbox('비표준 PT 대조값/상한 단위 의료진 확인',key=key('reference_confirm'))
    for group,(title,fields) in GROUPS.items():
        if st.toggle(title,key=key(group+'_enabled')):
            for k,label in fields: st.text_input(label,key=key(k))
    return interpret(state,(ctx or {}).get('labs'))
