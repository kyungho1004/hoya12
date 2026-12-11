"""BloodMap Phase 1: conservative triage overlay, not a diagnostic engine.
Thresholds require clinical approval before production deployment.
"""
import math
import re

SYMPTOM_KEYS = ('hematuria','melena','hematochezia','chest_pain','dyspnea','confusion','oliguria','persistent_vomit','petechiae','thunderclap','visual_change')

def parse_lab_number(value):
    """Strict scalar: dot decimal, comma thousands; no implicit unit conversion."""
    if value is None or isinstance(value, bool):
        return None
    raw = str(value).strip()
    if not re.fullmatch(r'[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?|[+-]?\.[0-9]+(?:[eE][+-]?[0-9]+)?', raw):
        return None
    try:
        n = float(raw.replace(',', ''))
        return n if math.isfinite(n) else None
    except (ValueError, OverflowError):
        return None


def number(value):
    n = parse_lab_number(value)
    return n if n is not None and n >= 0 else None


def sanitize_labs(labs):
    from data_integrity_guard import validate_labs
    return validate_labs(labs)

def assess(labs, temp, symptoms, oncology=None):
    labs, symptoms = labs or {}, symptoms or {}
    a, t = number(labs.get('ANC')), number(temp)
    if t is not None and not 20 <= t <= 45: t = None
    flags = []
    for key, reason in (
        ('confusion', '의식저하/혼돈'),
        ('seizure', '경련'),
        ('thunderclap', '갑작스러운 극심한 두통'),
        ('dyspnea', '호흡곤란'),
        ('chest_pain', '흉통'),
    ):
        if symptoms.get(key) is True:
            flags.append(reason)
    if a is not None and a < 500 and t is not None and t >= 38.0:
        flags.append('발열 + ANC<500: 발열성 호중구감소증 의심')
    if oncology is True and t is not None and t >= 38:
        flags.append('항암치료/면역저하 중 발열: 즉시 치료팀 연락 및 응급 평가')
    if symptoms.get('oliguria') is True and symptoms.get('persistent_vomit') is True:
        flags.append('소변량 급감 + 지속 구토: 중증 탈수 등 평가 필요')
    if symptoms.get('melena') is True or symptoms.get('hematochezia') is True:
        flags.append('흑색변/혈변: 위장관 출혈 평가 필요')
    if symptoms.get('visual_change') is True and symptoms.get('confusion') is True:
        flags.append('시야 이상 + 의식 변화')
    return flags

def overlay(level, reasons, contrib, labs, temp, symptoms, oncology=None):
    flags = assess(labs, temp, symptoms, oncology)
    if flags:
        return '🚨 응급', list(reasons) + ['Hard Stop: ' + f for f in flags] + ['즉시 응급실 평가; 심한 증상 또는 이동이 어려우면 119'], contrib
    if level.startswith('🟢'):
        return '🟧 평가 제한', list(reasons) + ['입력된 정보에서 고위험 신호 미검출; 미입력·미확인 정보 및 검사 시점에 따라 위험을 배제할 수 없음'], contrib
    return level, reasons, contrib


def assess_pediatric(*, fever, max_temp, anc=None, age_years=None, oncology=None,
                     persistent_vomit=False, oliguria=False, petechiae=False,
                     red_seizure=False, red_bloodstool=False, red_night=False,
                     red_dehydration=False, wheeze="없음", hives=False,
                     abd_pain=False, other_symptoms=False):
    """Conservative screening, not a validated pediatric triage score."""
    t = number(max_temp)
    if t is not None and not 20 <= t <= 45: t = None
    age = number(age_years)
    a = number(anc)
    fever38 = fever in ("38~38.5", "38.5~39", "39 이상") or (t is not None and t >= 38)
    emergency, urgent = [], []
    for condition, reason in (
        (red_seizure, "경련/의식저하"), (red_bloodstool, "혈변/검은변"),
        (persistent_vomit and (oliguria or red_dehydration), "지속 구토와 탈수 위험"),
        (wheeze == "심함", "심한 쌕쌕거림"),
        (hives and (wheeze != "없음" or persistent_vomit), "알레르기와 호흡기/구토 증상"),
        (petechiae and fever38, "발열과 점상출혈"),
        (fever38 and (oncology is True or (a is not None and a < 500)), "항암치료/중증 호중구감소와 발열"),
        (fever38 and age is not None and age < 0.25, "생후 3개월 미만 발열 가능"),
    ):
        if condition: emergency.append(reason)
    for condition, reason in (
        (persistent_vomit, "6시간 이상 지속 구토"), (oliguria, "소변량 급감"),
        (red_dehydration, "탈수 의심"), (petechiae, "점상출혈"),
        (hives, "전신 두드러기/입술부종 가능"), (red_night, "야간 악화"),
        (wheeze != "없음", "쌕쌕거림"), (abd_pain, "복통"),
        (fever38, "38℃ 이상 발열"),
    ):
        if condition: urgent.append(reason)
    if emergency:
        return "🚨", "즉시 의료진 연락 및 응급 평가 필요", emergency + urgent
    if urgent:
        return "🟠", "오늘 중 의료진 상담·진료 필요 (악화 시 즉시 응급 평가)", urgent
    if other_symptoms or fever != "없음":
        return "🟡", "증상 관찰 및 필요 시 의료진 상담 — 안전 판정 아님", []
    return "⚪", "평가 제한: 입력된 정보만으로 안전 여부를 판단할 수 없습니다.", []


