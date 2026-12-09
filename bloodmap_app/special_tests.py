"""BloodMap special-test compatibility reconstruction; screening, not diagnosis."""
from emergency_engine import number, coagulation_screen, validate_coag_inputs

COAG = [('inr','INR'),('aptt','aPTT (초)'),('fib','Fibrinogen (mg/dL)'),('dd','D-dimer (mg/L)'),('pt','PT (초)'),('control','PT 대조 (초)'),('uln','D-dimer 검사실 상한 (mg/L)'),('lactate','Lactate (mmol/L)')]
GROUPS = {'inflammation':('염증·감염',[('pct','Procalcitonin (ng/mL)'),('crp','CRP (mg/L)'),('esr','ESR (mm/h)'),('ferritin','Ferritin (ng/mL)')]),'cardiac':('심장',[('troponin','Troponin (검사실 단위 확인)'),('bnp','BNP (pg/mL)'),('ntprobnp','NT-proBNP (pg/mL)')]),'hemolysis':('용혈·조직손상',[('ldh','LDH (U/L)'),('haptoglobin','Haptoglobin (mg/dL)')]),'urine':('소변검사',[('urine_protein','요단백 (검사 결과)'),('urine_blood','요잠혈 (검사 결과)'),('urine_wbc','요백혈구 (검사 결과)')])}
NOTES = {'pct':'감염 선별 보조; 단독으로 감염 배제 불가','crp':'염증 지표; 추세와 임상 증상 확인','esr':'비특이적 염증 지표','ferritin':'염증 및 철대사 지표; 단독 HLH 진단 불가','troponin':'검사법별 99백분위 및 연속 측정 확인; 흉통 시 즉시 평가','bnp':'연령·신기능 및 검사실 참고치 확인','ntprobnp':'연령·신기능 및 검사실 참고치 확인','ldh':'조직 손상·용혈 등 비특이적 지표','haptoglobin':'용혈 평가 보조; 간기능과 염증 고려','urine_protein':'지속 양성 시 정량검사 및 신기능 평가 고려','urine_blood':'현미경 검사와 증상 확인; 잠혈만으로 혈뇨 확정 불가','urine_wbc':'증상 및 배양 결과와 함께 평가'}


