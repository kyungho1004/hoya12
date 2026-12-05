# -*- coding: utf-8 -*-
from typing import Dict, List, Any

# -----------------------------
# Korean label helpers
# -----------------------------
def _is_korean(s: str) -> bool:
    return any('\uac00' <= ch <= '\ud7a3' for ch in (s or ""))

def _norm(s: str) -> str:
    if not s:
        return ""
    s2 = (s or "").strip()
    code = s2.upper().replace(" ", "")
    # normalize common codes
    CODE_ALIASES = {
        "DLBCL": "DLBCL", "PMBCL": "PMBCL", "HGBL": "HGBL", "BL": "BL",
        "APL": "APL", "AML": "AML", "ALL": "ALL", "CML": "CML", "CLL": "CLL", "PCNSL": "PCNSL"
    }
    return CODE_ALIASES.get(code, s2)

# Korean display names (병기)
DX_KO: Dict[str, str] = {
    # Hematology
    "APL": "급성 전골수성 백혈병",
    "AML": "급성 골수성 백혈병",
    "ALL": "급성 림프구성 백혈병",
    "CML": "만성 골수성 백혈병",
    "CLL": "만성 림프구성 백혈병",
    "PCNSL": "원발성 중추신경계 림프종",

    # Lymphoma (with common Korean synonyms)
    "DLBCL": "미만성 거대 B세포 림프종",
    "B거대세포종": "미만성 거대 B세포 림프종",
    "B 거대세포종": "미만성 거대 B세포 림프종",
    "B거대세포 림프종": "미만성 거대 B세포 림프종",
    "b거대세포종": "미만성 거대 B세포 림프종",
    "PMBCL": "원발성 종격동 B세포 림프종",
    "HGBL": "고등급 B세포 림프종",
    "BL": "버킷 림프종",
    "FL": "여포성 림프종",
    "MZL": "변연부 림프종",
    "MALT lymphoma": "점막연관 변연부 B세포 림프종",
    "MCL": "외투세포 림프종",
    "cHL": "고전적 호지킨 림프종",
    "NLPHL": "결절성 림프구우세 호지킨 림프종",
    "PTCL-NOS": "말초 T세포 림프종 (NOS)",
    "AITL": "혈관면역모세포성 T세포 림프종",
    "ALCL (ALK+)": "역형성 대세포 림프종 (ALK 양성)",
    "ALCL (ALK−)": "역형성 대세포 림프종 (ALK 음성)",

    # Sarcoma
    "Osteosarcoma": "골육종",
    "Ewing sarcoma": "유잉육종",
    "Rhabdomyosarcoma": "횡문근육종",
    "Synovial sarcoma": "활막육종",
    "Leiomyosarcoma": "평활근육종",
    "Liposarcoma": "지방육종",
    "UPS": "미분화 다형성 육종",
    "Angiosarcoma": "혈관육종",
    "MPNST": "악성 말초신경초종",
    "DFSP": "피부섬유종증성 육종(DFSP)",
    "Clear cell sarcoma": "투명세포 육종",
    "Epithelioid sarcoma": "상피양 육종",

    # Solid & Rare
    "폐선암": "폐선암",
    "유방암": "유방암",
    "대장암": "결장/직장 선암",
    "위암": "위선암",
    "간세포암": "간세포암(HCC)",
    "췌장암": "췌장암",
    "난소암": "난소암",
    "자궁경부암": "자궁경부암",
    "방광암": "방광암",
    "식도암": "식도암",
    "GIST": "위장관 기질종양",
    "NSCLC": "비소세포폐암",
    "SCLC": "소세포폐암",
    "NET": "신경내분비종양",
    "MTC": "수질성 갑상선암",
}
# -----------------------------
# Canonical drug key mapping
# -----------------------------
KEY_ALIAS = {
    "Ara-C": "Cytarabine",
    "ATO": "Arsenic Trioxide",
    "ATRA": "ATRA",
    "6-MP": "6-MP",
    "5-FU": "5-FU",
    "T-DM1": "T-DM1",
    "ALCL (ALK−)": "ALCL (ALK-)"
}
def _canon(key: str) -> str:
    return KEY_ALIAS.get(key, key)


