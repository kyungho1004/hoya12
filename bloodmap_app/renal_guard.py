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


# P1: shared profile and conservative KDIGO screening (age >= 1 year).
from emergency_engine import number

def positive(v):
    n = number(v)
    return n if n is not None and n > 0 else None

def profile(st, wkey):
    return {k: st.session_state.get(wkey("p1_"+k)) for k in ("weight","height","baseline_weight","sex","age_confirm","baseline_cr","cr_hours","urine","urine_hours","stable","same_interval")}

def evaluate(p, age, cr):
    w,h,b,dt = [positive(p.get(k)) for k in ("weight","height","baseline_cr","cr_hours")]
    c=positive(cr); u=number(p.get("urine")); ut=positive(p.get("urine_hours"))
    age=number(age) if p.get("age_confirm") else None
    stage=0; assessed=False; flags=[]; notes=[]
    if age is not None and age>=1 and p.get("same_interval"):
        if c and b and dt and dt<=168:
            assessed=True; ratio=c/b
            if ratio>=3 or (c>=4 and (ratio>=1.5 or (dt<=48 and c-b>=0.3-1e-9))): stage=3
            elif ratio>=2: stage=2
            elif ratio>=1.5 or (dt<=48 and c-b>=0.3-1e-9): stage=1
        rate=u/(w*ut) if w and ut and u is not None else None
        if rate is not None and ut>=6:
            assessed=True
            if (u==0 and ut>=12) or (rate<0.3 and ut>=24): stage=max(stage,3)
            elif rate<0.5 and ut>=12: stage=max(stage,2)
            elif rate<0.5: stage=max(stage,1)
    else: rate=None
    if stage: flags.append(f"KDIGO AKI {stage}단계 기준 충족 가능: 신속한 의료진 평가 필요")
    estimate=None
    if p.get("stable") and not stage and age is not None and c and not (b and (c/b>=1.5 or c-b>=0.3-1e-9)):
        try: estimate=egfr(age,c,p.get("sex"),h)
        except (ValueError,OverflowError,ZeroDivisionError): pass
    if stage>=2: notes.append("중등도 이상 AKI 가능: 즉시 응급 평가")
    if estimate is None: notes.append("eGFR 산출 보류: 안정 신기능/연령/필수 입력 확인 필요")
    notes.append("AKI 기준 미충족은 AKI 배제 아님; 투석 및 소아 eGFR 기반 3단계 기준 미평가")
    return dict(weight_kg=w,height_cm=h,baseline_weight_kg=positive(p.get("baseline_weight")),BSA_m2=math.sqrt(w*h/3600) if w and h else None,BMI=w/(h/100)**2 if w and h else None,eGFR=estimate,urine_ml_kg_h=rate,AKI_stage=stage if assessed else None,flags=flags,notes=notes)

def summary(result):
    return [f"{k}: {v:.3g}" for k,v in result.items() if k not in ("flags","notes") and v is not None] + result["flags"] + result["notes"]

def render_profile(st,wkey):
    st.subheader("실측 신체정보")
    for k,label in (("weight","실측 체중(kg)"),("height","실측 신장(cm)"),("baseline_weight","기저 체중(kg, 선택)")):
        st.text_input(label,key=wkey("p1_"+k),placeholder="미입력")
    st.selectbox("eGFR 공식 성별 변수",["미확인","female","male"],key=wkey("p1_sex"))
    st.checkbox("위 나이 확인 완료",key=wkey("p1_age_confirm"))
    st.caption("BSA/BMI 참고용; 소아 BMI 백분위 미평가. 항암 용량 자동 계산 없음.")

def render_renal(st,wkey,age,cr):
    with st.expander("신장기능 / AKI 평가",expanded=True):
        for k,label in (("baseline_cr","기저 Cr(mg/dL)"),("cr_hours","기저 Cr부터 현재까지 경과(h)"),("urine","측정 소변량(mL)"),("urine_hours","연속 측정 시간(h)")):
            st.text_input(label,key=wkey("p1_"+k),placeholder="미입력")
        st.checkbox("Cr 단위 mg/dL 및 검사 시점·연속 소변량 측정 확인",key=wkey("p1_same_interval"))
        st.checkbox("현재 Cr mg/dL 및 안정 신기능 확인 (급성 변화 없음)",key=wkey("p1_stable"))
        result=evaluate(profile(st,wkey),age,cr)
        for line in summary(result): st.write(line)
        st.caption("eGFR mL/min/1.73m²: CKD-EPI 2021 / bedside Schwartz. AKI 및 약물 용량 결정에 단독 사용 금지.")
        return result
