
from typing import Dict, Any, List
import re

# Public API
def render_adverse_effects(st, drug_keys: List[str], db: Dict[str, Dict[str, Any]]):
    if not drug_keys:
        st.caption("선택된 항암제가 없습니다.")
        return

    # 1) 라벨/키 정리
    label_map = {k: db.get(k, {}).get("alias", k) for k in drug_keys}

    # 2) Ara-C 제형 라디오 (혼합 표기 모두 감지)
    def _is_arac_like(name: str) -> bool:
        s = (name or "").lower()
        return ("ara-c" in s) or ("cytarabine" in s) or ("시타라빈" in s)

    def _arac_formulation_picker(st, db: Dict[str, Dict[str, Any]]):
        opts = []
        label_map2 = {"Ara-C IV":"정맥(IV)","Ara-C SC":"피하(SC)","Ara-C HDAC":"고용량(HDAC)"}
        for key in ["Ara-C IV","Ara-C SC","Ara-C HDAC","Cytarabine IV","Cytarabine SC","Cytarabine HDAC"]:
            if key in db:
                opts.append(key if key.startswith("Ara-C") else key.replace("Cytarabine","Ara-C"))
        opts = sorted(set(opts))
        if not opts:
            return None
        return st.radio("Ara-C 제형 선택", opts, format_func=lambda k: label_map2.get(k, k), key="arac_form_pick")

    # 3) 렌더 루프
    from drug_db import display_label
    arac_rendered = False
    for k in drug_keys:
        if _is_arac_like(k):
            if arac_rendered:
                continue
            arac_rendered = True
            pick = _arac_formulation_picker(st, db)
            if pick:
                k = pick

        rec = db.get(k, {})
        alias = rec.get("alias", k)
        st.write(f"- **{display_label(k, db)}**")

        # 요약 AE
        ae = rec.get("ae", "")
        if ae and "부작용 정보 필요" not in ae:
            st.caption(" · ".join(map(str, ae)) if isinstance(ae, (list, tuple)) else str(ae))
        else:
            st.caption("요약 부작용 정보가 부족합니다.")

        # 모니터링 칩
        _render_monitoring_chips(st, rec)
        checks = rec.get("monitor") or []
        if isinstance(checks, str): checks = [checks]
        for check in _filter_monitor_items(checks):
            st.write(f"- 모니터링: {monitoring_label_ko(check)}")

        # 쉬운말 상세
        _render_ae_detail(st, rec)

        # Cardio-Guard
        _render_cardio_guard(st, dict(rec, alias=f"{k} {alias}"))

        st.divider()


def _render_monitoring_chips(st, rec: Dict[str, Any]):
    chips = []
    ae = rec.get("ae","")
    if not isinstance(ae, str): ae = " ".join(map(str, ae or []))
    if any(x in ae for x in ["골수억제","호중구","혈소판"]):
        chips.append("🩸 일반혈액검사(CBC) 주기 확인")
    if any(x in ae for x in ["고혈압","단백뇨"]):
        chips.append("🩺 혈압/소변 단백 모니터")
    if any(x in ae for x in ["간효소","간독성","황달"]):
        chips.append("🧪 간기능(LFT) 추적")
    if any(x in ae for x in ["신독성","크레아티닌","혈뇨"]):
        chips.append("🧪 신장기능(크레아티닌/eGFR) 추적")
    if any(x in ae for x in ["설사","오심","구토"]):
        chips.append("💧 탈수 주의")
    if "QT" in ae or "QT " in ae:
        chips.append("📈 심전도(ECG) 및 QT 간격 확인")

    if chips:
        st.markdown(" ".join([f"<span class='chip'>{c}</span>" for c in chips]), unsafe_allow_html=True)


def _render_ae_detail(st, rec: Dict[str, Any]):
    det = rec.get("ae_detail") if isinstance(rec, dict) else None
    if not isinstance(det, dict) or not det:
        return
    with st.expander("🔎 자세히 보기 (쉽게 설명)", expanded=False):
        def bullet(title, items):
            if not items: return ""
            lis = "".join([f"<li>{x}</li>" for x in items])
            return f"<p><b>{title}</b></p><ul>{lis}</ul>"
        html = ""
        html += bullet("자주 나타나는 증상", det.get("common"))
        html += bullet("중요한 경고 신호", det.get("serious"))
        html += bullet("관리 팁", det.get("tips"))
        html += bullet("바로 연락해야 할 때", det.get("call"))
        if html:
            st.markdown(f"<div class='ae-detail'>{html}</div>", unsafe_allow_html=True)