# Display 'code - 한글병기' without '암' and with compact spacing
# --- KOR DX DISPLAY (robust) ---
def _dx_norm_key(s: str) -> str:
    # normalize: lowercase, remove spaces, hyphens, slashes, plus/minus, and parentheses
    if not s:
        return ""
    t = str(s).lower()
    # drop parenthetical contents
    import re
    t = re.sub(r"\([^\)]*\)", "", t)
    # remove non-alnum (keep letters/numbers only)
    t = re.sub(r"[^a-z0-9]", "", t)
    return t

_DX_ALIAS = {
    # lymphoma common variants
    "dlbcl":"dlbcl",
    "diffuselargebcelllymphoma":"dlbcl",
    "aitl":"aitl",
    "angioimmunoblastictcelllymphoma":"aitl",
    "alcl":"alcl",
    "alclalk":"alcl",
    "alclalkplus":"alcl",
    "alclalkminus":"alcl",
    "fl":"fl",
    "follicularlymphoma":"fl",
    "hchl":"hchl", "hl":"hchl", "hodgkinlymphoma":"hchl",
    # leukemia examples
    "apl":"apl", "amlm3":"apl", "acutepromyelocyticleukemia":"apl",
    # add more as needed
}

def dx_display_kor(dx: str) -> str:
    key_upper = _norm(dx).upper() if '_norm' in globals() else str(dx).upper()
    # KO lookup: try exact map first
    ko = DX_KO.get(key_upper)
    if not ko:
        # try alias route using robust normalization
        k = _dx_norm_key(dx)
        alias = _DX_ALIAS.get(k)
        if alias:
            ko = DX_KO.get(alias.upper())
    if not ko:
        # fallback to original text as ko (but compacted)
        ko = str(dx)
    ko2 = str(ko).replace(" ", "")
    if ko2.endswith("암"):
        ko2 = ko2[:-1]
    return f"{key_upper.lower()} - {ko2}"
# --- /KOR DX DISPLAY ---

def dx_display_kor(dx: str) -> str:
    key = _norm(dx).upper()
    ko = DX_KO.get(key) or DX_KO.get(dx) or dx
    ko2 = (ko or "").replace(" ", "")
    # remove a trailing '암' if present (유방암 -> 유방, 간암 -> 간 등)
    if ko2.endswith("암"):
        ko2 = ko2[:-1]
    return f"{key.lower()} - {ko2}"

# [PATCH] Display only: preserve diagnosis IDs and drug mappings.
def format_dx_label(dx: str) -> str:
    import re
    text = str(dx or "").strip()
    if not text or _is_korean(text):
        return text
    ko = DX_KO.get(_norm(text)) or DX_KO.get(text)
    if not ko:
        match = re.fullmatch(r"(NSCLC|SCLC)\s*\(([^()]+)\)", text, re.IGNORECASE)
        if match:
            ko = f"{DX_KO[match.group(1).upper()]}({match.group(2).strip()})"
    if not ko or str(ko).strip().casefold() == text.casefold():
        return text
    return f"{ko} ({text})"


def dx_display(group: str, dx: str) -> str:
    return f"{group} - {format_dx_label(dx)}"

