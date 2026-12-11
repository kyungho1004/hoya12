"""P0-VITAL isolated module; preserves existing emergency engine."""
import math
import re

TRIAGE_RUNTIME_REVISION = "RC8"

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


VITAL_FIELDS = (("sbp","수축기 혈압(mmHg)"),("dbp","이완기 혈압(mmHg)"),
                ("spo2","SpO₂(%)"),("rr","호흡수(회/min)"),("crt","CRT(초)"))

def vital_inputs(st, wkey):
    values = {k: st.session_state.get(wkey("vital_"+k)) for k in
            ("sbp","dbp","spo2","rr","crt","oxygen","avpu","term","bp95s","bp95d","fever_history")}
    values["adult_mode"] = st.session_state.get(wkey("is_peds")) is False
    return values

def render_vitals(st,wkey):
    fields = (
        ("sbp", "수축기 혈압 (위 숫자, mmHg)", "예: 120", "혈압계의 SYS 또는 위 숫자. 안정 상태에서 적절한 크기의 커프로 측정하세요."),
        ("dbp", "이완기 혈압 (아래 숫자, mmHg)", "예: 80", "혈압계의 DIA 또는 아래 숫자."),
        ("spo2", "혈중 산소포화도 (SpO₂, %)", "예: 98", "산소포화도 측정기의 SpO₂ 숫자. 손을 따뜻하게 하고 움직이지 않은 상태에서 안정된 값을 확인하세요."),
        ("rr", "호흡수 (회/분)", "예: 18", "안정 상태에서 가슴이나 배가 올라왔다 내려오는 것을 한 번으로 세어 1분간 측정하세요."),
    )
    left, right = st.columns(2)
    for col, group in ((left, fields[:2]), (right, fields[2:])):
        with col:
            for k,label,example,help_text in group:
                st.text_input(label,key=wkey("vital_"+k),placeholder=example,help=help_text)
    st.checkbox("최근 24시간 이내 38℃ 이상 발열이 있었음", key=wkey("vital_fever_history"), help="해열 후 현재 체온이 내려갔더라도 실제 측정한 발열이 있었다면 체크하세요. 새 환자 평가 시 다시 확인하세요.")
    st.selectbox("현재 산소 공급 여부",["미확인","실내공기","산소 공급 중"],key=wkey("vital_oxygen"),help="산소 치료를 받지 않고 있다면 실내공기를 선택하세요. 처방된 산소를 임의로 중단하지 마세요.")
    avpu_labels = {"미확인":"미확인 / 잘 모르겠음", "A":"A — 깨어 있고 평소처럼 반응함", "V":"V — 불러야 반응함", "P":"P — 의료진 확인: 통증에만 반응함", "U":"U — 반응 없음"}
    st.selectbox("의식 및 반응 상태 (AVPU)",list(avpu_labels),key=wkey("vital_avpu"),format_func=avpu_labels.__getitem__,help="통증 자극을 직접 시행하지 마세요. 새로 발생한 의식 저하나 반응 없음은 병원 밖에서는 즉시 119 신고, 병원 안에서는 즉시 의료진 호출이 필요합니다.")
    with st.expander("손톱을 눌렀다 뗀 뒤 색이 돌아오는 시간 (선택)"):
        st.text_input("손톱 색이 돌아오는 시간 (CRT, 초)",key=wkey("vital_crt"),placeholder="예: 1.5",help="따뜻한 환경에서 손톱을 약 5초간 눌렀다가 떼고 원래 색으로 돌아오는 시간을 측정하세요. 확인하기 어렵다면 빈칸으로 두세요.")
        st.caption("추위, 조명, 매니큐어 등에 영향을 받습니다. 정상처럼 보여도 쇼크를 배제할 수 없습니다.")
    with st.expander("신생아·소아 전문 참고치 (선택)"):
        st.checkbox("신생아인 경우 만삭 출생 확인",key=wkey("vital_term"))
        st.text_input("연령·성별·신장별 SBP 95백분위(mmHg)",key=wkey("vital_bp95s"))
        st.text_input("연령·성별·신장별 DBP 95백분위(mmHg)",key=wkey("vital_bp95d"))
        st.caption("1–12세: 의료진이 확인한 참고치만 입력. 미입력 시 AAP 간이 선별만 적용.")