def validate_coag_inputs(special):
    """Input plausibility checks, not laboratory reference intervals."""
    clean = dict(special or {})
    errors = []
    for key, label in (("pt", "PT 실측"), ("control", "PT 대조"), ("uln", "D-dimer 상한")):
        raw = clean.get(key)
        if raw is None or not str(raw).strip(): continue
        n = number(raw)
        invalid = n is None or n <= 0 or (key in ("pt", "control") and n < 1)
        unusual = n is not None and ((key == "control" and not 5 <= n <= 30) or (key == "uln" and not 0.05 <= n <= 5))
        if invalid or (unusual and clean.get("reference_confirm") is not True):
            errors.append(label + " 입력 재확인: 단위/검사실 기준 확인 전 계산 제외")
            clean[key] = None
    i, pt, control = (number(clean.get(k)) for k in ('inr','pt','control'))
    if i is not None and pt is not None and control is not None and control>0 and ((abs(pt/control-1)<.02 and abs(i-1)>.2) or (pt>control and i<.8) or (pt<control and i>1.2)):
        errors.append('INR/PT 대조 불일치: 동일 검체 및 정상 평균 PT 확인; DIC 점수 보류')
        clean['control']=None
    return clean, errors


def coagulation_screen(labs, special):
    """Conservative screening only; PLT in 10^3/uL, fibrinogen mg/dL."""
    special, _ = validate_coag_inputs(special)
    p = number((labs or {}).get('PLT'))
    i,a,f,d,pt,control,uln,lc = [number(special.get(k)) for k in ('inr','aptt','fib','dd','pt','control','uln','lactate')]
    # Zero is not a valid clotting time or laboratory upper limit.
    pt = pt if pt is not None and pt > 0 else None
    control = control if control is not None and control > 0 else None
    uln = uln if uln is not None and uln > 0 else None
    unit = special.get('unit')
    category = special.get('category')
    dd_high = d is not None and uln is not None and uln > 0 and unit in ('FEU','DDU') and d > uln
    prolonged = (i is not None and i >= 1.5) or (a is not None and a >= 40) or (pt is not None and control is not None and control > 0 and pt-control >= 3)
    low_fib = f is not None and f < 150
    flags = []
    if p is not None and p < 50 and prolonged and (low_fib or dd_high):
        flags.append('소모성 응고장애/DIC 가능성: 혈소판 감소 + 응고시간 연장 + 추가 응고 이상; 즉시 평가 필요')
    if lc is not None and lc >= 4:
        flags.append('Lactate ≥4 mmol/L: 고위험, 즉시 응급 평가 필요')
    score = None
    if (p is not None and f is not None and pt is not None and pt > 0 and control is not None and control > 0 and d is not None and uln is not None and uln > 0 and unit in ('FEU','DDU') and category in ('none','moderate','strong') and ((d <= uln) == (category == 'none')) and special.get('context') is True):
        delta = pt-control
        score = (2 if p < 50 else 1 if p < 100 else 0) + {'none':0,'moderate':2,'strong':3}[category] + (2 if delta >= 6 else 1 if delta >= 3 else 0) + (1 if f < 100 else 0)
        if score >= 5:
            flags.append('ISTH overt DIC 참고 점수 ≥5: DIC 가능성 즉시 평가 필요')
    return flags, score