# -----------------------------
# Treatment map
# -----------------------------
def build_onco_map() -> Dict[str, Dict[str, Dict[str, List[str]]]]:
    return {
        "혈액암": {
            "APL": {"chemo": ["ATRA", "Arsenic Trioxide", "Idarubicin", "MTX", "6-MP", "Cytarabine"], "targeted": [], "abx": []},
            "AML": {"chemo": ["Cytarabine","Daunorubicin","Idarubicin"], "targeted": [], "abx": []},
            "ALL": {"chemo": ["Vincristine","Ara-C","MTX","6-MP","Cyclophosphamide","Prednisone"], "targeted": [], "abx": []},
            "CML": {"chemo": [], "targeted": ["Imatinib"], "abx": []},
            "CLL": {"chemo": ["Cyclophosphamide","Prednisone","Chlorambucil"], "targeted": ["Rituximab"], "abx": []},
            "PCNSL": {"chemo": ["MTX","Ara-C"], "targeted": ["Rituximab"], "abx": []},
        },
        "림프종": {
            "DLBCL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": ["Rituximab","Polatuzumab Vedotin"], "abx": []},
            "B거대세포종": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": ["Rituximab"], "abx": []},
            "PMBCL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": ["Rituximab","Pembrolizumab"], "abx": []},
            "HGBL": {"chemo": ["Etoposide","Doxorubicin","Cyclophosphamide","Vincristine","Prednisone"], "targeted": ["Rituximab"], "abx": []},
            "BL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","MTX","Ara-C"], "targeted": ["Rituximab"], "abx": []},
            "FL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone","Bendamustine"], "targeted": ["Rituximab","Obinutuzumab"], "abx": []},
            "MZL": {"chemo": ["Bendamustine","Chlorambucil"], "targeted": ["Rituximab"], "abx": []},
            "MALT lymphoma": {"chemo": ["Chlorambucil"], "targeted": ["Rituximab"], "abx": []},
            "MCL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone","Bendamustine"], "targeted": ["Rituximab","Ibrutinib"], "abx": []},
            "cHL": {"chemo": ["Doxorubicin","Bleomycin","Vinblastine","Dacarbazine"], "targeted": ["Brentuximab Vedotin","Nivolumab","Pembrolizumab"], "abx": []},
            "NLPHL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": ["Rituximab"], "abx": []},
            "PTCL-NOS": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": [], "abx": []},
            "AITL": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": [], "abx": []},
            "ALCL (ALK+)": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": ["Brentuximab Vedotin"], "abx": []},
            "ALCL (ALK−)": {"chemo": ["Cyclophosphamide","Doxorubicin","Vincristine","Prednisone"], "targeted": ["Brentuximab Vedotin"], "abx": []},
        },
        "고형암": {
            "폐선암": {"chemo": ["Cisplatin","Pemetrexed"], "targeted": ["Osimertinib","Alectinib","Crizotinib","Larotrectinib","Entrectinib","Capmatinib","Sotorasib","Lorlatinib"], "abx": []},
            "유방암": {"chemo": ["Doxorubicin","Cyclophosphamide","Paclitaxel"], "targeted": ["Trastuzumab","Pertuzumab","T-DM1","Trastuzumab deruxtecan","Lapatinib","Tucatinib"], "abx": []},
            "대장암": {"chemo": ["Oxaliplatin","5-FU","Irinotecan","Capecitabine"], "targeted": ["Bevacizumab","Cetuximab","Panitumumab","Regorafenib"], "abx": []},
            "위암": {"chemo": ["Cisplatin","5-FU","Capecitabine"], "targeted": ["Trastuzumab","Ramucirumab"], "abx": []},
            "간세포암": {"chemo": [], "targeted": ["Sorafenib","Lenvatinib","Atezolizumab","Bevacizumab","Durvalumab"], "abx": []},
            "췌장암": {"chemo": ["Oxaliplatin","Irinotecan","5-FU","Gemcitabine","Nab-Paclitaxel"], "targeted": [], "abx": []},
            "난소암": {"chemo": ["Carboplatin","Paclitaxel","Topotecan"], "targeted": ["Bevacizumab","Olaparib","Niraparib"], "abx": []},
            "자궁경부암": {"chemo": ["Cisplatin"], "targeted": ["Bevacizumab"], "abx": []},
            "방광암": {"chemo": ["Gemcitabine","Cisplatin"], "targeted": ["Pembrolizumab","Nivolumab","Atezolizumab"], "abx": []},
            "식도암": {"chemo": ["Cisplatin","5-FU"], "targeted": [], "abx": []},
            "GIST": {"chemo": [], "targeted": ["Imatinib","Sunitinib","Regorafenib","Ripretinib"], "abx": []},
            "NET": {"chemo": [], "targeted": ["Everolimus","Octreotide"], "abx": []},
            "MTC": {"chemo": [], "targeted": ["Vandetanib","Cabozantinib","Selpercatinib","Pralsetinib"], "abx": []},
        },
        "육종": {
            "Osteosarcoma": {"chemo": ["MTX","Doxorubicin","Cisplatin"], "targeted": [], "abx": []},
            "Ewing sarcoma": {"chemo": ["Vincristine","Doxorubicin","Cyclophosphamide","Ifosfamide","Etoposide"], "targeted": [], "abx": []},
            "Rhabdomyosarcoma": {"chemo": ["Vincristine","Dactinomycin","Cyclophosphamide"], "targeted": [], "abx": []},
            "Synovial sarcoma": {"chemo": ["Ifosfamide","Doxorubicin"], "targeted": ["Pazopanib"], "abx": []},
            "Leiomyosarcoma": {"chemo": ["Doxorubicin","Ifosfamide","Gemcitabine","Docetaxel"], "targeted": ["Pazopanib"], "abx": []},
            "Liposarcoma": {"chemo": ["Doxorubicin","Ifosfamide","Trabectedin"], "targeted": [], "abx": []},
            "UPS": {"chemo": ["Doxorubicin","Ifosfamide","Gemcitabine","Docetaxel"], "targeted": [], "abx": []},
            "Angiosarcoma": {"chemo": ["Paclitaxel","Doxorubicin"], "targeted": ["Pazopanib"], "abx": []},
            "MPNST": {"chemo": ["Doxorubicin","Ifosfamide"], "targeted": [], "abx": []},
            "DFSP": {"chemo": [], "targeted": ["Imatinib"], "abx": []},
            "Clear cell sarcoma": {"chemo": ["Doxorubicin","Ifosfamide"], "targeted": ["Pazopanib"], "abx": []},
            "Epithelioid sarcoma": {"chemo": ["Doxorubicin","Ifosfamide"], "targeted": ["Pazopanib"], "abx": []},
        },
        "희귀암": {
            "GIST": {"chemo": [], "targeted": ["Imatinib","Sunitinib","Regorafenib","Ripretinib"], "abx": []},
            "NET": {"chemo": [], "targeted": ["Everolimus","Octreotide"], "abx": []},
            "MTC": {"chemo": [], "targeted": ["Vandetanib","Cabozantinib","Selpercatinib","Pralsetinib"], "abx": []},
        },
    }