def vital_screen(v, age, hr, temp, symptoms, lactate=None, aki=None, dic=False, fn=False):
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
    # Out-of-range measurements are not accepted as valid, but must not hide danger.
    for key, raw, condition in (
        ('심박수', hr, lambda n: n > 350),
        ('호흡수', v.get('rr'), lambda n: n > 200),
        ('수축기 혈압', v.get('sbp'), lambda n: n == 0 or n > 350),
        ('이완기 혈압', v.get('dbp'), lambda n: n > 250),
        ('CRT', v.get('crt'), lambda n: n > 120),
    ):
        n = number(raw)
        if n is not None and condition(n):
            flag(3, f'{key} 극단적 입력: 측정값·단위 즉시 확인; 실제 상태가 위급할 가능성으로 응급 평가 지연 금지')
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
            # Preserve potential hypotension even when the pair cannot be trusted.
            cutoff = (60 if age is None or age < 28/365.25 else 70 if age < 1 else 70+2*int(age) if age < 11 else 90)
            if s < cutoff:
                flag(3, "혈압 조합 오류와 잠재적 중증 저혈압: 즉시 재측정 및 응급 평가 지연 금지")
            elif age is None and s < 70:
                flag(2, "혈압 조합 오류와 잠재적 저혈압: 즉시 의료진 평가")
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
    # Provisional conservative safety policy; not a heatstroke diagnosis.
    if temp not in (None, "") and bt is None:
        flag(1, "체온 입력 확인 필요: 소수점·섭씨 단위 확인 및 즉시 재측정. 정상 판정 불가; 위급 증상이 있으면 응급 평가 지연 금지.")
    if bt is not None and bt >= 40:
        flag(2, "중증 고체온 가능(40℃ 이상): 즉시 의료진 평가 및 재측정; 의식 변화 동반 시 119")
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
    if c is not None and c>=3 and tachypnea: flag(2,"빈호흡 및 CRT 지연 동반: 안정 상태 재측정 및 즉시 응급 평가")
    if c is not None and c>2: flag(1,"CRT 지연: 측정 환경 및 말초 관류 재평가")
    # Conservative infant perfusion floor; not a diagnosis of shock.
    if age is not None and age < 0.25 and c is not None and c >= 3:
        flag(2,"생후 3개월 미만 영아의 CRT 3초 이상: 말초 관류 저하 가능, 즉시 응급실 평가")
    if c is not None and c>=3 and (tach or symptoms.get("oliguria") or (number(lactate) or 0)>=2): flag(3,"말초 관류 저하 및 저혈압 동반: 쇼크 위험" if s is not None and low is not None and s<low and (d is None or d<s) else "말초 관류 저하 조합: 혈압과 무관하게 쇼크 가능")
    if symptoms.get("chest_pain") is True: flag(2,"흉통: 즉시 의료진 연락 및 응급 평가")
    if symptoms.get("dyspnea") is True: flag(2,"호흡곤란: 즉시 의료진 연락 및 응급 평가")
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
    # RC3: conditional adult-mode screening, never impute a confirmed age.
    # Reuse existing adult severe BP threshold; compound escalation needs review.
    if age is None and v.get("adult_mode") is True:
        severe_bp = (s is not None and s >= 180) or (d is not None and d >= 120)
        high_hr = h is not None and h > 100
        high_rr = r is not None and r > 20
        if (s is not None and s >= 140) or (d is not None and d >= 90):
            flag(1, "성인 모드 조건부 선별: 혈압 상승; 연령 확인 및 안정 상태 재측정")
        elif (s is not None and s >= 120) or (d is not None and d >= 80):
            notes.append("혈압 건강관리 참고(성인 모드): 연령 확인 및 반복 측정 (응급도 상승 근거 아님)")
        if severe_bp:
            flag(2, "성인 모드 조건부 선별: 현저한 혈압 상승(SBP ≥180 또는 DBP ≥120); 즉시 의료진 평가 및 재측정, 급성 장기손상 증상 확인; 고혈압성 응급 확정 아님")
            if any(symptoms.get(k) for k in ("confusion", "thunderclap", "chest_pain", "dyspnea", "visual_change")) or aki in (2, 3):
                flag(3, "현저한 혈압 상승과 급성 장기손상 의심 소견: 즉시 응급 평가")
        if high_hr:
            flag(1, "성인 모드 조건부 선별: 빈맥 가능(HR >100); 연령 및 안정 상태 확인")
        if high_rr:
            flag(1, "성인 모드 조건부 선별: 빈호흡 가능(RR >20); 연령 및 안정 상태 확인")
        if sum((severe_bp, high_hr, high_rr, c is not None and c > 2)) >= 2:
            flag(1, "복합 활력징후 이상: 성인 모드 조건부 선별; 반복 측정 및 관류·통증·감염·동반 증상 평가; 조합만으로 응급도 추가 상향하지 않음")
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
    if n >= 1:
        reasons = [r for r in reasons if not r.startswith("입력된 정보에서 고위험 신호 미검출")]

    if n==3: reasons.append("생명 위협 가능: 병원 밖에서는 즉시 119 신고. 검사 입력을 기다리지 마세요. 의료기관에서는 즉시 응급/소생 평가 및 ICU/PICU 협진 고려; 입실 확정 아님.")
    elif n==2: reasons.append("즉시 의료진 연락 및 응급 평가")
    return labels[n],list(dict.fromkeys(reasons))