# P0-VITAL: screening only, not a validated ICU admission score.
# AHA PALS hypotension reference; Red Cross PALS 2025 awake HR/RR;
# AAP 2017 Table 6 simplified BP screening (not diagnostic percentiles).
VITAL_FIELDS = (("sbp","수축기 혈압(mmHg)"),("dbp","이완기 혈압(mmHg)"),
                ("spo2","SpO₂(%)"),("rr","호흡수(회/min)"),("crt","CRT(초)"))

def vital_inputs(st, wkey):
    return {k: st.session_state.get(wkey("vital_"+k)) for k in
            ("sbp","dbp","spo2","rr","crt","oxygen","avpu","term","bp95s","bp95d","fever_history")}

def render_vitals(st,wkey):
    for k,label in VITAL_FIELDS:
        st.text_input(label,key=wkey("vital_"+k))
    st.checkbox("최근 24시간 이내 38℃ 이상 발열이 있었음", key=wkey("vital_fever_history"), help="해열 후 현재 체온이 내려갔더라도 실제 측정한 발열이 있었다면 체크하세요. 새 환자 평가 시 다시 확인하세요.")
    st.selectbox("산소 공급",["미확인","실내공기","산소 공급 중"],key=wkey("vital_oxygen"))
    st.selectbox("의식 상태(AVPU)",["미확인","A","V","P","U"],key=wkey("vital_avpu"))
    st.checkbox("신생아인 경우 만삭 출생 확인",key=wkey("vital_term"))
    with st.expander("소아 혈압 참고치 (의료진 확인)"):
        st.text_input("연령·성별·신장별 SBP 95백분위(mmHg)",key=wkey("vital_bp95s"))
        st.text_input("연령·성별·신장별 DBP 95백분위(mmHg)",key=wkey("vital_bp95d"))
        st.caption("1–12세: 확인된 참고치만 입력. 미입력 시 AAP 간이 선별만 적용.")