def auto_recs_by_dx(group: str, dx: str, DRUG_DB: Dict[str, Dict[str, Any]] = None,
                    ONCO_MAP: Dict[str, Dict[str, Dict[str, List[str]]]] = None) -> Dict[str, List[str]]:
    """Return drug lists for the selected diagnosis with safe canonicalization."""
    out = {"chemo": [], "targeted": [], "abx": []}
    omap = ONCO_MAP or build_onco_map()
    gmap = omap.get(group or "", {})
    dmap = gmap.get(dx or "", {})
    for k in out.keys():
        picks = [ _canon(p) for p in dmap.get(k, []) ]
        if DRUG_DB:
            # include if key exists OR lower() exists OR alias exists
            filtered = []
            for p in picks:
                if p in DRUG_DB or p.lower() in DRUG_DB:
                    filtered.append(p)
                    continue
                # alias check
                for kk, vv in DRUG_DB.items():
                    if isinstance(vv, dict) and vv.get("alias") == p:
                        filtered.append(kk)
                        break
            out[k] = filtered or picks
        else:
            out[k] = picks
    return out


# === AML 유지항암(6-MP/MTX) 보강: build_onco_map 래핑 ===
try:
    __orig_build_onco_map = build_onco_map
except NameError:
    __orig_build_onco_map = None

def build_onco_map():
    M = __orig_build_onco_map() if __orig_build_onco_map else {}
    try:
        heme = M.get("혈액암", {})
        aml = heme.get("AML", {})
        # maintenance ensure
        maint = list(aml.get("maintenance") or [])
        for x in ["6-MP", "MTX"]:
            if x not in maint:
                maint.append(x)
        aml["maintenance"] = maint
        # chemo에도 fallback로 추가(중복 방지)
        chemo = list(aml.get("chemo") or [])
        for x in ["6-MP", "MTX"]:
            if x not in chemo:
                chemo.append(x)
        aml["chemo"] = chemo
        heme["AML"] = aml
        M["혈액암"] = heme
    except Exception:
        pass
    return M