def _render_cardio_guard(st, rec: Dict[str, Any]):
    name = (rec.get("alias") or "").lower()
    moa  = (rec.get("moa") or "").lower()
    def any_in(s, kws): 
        return any(k in s for k in kws)
    show_anthr = any_in(name, ["doxorubicin","daunorubicin","idarubicin"]) or "anthracycline" in moa
    show_her2  = any_in(name, ["trastuzumab","pertuzumab","t-dm1","deruxtecan"]) or "her2" in moa
    show_qt    = any_in(name, ["vandetanib","selpercatinib","pralsetinib","osimertinib","lapatinib","entrectinib"]) or ("qt" in (str(rec.get("ae", "")).lower()))
    show_arac  = any_in(name, ["ara-c hdac","cytarabine hdac"])

    if not (show_anthr or show_her2 or show_qt or show_arac):
        return

    bullets = []
    if show_anthr:
        bullets += [
            "누적 용량 추적(도옥소루비신 환산) — 250–300mg/m²: 경계, 400–450mg/m²: 고위험",
            "LVEF: 기저 및 3개월 간격(센터 프로토콜 우선)",
            "LVEF <50% & 10%p 감소 또는 증상성: 일시중단·평가",
            "증상: 숨가쁨·정좌호흡·야간호흡곤란·말초부종·갑작스런 체중↑ → 즉시 상담",
            "고위험군(이전 흉부방사선, 심질환 등): Dexrazoxane 고려"
        ]
    if show_her2:
        bullets += [
            "Trastuzumab 계열: LVEF 기저 및 주기적(보통 q3mo)",
            "LVEF 저하 또는 심부전 증상 시 보류·심장평가"
        ]
    if show_qt:
        bullets += [
            "QT 연장 위험: 기저 ECG ± 추적, K≥4.0 / Mg≥2.0 유지",
            "동시 QT 연장 약물·저칼륨혈증·저마그네슘혈증 교정",
            "실신·심계항진·어지럼 발생 시 즉시 연락"
        ]
    if show_arac:
        bullets += [
            "Ara-C 고용량(HDAC) 드문 심낭염/심낭삼출: 흉통·호흡곤란 시 즉시 보고",
            "증상 시 ECG/심장효소(Troponin) 평가 고려"
        ]
    html = "<ul>" + "".join(f"<li>{b}</li>" for b in bullets) + "</ul>"
    st.markdown("<div class='cardio-guard'><div class='title'>❤️ Cardio-Guard</div>"+html+"</div>", unsafe_allow_html=True)


# --- 모니터링 항목 필터(사용자 혼동 방지) ---
EXCLUDED_MONITOR_TERMS = {"bnp", "nt-probnp", "nt probnp", "nt pro bnp"}

def _filter_monitor_items(items):
    """Hide advanced/ambiguous items like BNP/NT-proBNP from patient-facing UI."""
    out = []
    for it in items or []:
        s = str(it)
        s_low = s.lower()
        if any(term in s_low for term in EXCLUDED_MONITOR_TERMS):
            continue
        out.append(s)
    return out



# [PATCH] Patient-facing monitoring labels; raw clinical metadata unchanged.
_MONITOR_LABELS_KO = {'Allergy': '알레르기 반응', 'BP': '혈압', 'BP(Nira)': '혈압(니라파립)', 'CBC': '일반혈액검사(CBC: 백혈구·혈색소·혈소판 등)', 'CBC 장기 추적': '일반혈액검사(CBC) 장기 추적', 'CBC(Anemia/Platelet)': '일반혈액검사(CBC: 빈혈·혈소판)', 'CBC(Platelet)': '일반혈액검사(CBC: 혈소판)', 'Cold-induced neuropathy': '찬 자극에 따른 신경 증상', 'Cortisol±ACTH': '부신 호르몬 검사(코르티솔, 필요 시 ACTH)', 'Diarrhea': '설사', 'ECG/QT': '심전도(ECG) 및 QT 간격', 'Echo/LVEF': '심장초음파 및 좌심실 박출률(LVEF)', 'Edema': '부종(몸이 붓는 증상)', 'Edema(Doce)': '부종(도세탁셀)', 'Electrolytes': '전해질 검사', 'Fatigue/Nausea': '피로 및 메스꺼움', 'Fever/Sepsis': '발열 및 중증 감염·패혈증 의심 증상', 'Gallstone': '담석 관련 증상', 'Glucose': '혈당 검사', 'Hypersensitivity': '과민반응(알레르기 증상)', 'ILD': '간질성 폐질환(ILD) 의심 증상', 'ILD(deruxte칸)': '간질성 폐질환(ILD) 의심 증상(데룩스테칸)', 'K': '칼륨 검사(K)', 'LFT': '간기능검사(LFT)', 'LVEF': '좌심실 박출률(LVEF: 심장 펌프 기능)', 'Lipids': '혈중 지질 검사', 'Lipids(Lorlatinib)': '혈중 지질 검사(로를라티닙)', 'Mg/K': '마그네슘·칼륨 검사', 'Mg/K/Ca': '마그네슘·칼륨·칼슘 검사', 'Mucositis': '점막염(입안이 헐거나 아픈 증상 등)', 'N/V': '메스꺼움 및 구토', 'Neuropathy': '신경병증(저림·감각 이상 등)', 'Ototoxicity': '청각 독성(이명·청력 저하 등)', 'Photosensitivity': '햇빛에 대한 피부 과민반응', 'Platelet(T-DM1)': '혈소판 검사(T-DM1)', 'Proteinuria(UPCR)': '소변 단백 검사(단백질/크레아티닌 비율, UPCR)', 'QT(ECG)': '심전도(ECG) QT 간격', 'Rash/Diarrhea': '피부 발진 및 설사', 'Rash/Nausea': '피부 발진 및 메스꺼움', 'Renal(eGFR)': '신장기능검사(추정 사구체여과율, eGFR)', 'Sleep/Mood': '수면 및 기분 변화', 'SpO2(if respiratory)': '호흡기 증상이 있을 때 산소포화도(SpO₂)', 'Stool/Fatty stool': '대변 상태 및 지방변', 'TFT': '갑상선기능검사(TFT)', 'Weight': '체중 측정', 'Wound healing/bleeding': '상처 회복 및 출혈', 'iRAE screening': '면역 관련 이상반응 확인(iRAE)', 'BNP/NT-proBNP': '심장 부담 관련 혈액검사(BNP/NT-proBNP)'}

def monitoring_label_ko(value):
    text = str(value).strip()
    return _MONITOR_LABELS_KO.get(text, text)