def vital_screen(v, age, hr, temp, symptoms, lactate=None, aki=None, dic=False, fn=False):
    # Compatibility entry point: canonical vital policy lives in bloodmap_vital_p0.
    from bloodmap_vital_p0 import vital_screen as canonical_screen
    return canonical_screen(v, age, hr, temp, symptoms, lactate, aki, dic, fn)
    v=v or {}; symptoms=symptoms or {}; notes=[]; missing=[]; severity=0; vals={}
    def flag(n,msg):
        nonlocal severity
        severity=max(severity,n); notes.append(msg)
    for k,raw,lo,hi in [(k,v.get(k),lo,hi) for k,lo,hi in (("sbp",1,350),("dbp",1,250),("spo2",0,100),("rr",0,200),("crt",0,120))]+[("hr",hr,0,350),("temp",temp,20,45)]:
        n=number(raw)
        if n is None or not lo<=n<=hi:
            missing.append(k)
            if raw not in (None,""): flag(1,dict(VITAL_FIELDS, hr="심박수", temp="체온").get(k,k)+" 입력 범위/형식 확인")
        else: vals[k]=n
    age=number(age)
    if age is None or age>120: age=None; missing.append("확인된 연령")
    s,d,o,r,c,h=(vals.get(k) for k in ("sbp","dbp","spo2","rr","crt","hr"))
    av=v.get("avpu"); oxygen=v.get("oxygen")
    if av not in ("A","V","P","U"): missing.append("AVPU")
    if oxygen not in ("실내공기","산소 공급 중"): missing.append("산소 공급")
    mapv=None
    if s is not None and d is not None:
        if d>=s:
            flag(1,"혈압 조합 오류: 이완기 혈압(아래 숫자)이 수축기 혈압(위 숫자) 이상입니다. 즉시 재측정; 혈압 판정 제외")
            vals.pop("sbp", None); vals.pop("dbp", None)
            missing.extend(["sbp", "dbp"])
            s=d=None
        else: mapv=(s+2*d)/3
    # P0 infant fever: independent of labs and other normal vital signs.
    measured_fever = vals.get("temp") is not None and vals["temp"] >= 38.0
    reported_fever = v.get("fever_history") is True
    if measured_fever or reported_fever:
        if age is not None and age < 0.25:
            group = "생후 28일 미만 신생아" if age < 28/365.25 else "생후 3개월 미만 아기"
            flag(2, group + "의 38℃ 이상 발열(현재 또는 최근 24시간): 다른 증상이 없어도 즉시 응급실 진료가 필요합니다. 해열 후에도 기다리지 마세요.")
        elif age is None:
            flag(1,"38℃ 이상 발열: 나이를 확인하세요. 생후 3개월 미만이면 즉시 응급실 진료가 필요합니다.")
    # P0-HYPOTHERMIA: conservative screening, not a sepsis diagnosis.
    # NICE NG254: <36 C is high risk in suspected sepsis under age 5.
    # App-specific escalation thresholds; measurement site is not established.
    bt = vals.get("temp")
    if bt is not None and bt < 36:
        if bt < 32:
            flag(3,"체온이 매우 낮습니다(32℃ 미만): 즉시 119 및 응급 평가. 젖은 옷을 제거하고 담요로 보온하세요.")
        elif bt < 35:
            flag(2,"체온이 너무 낮습니다(35℃ 미만): 즉시 응급실 평가 및 안전한 보온이 필요합니다.")
        elif age is None or age < 5:
            flag(2,"체온이 36℃ 미만입니다: 어린 아기의 심각한 감염 또는 체온조절 이상 가능성(연령 미확인 포함). 즉시 응급실 평가가 필요합니다.")
        else:
            flag(1,"체온이 36℃ 미만입니다: 측정값을 확인하고 신속히 의료진에게 문의하세요. 감염을 배제할 수 없습니다.")
        if av in ("V","P","U") or symptoms.get("confusion") or symptoms.get("dyspnea"):
            flag(3,"낮은 체온과 의식 저하 또는 호흡곤란 동반: 즉시 119 및 응급 평가")
        # Existing shock and respiratory failure rules below retain maximum severity.
    low=None; tach=False; tachypnea=False
    if age is not None:
        if age<28/365.25:
            if v.get("term") is True: low=60
            else: missing.append("신생아 만삭 여부/전용 기준")
            hrlo,hrhi,rrlo,rrhi=100,205,35,55
        elif age<1: low=70; hrlo,hrhi,rrlo,rrhi=100,180,30,53
        elif age<3: low=70+2*int(age); hrlo,hrhi,rrlo,rrhi=98,140,22,37
        elif age<6: low=70+2*int(age); hrlo,hrhi,rrlo,rrhi=80,120,20,29
        elif age<13: low=70+2*int(age) if age<11 else 90; hrlo,hrhi,rrlo,rrhi=75,118,18,25
        else: low=90; hrlo,hrhi,rrlo,rrhi=60,100,12,20
        if h is not None and not hrlo<=h<=hrhi: flag(1,"연령별 각성 HR 참고범위 이탈 (수면·발열 등 고려)"); tach=h>hrhi
        if r is not None and not rrlo<=r<=rrhi: flag(1,"연령별 RR 참고범위 이탈"); tachypnea=r>rrhi
    if s is not None and low is not None and s<low: flag(3,"연령별 수축기 저혈압: 쇼크/관류 저하 즉시 평가")
    # Conservative screening when an age-specific threshold is unavailable.
    if s is not None and low is None:
        if s<60: flag(3,"수축기 혈압이 매우 낮습니다: 연령별 기준 미확인 상태에서도 즉시 119 및 응급 평가 필요")
        elif s<70: flag(2,"수축기 혈압이 낮을 가능성이 있습니다: 즉시 의료진 평가 및 연령 확인 필요")
        elif s<90: flag(1,"저혈압 가능성: 연령 확인 및 혈압 재측정 필요")
        if s<90 and c is not None and c>=3: flag(3,"낮은 혈압 가능성과 말초 관류 저하 동반: 즉시 응급 평가")
    if age is not None and age>=18 and mapv is not None and mapv<65: flag(2,"성인 추정 MAP <65: 관류 평가 필요")
    if o is not None:
        if o<90: flag(3,"SpO₂ <90%: 중증 저산소혈증 위험")
        elif o<94: flag(2,"SpO₂ 90–93%: 저산소혈증 평가 필요")
        if oxygen=="산소 공급 중" and o<94: flag(3,"산소 공급 중에도 SpO₂ <94%: 호흡부전 위험")
    if h==0 or r==0: flag(3,"맥박/호흡 0 입력: 즉시 실제 상태 확인 및 119")
    # P0-04: provisional extreme-rate safety screen; awake/resting measurements.
    # Not a validated pediatric score or a diagnosis; clinical review required.
    if age is None:
        hlow,hhigh,rlow,rhigh=40,220,8,80
    elif age<1:
        hlow,hhigh,rlow,rhigh=60,220,15,80
    elif age<6:
        hlow,hhigh,rlow,rhigh=50,200,10,60
    elif age<13:
        hlow,hhigh,rlow,rhigh=45,180,8,50
    else:
        hlow,hhigh,rlow,rhigh=40,150,8,30
    if h is not None and h>0:
        if h<=hlow: flag(3,"심박수가 매우 느립니다: 즉시 응급 평가 및 119 필요")
        elif h>=hhigh: flag(3,"심박수가 매우 빠릅니다: 즉시 응급 평가 및 119 필요")
    if r is not None and r>0:
        if r<=rlow: flag(3,"호흡이 매우 느립니다: 산소포화도가 정상이어도 저환기 위험, 즉시 119")
        elif r>=rhigh: flag(3,"호흡이 매우 빠릅니다: 호흡부전 가능성, 즉시 응급 평가 및 119 필요")
        elif age is not None and age>=13 and r>=25: flag(2,"호흡수가 현저히 증가했습니다: 즉시 의료진 평가 필요")
    if age is None and ((h is not None and 0<h<60) or (r is not None and 0<r<12)):
        flag(2,"심박수 또는 호흡수가 낮을 가능성: 연령 확인 및 즉시 의료진 평가")
    if av in ("V","P","U") or symptoms.get("confusion"): flag(3,"의식 저하: 즉시 소생 평가")
    if c is not None and c>=3 and tachypnea and (tach or c>=5): flag(3,"말초 관류 지연과 빈호흡 동반: 정상 혈압에서도 쇼크 가능, 즉시 응급 평가")
    if symptoms.get("thunderclap"): flag(3,"갑작스러운 극심한 두통: 즉시 응급 평가")
    if c is not None and c>2: flag(1,"CRT 지연: 측정 환경 및 말초 관류 재평가")
    if c is not None and c>=3 and (tach or symptoms.get("oliguria") or (number(lactate) or 0)>=2): flag(3,"말초 관류 저하 및 저혈압 동반: 쇼크 위험" if s is not None and low is not None and s<low and (d is None or d<s) else "말초 관류 저하 조합: 혈압과 무관하게 쇼크 가능")
    if symptoms.get("dyspnea") and o is not None and o<94: flag(3,"호흡곤란과 저산소혈증 동반")
    if age is not None and age>=1:
        if age<13:
            # Lower of male/female Table 6 thresholds: conservative screen only.
            bs,bd=[(98,52),(100,55),(101,58),(102,60),(103,63),(105,66),(106,68),(107,69),(107,70),(108,72),(110,74),(113,75)][int(age)-1]
            ps,pd=number(v.get("bp95s")),number(v.get("bp95d"))
            if ps is not None and pd is not None and 70<=ps<=180 and 40<=pd<=120 and ps>pd:
                severe=(s is not None and s>=ps+30) or (d is not None and d>=pd+30)
                stage2=(s is not None and s>=min(ps+12,140)) or (d is not None and d>=min(pd+12,90))
                if stage2: flag(2,"소아 2단계 혈압 범위: 즉시 임상 평가")
                if severe: flag(2,"소아 95백분위 +30 이상: 즉시 응급 평가")
            else:
                missing.append("소아 혈압 95백분위 참고치")
                severe=(s is not None and s>=140) or (d is not None and d>=90)
                if severe: flag(2,"소아 현저한 혈압 상승: 즉시 평가")
        else:
            bs,bd=120,80
            severe=(s is not None and s>=180) or (d is not None and d>=120)
            if severe: flag(2,"현저한 혈압 상승: 즉시 평가")
            elif age<18 and ((s is not None and s>=140) or (d is not None and d>=90)): flag(2,"청소년 2단계 혈압 범위: 신속 평가")
        high=(s is not None and s>=bs) or (d is not None and d>=bd)
        if high and age < 18: flag(1,"혈압 상승 선별: 적절한 커프 및 반복 측정 필요 (확진 아님)")
        elif age >= 18 and ((s is not None and s >= 140) or (d is not None and d >= 90)):
            flag(1,"혈압 상승: 안정 상태 재측정 및 임상 재평가 (확진 아님)")
        elif high and age >= 18:
            notes.append("혈압 건강관리 참고: 안정 상태에서 반복 측정 (응급도 상승 근거 아님)")
        if severe and (symptoms.get("confusion") or symptoms.get("thunderclap") or symptoms.get("chest_pain") or symptoms.get("dyspnea") or symptoms.get("visual_change") or aki in (2,3)):
            flag(3,"혈압 상승과 급성 장기손상 의심 소견: 고혈압성 응급 감별")
    elif age is not None: missing.append("영아 고혈압 전용 기준")
    lc=number(lactate)
    if lc is not None and lc>=4 and (fn or dic or aki in (2,3) or tach or (c is not None and c>=3)): flag(3,"고 Lactate와 동반 위험 소견: 중환자 평가 고려")
    if fn and dic and aki in (2,3): flag(3,"FN·DIC·AKI 동반: 다장기 기능장애 위험")
    if missing: notes.append("미평가/미확인: "+", ".join(dict(VITAL_FIELDS, hr="심박수", temp="체온").get(k,k) for k in missing))
    return {"severity":severity,"notes":notes,"values":vals,"map":mapv,"missing":missing,"oxygen":oxygen,"avpu":av,"fever_history":reported_fever}

