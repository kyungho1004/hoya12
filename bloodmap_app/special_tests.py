
# -*- coding: utf-8 -*-
"""
특수검사 UI/해석 모듈 (카테고리 토글 + 즐겨찾기)
- ✅ 소변검사/혈구지수/보체/지질/심부전/당/심장·근육/간담도/췌장/응고/염증/젖산
- ✅ 모든 입력 라벨을 영어+한글 병기(예: "UPCR (Protein/Cr, 단백/크레아티닌 비율)")
- ✅ UPCR/ACR 10000 초과 시 '단일 라인' 경고(극고값 + 단위/입력 오류 가능성)
"""
from __future__ import annotations
from typing import List, Optional
import streamlit as st

def _num(x):
    from emergency_engine import parse_lab_number
    return parse_lab_number(x)


def _flag(kind: Optional[str]) -> str:
    return {"ok":"🟢 정상", "warn":"🟡 주의", "risk":"🚨 위험"}.get(kind or "", "")

def _emit(lines: List[str], kind: Optional[str], msg: str):
    tag = _flag(kind)
    lines.append(f"{tag} {msg}" if tag else msg)

def _tog_key(name: str) -> str: return f"tog_{name}"
def _fav_key(name: str) -> str: return f"fav_{name}"

SECTIONS = [
    ("소변검사 (Urinalysis)", "urine"),
    ("혈구지수/망상 (RBC Indices / Reticulocyte)", "rbcidx"),
    ("보체 (Complement C3/C4/CH50)", "complement"),
    ("지질검사 (Lipid: TC/TG/HDL/LDL)", "lipid"),
    ("심부전 지표 (BNP / NT-proBNP)", "heartfail"),
    ("당 검사 (Glucose: FPG/PPG)", "glucose"),
    ("심장/근육 (CK / CK-MB / Troponin)", "cardio"),
    ("간담도 (GGT / ALP)", "hepatobiliary"),
    ("췌장 (Amylase / Lipase)", "pancreas"),
    ("응고 (PT-INR / aPTT / Fibrinogen / D-dimer)", "coag"),
    ("염증 (ESR / Ferritin / PCT·Procalcitonin)", "inflammation"),
    ("젖산 (Lactate)", "lactate"),
]

def _fav_list():
    st.session_state.setdefault("fav_tests", [])
    return st.session_state["fav_tests"]

def _selection_key():
    return str(st.session_state.get("key", "guest#PIN")) + ":stx:selected"


def _selected_groups():
    valid = {sec_id for _, sec_id in SECTIONS}
    return [k for k in st.session_state.get(_selection_key(), []) if k in valid]


def _save_selection():
    key = _selection_key()
    st.session_state[key] = list(st.session_state.get(key + ":widget", []))


def _add_favorite(sec_id):
    key = _selection_key()
    selected = list(dict.fromkeys(_selected_groups() + [sec_id]))
    st.session_state[key] = selected
    st.session_state[key + ":widget"] = selected


def critical_inputs(raw=False):
    prefix = str(st.session_state.get("key", "guest#PIN")) + ":dic:"
    result = {}
    for group, keys in (("coag", ("inr","aptt","fib","dd","pt","control","uln","unit","category","context","reference_confirm")), ("lactate", ("lactate",)), ("inflammation", ("pct",))):
        if group in _selected_groups():
            result.update({k: st.session_state.get(prefix+k) for k in keys})
    if raw: return result
    from emergency_engine import validate_coag_inputs
    return validate_coag_inputs(result)[0]


