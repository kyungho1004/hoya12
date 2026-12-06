"""P0-VITAL isolated module; preserves existing emergency engine."""
import math
import re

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
    return {k: st.session_state.get(wkey("vital_"+k)) for k in
            ("sbp","dbp","spo2","rr","crt","oxygen","avpu","term","bp95s","bp95d")}

def render_vitals(st,wkey):
    for k,label in VITAL_FIELDS:
        st.text_input(label,key=wkey("vital_"+k))
    st.selectbox("산소 공급",["미확인","실내공기","산소 공급 중"],key=wkey("vital_oxygen"))
    st.selectbox("의식 상태(AVPU)",["미확인","A","V","P","U"],key=wkey("vital_avpu"))
    st.checkbox("신생아인 경우 만삭 출생 확인",key=wkey("vital_term"))
    with st.expander("소아 혈압 참고치 (의료진 확인)"):
        st.text_input("연령·성별·신장별 SBP 95백분위(mmHg)",key=wkey("vital_bp95s"))
        st.text_input("연령·성별·신장별 DBP 95백분위(mmHg)",key=wkey("vital_bp95d"))
        st.caption("1–12세: 확인된 참고치만 입력. 미입력 시 AAP 간이 선별만 적용.")

def vital_screen(v, age, hr, temp, symptoms, lactate=None, aki=None, dic=False, fn=False):
    v=v or {}; symptoms=symptoms or {}; notes=[]; missing=[]; severity=0; vals={}
    def flag(n,msg):
        nonlocal severity
        severity=max(severity,n); notes.append(msg)
    for k,raw,lo,hi in [(k,v.get(k),lo,hi) for k,lo,hi in (("sbp",1,350),("dbp",1,250),("spo2",0,100),("rr",0,200),("crt",0,120))]+[("hr",hr,0,350),("temp",temp,20,45)]:
        n=number(raw)
        if n is None or not lo<=n<=hi:
            missing.append(k)
            if raw not in (None,""): flag(1,k+" 입력 범위/형식 확인")
        else: vals[k]=n
    age=number(age)
    if age is None or age>120: age=None; missing.append("확인된 연령")
    s,d,o,r,c,h=(vals.get(k) for k in ("sbp","dbp","spo2","rr","crt","hr"))
    av=v.get("avpu"); oxygen=v.get("oxygen")
    if av not in ("A","V","P","U"): missing.append("AVPU")
    if oxygen not in ("실내공기","산소 공급 중"): missing.append("산소 공급")
    mapv=None
    if s is not None and d is not None:
        if d>=s: flag(1,"혈압 조합 오류: DBP ≥ SBP, 즉시 재측정")
        else: mapv=(s+2*d)/3
    low=None; tach=False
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
        if r is not None and not rrlo<=r<=rrhi: flag(1,"연령별 RR 참고범위 이탈")
    if s is not None and low is not None and s<low: flag(3,"연령별 수축기 저혈압: 쇼크/관류 저하 즉시 평가")
    if age is not None and age>=18 and mapv is not None and mapv<65: flag(2,"성인 추정 MAP <65: 관류 평가 필요")
    if o is not None:
        if o<90: flag(3,"SpO₂ <90%: 중증 저산소혈증 위험")
        elif o<94: flag(2,"SpO₂ 90–93%: 저산소혈증 평가 필요")
        if oxygen=="산소 공급 중" and o<94: flag(3,"산소 공급 중에도 SpO₂ <94%: 호흡부전 위험")
    if h==0 or r==0: flag(3,"맥박/호흡 0 입력: 즉시 실제 상태 확인 및 119")
    if av in ("V","P","U") or symptoms.get("confusion"): flag(3,"의식 저하: 즉시 소생 평가")
    if c is not None and c>2: flag(1,"CRT 지연: 측정 환경 및 말초 관류 재평가")
    if c is not None and c>=3 and (tach or symptoms.get("oliguria") or (number(lactate) or 0)>=2): flag(3,"말초 관류 저하 조합: 정상 혈압에서도 쇼크 가능")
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
                severe=False
                if (s is not None and s>=140) or (d is not None and d>=90): flag(2,"소아 현저한 혈압 상승: 즉시 평가")
        else:
            bs,bd=120,80
            severe=(s is not None and s>=180) or (d is not None and d>=120)
            if severe: flag(2,"현저한 혈압 상승: 즉시 평가")
            elif age<18 and ((s is not None and s>=140) or (d is not None and d>=90)): flag(2,"청소년 2단계 혈압 범위: 신속 평가")
        high=(s is not None and s>=bs) or (d is not None and d>=bd)
        if high: flag(1,"혈압 상승 선별: 적절한 커프 및 반복 측정 필요 (확진 아님)")
        if high and (symptoms.get("confusion") or symptoms.get("thunderclap") or symptoms.get("chest_pain") or symptoms.get("dyspnea") or symptoms.get("visual_change") or aki in (2,3)):
            flag(3,"혈압 상승과 급성 장기손상 의심 소견: 고혈압성 응급 감별")
    elif age is not None: missing.append("영아 고혈압 전용 기준")
    lc=number(lactate)
    if lc is not None and lc>=4 and (fn or dic or aki in (2,3) or tach or (c is not None and c>=3)): flag(3,"고 Lactate와 동반 위험 소견: 중환자 평가 고려")
    if fn and dic and aki in (2,3): flag(3,"FN·DIC·AKI 동반: 다장기 기능장애 위험")
    if missing: notes.append("미평가/미확인: "+", ".join(missing))
    return {"severity":severity,"notes":notes,"values":vals,"map":mapv,"missing":missing,"oxygen":oxygen,"avpu":av}

def vital_summary(result):
    labels=dict(VITAL_FIELDS); labels.update(hr="HR(bpm)",temp="BT(℃)")
    lines=[f"{labels[k]}: {n:g}" for k,n in result["values"].items()]
    if result["map"] is not None: lines.append(f"추정 MAP(mmHg): {result['map']:.1f}")
    lines.extend(["산소 공급: "+str(result['oxygen'] or '미확인'),"AVPU: "+str(result['avpu'] or '미확인')])
    return lines

def merge_vital_level(level,reasons,result):
    old=2 if level.startswith("🚨") else 1 if level.startswith("🟧") and "평가 제한" not in level else 0
    n=max(old,result["severity"])
    labels=["⚪ LEVEL 0 — 특이 경보 없음/평가 제한","🟧 LEVEL 1 — 주의 및 재평가","🚨 LEVEL 2 — 응급","🚨 LEVEL 3 — 중환자 고위험"]
    reasons=list(reasons)+result["notes"]
    if n==3: reasons.append("즉시 응급/소생 평가 및 ICU/PICU 협진 고려; 입실 확정 아님. 119 이용 고려")
    elif n==2: reasons.append("즉시 의료진 연락 및 응급 평가")
    return labels[n],list(dict.fromkeys(reasons))