def vital_summary(result):
    labels=dict(VITAL_FIELDS); labels.update(hr="HR(bpm)",temp="BT(℃)")
    lines=[f"{labels[k]}: {n:g}" for k,n in result["values"].items()]
    if result["map"] is not None: lines.append(f"추정 MAP(mmHg): {result['map']:.1f}")
    lines.extend(["산소 공급: "+str(result['oxygen'] or '미확인'),"AVPU: "+str(result['avpu'] or '미확인')])
    lines.append("최근 24시간 38℃ 이상 발열: " + ("있음" if result.get("fever_history") else "미확인/선택 안 함"))
    return lines

def merge_vital_level(level,reasons,result):
    from clinical_integration import severity_of
    old=severity_of(level)
    n=max(old,result["severity"])
    labels=["⚪ LEVEL 0 — 특이 경보 없음/평가 제한","🟧 LEVEL 1 — 주의 및 재평가","🚨 LEVEL 2 — 응급","🚨 LEVEL 3 — 중환자 고위험"]
    reasons=list(reasons)+result["notes"]
    if n==3: reasons.append("즉시 응급/소생 평가 및 ICU/PICU 협진 고려; 입실 확정 아님. 119 이용 고려")
    elif n==2: reasons.append("즉시 의료진 연락 및 응급 평가")
    return labels[n],list(dict.fromkeys(reasons))