# === PATCH: diagnosis catalog expansion; no unreviewed drug recommendations ===
_DX_CATALOG_ADDITIONS = {'고형암': {'NSCLC': '비소세포폐암',
         'NSCLC(MET)': '비소세포폐암(MET)',
         'NSCLC(EGFR)': '비소세포폐암(EGFR)',
         'NSCLC(ALK)': '비소세포폐암(ALK)',
         'NSCLC(ROS1)': '비소세포폐암(ROS1)',
         'NSCLC(RET)': '비소세포폐암(RET)',
         'NSCLC(BRAF)': '비소세포폐암(BRAF)',
         'NSCLC(KRAS)': '비소세포폐암(KRAS)',
         'NSCLC(HER2)': '비소세포폐암(HER2)',
         'NSCLC(NTRK)': '비소세포폐암(NTRK)',
         'SCLC': '소세포폐암'},
 '소아 고형암·뇌종양': {'Neuroblastoma': '신경모세포종',
                'Wilms tumor': '윌름스종양',
                'Retinoblastoma': '망막모세포종',
                'Hepatoblastoma': '간모세포종',
                'Medulloblastoma': '수모세포종',
                'Ependymoma': '뇌실막종',
                'ATRT': '비정형 기형종/횡문근양 종양',
                'Pilocytic astrocytoma': '모양세포성 성상세포종',
                'Diffuse midline glioma': '미만성 정중선 교종',
                'Pediatric high-grade glioma': '소아 고등급 교종'}}

for _dx_group in _DX_CATALOG_ADDITIONS.values():
    for _dx_code, _dx_label in _dx_group.items():
        DX_KO.setdefault(_dx_code, _dx_label)

_build_onco_map_before_catalog_patch = build_onco_map

def build_onco_map():
    result = _build_onco_map_before_catalog_patch()
    for group, diagnoses in _DX_CATALOG_ADDITIONS.items():
        target = result.setdefault(group, {})
        for dx in diagnoses:
            target.setdefault(dx, {"chemo": [], "targeted": [], "abx": []})
    return result


