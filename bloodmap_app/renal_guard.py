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

def parse_age(raw, unit):
    if isinstance(raw, bool): return None
    try:
        n = float(raw)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(n) or n < 0 or unit not in ("일", "개월", "세"):
        return None
    if unit != "세" and not n.is_integer():
        return None
    if n > {"일": 43830, "개월": 1440, "세": 120}[unit]:
        return None
    return n / {"일": 365.25, "개월": 12, "세": 1}[unit]


def confirmed_age(state, key):
    # Saved raw input is authoritative; never resurrect a cleared age.
    if key("age_entry_saved") in state:
        return parse_age(state.get(key("age_entry_saved")), state.get(key("age_unit_saved")))
    return parse_age(state.get(key("age_years")), "세")

def profile(st, wkey):
    result = {k: st.session_state.get(wkey("p1_"+k)) for k in ("weight","height","baseline_weight","sex","age_confirm","baseline_cr","cr_hours","urine","urine_hours","stable","same_interval")}

    result["age_confirm"] = confirmed_age(st.session_state, wkey) is not None
    return result

def evaluate(p, age, cr):
    w,h,b,dt = [positive(p.get(k)) for k in ("weight","height","baseline_cr","cr_hours")]
    c=positive(cr); u=number(p.get("urine")); ut=positive(p.get("urine_hours"))
    age=number(age) if p.get("age_confirm") else None
    if age is not None and age > 120: age=None
    stage=0; assessed=False; flags=[]; notes=[]
    cr_stage=None; urine_stage=None; ratio=None
    bw=positive(p.get("baseline_weight"))
    # Broad input sanity limits, not physiological reference ranges.
    for key, value, low, high, label in (("weight",w,0.2,500,"체중"),("height",h,20,270,"신장"),("baseline_weight",bw,0.2,500,"기저 체중")):
        raw=p.get(key)
        if raw is not None and str(raw).strip() and (value is None or not low <= value <= high):
            notes.append(label+" 입력 확인 필요: 단위/실측값 재확인; 관련 계산 제외")
            if key=="weight": w=None
            elif key=="height": h=None
            else: bw=None
    if w and h and not 5 <= w/(h/100)**2 <= 100:
        notes.append("체중/신장 조합 재확인 필요: BMI 입력 검증 범위 밖; 관련 계산 제외")
        h=None
        notes.append("신장 관련 계산 보류; 독립적으로 입력된 체중은 유지하며 실측값 재확인 필요")
    if age is not None and age>=1 and p.get("same_interval"):
        if c and b and dt and dt<=168:
            assessed=True; ratio=c/b
            if ratio>=3 or (c>=4 and (ratio>=1.5 or (dt<=48 and c-b>=0.3-1e-9))): stage=3
            elif ratio>=2: stage=2
            elif ratio>=1.5 or (dt<=48 and c-b>=0.3-1e-9): stage=1
            cr_stage=stage
        rate=u/(w*ut) if w and ut and u is not None else None
        if rate is not None and ut>=6:
            assessed=True
            urine_stage=0
            if (u==0 and ut>=12) or (rate<0.3 and ut>=24): urine_stage=3
            elif rate<0.5 and ut>=12: urine_stage=2
            elif rate<0.5: urine_stage=1
            stage=max(stage,urine_stage)
    else: rate=None
    if stage: flags.append(f"KDIGO AKI {stage}단계 기준 충족 가능: 신속한 의료진 평가 필요")
    estimate=None
    if p.get("stable") and not stage and age is not None and c and not (b and (c/b>=1.5 or c-b>=0.3-1e-9)):
        try: estimate=egfr(age,c,p.get("sex"),h)
        except (ValueError,OverflowError,ZeroDivisionError): pass
    if stage>=2: notes.append("중등도 이상 AKI 가능: 즉시 응급 평가")
    if estimate is None: notes.append("eGFR 산출 보류: 안정 신기능/연령/필수 입력 확인 필요")
    if not assessed:
        notes.append("AKI 평가 불가: 확인된 연령(1세 이상), 단위·시간 확인 및 유효한 Cr 쌍 또는 6시간 이상 소변량 필요")
    elif not stage:
        notes.append("평가 가능한 AKI 기준 미충족: AKI 배제 아님")
    if cr_stage is None: notes.append("Cr 기준 평가 불가: 기저/현재 Cr 및 168시간 이내 경과·확인 필요")
    if urine_stage is None: notes.append("소변량 기준 평가 불가: 실측 체중 및 6시간 이상 연속 측정·확인 필요")
    notes.append("투석 및 소아 eGFR 기반 3단계 기준 미평가")
    return dict(weight_kg=w,height_cm=h,baseline_weight_kg=bw,weight_change_kg=w-bw if w and bw else None,weight_change_pct=(w-bw)/bw*100 if w and bw else None,baseline_cr_mg_dl=b,current_cr_mg_dl=c,cr_elapsed_h=dt,cr_ratio=ratio,cr_delta_mg_dl=c-b if ratio is not None else None,urine_total_ml=u,urine_duration_h=ut,AKI_cr_stage=cr_stage,AKI_urine_stage=urine_stage,BSA_m2=math.sqrt(w*h/3600) if w and h else None,BMI=w/(h/100)**2 if w and h else None,eGFR=estimate,urine_ml_kg_h=rate,AKI_stage=stage if assessed else None,flags=flags,notes=notes)