def independent_triage(v, age, hr, temp, symptoms=None):
    """Vital-only screening; no laboratory or diagnosis dependencies."""
    result = vital_screen(v, age, hr, temp, symptoms or {})
    return (*merge_vital_level("", [], result), result)


def render_independent_triage(st, wkey, age, hr, temp):
    symptoms = {name: st.session_state.get(wkey("sym_"+widget), False) for name, widget in (("confusion","confusion"),("dyspnea","dyspnea"),("chest_pain","chest"),("thunderclap","thunderclap"),("visual_change","visual_change"),("oliguria","oliguria"))}
    hr = st.session_state.get(wkey("cur_hr"), hr)
    temp = st.session_state.get(wkey("cur_temp"), temp)
    level, reasons, result = independent_triage(vital_inputs(st,wkey), age, hr, temp, symptoms)
    st.subheader("활력징후·응급 증상 평가")
    st.caption("혈액검사·암 진단·항암제 입력 없이 평가합니다. 홈에서 선택한 응급 증상도 반영합니다. 검사 기반 위험은 별도 통합 평가 대상입니다.")
    if age is None:
        st.caption("연령별 평가를 위해 왼쪽 프로필에서 나이를 입력하세요. 연령 미확인 상태에서도 산소포화도·의식 등은 평가합니다.")
    values = result["values"]
    st.caption("실제 평가 입력: 나이 " + (f"{age*365.25:.1f}일" if age is not None and age < 28/365.25 else f"{age*12:g}개월" if age is not None and age < 1 else f"{age:g}세" if age is not None else "미확인") + " / 체온 " + (f"{values['temp']:g}℃" if 'temp' in values else "미확인") + " / CRT " + (f"{values['crt']:g}초" if 'crt' in values else "미확인") + " / AVPU " + str(result.get("avpu") or "미확인") + " / 최근 발열 " + ("있음" if st.session_state.get(wkey("vital_fever_history")) is True else "미확인/선택 안 함"))
    if result["severity"] >= 2:
        st.error(level)
    elif result["severity"] == 1:
        st.warning(level)
    else:
        st.info(level + " — 안전 보장 아님")
    from safety_precision import action_priority
    for reason in action_priority(level, reasons, st.session_state.get(wkey("patient_location_v1")), show_low=True):
        st.write("• " + reason)
    if result["map"] is not None:
        st.caption(f"추정 평균동맥압(MAP): {result['map']:.1f} mmHg")
    st.caption("미측정 값은 정상으로 간주하지 않습니다. 심한 호흡곤란, 새로 발생한 의식저하 또는 반응 없음은 수치와 관계없이 병원 밖에서는 즉시 119 신고, 병원 안에서는 즉시 의료진 호출이 필요합니다.")