def enforce_electrolyte_floor(level, reasons, labs, age=None, trace=None):
    """P0 runtime contract: preserve severity and detect stale electrolyte policy."""
    from clinical_integration import LABELS, severity_of, critical_electrolytes
    reasons = list(reasons)
    severity = severity_of(level)
    try:
        probes = [('Na',147,1),('K',5.99,1),('iCa',1.59,1),('Ca',7,2),
                  ('Mg',0.5,2),('P',0.5,2),('Cl',60,2),('HCO3',5,2)]
        mismatches = [key for key,value,expected in probes
                      if critical_electrolytes({key:value},age=12)[0] != expected]
        n, notes = critical_electrolytes(labs, age=age)
        severity = max(severity,n)
        reasons.extend(notes)
        if trace is not None:
            trace['electrolyte floor'] = n
            trace['policy mismatches'] = mismatches
        if mismatches:
            severity = max(severity,2)
            reasons.append('전해질 정책 버전 불일치: '+', '.join(mismatches)+' — 정상 판정 불가; 의료진 확인 필요')
    except Exception as exc:
        severity = max(severity,2)
        # Independent minimal emergency fallback for known critical inputs.
        k, na = number(labs.get("K")), number(labs.get("Na"))
        if (k is not None and k >= 6.5) or (na is not None and (na <= 110 or na >= 170)):
            severity = 3
        reasons.append('전해질 안전 검증 오류: 정상 판정 불가; 의료진 확인 필요')
        if trace is not None: trace['electrolyte floor error'] = type(exc).__name__
    # Independent critical floor applies even when a stale engine returns successfully.
    k, na = number(labs.get('K')), number(labs.get('Na'))
    for key, value, critical in [('K', k, k is not None and k >= 6.5), ('Na', na, na is not None and (na <= 110 or na >= 170))]:
        if critical:
            severity = 3
            reasons.append(f'{key} {value:g} mmol/L: 독립 응급 안전장치 — 즉시 응급 평가; 자가 교정 금지')
    if severity >= 1:
        reasons = [r for r in reasons if not r.startswith('입력된 정보에서 고위험 신호 미검출')]
    if severity == 3:
        reasons.append('생명 위협 가능: 즉시 119 또는 의료기관 내 응급/소생 평가. ICU/PICU 협진 고려.')
    elif severity == 2:
        reasons.append('즉시 의료진 연락 및 응급 평가; 심한 증상 또는 이동 곤란 시 119')
    return LABELS[severity], list(dict.fromkeys(reasons))