# === PATCH: additional diagnosis labels only; no treatment inference ===
_SOLID_CATALOG_PATCH = {'고형암': {'NSCLC squamous': '폐 편평세포암',
         'NSCLC large cell': '폐 대세포암',
         'Pulmonary LCNEC': '폐 대세포 신경내분비암',
         'Breast HR+/HER2-': '호르몬수용체 양성 HER2 음성 유방암',
         'Breast HER2+': 'HER2 양성 유방암',
         'TNBC': '삼중음성 유방암',
         'Esophageal SCC': '식도 편평세포암',
         'Esophageal adenocarcinoma': '식도 선암',
         'GEJ adenocarcinoma': '위식도접합부 선암',
         'Small bowel adenocarcinoma': '소장 선암',
         'Anal SCC': '항문 편평세포암',
         'Appendiceal adenocarcinoma': '충수 선암',
         'Intrahepatic cholangiocarcinoma': '간내 담관암',
         'Extrahepatic cholangiocarcinoma': '간외 담관암',
         'Gallbladder carcinoma': '담낭암',
         'Ampullary carcinoma': '팽대부암',
         'Pancreatic acinar cell carcinoma': '췌장 선방세포암',
         'Clear cell RCC': '투명세포 신세포암',
         'Papillary RCC': '유두상 신세포암',
         'Chromophobe RCC': '혐색소성 신세포암',
         'Collecting duct carcinoma': '집합관암',
         'UTUC': '상부요로 요로상피암',
         'Prostate adenocarcinoma': '전립선 선암',
         'Penile SCC': '음경 편평세포암',
         'Testicular seminoma': '고환 정상피종',
         'Testicular NSGCT': '고환 비정상피종성 생식세포종양',
         'Endometrial carcinoma': '자궁내막암',
         'Uterine carcinosarcoma': '자궁 암육종',
         'Ovarian high-grade serous carcinoma': '난소 고등급 장액성 암',
         'Ovarian low-grade serous carcinoma': '난소 저등급 장액성 암',
         'Ovarian clear cell carcinoma': '난소 투명세포암',
         'Ovarian endometrioid carcinoma': '난소 자궁내막양 암',
         'Ovarian mucinous carcinoma': '난소 점액성 암',
         'Fallopian tube carcinoma': '난관암',
         'Primary peritoneal carcinoma': '원발성 복막암',
         'Vulvar carcinoma': '외음부암',
         'Vaginal carcinoma': '질암',
         'Gestational choriocarcinoma': '임신성 융모암',
         'Oral cavity SCC': '구강 편평세포암',
         'Oropharyngeal SCC': '구인두 편평세포암',
         'Hypopharyngeal SCC': '하인두 편평세포암',
         'Laryngeal SCC': '후두 편평세포암',
         'Nasopharyngeal carcinoma': '비인두암',
         'Sinonasal carcinoma': '비강 및 부비동암',
         'Salivary duct carcinoma': '타액선관암',
         'Adenoid cystic carcinoma': '선양낭성암',
         'Mucoepidermoid carcinoma': '점액표피양암',
         'Papillary thyroid carcinoma': '갑상선 유두암',
         'Follicular thyroid carcinoma': '갑상선 여포암',
         'Anaplastic thyroid carcinoma': '갑상선 역형성암',
         'Adrenocortical carcinoma': '부신피질암',
         'Parathyroid carcinoma': '부갑상선암',
         'Cutaneous melanoma': '피부 흑색종',
         'Mucosal melanoma': '점막 흑색종',
         'Uveal melanoma': '포도막 흑색종',
         'Cutaneous SCC': '피부 편평세포암',
         'BCC': '기저세포암',
         'Merkel cell carcinoma': '메르켈세포암'},
 '육종': {'Chondrosarcoma': '연골육종',
        'Chordoma': '척삭종',
        'Myxofibrosarcoma': '점액섬유육종',
        'Alveolar soft part sarcoma': '폐포상 연부조직 육종',
        'DSRCT': '결합조직형성 소원형세포종양',
        'PEComa': '혈관주위 상피양세포종양',
        'Endometrial stromal sarcoma': '자궁내막 기질육종',
        'CIC-rearranged sarcoma': 'CIC 재배열 육종',
        'BCOR-altered sarcoma': 'BCOR 이상 육종',
        'Extraskeletal myxoid chondrosarcoma': '골외 점액성 연골육종',
        'Dedifferentiated liposarcoma': '탈분화 지방육종',
        'Myxoid liposarcoma': '점액성 지방육종',
        'Pleomorphic liposarcoma': '다형성 지방육종',
        'Embryonal rhabdomyosarcoma': '배아형 횡문근육종',
        'Alveolar rhabdomyosarcoma': '포상형 횡문근육종'},
 '희귀암': {'Thymoma': '흉선종',
         'Thymic carcinoma': '흉선암',
         'Pleural mesothelioma': '흉막 중피종',
         'Peritoneal mesothelioma': '복막 중피종',
         'CUP': '원발불명암',
         'Pancreatic NET': '췌장 신경내분비종양',
         'GI NET': '위장관 신경내분비종양',
         'NEC': '저분화 신경내분비암',
         'Pheochromocytoma': '갈색세포종',
         'Paraganglioma': '부신경절종',
         'NUT carcinoma': 'NUT 암종'},
 '중추신경계 종양': {'Glioblastoma IDH-wildtype': '교모세포종 IDH 야생형',
              'Astrocytoma IDH-mutant': '성상세포종 IDH 변이형',
              'Oligodendroglioma IDH-mutant 1p/19q-codeleted': '희소돌기교종 IDH 변이 및 1p/19q 공동결실',
              'Meningioma': '수막종',
              'CNS germinoma': '중추신경계 배아종',
              'CNS NGGCT': '중추신경계 비배아종성 생식세포종양',
              'Choroid plexus carcinoma': '맥락총암',
              'Pineoblastoma': '송과체모세포종'},
 '소아 고형암·뇌종양': {'Malignant rhabdoid tumor': '악성 횡문근양 종양',
                'Clear cell sarcoma of kidney': '신장 투명세포육종',
                'Pediatric extracranial germ cell tumor': '소아 두개외 생식세포종양',
                'ETMR': '다층 로제트 배아종양',
                'Diffuse hemispheric glioma H3 G34-mutant': '미만성 반구 교종 H3 G34 변이형',
                'Infant-type hemispheric glioma': '영아형 반구 교종',
                'Pleuropulmonary blastoma': '흉막폐모세포종'}}

for _catalog in _SOLID_CATALOG_PATCH.values():
    for _code, _label in _catalog.items():
        DX_KO.setdefault(_code, _label)

_build_before_solid_catalog = build_onco_map

def build_onco_map():
    result = _build_before_solid_catalog()
    for group, diagnoses in _SOLID_CATALOG_PATCH.items():
        target = result.setdefault(group, {})
        for dx in diagnoses:
            target.setdefault(dx, {"chemo": [], "targeted": [], "abx": []})
    return result
