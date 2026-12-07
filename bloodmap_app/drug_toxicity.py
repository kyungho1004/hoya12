"""Read-only drug monitoring checklist; not a toxicity diagnosis or CTCAE grade."""
import math

# Explicit mappings, not inferred from broad drug classes or free-text adverse effects.
DOMAINS = {
    "CBC": ("WBC", "ANC", "Hb", "PLT"),
    "CBC(Platelet)": ("PLT",),
    "CBC(Anemia/Platelet)": ("Hb", "PLT"),
    "Platelet(T-DM1)": ("PLT",),
    "LFT": ("AST", "ALT", "T.B"),
    "Renal(eGFR)": ("Cr", "BUN"),
    "Electrolytes": ("K", "Mg", "Ca", "P", "Na", "iCa"),
    "Mg/K": ("Mg", "K"),
    "Glucose": ("Glu",),
}
UNITS = {"WBC":"×10³/µL", "ANC":"/µL", "Hb":"g/dL", "PLT":"×10³/µL", "AST":"U/L", "ALT":"U/L", "T.B":"mg/dL", "Cr":"mg/dL", "BUN":"mg/dL", "K":"mmol/L", "Mg":"mg/dL", "Ca":"mg/dL", "P":"mg/dL", "Na":"mmol/L", "iCa":"mmol/L", "Glu":"mg/dL"}

def numeric(v):
    if isinstance(v, bool): return None
    try: n=float(v)
    except (ValueError, TypeError, OverflowError): return None
    return n if math.isfinite(n) and n>=0 else None

def assess(drugs, db, labs, renal=None):
    renal=renal or {}; result=[]
    for drug in dict.fromkeys(drugs):
        rec=db.get(drug, {})
        monitors=rec.get("monitor", []) if isinstance(rec, dict) else []
        if not isinstance(monitors, (list, tuple)): monitors=[]
        monitors=list(dict.fromkeys(m for m in monitors if isinstance(m,str) and m.strip()))
        fields=list(dict.fromkeys(k for m in monitors for k in DOMAINS.get(m,())))
        values={k:numeric(labs.get(k)) for k in fields}
        # Limited, age-independent high-risk screening; existing emergency engine remains authoritative.
        flags=[]
        for k,limit in (("ANC",500),("PLT",20),("Hb",7),("Mg",1.2),("K",2.5),("iCa",0.9)):
            if k in values and values[k] is not None and values[k]<limit:
                flags.append(f"{k} {values[k]:g} {UNITS[k]}: 낮은 수치, 의료진 확인 필요")
        if values.get("K") is not None and values["K"]>=6:
            flags.append("K ≥6 mmol/L: 기존 응급 평가 확인")
        r={}
        if "Renal(eGFR)" in monitors:
            for k in ("eGFR","AKI_stage","urine_ml_kg_h"):
                r[k]=numeric(renal.get(k))
            if r["AKI_stage"] is not None and r["AKI_stage"]>=1:
                flags.append("기존 신기능 평가: AKI 기준 충족 가능")
        result.append(dict(drug=drug, monitors=monitors, values=values, renal=r, flags=flags,
                           other=[m for m in monitors if m not in DOMAINS]))
    return result

def render(st, drugs, db, labs, renal, context):
    with st.expander("항암제별 독성 모니터링 (참고)", expanded=False):
        st.caption("선택 약물은 투여 계획일 수도 있습니다. 검사 이상은 약제 독성 확진이 아니며 정상 수치도 독성을 배제하지 않습니다. 기존 응급 경보를 우선 확인하세요. CTCAE 등급·투약 중단/감량 자동 결정 없음.")
        st.write("치료 단계/Day/최근 투약 입력: " + " / ".join(str(x or "미확인") for x in context))
        st.caption("시간축은 입력 참고용이며 약제별 실제 투약 시점이나 인과관계를 확인하지 않습니다.")
        for row in assess(drugs, db, labs, renal):
            st.markdown("**"+row["drug"]+"**")
            if not row["monitors"]: st.warning("등록된 모니터링 정보 없음 — 평가 제한")
            for k,v in row["values"].items():
                st.write(f"{k}: {v:g} {UNITS[k]}" if v is not None else f"{k}: 미평가")
            for k,v in row["renal"].items():
                st.write(f"{k}: {v:g}" if v is not None else f"{k}: 미평가")
            for flag in row["flags"]: st.warning(flag)
            if row["other"]: st.write("별도 검사/증상 확인 필요 (자동 평가하지 않음): " + ", ".join(row["other"]))
            st.caption("간기능 이상 등은 검사실 참고치·기저치·치료 프로토콜과 함께 의료진이 평가해야 합니다.")