def special_tests_ui() -> List[str]:
    prefix = str(st.session_state.get("key", "guest#PIN")) + ":dic:"
    lines: List[str] = []
    raw_results: List[str] = []

    def _record_input(label, **kwargs):
        kwargs.setdefault("key", prefix+"input:"+label)
        raw = st.text_input(label, **kwargs)
        if str(raw).strip():
            value = _num(raw)
            if value is None or value < 0:
                st.warning(f"{label}: 0 이상의 숫자를 입력하세요.")
                raw_results.append(f"입력 오류: {label} — 재확인 필요")
                return ""
            if kwargs.get("key") in (prefix+"pt", prefix+"control", prefix+"uln"):
                return raw
            raw_results.append(f"검사값: {label}: {value:g}")
        return raw

    with st.expander("🧪 특수검사 (선택 입력)", expanded=True):
        st.caption("검사 종류를 검색하여 선택하세요. 선택한 검사 그룹만 표시됩니다.")
        st.caption("선택 해제하면 해당 검사 입력 및 평가에서 제외됩니다. 기존 이상 결과가 사라져도 정상이라는 뜻은 아닙니다.")
        favs = _fav_list()
        labels = {sec_id: title for title, sec_id in SECTIONS}
        key = _selection_key()
        widget_key = key + ":widget"
        if widget_key not in st.session_state:
            st.session_state[widget_key] = _selected_groups()
        selected = st.multiselect("특수검사 선택 (복수 선택 가능)", list(labels),
                                  format_func=labels.__getitem__, key=widget_key,
                                  on_change=_save_selection, placeholder="검사 이름 검색 또는 선택")
        st.session_state[key] = list(selected)
        if favs:
            with st.expander("⭐ 즐겨찾기", expanded=False):
                for sec_id in favs:
                    if sec_id in labels:
                        st.button("★ " + labels[sec_id], key=key+":chip:"+sec_id,
                                  on_click=_add_favorite, args=(sec_id,))
        for title, sec_id in SECTIONS:
            if sec_id not in selected:
                continue
            c1, c2 = st.columns([0.8, 0.2])
            with c1:
                st.markdown("**" + title + "**")
            with c2:
                isfav = sec_id in favs
                if st.button("★" if isfav else "☆", key=key+":fav:"+sec_id):
                    if isfav: favs.remove(sec_id)
                    else: favs.append(sec_id)
                    st.rerun()

            # --- 소변검사 / Urinalysis ---
            if sec_id == "urine":
                st.markdown("**요시험지/현미경 (Dipstick / Microscopy)**")
                row1 = st.columns(6)
                with row1[0]: alb = st.selectbox("Albumin (알부민뇨)", ["미확인","없음","+","++","+++"], index=0, key=prefix+"qual:Albumin (알부민뇨)")
                with row1[1]: hem = st.selectbox("Hematuria/Blood (혈뇨/잠혈)", ["미확인","없음","+","++","+++"], index=0, key=prefix+"qual:Hematuria/Blood (혈뇨/잠혈)")
                with row1[2]: glu = st.selectbox("Glucose (요당)", ["미확인","없음","+","++","+++"], index=0, key=prefix+"qual:Glucose (요당)")
                with row1[3]: nit = st.selectbox("Nitrite (아질산염)", ["미확인","없음","+","++","+++"], index=0, key=prefix+"qual:Nitrite (아질산염)")
                with row1[4]: leu = st.selectbox("Leukocyte esterase (백혈구 에스테라제)", ["미확인","없음","+","++","+++"], index=0, key=prefix+"qual:Leukocyte esterase (백혈구 에스테라제)")
                with row1[5]: sg  = _record_input("Specific gravity (요비중)", placeholder="예: 1.015")

                row2 = st.columns(4)
                with row2[0]: rbc  = _num(_record_input("RBC (/HPF, 적혈구/고배율 시야당)", placeholder="예: 0~2 정상, 3↑ 비정상"))
                with row2[1]: wbc  = _num(_record_input("WBC (/HPF, 백혈구/고배율 시야당)", placeholder="예: 0~4 정상, 5↑ 비정상"))
                with row2[2]: upcr = _num(_record_input("UPCR (Protein/Cr, 단백/크레아티닌 비율, mg/gCr)", placeholder="예: 120"))
                with row2[3]: acr  = _num(_record_input("ACR (Albumin/Cr, 알부민/크레아티닌 비율, mg/gCr)", placeholder="예: 25"))

                if "미확인" in (alb, hem, glu, nit, leu):
                    _emit(lines, None, "요시험지 일부 미확인: 음성으로 간주하지 않음")
                # 시험지/정성
                if alb in ("+","++","+++"): _emit(lines, "warn" if alb in ["+","++"] else "risk", f"알부민뇨 {alb} → 단백뇨 평가 필요")
                if hem in ("+","++","+++"): _emit(lines, "warn" if hem in ["+","++"] else "risk", f"혈뇨(잠혈) {hem} → 요로계 출혈/염증 가능")
                if glu in ("+","++","+++"): _emit(lines, "warn", f"요당 {glu} → 당뇨/세뇨관 이상 가능, 혈당 확인")
                if nit in ("+","++","+++"): _emit(lines, "warn", f"아질산염 {nit} → 세균성 요로감염 가능")
                if leu in ("+","++","+++"): _emit(lines, "warn" if leu in ["+","++"] else "risk", f"Leukocyte esterase {leu} → 백혈구뇨/요로감염 가능")

                # 현미경 수치
                if rbc is not None:
                    if rbc >= 25: _emit(lines, "risk", f"RBC {rbc}/HPF (다량) → 결석/종양/사구체 질환 등 평가 필요")
                    elif rbc >= 3: _emit(lines, "warn", f"RBC {rbc}/HPF (현미경적 혈뇨)")
                if wbc is not None:
                    if wbc >= 20: _emit(lines, "risk", f"WBC {wbc}/HPF (다량) → 급성 요로감염/신우신염 의심")
                    elif wbc >= 5: _emit(lines, "warn", f"WBC {wbc}/HPF (백혈구뇨)")

                # UPCR/ACR 해석 (고값>10000은 '단일 라인'으로 정리)
                if upcr is not None:
                    if upcr > 10000:
                        _emit(lines, "risk", f"UPCR {upcr} mg/gCr → 신증후군 범위(극고값). 단위/입력 오류 가능성도 있어 검사실/의료진에게 문의하세요.")
                    elif upcr >= 3500:
                        _emit(lines, "risk", f"UPCR {upcr} mg/gCr ≥ 3500 → 신증후군 범위 단백뇨 가능")
                    elif upcr >= 500:
                        _emit(lines, "warn", f"UPCR {upcr} mg/gCr 500~3499 → 유의한 단백뇨")
                    elif upcr >= 150:
                        _emit(lines, "warn", f"UPCR {upcr} mg/gCr 150~499 → 경미~중등 단백뇨")
                if acr is not None:
                    if acr > 10000:
                        _emit(lines, "risk", f"ACR {acr} mg/gCr → A3(중증) 범위(극고값). 단위/입력 오류 가능성도 있어 검사실/의료진에게 문의하세요.")
                    elif acr >= 300:
                        _emit(lines, "risk", f"ACR {acr} mg/gCr ≥ 300 → 알부민뇨 A3(중증)")
                    elif acr >= 30:
                        _emit(lines, "warn", f"ACR {acr} mg/gCr 30~299 → 알부민뇨 A2(중등)")
                    elif acr < 30:
                        _emit(lines, "ok",  f"ACR {acr} mg/gCr < 30 → A1 범주")

                # 패턴 종합
                uti_flag = ((wbc is not None and wbc >= 5) or leu in ("+","++","+++") or nit in ("+","++","+++"))
                if uti_flag:
                    _emit(lines, "warn", "요로감염 의심 패턴 → 요배양/항생제 필요성 상담")

            # --- 혈구지수/망상 / RBC Indices & Reticulocytes ---
            elif sec_id == "rbcidx":
                g1, g2, g3, g4 = st.columns(4)
                with g1: mcv = _num(_record_input("MCV (Mean Corpuscular Volume, 평균적혈구용적, fL)",  placeholder="예: 75"))
                with g2: mch = _num(_record_input("MCH (Mean Corpuscular Hemoglobin, 평균적혈구혈색소량, pg)",  placeholder="예: 26"))
                with g3: rdw = _num(_record_input("RDW (Red Cell Distribution Width, 적혈구분포폭, %)",   placeholder="예: 13.5"))
                with g4: ret = _num(_record_input("Reticulocyte (망상적혈구, %)", placeholder="예: 1.0"))
                # MCV
                if mcv is not None:
                    if mcv < 80: _emit(lines, "warn", f"MCV {mcv} < 80 → 소구성 빈혈(철결핍/지중해빈혈 등) 감별")
                    elif mcv > 100: _emit(lines, "warn", f"MCV {mcv} > 100 → 대구성 빈혈(B12/엽산/간질환/골수이상) 감별")
                    else: _emit(lines, "ok", f"MCV {mcv} 정상범위(80~100)")
                # RDW
                if rdw is not None:
                    if rdw > 14.5: _emit(lines, "warn", f"RDW {rdw}% ↑ → 적혈구 크기 불균일(철결핍/혼합결핍) 의심")
                # 조합 규칙
                if mcv is not None and rdw is not None:
                    if mcv < 80 and rdw > 14.5:
                        _emit(lines, "warn", "소구성 + RDW 증가 → **철결핍** 가능성 높음")
                    if mcv < 80 and (rdw <= 14.5):
                        _emit(lines, "warn", "소구성 + RDW 정상 → **지중해 빈혈 보인자** 감별")
                    if mcv > 100 and (ret is not None and ret < 0.5):
                        _emit(lines, "warn", "대구성 + 망상 저하 → **B12/엽산 결핍** 등 생성 저하형")
                # Retic
                if ret is not None:
                    if ret >= 2.0:
                        _emit(lines, "warn", f"Reticulocyte {ret}% ↑ → 용혈/실혈 회복기 등 생산 증가 소견")
                    elif ret < 0.5:
                        _emit(lines, "warn", f"Reticulocyte {ret}% ↓ → 조혈 저하(골수억제/영양결핍) 의심")

            elif sec_id == "complement":
                d1,d2,d3 = st.columns(3)
                with d1: c3   = _num(_record_input("C3 (Complement 3, 보체 C3, mg/dL)", placeholder="예: 90"))
                with d2: c4   = _num(_record_input("C4 (Complement 4, 보체 C4, mg/dL)", placeholder="예: 20"))
                with d3: ch50 = _num(_record_input("CH50 (Total Complement Activity, 총보체활성, U/mL)", placeholder="예: 50"))
                if c3 is not None and c3 < 85: _emit(lines, "warn", f"C3 낮음({c3}) → 면역복합체 질환/활성화 가능성")
                if c4 is not None and c4 < 15: _emit(lines, "warn", f"C4 낮음({c4}) → 보체소모/면역 이상 가능성")
                if ch50 is not None:
                    if ch50 < 30: _emit(lines, "risk", f"CH50 {ch50} (낮음) → 보체 결핍/소모 의심")
                    elif ch50 < 40: _emit(lines, "warn", f"CH50 {ch50} (경도 저하) → 추적 필요")

            elif sec_id == "lipid":
                l1,l2,l3,l4 = st.columns(4)
                with l1: tc  = _num(_record_input("Total Cholesterol (총콜레스테롤, mg/dL)", placeholder="예: 180"))
                with l2: tg  = _num(_record_input("Triglyceride (중성지방, mg/dL)", placeholder="예: 120"))
                with l3: hdl = _num(_record_input("HDL (고밀도지단백, mg/dL)", placeholder="예: 55"))
                with l4: ldl = _num(_record_input("LDL (저밀도지단백, mg/dL)", placeholder="예: 110"))
                if tc is not None and tc >= 240: _emit(lines, "risk", f"총콜레스테롤 {tc} ≥ 240 → 고지혈증 가능")
                elif tc is not None and tc >= 200: _emit(lines, "warn", f"총콜레스테롤 {tc} 200~239 → 경계역")
                if tg is not None and tg >= 500: _emit(lines, "risk", f"중성지방 {tg} ≥ 500 → 췌장염 위험")
                elif tg is not None and tg >= 200: _emit(lines, "warn", f"중성지방 {tg} 200~499 → 고중성지방혈증")
                if hdl is not None and hdl < 40: _emit(lines, "warn", f"HDL {hdl} < 40 → 낮음")
                if ldl is not None and ldl >= 190: _emit(lines, "risk", f"LDL {ldl} ≥ 190 → 매우 높음")
                elif ldl is not None and ldl >= 160: _emit(lines, "warn", f"LDL {ldl} 160~189 → 높음")
                elif ldl is not None and ldl >= 130: _emit(lines, "warn", f"LDL {ldl} 130~159 → 경계역")

            elif sec_id == "heartfail":
                h5,h6 = st.columns(2)
                with h5: bnp = _num(_record_input("BNP (B-type Natriuretic Peptide, 뇌나트륨이뇨펩티드, pg/mL)", placeholder="예: 60"))
                with h6: ntp = _num(_record_input("NT-proBNP (N-terminal proBNP, pg/mL)", placeholder="예: 125"))
                if bnp is not None and bnp >= 100: _emit(lines, "warn", f"BNP {bnp} ≥ 100 → 심부전 의심(연령/신장기능 고려)")
                if ntp is not None and ntp >= 900: _emit(lines, "warn", f"NT-proBNP {ntp} 상승 → 연령/신장 기능 고려")

            elif sec_id == "glucose":
                g1,g2,g3 = st.columns(3)
                with g1: fpg  = _num(_record_input("FPG (Fasting Plasma Glucose, 식전혈당, mg/dL)", placeholder="예: 95"))
                with g2: ppg1 = _num(_record_input("PPG 1h (Postprandial 1-hour Glucose, 식후1시간, mg/dL)", placeholder="예: 150"))
                with g3: ppg2 = _num(_record_input("PPG 2h (Postprandial 2-hour Glucose, 식후2시간, mg/dL)", placeholder="예: 120"))
                if fpg is not None:
                    if fpg >= 126: _emit(lines, "risk", f"FPG {fpg} ≥ 126 → 당뇨병 가능성")
                    elif fpg >= 100: _emit(lines, "warn", f"FPG {fpg} 100~125 → 공복혈당장애")
                if ppg1 is not None and ppg1 >= 200: _emit(lines, "warn", f"식후1h {ppg1} ≥ 200 → 고혈당")
                if ppg2 is not None:
                    if ppg2 >= 200: _emit(lines, "risk", f"식후2h {ppg2} ≥ 200 → 당뇨병 가능성")
                    elif ppg2 >= 140: _emit(lines, "warn", f"식후2h {ppg2} 140~199 → 내당능장애")

            elif sec_id == "cardio":
                h1,h2,h3,h4 = st.columns(4)
                with h1: ck   = _num(_record_input("CK (Creatine Kinase, 크레아틴키나아제, U/L)", placeholder="예: 160"))
                with h2: ckmb = _num(_record_input("CK-MB (MB fraction, MB분획, ng/mL)", placeholder="예: 2.5"))
                with h3: troI = _num(_record_input("Troponin I (트로포닌 I, ng/mL)", placeholder="예: 0.01"))
                with h4: troT = _num(_record_input("Troponin T (트로포닌 T, ng/mL)", placeholder="예: 0.005"))
                ulnI = _num(_record_input("ULN for Troponin I (정상상한, ng/mL)", placeholder="예: 0.04"))
                ulnT = _num(_record_input("ULN for Troponin T (정상상한, ng/mL)", placeholder="예: 0.014"))
                if ck is not None:
                    if ck >= 5000: _emit(lines, "risk", f"CK {ck} → 횡문근융해 의심(즉시 상담)")
                    elif ck >= 1000: _emit(lines, "warn", f"CK {ck} → 근손상/운동/약물 영향 가능")
                if ckmb is not None and ckmb >= 5: _emit(lines, "warn", f"CK-MB {ckmb} ≥ 5 → 심근 손상 지표 상승 가능")
                if troI is not None and troI >= (ulnI if ulnI is not None else 0.04): _emit(lines, "risk", f"Troponin I {troI} ≥ ULN → 심근 손상 의심")
                if troT is not None and troT >= (ulnT if ulnT is not None else 0.014): _emit(lines, "risk", f"Troponin T {troT} ≥ ULN → 심근 손상 의심")

            elif sec_id == "hepatobiliary":
                a1,a2 = st.columns(2)
                with a1: ggt = _num(_record_input("GGT (Gamma-GT, 감마지티피, U/L)", placeholder="예: 35"))
                with a2: alp = _num(_record_input("ALP (Alkaline Phosphatase, 알칼리인산분해효소, U/L)", placeholder="예: 110"))
                if ggt is not None and ggt >= 100: _emit(lines, "warn", f"GGT 상승({ggt}) → 담도/약물 영향 가능")
                if alp is not None and alp >= 150: _emit(lines, "warn", f"ALP 상승({alp}) → 담도/골질환 감별")

            elif sec_id == "pancreas":
                p1,p2 = st.columns(2)
                with p1: amy = _num(_record_input("Amylase (아밀라아제, U/L)", placeholder="예: 60"))
                with p2: lip = _num(_record_input("Lipase (리파아제, U/L)", placeholder="예: 40"))
                if amy is not None and amy >= 300: _emit(lines, "warn", f"Amylase 상승({amy}) → 췌장/타장기 영향 가능")
                if lip is not None and lip >= 180:  _emit(lines, "risk", f"Lipase 현저 상승({lip}) → 급성 췌장염 의심")

            elif sec_id == "coag":
                c1,c2,c3,c4 = st.columns(4)
                with c1: inr  = _num(_record_input("PT-INR (프로트롬빈 시간-INR)", key=prefix+"inr", placeholder="예: 1.0"))
                with c2: aptt = _num(_record_input("aPTT (활성화 부분 트롬보플라스틴 시간, sec)", key=prefix+"aptt", placeholder="예: 30"))
                with c3: fib  = _num(_record_input("Fibrinogen (피브리노겐, mg/dL)", key=prefix+"fib", placeholder="예: 300"))
                with c4: dd   = _num(_record_input("D-dimer (디-다이머, µg/mL)", key=prefix+"dd", placeholder="예: 0.3"))
                st.caption("ISTH overt DIC 참고 점수: 동일 검사 시점, 검사실 기준 및 임상적 DIC 관련 기저질환 확인 필요. 소아 검증 제한.")
                _record_input("PT 실측 (sec)", key=prefix+"pt")
                _record_input("PT 정상 대조 (sec)", key=prefix+"control")
                _record_input("D-dimer 검사실 상한 (µg/mL, 동일 단위)", key=prefix+"uln")
                st.checkbox("특이한 검사실 대조값/상한값을 원본과 대조 확인", key=prefix+"reference_confirm")
                from emergency_engine import validate_coag_inputs, number
                clean, errors = validate_coag_inputs(critical_inputs(raw=True))
                for error in errors: _emit(lines, "warn", error)
                for field, label in (("pt","PT 실측 (sec)"),("control","PT 정상 대조 (sec)"),("uln","D-dimer 검사실 상한 (µg/mL, 동일 단위)")):
                    n = number(clean.get(field))
                    if n is not None: raw_results.append(f"검사값: {label}: {n:g}")
                st.selectbox("D-dimer 단위", ["미확인", "FEU", "DDU"], key=prefix+"unit")
                if dd is not None: raw_results.append("D-dimer 단위: " + str(st.session_state.get(prefix+"unit", "미확인")))
                st.selectbox("검사실 fibrin marker 상승 분류", ["미확인", "none", "moderate", "strong"], key=prefix+"category", format_func=lambda x: {"none":"상승 없음","moderate":"중등도 상승","strong":"현저 상승"}.get(x,x))
                st.checkbox("DIC 관련 기저질환 및 동일 시점 검사 확인 (의료진 확인)", key=prefix+"context")
                if inr is not None and inr >= 1.5: _emit(lines, "warn", f"INR {inr} ≥ 1.5 → 응고 저하/간기능 저하 가능")
                if aptt is not None and aptt >= 40: _emit(lines, "warn", f"aPTT {aptt} ≥ 40s → 내인성 경로 지연")
                if fib is not None and fib < 150: _emit(lines, "risk", f"Fibrinogen {fib} < 150 → 소모/간기능 저하")
                if dd is not None:
                    from emergency_engine import number
                    limit = number(clean.get("uln"))
                    if limit and st.session_state.get(prefix+"unit") in ("FEU","DDU"):
                        if dd > limit: _emit(lines, "warn", f"D-dimer {dd} > 검사실 상한 {limit} → 혈전/염증 반응 가능")
                    else: _emit(lines, None, "D-dimer 단위/검사실 상한 미확인: 상승 정도 판정 제한")

            elif sec_id == "inflammation":
                i1,i2,i3 = st.columns(3)
                with i1: esr  = _num(_record_input("ESR (적혈구침강속도, mm/h)", placeholder="예: 10"))
                with i2: ferr = _num(_record_input("Ferritin (페리틴, ng/mL)", placeholder="예: 100"))
                with i3: pct  = _num(_record_input("PCT / Procalcitonin (프로칼시토닌, ng/mL)", key=prefix+"pct", placeholder="예: 0.05"))
                if esr is not None and esr >= 40: _emit(lines, "warn", f"ESR {esr} ≥ 40 → 염증/만성질환 가능")
                if ferr is not None and ferr >= 300: _emit(lines, "warn", f"Ferritin {ferr} ≥ 300 → 염증/철과부하 감별")
                if pct is not None:
                    if pct >= 2: _emit(lines, "risk", f"PCT {pct} ng/mL ≥ 2 → 중증 세균감염 가능성 평가 필요")
                    elif pct >= 0.5: _emit(lines, "warn", f"PCT {pct} ng/mL 0.5 이상 2 미만 → 세균감염 가능성 평가")

                    else: _emit(lines, None, f"PCT {pct} ng/mL: 기존 상승 경고 기준 미만; 감염 배제 불가")
                    _emit(lines, None, "PCT 단독으로 FN/패혈증을 배제하거나 응급도를 낮추지 마세요.")

            elif sec_id == "lactate":
                lc = _num(_record_input("Lactate (젖산, mmol/L)", key=prefix+"lactate", placeholder="예: 1.5"))
                if lc is not None and lc >= 4: _emit(lines, "risk", f"Lactate {lc} ≥ 4 → 고위험, 즉시 응급 평가; 쇼크 확진 아님")
                elif lc is not None and lc >= 2: _emit(lines, "warn", f"Lactate {lc} ≥ 2 → 조직저산소/패혈증 감시")
    from emergency_engine import coagulation_screen
    values = critical_inputs()
    flags, score = coagulation_screen(st.session_state.get(str(st.session_state.get("key", "guest#PIN")) + ":labs_dict", {}), values)
    for flag in flags: _emit(lines, "risk", flag)
    if any(values.get(k) not in (None, "") for k in ("inr","aptt","fib","dd","pt")):
        lines.append("ISTH overt DIC 참고 점수: " + (str(score) + "/8 (5 이상이면 overt DIC 가능성; 확진 아님)" if score is not None else "산출 불가: 필수 검사/단위/임상 확인 필요"))
        lines.append("소아, 항암성 골수억제, 간기능 저하 등에서는 점수 해석 제한; 낮은 점수로 DIC 배제 불가.")
    return raw_results + lines