def summary(result):
    labels = {"weight_kg":"체중(kg)","height_cm":"신장(cm)","baseline_weight_kg":"기저 체중(kg)","weight_change_kg":"체중 변화(kg)","weight_change_pct":"체중 변화율(%)", "baseline_cr_mg_dl":"기저 Cr(mg/dL)","current_cr_mg_dl":"현재 Cr(mg/dL)","cr_elapsed_h":"Cr 검사 간격(h)","cr_ratio":"Cr 상승 배수","cr_delta_mg_dl":"Cr 변화량(mg/dL)","urine_total_ml":"소변량(mL)","urine_duration_h":"소변 측정시간(h)","AKI_cr_stage":"Cr 기준 AKI 단계","AKI_urine_stage":"소변량 기준 AKI 단계","BSA_m2":"체표면적(m²)","BMI":"체질량지수(kg/m²)","eGFR":"추정 eGFR(mL/min/1.73m²)","urine_ml_kg_h":"시간당 체중별 소변량(mL/kg/h)","AKI_stage":"통합 AKI 단계"}
    return [f"{labels.get(k,k)}: {v:.6g}" for k,v in result.items() if k not in ("flags","notes") and v is not None] + result["flags"] + result["notes"]

def render_profile(st,wkey,age_valid=True):
    st.subheader("실측 신체정보")
    for k,label in (("weight","실측 체중(kg)"),("height","실측 신장(cm)"),("baseline_weight","기저 체중(kg, 선택)")):
        st.text_input(label,key=wkey("p1_"+k),placeholder="미입력")
    st.selectbox("eGFR 공식 성별 변수",["미확인","female","male"],key=wkey("p1_sex"))
    st.caption("나이는 유효한 입력값을 자동으로 평가에 반영합니다." if age_valid else "나이 미입력/오류: 연령별 평가는 제한됩니다.")
    st.caption("BSA/BMI 참고용; 소아 BMI 백분위 미평가. 항암 용량 자동 계산 없음.")

def render_renal(st,wkey,age,cr):
    with st.expander("신기능 정밀 평가 (eGFR / AKI, 선택)",expanded=False):
        for k,label in (("baseline_cr","기저 Cr(mg/dL)"),("cr_hours","기저 Cr부터 현재까지 경과(h)"),("urine","측정 소변량(mL)"),("urine_hours","연속 측정 시간(h)")):
            st.text_input(label,key=wkey("p1_"+k),placeholder="미입력")
        st.checkbox("Cr 단위 mg/dL 및 검사 시점·연속 소변량 측정 확인",key=wkey("p1_same_interval"))
        st.checkbox("현재 Cr mg/dL 및 안정 신기능 확인 (급성 변화 없음)",key=wkey("p1_stable"))
        result=evaluate(profile(st,wkey),age,cr)
        if result["urine_ml_kg_h"] is not None:
            st.caption(f"소변량 검산: {result['urine_total_ml']:g} mL / ({result['weight_kg']:g} kg × {result['urine_duration_h']:g} h) = {result['urine_ml_kg_h']:.6g} mL/kg/h")
        for line in summary(result): st.write(line)
        st.caption("eGFR mL/min/1.73m²: CKD-EPI 2021 / bedside Schwartz. AKI 및 약물 용량 결정에 단독 사용 금지.")
        return result
