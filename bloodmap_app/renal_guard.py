"""Creatinine-based estimates; not valid for AKI or medication dosing alone."""
import math

def egfr(age, cr, sex=None, height=None):
    if not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in (age,cr)) or not 1 <= age <= 120 or cr <= 0:
        raise ValueError('Invalid age or creatinine')
    if age < 18:
        if not isinstance(height,(int,float)) or not math.isfinite(height) or not 40 <= height <= 220:
            raise ValueError('Height required')
        return 0.413 * height / cr
    if sex not in ('female','male'): raise ValueError('Sex required')
    k,a = (0.7,-0.241) if sex=='female' else (0.9,-0.302)
    return 142 * min(cr/k,1)**a * max(cr/k,1)**-1.2 * 0.9938**age * (1.012 if sex=='female' else 1)

def render_egfr(st,wkey,cr):
    with st.expander('신기능 추정 eGFR', expanded=False):
        st.caption('성인 CKD-EPI 2021 / 소아 bedside Schwartz 2009. 단위 mL/min/1.73m². AKI, 근육량 이상, 항암환자에서는 오차 가능. 약물 용량 결정용 아님.')
        age=st.number_input('확인된 나이(년)',0.0,120.0,0.0,key=wkey('egfr_age'))
        sex=st.selectbox('성인 공식의 성별 변수',['미확인','female','male'],key=wkey('egfr_sex')) if age>=18 else None
        height=st.number_input('실측 신장(cm)',0.0,220.0,0.0,key=wkey('egfr_height')) if age<18 else None
        ok=st.checkbox('Cr 단위 mg/dL 및 안정된 신기능(급성 변화 없음) 확인',key=wkey('egfr_confirm'))
        if ok:
            try: st.write(f'추정 eGFR: {egfr(age,cr,sex,height):.1f} mL/min/1.73m²')
            except (ValueError,OverflowError,ZeroDivisionError): st.warning('입력값 확인 필요. 1세 미만은 계산하지 않습니다.')