# Additive reconstruction: original keys and critical-input contract unchanged.
EXTRA_GROUPS = {'coag_extended': ('추가 응고검사', [('antithrombin', 'Antithrombin (%)', '항응고 단백 평가; 항응고제 및 간기능 고려'), ('factor_viii', 'Factor VIII (%)', '응고인자 평가; 염증 및 검사법 고려'), ('thrombin_time', 'Thrombin time (초)', '헤파린 및 피브리노겐 영향 확인')]), 'hematology': ('혈액·용혈·철대사', [('retic', 'Reticulocyte (%)', '빈혈과 골수 반응을 함께 평가'), ('retic_abs', 'Absolute reticulocyte (×10³/µL)', '연령별 참고치 및 빈혈 고려'), ('iron', 'Serum iron (µg/dL)', '철대사 평가; 단독 철결핍 진단 불가'), ('tibc', 'TIBC (µg/dL)', '철대사 및 염증 상태 고려'), ('tsat', 'Transferrin saturation (%)', '철대사 평가; 검사실 기준 확인'), ('b12', 'Vitamin B12 (pg/mL)', '빈혈 및 신경 증상과 함께 평가'), ('folate', 'Folate (ng/mL)', '영양 및 빈혈 평가'), ('direct_bili', 'Direct bilirubin (mg/dL)', '총빌리루빈 및 간담도 소견과 비교'), ('dat', '직접 항글로불린 검사 (DAT)', '양성만으로 용혈 확진 불가')]), 'renal_urine': ('신장·정량 소변검사', [('cystatin_c', 'Cystatin C (mg/L)', '연령·스테로이드·신기능 고려; 단독 eGFR 산출 안 함'), ('acr', 'Urine ACR (mg/g)', '반복 측정 및 연령별 기준 확인'), ('pcr', 'Urine PCR (mg/g)', '연령별 단백뇨 기준 확인'), ('urine_rbc', 'Urine RBC (/HPF)', '채취 상태 및 현미경 소견 확인'), ('urine_wbc_count', 'Urine WBC (/HPF)', '증상 및 배양과 함께 평가'), ('urine_sg', 'Urine specific gravity', '수분 상태 및 검사법 고려'), ('urine_ph', 'Urine pH', '채취 시점과 검사실 기준 확인'), ('urine_nitrite', 'Urine nitrite', '음성만으로 요로감염 배제 불가'), ('urine_ketone', 'Urine ketone', '혈당 및 산염기 상태와 함께 평가'), ('urine_glucose', 'Urine glucose', '혈당 및 약물 영향 고려')]), 'blood_gas': ('혈액가스·산염기', [('gas_type', '검체 종류 (동맥/정맥/모세혈관)', '검체 종류별 해석 필요'), ('gas_ph', 'Blood gas pH', '검체 및 산염기 상태 확인'), ('pco2', 'pCO₂ (mmHg)', '검체 및 환기 상태 확인'), ('po2', 'pO₂ (mmHg)', '검체 및 산소 공급 확인; 정맥값으로 산소화 판정 금지'), ('gas_hco3', 'Blood gas HCO₃ (mmol/L)', 'pH 및 pCO₂와 함께 평가'), ('base_excess', 'Base excess (mmol/L)', '산염기 상태 평가; 음수 허용')]), 'liver_pancreas': ('간담도·췌장', [('ggt', 'GGT (U/L)', '연령별 기준 및 간담도 소견 확인'), ('alp', 'ALP (U/L)', '소아 성장 및 간담도 상태 고려'), ('amylase', 'Amylase (U/L)', '증상과 검사실 상한 확인'), ('lipase', 'Lipase (U/L)', '복통 및 검사실 상한과 함께 평가')]), 'immune': ('면역·감염 추가검사', [('igg', 'IgG (mg/dL)', '연령 및 면역치료 이력 고려'), ('iga', 'IgA (mg/dL)', '연령별 참고치 확인'), ('igm', 'IgM (mg/dL)', '연령별 참고치 확인'), ('c3', 'C3 (mg/dL)', '보체 평가; 임상 맥락 확인'), ('c4', 'C4 (mg/dL)', '보체 평가; 임상 맥락 확인'), ('blood_culture', '혈액배양 결과', '균종·채취 부위·오염 가능성 및 임상 상태 확인'), ('urine_culture', '소변배양 결과', '채취 방법 및 증상 고려')]), 'other_special': ('근육·내분비·대사', [('ck', 'CK (U/L)', '근육 손상 및 약물 영향 고려'), ('ammonia', 'Ammonia (µmol/L)', '검체 처리 및 의식 상태 확인'), ('tsh', 'TSH (mIU/L)', '연령별 참고치 및 free T4와 함께 평가'), ('ft4', 'Free T4 (ng/dL)', '검사법·연령별 참고치 확인'), ('bhb', 'Beta-hydroxybutyrate (mmol/L)', '혈당 및 산염기 상태와 함께 평가')])}
TEXT_FIELDS = {"dat", "urine_nitrite", "urine_ketone", "urine_glucose", "gas_type", "blood_culture", "urine_culture"}
for _group, (_title, _fields) in EXTRA_GROUPS.items():
    GROUPS[_group] = (_title, [(k, label) for k, label, note in _fields])
    NOTES.update({k: note for k, label, note in _fields})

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

def _valid_value(k, value):
    if k == "base_excess":
        from math import isfinite
        try: return isfinite(float(value))
        except (ValueError, TypeError, OverflowError): return False
    return number(value) is not None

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
            if group!='urine' and k not in TEXT_FIELDS and not _valid_value(k, value):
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
    from special_qa import render as render_special_qa
    render_special_qa(st, key)
    return interpret(state,(ctx or {}).get('labs'))
