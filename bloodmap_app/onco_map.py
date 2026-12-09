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
    "GIST": "위장관기저종양",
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

def dx_display(group: str, dx: str) -> str:
    dx = (dx or "").strip()
    key = _norm(dx)
    ko = DX_KO.get(key) or DX_KO.get(dx)
    if _is_korean(dx):
        return f"{group} - {dx}"
    if ko:
        return f"{group} - {dx} ({ko})"
    return f"{group} - {dx}"

# -----------------------------
# Treatment map
# -----------------------------
def build_onco_map() -> Dict[str, Dict[str, Dict[str, List[str]]]]:
    return {
        "혈액암": {
            "APL": {"chemo": ["ATRA", "Arsenic Trioxide", "Idarubicin", "MTX", "6-MP", "Cytarabine"], "targeted": [], "abx": []},
            "AML": {"chemo": ["Cytarabine","Daunorubicin","Idarubicin"], "targeted": [], "abx": []},
            "ALL": {"chemo": ["Vincristine","Ara-C","MTX","6-MP","Cyclophosphamide","Prednisone","Daunorubicin"], "targeted": [], "abx": []},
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



# P0 clinical flexibility: stable catalogue independent of selected diagnosis/mode.
def all_drug_options(db, onco):
    keys = set(db)
    for diseases in onco.values():
        for mapping in diseases.values():
            for category in ("chemo", "targeted"):
                keys.update(_canon(k) for k in mapping.get(category, []))
    return sorted(keys, key=lambda k: (k.casefold(), k))


# P0: preserve legacy DB keys, expose one option per verified identity.
def drug_identity_index(db, onco):
    from drug_db import display_label
    explicit = {"ato":"Arsenic Trioxide", "ara-c":"Cytarabine",
                "methotrexate":"MTX", "mercaptopurine":"6-MP",
                **{"ara-c "+r.lower():"Cytarabine "+r for r in ("IV","SC","HDAC")}}
    keys = all_drug_options(db, onco)
    def norm(x): return " ".join(x.split()).casefold()
    base = {}
    for k in keys:
        if k.isascii() and "(" not in k and ")" not in k:
            n = norm(k)
            if n not in base or (base[n].islower() and not k.islower()): base[n] = k
    def canonical(k): return explicit.get(norm(k), base.get(norm(k), k))
    candidates = {}
    for k in base.values():
        target = canonical(k)
        alias = db.get(k, {}).get("alias")
        forms = [k, display_label(k, db)]
        if alias:
            forms += [alias, f"{alias} ({k})", f"{k} ({alias})"]
        for f in forms: candidates.setdefault(norm(f), set()).add(target)
    # Resolve nested generated mirrors only when every component identifies
    # the same drug; never infer identity from similar toxicity.
    candidates.setdefault(norm("시타라빈(Ara-C)"), set()).add("Cytarabine")
    def resolve_form(k):
        direct = candidates.get(norm(k), set())
        if norm(k) == norm("시타라빈(Ara-C)"): return {"Cytarabine"}
        if len(direct)==1: return direct
        if " (" in k and k.endswith(")"):
            for pos in range(len(k)):
                if k[pos:pos+2] != " (": continue
                a, b = resolve_form(k[:pos]), resolve_form(k[pos+2:-1])
                if len(a)==1 and a==b: return a
        return direct
    index = {}
    for k in keys:
        targets = resolve_form(k)
        # Explicit route/formulation names always outrank shared brand aliases.
        target = canonical(k) if norm(k) in base else (next(iter(targets)) if len(targets)==1 else k)
        index[k] = target if target in keys else k
    labels = {}
    for k, target in index.items():
        for label in (k, display_label(k, db)):
            labels.setdefault(norm(label), set()).add(target)
    return index, labels

def normalized_drug_options(db, onco):
    index, _ = drug_identity_index(db, onco)
    return sorted(set(index.values()), key=lambda k:(k.casefold(), k))

def reconcile_drug_labels(values, db, onco):
    from drug_db import display_label
    index, labels = drug_identity_index(db, onco)
    out, unresolved = [], []
    for value in values:
        targets = labels.get(" ".join(str(value).split()).casefold(), set())
        target = index.get(value) or (next(iter(targets)) if len(targets)==1 else None)
        if target is None: unresolved.append(value); continue
        label = display_label(target, db)
        if label not in out: out.append(label)
    return out, unresolved


def scoped_drug_options(db, onco, group, disease, selected=(), show_all=False):
    """Browse related drugs by default; retain all explicit selections."""
    index, _ = drug_identity_index(db, onco)
    full = normalized_drug_options(db, onco)
    mapping = onco.get(group or "", {}).get(disease or "", {})
    related = list(mapping.get("chemo", [])) + list(mapping.get("targeted", []))
    if group == "혈액암" and disease in ("AML", "APL"):
        related += ["ATRA", "Arsenic Trioxide"]
    from drug_db import display_label
    labels, _ = reconcile_drug_labels(selected, db, onco)
    retained = {k for k in full if display_label(k, db) in labels}
    scoped = {index.get(_canon(k), _canon(k)) for k in related} | retained
    return full if show_all else [k for k in full if k in scoped]
