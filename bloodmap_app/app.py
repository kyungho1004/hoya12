

# ---- HomeBlocker v1 ----
def _block_spurious_home():
    ss = st.session_state
    cur = ss.get("_route") or "home"
    last = ss.get("_route_last")
    intent_home = ss.get("_home_intent", False)
    # If we have a known last non-home route and no explicit intent to go home,
    # prevent accidental drop to 'home' (e.g., first click anomalies).
    if (cur == "home") and (last and last != "home") and (not intent_home):
        ss["_route"] = last
        try:
            if st.query_params.get("route") != last:
                st.query_params.update(route=last)
        except Exception:
            st.experimental_set_query_params(route=last)
        # do not rerun here; early/anti guards will sync on next pass
    # Remember last non-home route if current is valid
    try:
        if ss.get("_route") and ss["_route"] != "home":
            ss["_route_last"] = ss["_route"]
    except Exception:
        pass

# ---- End HomeBlocker v1 ----


# ---- Hard redirect guard v2 (pre-render; URL-only hydrate, safer) ----
try:
    import streamlit as st  # ultra-early
    def __hr_qp(name: str) -> str:
        try:
            v = st.query_params.get(name)
            return v[0] if isinstance(v, list) else (v or "")
        except Exception:
            v = st.experimental_get_query_params().get(name, [""])
            return v[0]

    url_route = __hr_qp("route")
    ss = st.session_state
    cur = ss.get("_route")
    last = ss.get("_route_last")

    # Run once per session to hydrate from URL only.
    if not ss.get("_hrg_v2_done", False):
        ss["_hrg_v2_done"] = True
        if url_route:
            want = url_route
            if cur != want:
                ss["_route"] = want
                ss["_route_last"] = want
                try:
                    if st.query_params.get("route") != want:
                        st.query_params.update(route=want)
                except Exception:
                    st.experimental_set_query_params(route=want)
                st.rerun()
except Exception:
    pass
# ---- End hard redirect guard v2 ----


# ---- Initial route bootstrap (anti first-click→home) ----
try:
    import streamlit as st
    ss = st.session_state
    if not ss.get("_route"):
        try:
            url_r = st.query_params.get("route")
            url_r = url_r[0] if isinstance(url_r, list) else url_r
        except Exception:
            url_r = (st.experimental_get_query_params().get("route") or [""])[0]
        if not url_r:
            last = ss.get("_route_last")
            if last and last != "home":
                ss["_route"] = last
            else:
                ss["_route"] = "chemo"
                ss["_route_last"] = "chemo"
            try:
                if st.query_params.get("route") != ss["_route"]:
                    st.query_params.update(route=ss["_route"])
            except Exception:
                st.experimental_set_query_params(route=ss["_route"])
            st.rerun()
except Exception:
    pass
# ---- End initial route bootstrap ----



# app.py

# ===== Robust import guard (auto-injected) =====
import importlib, types
from peds_guide import render_section_constipation, render_section_diarrhea, render_section_vomit

def _safe_import(modname):
    try:
        return importlib.import_module(modname)
    except Exception:
        return None

def _call_first(mod, names):
    """Call functions by name on module if they exist."""
    if mod is None:
        return
    for n in names:
        fn = getattr(mod, n, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass

# Optional modules (no-op if absent)
branding = _safe_import("branding")
pdf_export = _safe_import("pdf_export")
lab_diet = _safe_import("lab_diet")
special_tests = _safe_import("special_tests")
onco_map = _safe_import("onco_map")
drug_db = _safe_import("drug_db")
peds_dose = _safe_import("peds_dose")
core_utils = _safe_import("core_utils")
ui_results = _safe_import("ui_results")

# Utility: wkey (avoid duplicate definitions)
if "wkey" not in globals():
    def wkey(x): 
        try:
            import streamlit as st
            return f"{x}_{st.session_state.get('_uid','')}".strip('_')
        except Exception:
            return str(x)

# ===== End import guard =====
# ---- Onco import shim (robust) ----
import sys
from pathlib import Path
try:
    # 1) Standard import if available
    from onco_map import ensure_onco_map, ONCO_REGIMENS, build_onco_map, auto_recs_by_dx  # type: ignore
except Exception:
    # 2) Dynamic load from multiple candidate paths
    def _load_local_module(mod_name: str, file_path: str):
        import importlib.util
        spec = importlib.util.spec_from_file_location(mod_name, file_path)
        m = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = m
        spec.loader.exec_module(m)
        return m

    _onco = None
    _candidates = [
        Path(__file__).parent / "onco_map.py",
        Path(__file__).parent / "modules" / "onco_map.py",
        Path("/mount/src/hoya12/bloodmap_app/onco_map.py"),
        Path("/mount/src/hoya12/bloodmap_app/modules/onco_map.py"),
        Path("/mnt/data/onco_map.py"),
    ]
    for _p in _candidates:
        try:
            if _p.is_file():
                _onco = _load_local_module("onco_map", str(_p))
                break
        except Exception:
            pass

    if _onco is None:
        # 3) Safe fallbacks to keep app running
        def ensure_onco_map(m): return m
        ONCO_REGIMENS = {}
        def build_onco_map(): return {}
        def auto_recs_by_dx(*args, **kwargs): return {"chemo": [], "targeted": [], "abx": []}
    else:
        ensure_onco_map = getattr(_onco, "ensure_onco_map", lambda m: m)
        ONCO_REGIMENS  = getattr(_onco, "ONCO_REGIMENS", {})
        build_onco_map = getattr(_onco, "build_onco_map", lambda: {})
        auto_recs_by_dx = getattr(_onco, "auto_recs_by_dx",
                                  lambda *a, **k: {"chemo": [], "targeted": [], "abx": []})
# ---- End Onco import shim ----
import datetime as _dt
from zoneinfo import ZoneInfo as _ZoneInfo
KST = _ZoneInfo("Asia/Seoul")

def now_kst():
    return _dt.datetime.now(tz=KST)

import os, sys, re, io, csv
from pathlib import Path
import importlib.util
import streamlit as st

# === [P0 PATCH] Single expander guard, installed before any UI ===
def _install_bloodmap_expander_guard(_st):
    import os
    import hmac
    # Use Streamlit's native bound method, never a previously wrapped function.
    from streamlit.delta_generator_singletons import DeltaGeneratorSingleton
    _native = DeltaGeneratorSingleton.instance().main_dg.expander
    _markers = ("(β", "β)", "베타", "beta", "Beta")
    _deny = frozenset(("ER 원페이지 PDF (소아)", "내보내기(소아 요약)"))

    class _BlockedBetaContext:
        def __enter__(self):
            raise RuntimeError("_beta_blocked")
        def __exit__(self, exc_type, exc, tb):
            return False

    def _bloodmap_expander_guard(label, *args, **kwargs):
        text = str(label or "")
        if text in _deny or any(marker in text for marker in _markers):
            try:
                password = os.environ.get("BETA_PASSWORD", "")
                typed = _st.session_state.get("_beta_pwd_input") or ""
                allowed = bool(_st.session_state.get("_beta_enabled", False)) and bool(password) and hmac.compare_digest(typed.encode("utf-8"), password.encode("utf-8"))
            except Exception:
                allowed = False
            if not allowed:
                return _BlockedBetaContext()
        return _native(label, *args, **kwargs)

    _st.expander = _bloodmap_expander_guard
    _st._beta_gate_installed = True
    _st._beta_gate_password_installed = True
    _st._beta_gate_denylist_installed = True

_install_bloodmap_expander_guard(st)
# === [/P0 PATCH] ===

st.markdown("""
<style>
/* smooth-scroll */
html { scroll-behavior: smooth; }
.peds-nav-md{display:grid;grid-template-columns:repeat(3,1fr);gap:.5rem;margin:.25rem 0 .5rem;}
.peds-nav-md a{display:block;text-align:center;padding:.6rem .8rem;border-radius:12px;border:1px solid #ddd;text-decoration:none;color:inherit;background:#fff}
.peds-nav-md a:active{transform:scale(.98)}
</style>
""", unsafe_allow_html=True)

# --- in-place smooth scroll (no rerun) ---


# --- HTML-only pediatric navigator (no rerun) ---
def render_peds_nav_md():
    from streamlit.components.v1 import html as _html
    _html("""
    <style>
    .peds-nav{display:grid;grid-template-columns:repeat(3,1fr);gap:.5rem;margin:.25rem 0 0.5rem}
    .peds-nav button{padding:.6rem .8rem;border-radius:12px;border:1px solid #ddd;cursor:pointer;background:#fff}
    .peds-nav button:active{transform:scale(.98)}
    </style>
    <div class="peds-nav">
        <button onclick="document.getElementById('peds_constipation')?.scrollIntoView({behavior:'smooth',block:'start'})">🧻 변비</button>
        <button onclick="document.getElementById('peds_diarrhea')?.scrollIntoView({behavior:'smooth',block:'start'})">💦 설사</button>
        <button onclick="document.getElementById('peds_vomit')?.scrollIntoView({behavior:'smooth',block:'start'})">🤢 구토</button>
        <button onclick="document.getElementById('peds_antipyretic')?.scrollIntoView({behavior:'smooth',block:'start'})">🌡️ 해열제</button>
        <button onclick="document.getElementById('peds_ors')?.scrollIntoView({behavior:'smooth',block:'start'})">🥤 ORS·탈수</button>
        <button onclick="document.getElementById('peds_respiratory')?.scrollIntoView({behavior:'smooth',block:'start'})">🫁 가래·쌕쌕</button>
    </div>
    """, height=70)
# --- /HTML-only pediatric navigator ---



# --- Markdown-based pediatric navigator (no rerun, no iframe) ---
def render_peds_nav_md():
    import streamlit as st
    st.markdown("""
    <div class="peds-nav-md">
      <a href="#peds_constipation">🧻 변비</a>
      <a href="#peds_diarrhea">💦 설사</a>
      <a href="#peds_vomit">🤢 구토</a>
      <a href="#peds_antipyretic">🌡️ 해열제</a>
      <a href="#peds_ors">🥤 ORS·탈수</a>
      <a href="#peds_respiratory">🫁 가래·쌕쌕</a>
    </div>
    """, unsafe_allow_html=True)
# --- /Markdown-based pediatric navigator ---

def _scroll_now(target: str):
    from streamlit.components.v1 import html as _html
    if not target:
        return
    _html(f"""
    <script>
    (function(){{
        const el = document.getElementById("{target}");
        if (el) el.scrollIntoView({{behavior:'smooth', block:'start'}});
    }})();
    </script>
    """, height=0)
# --- /in-place smooth scroll ---

# --- Session defaults to prevent NameError on first load ---
if 'peds_notes' not in st.session_state:
    st.session_state['peds_notes'] = ''
if 'peds_actions' not in st.session_state:
    st.session_state['peds_actions'] = []


APP_VERSION = "항상 여러분들의 힘이 되도록 노력하겠습니다. 여러분들의 피드백이 업데이트에 많은 도움이 됩니다"

# ---------- Safe Import Helper ----------
def _load_local_module(mod_name: str, rel_paths):
    here = Path(__file__).resolve().parent
    for rel in rel_paths:
        cand = (here / rel).resolve()
        if cand.exists():
            spec = importlib.util.spec_from_file_location(mod_name, str(cand))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sys.modules[mod_name] = mod
            return mod, str(cand)
    try:
        mod = __import__(mod_name)
        return mod, f"(sys.path)::{mod.__file__}"
    except Exception:
        return None, None

# ---------- Optional modules with graceful fallback ----------
_branding, BRANDING_PATH = _load_local_module("branding", ["branding.py", "modules/branding.py"])
if _branding and hasattr(_branding, "render_deploy_banner"):
    render_deploy_banner = _branding.render_deploy_banner
else:
    def render_deploy_banner(*a, **k):
        return None

_core, CORE_PATH = _load_local_module("core_utils", ["core_utils.py", "modules/core_utils.py"])
if _core and hasattr(_core, "ensure_unique_pin"):
    ensure_unique_pin = _core.ensure_unique_pin
else:
    def ensure_unique_pin(user_key: str, auto_suffix: bool = True):
        if not user_key:
            return "guest#PIN", False, "empty"
        if "#" not in user_key:
            user_key += "#0001"
        return user_key, False, "ok"

_pdf, PDF_PATH = _load_local_module("pdf_export", ["pdf_export.py", "modules/pdf_export.py"])
if _pdf and hasattr(_pdf, "export_md_to_pdf"):
    export_md_to_pdf = _pdf.export_md_to_pdf
else:
    def export_md_to_pdf(md_text: str) -> bytes:
        return md_text.encode("utf-8")

_onco, ONCO_PATH = _load_local_module("onco_map", ["onco_map.py", "modules/onco_map.py"])
if _onco:
    build_onco_map = getattr(_onco, "build_onco_map", lambda: {})
    dx_display = getattr(_onco, "dx_display", lambda g, d: f"{g} - {d}")
    auto_recs_by_dx = getattr(_onco, "auto_recs_by_dx", lambda *a, **k: {"chemo": [], "targeted": [], "abx": []})
else:
    build_onco_map = lambda: {}
    dx_display = lambda g, d: f"{g} - {d}"
    def auto_recs_by_dx(*args, **kwargs):
        return {"chemo": [], "targeted": [], "abx": []}

_drugdb, DRUGDB_PATH = _load_local_module("drug_db", ["drug_db.py", "modules/drug_db.py"])
if _drugdb:
    DRUG_DB = getattr(_drugdb, "DRUG_DB", {})
    ensure_onco_drug_db = getattr(_drugdb, "ensure_onco_drug_db", lambda db: None)
    display_label = getattr(_drugdb, "display_label", lambda k, db=None: str(k))
else:
    DRUG_DB = {}
    def ensure_onco_drug_db(db):
        pass
    def display_label(k, db=None):
        return str(k)

_ld, LD_PATH = _load_local_module("lab_diet", ["lab_diet.py", "modules/lab_diet.py"])
if _ld and hasattr(_ld, "lab_diet_guides"):
    lab_diet_guides = _ld.lab_diet_guides
else:
    def lab_diet_guides(labs, heme_flag=False):
        return []

_pd, PD_PATH = _load_local_module("peds_dose", ["peds_dose.py", "modules/peds_dose.py"])
if _pd:
    acetaminophen_ml = getattr(_pd, "acetaminophen_ml", lambda wt: (0.0, 0.0))
    ibuprofen_ml = getattr(_pd, "ibuprofen_ml", lambda wt: (0.0, 0.0))
else:
    def acetaminophen_ml(w):
        return (0.0, 0.0)
    def ibuprofen_ml(w):
        return (0.0, 0.0)

# === LOCAL MODULE LOADER v2 (early) ===
try:
    _bm__LML2_ready  # guard
except Exception:
    def _load_local_module2(mod_name: str, candidates):
        """
        Try multiple candidate paths. Return (module, used_path) or (None, None).
        Searches common bases; safe for both single path and list of paths.
        """
        import importlib.util, sys
        from pathlib import Path
        def _try(fp: Path):
            try:
                spec = importlib.util.spec_from_file_location(mod_name, str(fp))
                if not spec or not spec.loader:
                    return None, None
                m = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = m
                spec.loader.exec_module(m)
                return m, str(fp)
            except Exception:
                return None, None
        base_candidates = []
        seq = candidates if isinstance(candidates, (list, tuple)) else [candidates]
        for c in seq:
            c = str(c)
            if c.startswith("/"):
                fps = [Path(c)]
            else:
                fps = [
                    Path(__file__).parent / c,
                    Path(__file__).parent / "modules" / c,
                    Path("/mount/src/hoya12/bloodmap_app") / c,
                    Path("/mount/src/hoya12/bloodmap_app/modules") / c,
                    Path("/mnt/data") / c,
                ]
            for fp in fps:
                base_candidates.append(fp)
        for fp in base_candidates:
            if fp.exists():
                m, used = _try(fp)
                if m:
                    return m, used
        return None, None
    _bm__LML2_ready = True
# === /LOCAL MODULE LOADER v2 (early) ===
_sp, SPECIAL_PATH = _load_local_module2("special_tests", ["special_tests.py", "modules/special_tests.py", "/mnt/data/special_tests.py"])
if _sp and hasattr(_sp, "special_tests_ui"):
    special_tests_ui = _sp.special_tests_ui
else:
    SPECIAL_PATH = None
    def special_tests_ui():
        st.warning("special_tests.py를 찾지 못해, 특수검사 UI는 더미로 표시됩니다.")
        return []

# --- plotting backend (matplotlib → st.line_chart → 표 폴백) ---
try:
    import matplotlib.pyplot as plt
    _HAS_MPL = True
except Exception:
    plt = None
    _HAS_MPL = False

# ---------- Page & Banner ----------
st.set_page_config(page_title=f"Bloodmap {APP_VERSION}", layout="wide")
st.title(f"Bloodmap {APP_VERSION} · RC16-T4")
st.markdown(
    """> In memory of Eunseo, a little star now shining in the sky.
> This app is made with the hope that she is no longer in pain,
> and resting peacefully in a world free from all hardships."""
)
st.markdown("---")
render_deploy_banner("https://bloodmap.streamlit.app/", "제작: Hoya/GPT · 자문: Hoya/GPT")
st.caption(f"모듈 경로 — special_tests: {SPECIAL_PATH or '(not found)'} | onco_map: {ONCO_PATH or '(not found)'} | drug_db: {DRUGDB_PATH or '(not found)'}")

# ---------- Helpers ----------
def wkey(name: str) -> str:
    who = st.session_state.get("key", "guest#PIN")
    return f"{who}:{name}"

def _try_float(s):
    from emergency_engine import number
    return number(s)


def _safe_float(v, default=0.0):
    try:
        if v in (None, ""):
            return default
        if isinstance(v, (int, float)):
            return float(v)
        return float(str(v).strip())
    except Exception:
        return default

# ---------- Emergency scoring (Weights + Presets) ----------
DEFAULT_WEIGHTS = {
    "w_anc_lt500": 1.0, "w_anc_500_999": 1.0,
    "w_temp_38_0_38_4": 1.0, "w_temp_ge_38_5": 1.0,
    "w_plt_lt20k": 1.0, "w_hb_lt7": 1.0, "w_crp_ge10": 1.0, "w_hr_gt130": 1.0,
    "w_hematuria": 1.0, "w_melena": 1.0, "w_hematochezia": 1.0,
    "w_chest_pain": 1.0, "w_dyspnea": 1.0, "w_confusion": 1.0,
    "w_oliguria": 1.0, "w_persistent_vomit": 1.0, "w_petechiae": 1.0,
    "w_thunderclap": 1.0, "w_visual_change": 1.0,
}
PRESETS = {
    "기본(Default)": DEFAULT_WEIGHTS,
    "발열·감염 민감": {**DEFAULT_WEIGHTS, "w_temp_ge_38_5": 2.0, "w_temp_38_0_38_4": 1.5, "w_crp_ge10": 1.5, "w_anc_lt500": 2.0, "w_anc_500_999": 1.5},
    "출혈 위험 민감": {**DEFAULT_WEIGHTS, "w_plt_lt20k": 2.5, "w_petechiae": 2.0, "w_hematochezia": 2.0, "w_melena": 2.0},
    "신경계 위중 민감": {**DEFAULT_WEIGHTS, "w_thunderclap": 3.0, "w_visual_change": 2.5, "w_confusion": 2.5, "w_chest_pain": 1.2},
}

def get_weights():
    key = st.session_state.get("key", "guest#PIN")
    store = st.session_state.setdefault("weights", {})
    return store.setdefault(key, dict(DEFAULT_WEIGHTS))

def set_weights(new_w):
    key = st.session_state.get("key", "guest#PIN")
    st.session_state.setdefault("weights", {})
    st.session_state["weights"][key] = dict(new_w)

def anc_band(anc: float) -> str:
    if anc is None:
        return "(미입력)"
    try:
        anc = float(anc)
    except Exception:
        return "(값 오류)"
    if anc < 500:
        return "🚨 중증 호중구감소(<500)"
    if anc < 1000:
        return "🟧 중등도 호중구감소(500~999)"
    if anc < 1500:
        return "🟡 경도 호중구감소(1000~1499)"
    return "🟢 정상(≥1500)"

def normalize_platelet(raw, unit):
    from emergency_engine import number
    n = number(raw)
    if n is None:
        return None, "음수 또는 숫자 형식 오류"
    if unit == "/µL":
        n /= 1000
    elif unit != "×10³/µL":
        return None, "혈소판 단위 미확인"
    if n > 2000:
        return None, "혈소판 단위 또는 극단값 확인 필요: 즉시 원본 검사결과 및 의료진 확인"
    return n, None


# RC16: bind the presentation module to this deployment, not a stale sys.path entry.
_precision, _precision_path = _load_local_module("safety_precision", ["safety_precision.py"])
if _precision is None or not callable(getattr(_precision, "display_triage", None)):
    st.error("RC16 안전 모듈 불일치: 평가를 중단합니다. 응급 증상이 있으면 즉시 의료진에게 연락하세요.")
    st.stop()
from safety_precision import display_triage

def emergency_level(labs: dict, temp_c, hr, symptoms: dict, *, _trace=None):
    import clinical_integration as _ci
    from clinical_integration import assess_patient, persistent_safety_lock, severity_of, LABELS
    try:
        level, reasons, contrib = assess_patient(labs, temp_c, hr, symptoms, st=st, wkey=wkey,
                              get_weights=get_weights, _trace=_trace)
    except Exception:
        level, reasons, contrib = LABELS[2], ["임상 평가 엔진 오류: 정상 판정 불가; 의료진 확인 및 관리자 점검 필요"], []
    # Verify the actual runtime modules before applying the persistent lock.
    try:
        import special_tests as _active_special
        from pathlib import Path as _PolicyPath
        from safety_precision import verify_release
        import bloodmap_vital_p0 as _active_vital
        _integrity = verify_release(_PolicyPath(__file__).resolve().parent)
        if any(getattr(m, "TRIAGE_RUNTIME_REVISION", None) != "RC8" or _PolicyPath(m.__file__).resolve().parent != _PolicyPath(__file__).resolve().parent for m in (_ci, _active_vital)):
            raise RuntimeError("RC8 runtime mismatch; restart deployment")
        if not _integrity["ok"]:
            raise RuntimeError("release integrity mismatch")
        _expected = "P0-INTEGRATION-20261210-R2"
        _base = _PolicyPath(__file__).resolve().parent
        if (getattr(_ci, "CLINICAL_POLICY_VERSION", None) != _expected
                or getattr(_active_special, "SPECIAL_POLICY_VERSION", None) != _expected
                or _active_special is not _sp
                or any(_PolicyPath(m.__file__).resolve().parent != _base for m in (_ci, _active_special))):
            raise RuntimeError("policy mismatch")
        _special_floor, _special_notes = _active_special.risk_screen(st.session_state, labs)
        if _special_floor>=2:
            reasons=[x for x in reasons if x!=_ci.ED_REVIEW]
        level = LABELS[max(severity_of(level), _special_floor)]
        reasons = list(dict.fromkeys(reasons + _special_notes))
        if _trace is not None:
            _trace["special policy"] = _active_special.SPECIAL_POLICY_VERSION
            _trace["special floor"] = _special_floor
            _trace["pre-lock level"] = severity_of(level)
    except Exception:
        level = LABELS[max(2, severity_of(level))]
        reasons=[x for x in reasons if x!=getattr(_ci,"ED_REVIEW",None)]
        reasons.append("임상 모듈 버전/연동 확인 실패: 정상 판정 불가; 의료진 확인 및 관리자 배포 점검 필요")

    independent_level = severity_of(level)
    try:
        level, reasons = persistent_safety_lock(st.session_state, wkey, level, reasons, labs, temp_c, hr, symptoms)
    except Exception:
        level = LABELS[max(3, severity_of(level))]
        reasons.append("Safety Lock 처리 오류: 이전 경보 해제 불가; 즉시 의료진 확인")
        _failed_lock = dict(st.session_state.get(wkey("persistent_safety_lock_v1")) or {})
        if _failed_lock:
            _failed_lock["ready"] = False
            st.session_state[wkey("persistent_safety_lock_v1")] = _failed_lock
    # RC2 import diagnostic: log module metadata only, never patient/session data.
    try:
        from safety_precision import pain_action_context, action_priority, independent_reason, oncology_action_context
    except ImportError:
        import sys as _diag_sys
        import logging as _diag_logging
        import hashlib as _diag_hash
        from pathlib import Path as _DiagPath
        _diag_module = _diag_sys.modules.get("safety_precision")
        _diag_file = getattr(_diag_module, "__file__", None)
        _diag_expected = _DiagPath(__file__).resolve().with_name("safety_precision.py")
        def _diag_digest(path):
            try:
                return _diag_hash.sha256(_DiagPath(path).read_bytes()).hexdigest()
            except (OSError, TypeError, ValueError):
                return "unavailable"
        _diag_logging.getLogger("bloodmap.import").exception(
            "BLOODMAP_IMPORT_DIAG loaded=%r expected=%s loaded_sha=%s expected_sha=%s exports=%s initializing=%s",
            _diag_file, _diag_expected, _diag_digest(_diag_file), _diag_digest(_diag_expected),
            {name: callable(getattr(_diag_module, name, None)) for name in
             ("action_priority", "independent_reason", "oncology_action_context")},
            getattr(getattr(_diag_module, "__spec__", None), "_initializing", None))
        raise
    reasons = independent_reason(reasons, independent_level)
    return level, action_priority(level, reasons, st.session_state.get(wkey("patient_location_v1")), show_low=True, pain=pain_action_context(st.session_state, wkey), oncology=oncology_action_context(st.session_state, wkey)), contrib


# PATCH: one Secrets-backed administrator session; clinical alarms remain public.
def _bloodmap_admin_authenticated():
    import hmac as _auth_hmac
    try:
        secret = st.secrets.get("ADMIN_PASS", "")
    except Exception:
        secret = ""
    if not isinstance(secret, str) or not secret.strip():
        st.session_state.pop("_bloodmap_admin_authenticated", None)
        return False
    # Do not retain the password in session state after successful verification.
    import hashlib as _auth_hashlib
    fingerprint = _auth_hashlib.sha256(secret.encode("utf-8")).hexdigest()
    return st.session_state.get("_bloodmap_admin_authenticated") is True and st.session_state.get("_bloodmap_admin_secret_fingerprint") == fingerprint


def _bloodmap_admin_login():
    import hmac as _auth_hmac
    try:
        secret = st.secrets.get("ADMIN_PASS", "")
    except Exception:
        secret = ""
    if not isinstance(secret, str) or not secret.strip():
        st.warning("관리자 인증 설정이 없습니다. 서버 Secrets의 ADMIN_PASS를 확인하세요.")
        return False
    if _bloodmap_admin_authenticated():
        if st.button("관리자 로그아웃", key="_bloodmap_admin_logout"):
            st.session_state.pop("_bloodmap_admin_authenticated", None)
            st.session_state.pop("_bloodmap_admin_secret_fingerprint", None)
            st.rerun()
        return True
    with st.form("_bloodmap_admin_login_form", clear_on_submit=True):
        typed = st.text_input("관리자 비밀번호", type="password")
        submitted = st.form_submit_button("관리자 로그인")
    if submitted:
        if typed and _auth_hmac.compare_digest(typed.encode("utf-8"), secret.encode("utf-8")):
            import hashlib as _auth_hashlib
            st.session_state["_bloodmap_admin_authenticated"] = True
            st.session_state["_bloodmap_admin_secret_fingerprint"] = _auth_hashlib.sha256(secret.encode("utf-8")).hexdigest()
            st.rerun()
        else:
            st.error("관리자 인증에 실패했습니다.")
    return False


def render_safety_lock_release(route, recheck=None):
    from clinical_integration import release_persistent_safety_lock
    record = st.session_state.get(wkey("persistent_safety_lock_v1")) or {}
    if record.get("severity", 0) < 2:
        return
    st.error(f"🔒 Safety Lock — {display_triage(record['severity'], ['Safety Lock: 3등급(응급실)'] if record.get('ed_review') else [])} 유지 (현재 브라우저 세션)")
    st.caption("의료진의 응급 원인 재평가 또는 입력 오류 확인 후에만 해제하세요. 앱 해제는 의료적 안전 확인이 아닙니다. 새 세션에서는 잠금이 유지되지 않습니다.")
    with st.expander("Safety Lock 재평가 및 해제", expanded=True):
        if route in ("home", "pain", "peds"):
            st.info("최종 통합 평가가 완료되는 활력징후 또는 보고서 탭에서 재평가 및 해제하세요.")
            return
        if not _bloodmap_admin_authenticated():
            st.warning("관리자 로그인이 필요합니다. 아래 관리자 인증 메뉴에서 로그인하세요.")
            return
        if record.get("episodes"):
            st.caption("응급 평가 당시 입력 스냅샷 (입력 시각이며 채혈 시각 아님)")
            st.write(record["episodes"][-1])
            st.caption("이전 응급 원인 전체 기록")
            st.write(record.get("reasons", []))
            st.write(record["episodes"])
        if record.get("missing_recheck_labs"):
            st.warning("기존 잠금 재확인 검사: " + ", ".join(record["missing_recheck_labs"]))
        if record.get("release_optional_missing"):
            st.info("원인별 재평가: 선택 미확인 항목 " + ", ".join(record["release_optional_missing"]) + " — 의료진 확인 필수, 자동 해제 아님")
        if record.get("release_missing_vitals"):
            st.warning("재확인 활력징후: " + ", ".join(record["release_missing_vitals"]))
        if not record.get("ready"):
            st.warning("현재 응급 신호, 미확인 활력징후, 통증 점수 또는 기존 검사값을 재확인하세요. 해제 불가.")
        with st.form(wkey("safety_lock_release_" + route), clear_on_submit=True):
            confirmed = st.checkbox("의료진이 기존 응급 원인과 재측정 결과를 확인했으며 경보 해제를 안내했습니다.")
            reason = st.text_input("재평가/입력 정정 및 해제 근거", max_chars=500, help="전체 보고서에 포함됩니다. 이름·등록번호 등 개인정보를 입력하지 마세요.")
            release_password = st.text_input("잠금 해제 재인증 (관리자 비밀번호)", type="password")
            submitted = st.form_submit_button("재평가 후 잠금 해제", disabled=not record.get("ready", False))
        if submitted:
            import hmac as _release_hmac
            try:
                _release_secret = st.secrets.get("ADMIN_PASS", "")
            except Exception:
                _release_secret = ""
            if not (_bloodmap_admin_authenticated() and isinstance(_release_secret, str) and _release_secret and release_password and _release_hmac.compare_digest(release_password.encode("utf-8"), _release_secret.encode("utf-8"))):
                st.error("관리자 재인증에 실패했습니다.")
                return
            # Re-run the full integrated assessment (including special tests and integrity).
            # The callback is local to this rerun; never reuse cached patient arguments across reruns.
            try:
                if not callable(recheck):
                    raise RuntimeError("missing current assessment")
                from clinical_integration import _lock_input_digest
                if record.get("input_digest") != _lock_input_digest(st.session_state, wkey):
                    raise RuntimeError("inputs changed")
                _, fresh_reasons, _ = recheck()
                if any("Safety Lock 처리 오류" in r for r in fresh_reasons):
                    raise RuntimeError("lock evaluation failed")
            except Exception:
                st.error("최신 입력 재평가 실패 또는 변경 감지: 잠금 유지. 다시 평가하세요.")
                return
            if release_persistent_safety_lock(st.session_state, wkey, confirmed=confirmed, reason=reason):
                st.rerun()
            else:
                st.warning("의료진 확인 및 해제 근거 또는 최신 재평가 조건을 확인하세요.")

# ---------- Preload ----------
ensure_onco_drug_db(DRUG_DB)
ONCO = build_onco_map() or {}

from renal_guard import parse_age as _age_value, confirmed_age

def _age_label(state, key):
    age = confirmed_age(state, key)
    if age is None: return "미확인"
    raw = state.get(key("age_entry_saved"), age)
    unit = state.get(key("age_unit_saved"), "세")
    return ("생후 " if unit != "세" else "") + f"{float(raw):g}{unit}"


# ---------- Sidebar ----------
if _bloodmap_admin_authenticated():
    with st.sidebar.expander("Clinical Chaos Lab — 가상 검증 전용"):
        from chaos_clinical import run_suite
        chaos_seed = st.number_input("재현 시드", min_value=0, max_value=2147483647, value=42, step=1, key="__chaos_seed")
        chaos_count = st.selectbox("반복 횟수", [20, 100, 500], key="__chaos_count")
        if st.button("자동 검증 실행", key="__chaos_run"):
            result = run_suite(int(chaos_seed), int(chaos_count))
            st.write({k:v for k,v in result.items() if k != "failures"})
            if result["failures"]: st.json(result["failures"])
            else: st.success("선언된 테스트 계약 통과 — 임상 검증 완료를 의미하지 않음")

# Recovery patch: isolate optional administrator laboratory from patient UI.
_synthetic_profile = None
with st.sidebar:
    _lab_enabled = st.checkbox("관리자 가상환자 실험실 사용", value=False, key="__synthetic_enabled_recovery_v1")
try:
    from test_patient import render as _render_synthetic_lab, clear as _clear_synthetic_lab
    if _lab_enabled:
        _synthetic_profile = _render_synthetic_lab(st, ONCO, DRUG_DB, display_label)
    else:
        _clear_synthetic_lab(st)
except Exception as _lab_error:
    # Never silently continue with a partially loaded synthetic profile.
    if st.session_state.get("__synthetic_profile") or str(st.session_state.get("key", "")).startswith("__synthetic_"):
        try:
            from test_patient import clear as _clear_synthetic_lab
            _clear_synthetic_lab(st)
        except Exception:
            pass
        if st.session_state.get("__synthetic_profile") or str(st.session_state.get("key", "")).startswith("__synthetic_"):
            st.error("가상환자 세션 복구 실패 — 새 브라우저 세션에서 다시 시작하세요.")
            st.stop()
    st.sidebar.error("가상환자 실험실 오류 (환자 화면과 분리): " + type(_lab_error).__name__)
    _synthetic_profile = None
with st.sidebar:
    st.header("프로필")
    raw_key = st.text_input("별명#PIN (또는 별명만)", value=st.session_state.get("key", "guest#PIN"), key="user_key_raw", disabled=bool(_synthetic_profile))
    pin_field = st.text_input("PIN 숫자 (별명만 입력한 경우)", value=st.session_state.get("_pin_raw",""), key="_pin_raw", disabled=bool(_synthetic_profile), type="password", help="숫자 4~8자리")
    # PIN 추출
    if "#" in raw_key:
        nickname, pin = raw_key.split("#", 1)[0].strip(), raw_key.split("#", 1)[1].strip()
    else:
        nickname, pin = raw_key.strip(), pin_field.strip()
    def _is_valid_pin(p):
        return p.isdigit() and 4 <= len(p) <= 8
    unique_key, was_modified, msg = ensure_unique_pin(f"{nickname}#{pin if pin else '0000'}", auto_suffix=True)
    if _synthetic_profile: unique_key = _synthetic_profile
    if st.session_state.get("key") != unique_key:
        st.session_state.pop("_pin_last_auth_ts", None)
        st.session_state.pop("_pin_ok", None)
        # Legacy unscoped clinical aliases must not follow a new profile.
        for _alias in ("chemo_keys", "peds_notes", "peds_actions", "peds_explain", "onco_group", "onco_disease", "dx_disp", "recs_by_dx", "special_interpretations", "onco_disease_sel", "onco_disease_sel_candidate", "group", "dx_group", "암종", "G", "disease", "dx_disease", "진단", "D", "labs", "_labs_df", "LABS", "input_labs"):
            st.session_state.pop(_alias, None)
    st.session_state["key"] = unique_key
    pin_timeout_min = st.number_input("PIN 재인증 타임아웃(분)", min_value=5, max_value=240, value=int(st.session_state.get("_pin_to",30) or 30), key="_pin_to")
    last_auth = st.session_state.get("_pin_last_auth_ts")
    need_auth = True
    if _is_valid_pin(pin):
        if last_auth:
            elapsed = (now_kst() - last_auth).total_seconds() / 60.0
            need_auth = elapsed > float(pin_timeout_min)
        else:
            need_auth = True
    else:
        need_auth = True
    if _is_valid_pin(pin):
        if st.button("PIN 인증", key="btn_pin_auth"):
            st.session_state["_pin_last_auth_ts"] = now_kst()
            st.session_state["_pin_ok"] = True
            need_auth = False
    if need_auth:
        st.warning("세션 PIN 확인 필요(기능 사용 가능). 환자 소유권 인증은 아닙니다.")
    else:
        st.caption("세션 PIN 형식 확인됨 · 환자 소유권 인증 아님")
    st.subheader("연령/모드")
    _old_age = st.session_state.get(wkey("age_years"))
    _old_confirm = confirmed_age(st.session_state, wkey) is not None
    _saved_unit = st.session_state.get(wkey("age_unit_saved"), "세")
    _saved_raw = st.session_state.get(wkey("age_entry_saved"), str(_old_age) if _old_confirm and _old_age is not None else "")
    _units = ["일", "개월", "세"]
    if _saved_unit not in _units: _saved_unit = "세"
    def _reset_age_unit():
        st.session_state.pop(wkey("age_entry_v2_" + st.session_state[wkey("age_unit_v2")]), None)
        st.session_state[wkey("p1_age_confirm")] = False
    _unit = st.radio("나이 단위", _units, index=_units.index(_saved_unit), horizontal=True, key=wkey("age_unit_v2"), on_change=_reset_age_unit)
    _raw = st.text_input("나이", value=_saved_raw if _unit == _saved_unit else "", key=wkey("age_entry_v2_" + _unit), placeholder="예: 14", help="신생아는 일, 영아는 개월, 그 외는 세로 입력하세요. 생후 0일도 입력 가능합니다.")
    _parsed_age = _age_value(_raw, _unit)
    st.session_state[wkey("p1_age_confirm")] = _parsed_age is not None
    st.session_state[wkey("age_entry_saved")] = _raw
    st.session_state[wkey("age_unit_saved")] = _unit
    if _parsed_age is None and _raw.strip():
        st.warning("나이를 확인해 주세요. 일·개월은 정수로 입력하세요.")
    age_years = _parsed_age
    st.session_state[wkey("age_years")] = _parsed_age
    from renal_guard import render_profile, profile as renal_profile, evaluate as renal_evaluate, summary as renal_summary
    st.caption("평가 적용 나이: " + _age_label(st.session_state, wkey))
    render_profile(st,wkey, age_valid=_parsed_age is not None)
    auto_peds = _parsed_age is not None and _parsed_age < 18.0
    manual_override = st.checkbox("소아/성인 수동 선택", value=False, key=wkey("mode_override"))
    if manual_override:
        is_peds = st.toggle("소아 모드", value=bool(st.session_state.get(wkey("is_peds"), auto_peds)), key=wkey("is_peds_tgl"))
    else:
        is_peds = auto_peds
    st.session_state[wkey("is_peds")] = is_peds
    st.caption(("현재 모드: **소아**" if is_peds else "현재 모드: **성인**") + (" (자동)" if not manual_override else " (수동)"))

# ---------- Caregiver notes ----------
def render_caregiver_notes_peds(
    *,
    stool,
    fever,
    persistent_vomit,
    oliguria,
    cough,
    nasal,
    eye,
    abd_pain,
    ear_pain,
    rash,
    hives,
    migraine,
    hfmd,
    sputum=None,
    wheeze=None,
    max_temp=None,
):
    st.markdown("---")

    # 증상별 보호자 설명 상세 렌더 + 세션 저장
    render_symptom_explain_peds(
        stool=stool, fever=fever, persistent_vomit=persistent_vomit, oliguria=oliguria,
        cough=cough, nasal=nasal, eye=eye, abd_pain=abd_pain, ear_pain=ear_pain,
        rash=rash, hives=hives, migraine=migraine, hfmd=hfmd, max_temp=max_temp,
        sputum=sputum, wheeze=wheeze
    )
    
    def bullet(title, body):
        st.markdown(f"**{title}**")
        st.markdown(body.strip())

    # 아데노바이러스 의심 안내
    try:
        _mt = float(max_temp) if max_temp is not None else None
    except Exception:
        _mt = None
    if (_mt is not None and _mt >= 39.0) and (eye in ["노랑-농성","양쪽"]) and (cough in ["보통","심함"] or stool != "없음"):
        bullet(
            "🧬 아데노바이러스 의심",
            """
- 특징: **높은 열**, **양측 결막충혈/농성 눈곱**, **인후통/기침** 또는 **설사**
- 가정관리: 수분 충분히, 해열 간격 준수(APAP ≥4h, IBU ≥6h), 눈 분비물 위생 관리
- 진료 기준: **고열 3일↑**, **호흡곤란/무기력**, **탈수(소변감소/입마름)**, **심한 결막통증/시야 이상**
            """,
        )
    st.subheader("보호자 설명 (증상별)")


    if stool in ["3~4회", "5~6회", "7회 이상"]:
        bullet(
            "💧 설사/장염 의심",
            """
- 하루 **3회 이상 묽은 변** → 장염 가능성
- **노란/초록 변**, **거품 많고 냄새 심함** → 로타/노로바이러스 고려
- **대처**: ORS·미음/쌀죽 등 수분·전해질 보충
- **즉시 진료**: 피 섞인 변, 고열, 소변 거의 없음/축 늘어짐
            """,
        )
    if fever in ["38~38.5", "38.5~39", "39 이상"]:
        bullet(
            "🌡️ 발열 대처",
            """
- 옷은 가볍게, 실내 시원하게(과도한 땀내기 X)
- **미온수 마사지**는 잠깐만
- **해열제 간격**: 아세트아미노펜 ≥4h, 이부프로펜 ≥6h
            """,
        )
    if persistent_vomit:
        bullet(
            "🤢 구토 지속",
            """
- 10~15분마다 **소량씩 수분**(ORS/미지근한 물)
- 우유·기름진 음식 일시 회피
- **6시간 이상 지속 구토는 오늘 중 진료**. 물도 못 마시거나 초록·커피색 토물 / 혈토가 있으면 즉시 진료.
            """,
        )
    if oliguria:
        bullet(
            "🚨 탈수 의심(소변량 급감)",
            """
- 입술 마름, 눈물 없음, 피부 탄력 저하, 축 늘어짐 동반 시 **중등~중증** 가능
- **오늘 중 진료**, 지속 구토 또는 심한 탈수 동반 시 즉시 평가. 의식이 명료하고 삼킬 수 있으면 ORS를 소량씩 제공.
            """,
        )
    if cough in ["조금", "보통", "심함"] or nasal in ["진득", "누런"]:
        bullet(
            "🤧 기침·콧물(상기도감염)",
            """
- **생리식염수/흡인기**로 콧물 제거, 수면 시 머리 높이기
- **즉시 진료**: 숨차함/청색증/가슴함몰
            """,
        )
    if eye in ["노랑-농성", "양쪽"]:
        bullet(
            "👀 결막염 의심",
            """
- 손 위생 철저, 분비물은 깨끗이 닦기
- **양쪽·고열·눈 통증/빛 통증** → 진료 권장
            """,
        )
    if abd_pain:
        bullet(
            "😣 복통/배 마사지 거부",
            """
- 우하복부 통증·보행 악화·구토/발열 동반 → **충수염 평가**
- 혈변/흑변 동반 → **즉시 진료**
            """,
        )
    if ear_pain:
        bullet(
            "👂 귀 통증(중이염 의심)",
            """
- 눕기 불편 시 **머리 살짝 높이기**
- 38.5℃↑, 지속 통증, **귀 분비물** → 진료 필요
            """,
        )
    if rash:
        bullet(
            "🩹 발진/두드러기(가벼움)",
            """
- **미온 샤워**, 면 소재 옷, 시원한 로션
- 새로운 음식/약 후 시작했는지 확인
            """,
        )
    if hives:
        bullet(
            "⚠️ 두드러기/알레르기(주의)",
            """
- 전신 두드러기/입술·눈 주위 부종/구토·복통 동반 시 알레르기 가능
- **호흡곤란/쌕쌕/목 조임** → **즉시 응급실**
            """,
        )
    if migraine:
        bullet(
            "🧠 편두통 의심",
            """
- **한쪽·박동성 두통**, **빛/소리 민감**, **구역감**
- 어두운 곳 휴식, 수분 보충
- **번개치듯 새로 시작한 극심한 두통**/신경학적 이상 → 응급평가
            """,
        )
    if hfmd:
        bullet(
            "✋👣 수족구 의심(HFMD)",
            """
- **손·발·입 안** 물집/궤양 + 발열
- 전염성: 손 씻기/식기 구분
- **탈수(소변 감소·축 늘어짐)**, **고열 >3일**, **경련/무기력** → 진료 필요
            """,
        )
    st.info("❗ 즉시 병원 평가: 번개치는 두통 · 시야 이상/복시/암점 · 경련 · 의식저하 · 심한 목 통증 · 호흡곤란/입술부종")

def build_peds_notes(
    *, stool, fever, persistent_vomit, oliguria, cough, nasal, eye, abd_pain, ear_pain, rash, hives, migraine, hfmd, sputum=None, wheeze=None,
    duration=None, score=None, max_temp=None, red_seizure=False, red_bloodstool=False, red_night=False, red_dehydration=False
) -> str:
    """소아 증상 선택을 요약하여 보고서용 텍스트를 생성."""
    lines = []
    if duration:
        lines.append(f"[지속일수] {duration}")
    if max_temp is not None:
        try:
            lines.append(f"[최고 체온] {float(max_temp):.1f}℃")
        except Exception:
            lines.append(f"[최고 체온] {max_temp}")
    sx = []
    if fever != "없음":
        sx.append(f"발열:{fever}")
    if cough != "없음":
        sx.append(f"기침:{cough}")
    if nasal != "없음":
        sx.append(f"콧물:{nasal}")
    if stool != "없음":
        sx.append(f"설사:{stool}")
    if eye != "없음":
        sx.append(f"눈:{eye}")
    if sputum and sputum != "없음":
        sx.append(f"가래:{sputum}")
    if wheeze and wheeze != "없음":
        sx.append(f"쌕쌕거림:{wheeze}")
    if persistent_vomit:
        sx.append("지속 구토")
    if oliguria:
        sx.append("소변량 급감")
    if abd_pain:
        sx.append("복통/배마사지 거부")
    if ear_pain:
        sx.append("귀 통증")
    if rash:
        sx.append("발진/두드러기")
    if hives:
        sx.append("알레르기 의심")
    if migraine:
        sx.append("편두통 의심")
    if hfmd:
        sx.append("수족구 의심")
    if red_seizure:
        lines.append("[위험 징후] 경련/의식저하")
    if red_bloodstool:
        lines.append("[위험 징후] 혈변/검은변")
    if red_night:
        lines.append("[위험 징후] 야간 악화/새벽 악화")
    if red_dehydration:
        lines.append("[위험 징후] 탈수 의심(눈물 감소/구강 건조/소변 급감)")
    if sx:
        lines.append("[증상] " + ", ".join(sx))
    # 상위 점수 3개 요약
    if isinstance(score, dict):
        top3 = sorted(score.items(), key=lambda x: x[1], reverse=True)[:3]
        top3 = [(k, v) for k, v in top3 if v > 0]
        if top3:
            lines.append("[상위 점수] " + " / ".join([f"{k}:{v}" for k, v in top3]))
    if not lines:
        lines.append("(선택된 증상 없음 — 미확인 포함)")
    return "\n".join(lines)

# ---------- Tabs ----------
tab_labels = ["🏠 홈", "🩺 활력징후", "📋 통증 및 증상", "👶 소아 증상", "🧬 암 선택", "💊 항암제(진단 기반)", "🧪 피수치 입력", "🔬 특수검사", "📄 보고서", "📊 기록/그래프"]
# [PATCH] Native tab state, where supported; never force navigation from hidden tabs.
import inspect as _tab_inspect
_tab_params = _tab_inspect.signature(st.tabs).parameters
_tab_kwargs = {}
if "key" in _tab_params and "on_change" in _tab_params:
    _tab_kwargs.update(key="bloodmap_main_tabs", on_change="rerun")
st.caption(f"RC16-T4 · 메뉴 {len(tab_labels)}개 · 세 번째 탭 {tab_labels[2]}")
t_home, t_vitals, t_pain, t_peds, t_dx, t_chemo, t_labs, t_special, t_report, t_graph = st.tabs(tab_labels, **_tab_kwargs)

# Single patient-scoped pain score shared by all assessments.
def _sync_pain_score(source):
    st.session_state[wkey("sym_pain_score")] = st.session_state.get(source)

def _render_pain_score(key):
    st.markdown("**통증 정도**")
    st.selectbox("현재 통증 정도 (0~10점)", options=[None, *range(11)], index=0,
                 format_func=lambda n: "미입력 / 잘 모르겠어요" if n is None else
                 f"{n}점 — " + ("통증 없음" if n == 0 else "가벼운 통증" if n <= 3 else "중간 정도의 통증" if n <= 6 else "심한 통증"),
                 key=key, on_change=_sync_pain_score, args=(key,))
    st.caption("0점은 통증 없음, 10점은 상상할 수 있는 가장 심한 통증입니다. 통증 위치와 동반 증상도 선택하세요.")

# [Pain UI v4 + P0] Structured history feeds the independent safety floor.
_PAIN_HISTORY = (
    ("onset", "언제부터 아팠나요?", ("방금", "오늘", "어제", "2~7일 전", "1~4주 전", "1개월 이상 전")),
    ("duration", "한 번 아플 때 얼마나 지속되나요?", ("수초", "수분", "30분 미만", "30분~1시간", "1시간 이상", "계속 지속")),
    ("start", "어떻게 시작됐나요?", ("갑자기", "서서히")),
    ("location", "가장 아픈 위치", ("머리", "목", "가슴", "복부", "등·허리", "팔·다리", "전신", "기타")),
    ("quality", "어떤 느낌인가요?", ("찌르는 듯함", "쥐어짜는 듯함", "욱신거림", "타는 듯함", "둔한 통증", "전기가 오는 듯함", "기타")),
    ("pattern", "통증 지속 양상", ("계속 아픔", "간헐적으로 아픔")),
    ("trend", "통증 변화", ("악화", "비슷함", "호전")),
    ("worse", "통증이 심해지는 요인", ("움직임", "호흡·기침", "식사", "누르기", "특별한 요인 없음", "기타")),
    ("relief", "통증이 줄어드는 요인", ("휴식", "자세 변경", "진통제", "특별한 요인 없음", "기타")),
    ("radiation", "다른 부위로 통증이 퍼지나요?", ("아니요", "예 — 팔·어깨", "예 — 등", "예 — 턱·목", "예 — 다리", "예 — 기타")),
)

def _pain_history_summary():
    parts = []
    for name, label, options in _PAIN_HISTORY:
        value = st.session_state.get(wkey("pain_history_" + name))
        if value in options:
            parts.append(label + ": " + value)
    return "; ".join(parts) or "미입력"

def _sync_mirrored_field(source, target):
    st.session_state[target] = st.session_state.get(source)

def _shared_select(name, label, options, route, unknown="모름 / 미입력"):
    canonical = wkey(name)
    key = canonical if route == "home" else wkey(name + "_vitals_mirror")
    if route != "home":
        st.session_state[key] = st.session_state.get(canonical)
    return st.selectbox(label, [None, *options], format_func=lambda v: unknown if v is None else v,
                        key=key, on_change=_sync_mirrored_field if route != "home" else None,
                        args=(key, canonical) if route != "home" else None)

def _render_pain_history(route="home"):
    st.markdown("**통증 상세 문진**")
    st.caption("아는 항목만 선택하세요. 응급 증상은 입력을 마칠 때까지 기다리지 마세요.")
    for name, label, options in _PAIN_HISTORY:
        _shared_select("pain_history_" + name, label, options, route)

def _render_clinical_history(route="home"):
    from clinical_integration import HISTORY_FIELDS
    st.caption("아는 항목만 선택하세요. 모름은 없음이 아닙니다.")
    fields = {k:(label, options) for k,label,options in HISTORY_FIELDS}
    def field(k):
        label, options = fields[k]
        return _shared_select("hx_"+k, label, options, route)
    st.caption("위험 증상 — 현재 해당하는지 확인하세요. 심한 호흡곤란, 멈추지 않는 출혈, 새 마비 또는 의식 저하가 있으면 병원 밖에서는 즉시 119, 병원 안에서는 의료진 호출이 우선입니다.")
    for k in ("breath","bleed","neuro","syncope","sweat","bladder"):
        field(k)
    st.caption("기본 병력 — 최근 다친 적이나 수술 여부를 확인하세요.")
    answers = {parent: field(parent) for parent in ("trauma", "surgery")}
    # Preserve hidden widget values on rerun; explicit negative parent clears only its details.
    for parent, children in (("trauma", ("trauma_time","mechanism","site","major_trauma")), ("surgery", ("surgery_time","surgery_site"))):
        answer = answers[parent]
        for child in children:
            if answer == "있음":
                field(child)
            elif route == "home":
                key = wkey("hx_"+child)
                st.session_state[key] = None if answer == "없음" else st.session_state.get(key)
    with st.expander("기타 병력 (약물·부동·기저질환 등)", expanded=False):
        for k in ("anticoag","immobile","cardiac","immune","infection","allergy"):
            field(k)

from clinical_integration import immune_history, IMMUNE_CONTEXT, IMMUNE_CONFLICT

def _clinical_history_summary():
    from clinical_integration import HISTORY_FIELDS
    status, conflict = immune_history(st.session_state, wkey)
    parts = []
    for key,label,options in HISTORY_FIELDS:
        value = st.session_state.get(wkey("hx_"+key))
        if key == "immune":
            value = {True:"있음",False:"없음",None:None}[status]
        if value in options:
            parts.append(f"{label}: {value}")
    if conflict:
        parts.append(IMMUNE_CONFLICT)
    return "; ".join(parts) or "미확인"


def _render_shared_symptoms(route):
    st.subheader("증상 확인")
    st.caption("해당 증상을 선택하세요. 미선택은 없음으로 확인된 것이 아닙니다.")
    st.caption("심한 호흡곤란·의식 저하·멈추지 않는 출혈은 입력보다 즉시 119 또는 의료진 호출이 우선입니다.")
    _shared_checkbox('sym_confusion', "깨우기 어렵거나 갑자기 정신이 혼란스러워요 (의식저하/혼돈)", route)
    _shared_checkbox('sym_dyspnea', "숨쉬기가 힘들어요 (호흡곤란)", route)
    _shared_checkbox('sym_chest', "가슴이 아파요 (흉통)", route)
    _shared_checkbox('sym_thunderclap', "갑자기 번개처럼 극심한 두통이 생겼어요", route)
    _shared_checkbox('sym_visual_change', "시야가 이상하거나 물체가 두 개로 보여요", route)
    _shared_checkbox('sym_new_seizure', '새로 발생한 경련', route)
    _shared_checkbox('sym_focal_weakness', '갑작스러운 한쪽 팔다리 힘 빠짐', route)
    _shared_checkbox('sym_severe_abdominal_pain', '심하거나 빠르게 악화되는 복통', route)
    with st.expander("추가 증상 (출혈·소화기·기타)", expanded=False):
        _shared_checkbox('sym_hematuria', "소변에 피가 섞여 나와요 (혈뇨)", route)
        _shared_checkbox('sym_melena', "변이 타르처럼 검고 끈적해요 (흑색변)", route)
        _shared_checkbox('sym_hematochezia', "변에 피가 섞여 나와요 (혈변)", route)
        _shared_checkbox('sym_petechiae', "피부에 눌러도 사라지지 않는 작은 붉거나 보라색 점이 생겼어요 (점상출혈)", route)
        _shared_checkbox('sym_oliguria', "평소보다 소변량이 갑자기 크게 줄었어요", route)
        _shared_checkbox('sym_pvomit', "구토가 6시간 넘게 계속돼요", route)
        _shared_checkbox('sym_abdominal_pain', '복통', route)
        _shared_checkbox('sym_right_lower_abdominal_pain', '오른쪽 아랫배 통증', route)
        _shared_checkbox('sym_abdominal_distension', '복부팽만', route)
        _shared_checkbox('sym_diarrhea', '설사', route)
        _shared_checkbox('sym_no_stool_gas', '배변과 방귀가 모두 멈춤', route)
        _shared_checkbox('sym_bilious_vomit', '초록색 담즙성 구토', route)
        _shared_checkbox('sym_chills', '오한', route)
        _shared_checkbox('sym_swallowing_difficulty', '삼키기 어려움', route)

def _shared_checkbox(name, label, route):
    canonical = wkey(name)
    key = canonical if route == "home" else wkey(name + "_vitals_mirror")
    if route != "home":
        st.session_state[key] = bool(st.session_state.get(canonical, False))
    return st.checkbox(label, key=key, on_change=_sync_mirrored_field if route != "home" else None, args=(key, canonical) if route != "home" else None)

with t_home:
    _home_final_slot = st.container()
    st.caption("위 탭에서 활력징후, 통증 및 증상, 소아 증상을 입력하세요. 입력한 내용은 함께 평가됩니다.")
    from safety_precision import LOCATION_OPTIONS
    st.selectbox("현재 환자 위치 (선택사항)", LOCATION_OPTIONS, key=wkey("patient_location_v1"), help="응급 행동 안내에만 사용하며 응급도에는 영향을 주지 않습니다.")

with t_pain:
    _pain_alert = st.container()
    st.subheader("통증 및 증상")
    _render_pain_score(wkey("sym_pain_score"))
    _pain_final_slot = st.container()
    _render_pain_history()
    st.subheader("위험 증상과 병력")
    _render_clinical_history()
    _render_shared_symptoms("home")

with t_vitals:
    _vital_alert = st.container()
    st.subheader("활력징후")
    st.caption("측정한 값만 입력하세요. 심한 호흡곤란이나 의식 저하가 있으면 병원 밖에서는 즉시 119에 신고하고 병원 안에서는 의료진을 호출하세요.")
    _vital_top = st.columns(2)
    with _vital_top[0]:
        temp = st.text_input("현재 체온(℃)", value=st.session_state.get(wkey("cur_temp"), ""), key=wkey("cur_temp"), placeholder="예: 36.8", help="체온계에 표시된 섭씨 온도를 입력하세요.")
    with _vital_top[1]:
        hr = st.text_input("심박수 (회/분)", value=st.session_state.get(wkey("cur_hr"), ""), key=wkey("cur_hr"), placeholder="예: 80", help="혈압계 또는 산소포화도 측정기의 맥박 숫자(PR)를 입력하거나, 안정 상태에서 1분간 맥박을 세세요.")

    from antipyretic_guard import temperature_guidance
    from bloodmap_vital_p0 import render_vitals
    render_vitals(st,wkey)
    st.caption(temperature_guidance(temp))
    _vital_final_slot = st.container()
    with st.expander("위험 증상과 병력 확인 · 통증 및 증상 탭과 연동"):
        _render_clinical_history("vitals")
        _render_shared_symptoms("vitals")
    from bloodmap_vital_p0 import render_independent_triage
    with st.expander("의료진용 활력징후 단독 평가 (최종 판정 아님)", expanded=False):
        render_independent_triage(st, wkey, confirmed_age(st.session_state, wkey), hr, temp)


# [Phase 1 public] Patient context uses existing presets only; never lowers defaults.
with t_home:
    st.subheader("환자 상태 선택")
    st.caption("해당되는 상태를 모두 선택하세요. 해당 사항이 없거나 잘 모르겠으면 선택하지 않아도 됩니다.")
    _contexts = st.multiselect("현재 환자 상태", ["항암치료 중 또는 면역력이 떨어진 상태", "출혈 위험이 있는 상태", "신장질환이 있는 상태"], key=wkey("public_risk_context"))
    _immune_slot = st.empty()
    _public_weights = dict(DEFAULT_WEIGHTS)
    for _context, _preset in (("항암치료 중 또는 면역력이 떨어진 상태", "발열·감염 민감"), ("출혈 위험이 있는 상태", "출혈 위험 민감")):
        if _context in _contexts or (_context == IMMUNE_CONTEXT and immune_history(st.session_state, wkey)[0] is True):
            for _factor, _weight in PRESETS[_preset].items():
                _public_weights[_factor] = max(_public_weights[_factor], _weight)
    if "신장질환이 있는 상태" in _contexts:
        st.caption("신장질환 전용 위험도 기준은 아직 제공되지 않습니다. 기존 응급 기준은 유지됩니다.")
    st.caption("선택한 상태는 기존 위험도 평가에 반영됩니다. 응급 위험 신호 기준은 변경되지 않습니다.")
    set_weights(_public_weights)
    try:
        _expert_secret = st.secrets.get("EMERGENCY_EXPERT_PASS", "")
    except Exception:
        _expert_secret = ""
    show_prof = _bloodmap_admin_authenticated()
    if not show_prof and isinstance(_expert_secret, str) and _expert_secret:
        with st.expander("전문가 전용 설정"):
            _expert_input = st.text_input("전문가 비밀번호", type="password", key=wkey("emergency_expert_password"))
            import hmac as _expert_hmac
            show_prof = _expert_hmac.compare_digest(_expert_input.encode(), _expert_secret.encode())
    if show_prof:
        st.subheader("응급도 가중치 (편집 + 프리셋)")
        colp = st.columns(3)
        with colp[0]:
            preset_name = st.selectbox("프리셋 선택", list(PRESETS.keys()), key=wkey("preset_sel"))
        with colp[1]:
            if st.button("프리셋 적용", key=wkey("preset_apply")):
                set_weights(PRESETS[preset_name])
                for _k in DEFAULT_WEIGHTS:
                    st.session_state.pop(wkey(f"w_{_k}"), None)
                st.success(f"'{preset_name}' 가중치를 적용했습니다.")
        with colp[2]:
            if st.button("기본값으로 초기화", key=wkey("preset_reset")):
                set_weights(DEFAULT_WEIGHTS)
                for _k in DEFAULT_WEIGHTS:
                    st.session_state.pop(wkey(f"w_{_k}"), None)
                st.info("가중치를 기본값으로 되돌렸습니다.")
        W = get_weights()
        grid = [
            ("ANC<500", "w_anc_lt500"),
            ("ANC 500~999", "w_anc_500_999"),
            ("발열 38.0~38.4", "w_temp_38_0_38_4"),
            ("고열 ≥38.5", "w_temp_ge_38_5"),
            ("혈소판 <20k", "w_plt_lt20k"),
            ("중증빈혈 Hb<7", "w_hb_lt7"),
            ("CRP ≥10", "w_crp_ge10"),
            ("HR>130", "w_hr_gt130"),
            ("혈뇨", "w_hematuria"),
            ("흑색변", "w_melena"),
            ("혈변", "w_hematochezia"),
            ("흉통", "w_chest_pain"),
            ("호흡곤란", "w_dyspnea"),
            ("의식저하", "w_confusion"),
            ("소변량 급감", "w_oliguria"),
            ("지속 구토", "w_persistent_vomit"),
            ("점상출혈", "w_petechiae"),
            ("번개두통", "w_thunderclap"),
            ("시야 이상", "w_visual_change"),
        ]
        cols = st.columns(3)
        newW = dict(W)
        for i, (label, keyid) in enumerate(grid):
            with cols[i % 3]:
                newW[keyid] = st.slider(label, 0.0, 3.0, float(W.get(keyid, 1.0)), 0.1, key=wkey(f"w_{keyid}"))
        if newW != W:
            set_weights(newW)
            st.success("가중치 변경 사항 저장됨.")

# HOME
with t_home:
    confusion = bool(st.session_state.get(wkey('sym_confusion'), False))
    dyspnea = bool(st.session_state.get(wkey('sym_dyspnea'), False))
    chest_pain = bool(st.session_state.get(wkey('sym_chest'), False))
    thunderclap = bool(st.session_state.get(wkey('sym_thunderclap'), False))
    visual_change = bool(st.session_state.get(wkey('sym_visual_change'), False))
    hematuria = bool(st.session_state.get(wkey('sym_hematuria'), False))
    melena = bool(st.session_state.get(wkey('sym_melena'), False))
    hematochezia = bool(st.session_state.get(wkey('sym_hematochezia'), False))
    petechiae = bool(st.session_state.get(wkey('sym_petechiae'), False))
    oliguria = bool(st.session_state.get(wkey('sym_oliguria'), False))
    persistent_vomit = bool(st.session_state.get(wkey('sym_pvomit'), False))
    # [Phase 1] Read current profile widgets, not the previous rerun's lab cache.
    labs = {name: st.session_state.get(wkey(name)) for name in
            ("WBC", "Ca", "K", "Glu", "CRP", "Hb", "P", "T.P", "Cr", "PLT", "Na", "AST", "T.B", "ANC", "Alb", "ALT", "BUN", "UA", "LDH", "iCa", "Mg", "Cl", "HCO3")}
    labs["PLT"], _ = normalize_platelet(labs.get("PLT"), st.session_state.get(wkey("plt_input_unit_v1")))
    _home_sym = {name: st.session_state.get(wkey("sym_" + widget), False)
                 for name, widget in (("hematuria", "hematuria"), ("melena", "melena"),
                 ("hematochezia", "hematochezia"), ("chest_pain", "chest"),
                 ("dyspnea", "dyspnea"), ("confusion", "confusion"), ("oliguria", "oliguria"),
                 ("persistent_vomit", "pvomit"), ("petechiae", "petechiae"),
                 ("thunderclap", "thunderclap"), ("visual_change", "visual_change"), ('abdominal_pain', 'abdominal_pain'), ('right_lower_abdominal_pain', 'right_lower_abdominal_pain'), ('severe_abdominal_pain', 'severe_abdominal_pain'), ('abdominal_distension', 'abdominal_distension'), ('diarrhea', 'diarrhea'), ('no_stool_gas', 'no_stool_gas'), ('bilious_vomit', 'bilious_vomit'), ('chills', 'chills'), ('new_seizure', 'new_seizure'), ('focal_weakness', 'focal_weakness'), ('swallowing_difficulty', 'swallowing_difficulty'))}
    _home_sym["pain_score"] = st.session_state.get(wkey("sym_pain_score"))
    level_tmp, reasons_tmp, contrib_tmp = emergency_level(
        labs, st.session_state.get(wkey("cur_temp")), st.session_state.get(wkey("cur_hr")), _home_sym
    )
    # Display-only initial state: never suppress an actual clinical warning.
    def _home_waiting(level, reasons, state, key, lab_names, symptoms):
        from clinical_integration import severity_of
        if severity_of(level) >= 2 or any(symptoms.values()) or symptoms.get("pain_score") is not None:
            return False
        missing_only = (
            "미평가/미확인: ",
            "핵심 검사 미평가/미확인: ",
            "eGFR 산출 보류:",
            "AKI 미평가/평가 제한",
            "ISTH DIC 점수 미평가/평가 제한",
            "입력된 정보에서 고위험 신호 미검출",
        )
        if any(not str(r).startswith(missing_only) for r in reasons):
            return False
        fields = tuple(lab_names) + (
            "cur_temp", "cur_hr", "vital_sbp", "vital_dbp", "vital_spo2",
            "vital_rr", "vital_crt", "vital_bp95s", "vital_bp95d",
            "p1_weight", "p1_height", "p1_baseline_weight", "p1_baseline_cr",
            "p1_cr_hours", "p1_urine", "p1_urine_hours",
        )
        def entered(value):
            return value is not None and str(value).strip() != ""
        if any(entered(state.get(key(k))) for k in fields):
            return False
        if state.get(key("vital_avpu")) in ("A", "V", "P", "U"):
            return False
        if state.get(key("vital_oxygen")) in ("실내공기", "산소 공급 중"):
            return False
        # Include special-test values, including non-critical selected tests.
        prefixes = (key("dic:"), key("stx_v2_"))
        for k in state.keys():
            if str(k).startswith(prefixes):
                if str(k).endswith(("_enabled", "_unit", "_category", "_context", "_reference_confirm")):
                    continue
                value = state.get(k)
                if isinstance(value, bool):
                    if value: return False
                elif entered(value) and str(value) not in ("미확인", "모름/미확인"):
                    return False
        return True

    _home_is_waiting = _home_waiting(level_tmp, reasons_tmp, st.session_state, wkey, labs.keys(), _home_sym)
    st.markdown("---")

    sym = dict(
        hematuria=hematuria,
        melena=melena,
        hematochezia=hematochezia,
        chest_pain=chest_pain,
        dyspnea=dyspnea,
        confusion=confusion,
        oliguria=oliguria,
        persistent_vomit=persistent_vomit,
        petechiae=petechiae,
        thunderclap=thunderclap,
        visual_change=visual_change,
    )
    sym.update({k: _home_sym[k] for k in ('abdominal_pain', 'right_lower_abdominal_pain', 'severe_abdominal_pain', 'abdominal_distension', 'diarrhea', 'no_stool_gas', 'bilious_vomit', 'chills', 'new_seizure', 'focal_weakness', 'swallowing_difficulty')})

    sym["pain_score"] = _home_sym["pain_score"]
    alerts = []
    a = _try_float((labs or {}).get("ANC"))
    p = _try_float((labs or {}).get("PLT"))
    if thunderclap or (visual_change and (confusion or chest_pain or dyspnea)):
        alerts.append("🧠 **신경계 위중 의심** — 번개치듯 두통/시야 이상/의식장애 → 즉시 응급평가")
    if (a is not None and a < 500) and (_try_float(st.session_state.get(wkey("cur_temp"))) and _try_float(st.session_state.get(wkey("cur_temp"))) >= 38.0):
        alerts.append("🔥 **발열성 호중구감소증 의심** — ANC<500 + 발열 → 즉시 항생제 평가")
    if (p is not None and p < 20) and (melena or hematochezia or petechiae):
        alerts.append("🩸 **출혈 고위험** — 혈소판<20k + 출혈징후 → 즉시 병원")
    if oliguria and persistent_vomit:
        alerts.append("💧 **중등~중증 탈수 가능** — 소변 급감 + 지속 구토 → 수액 고려")
    if chest_pain and dyspnea:
        alerts.append("❤️ **흉통+호흡곤란** — 응급평가 권장")
    if alerts:
        for msg in alerts:
            st.error(msg)

    level, reasons, contrib = emergency_level(
        labs, st.session_state.get(wkey("cur_temp")), st.session_state.get(wkey("cur_hr")), sym
    )
    # ======= 홈: 피드백 (응급도 체크 하단) =======
    # ======= 홈: 피드백 (응급도 체크 하단) =======
    with st.expander("💬 피드백(앱 개선 제안/오류 신고)", expanded=False):
        st.caption("※ 별명#PIN 기준 세션 임시 저장. 보고서에는 포함되지 않습니다.")
        fb_store_key = wkey("home_feedback_store")   # 저장용
        fb_widget_key = wkey("home_feedback_input")  # 위젯용(분리)
        # 초기값: 저장된 내용이 있으면 그걸 기본값으로
        _default_fb = st.session_state.get(fb_store_key, "")
        fb_txt = st.text_area("피드백을 남겨주세요", value=_default_fb, height=120, key=fb_widget_key)
        col_fb1, col_fb2 = st.columns([1,1])

        def _save_fb():
            st.session_state[fb_store_key] = st.session_state.get(fb_widget_key, "")
            st.success("피드백이 저장되었습니다(세션 기준).")

        def _clear_fb():
            st.session_state[fb_store_key] = ""
            st.session_state[fb_widget_key] = ""
            None  # rerun removed

        with col_fb1:
            st.button("피드백 저장(세션)", key=wkey("btn_fb_save"), disabled=bool(_synthetic_profile), on_click=_save_fb)
        with col_fb2:
            st.button("피드백 지우기", key=wkey("btn_fb_clear"), on_click=_clear_fb)
    
        st.divider()
        st.markdown("#### 🙌 도움이 되었나요? (1~5점)")
        _score_key = wkey("home_fb_score")
        _score = st.radio(
            "도움 정도 선택",
            options=[5,4,3,2,1],
            format_func=lambda x: {5:"👍 매우 도움됨",4:"🙂 도움됨",3:"😐 보통",2:"🙁 별로",1:"👎 도움이 안 됨"}[x],
            horizontal=True,
            key=_score_key,
            index=0,
        )

        st.markdown("##### 빠른 태그(선택)")
        _tag_key = wkey("home_fb_tags")
        _tags = st.multiselect(
            "어떤 점이 좋았나요/아쉬웠나요?",
            ["속도가 빨라요","설명이 명확해요","UI가 편해요","오류가 있어요","모바일이 불편해요","기능이 부족해요","응급도 판정이 정확해요"],
            default=[],
            key=_tag_key,
        )

        
        # 저장소: /mnt/data/feedback/home_feedback_metrics.json
        import json, os
        from pathlib import Path
        # 동적 저장소 선택: /mnt/data → /mount/data → /tmp (순서대로 시도)
        _CANDIDATES = ["/mnt/data", "/mount/data", "/tmp"]
        _BASE = None
        for _p in _CANDIDATES:
            try:
                p = Path(_p)
                if p.exists() and os.access(_p, os.W_OK):
                    _BASE = p
                    break
            except Exception:
                continue
        if _BASE is None:
            p = Path("/tmp")
            try:
                p.mkdir(exist_ok=True)
            except Exception:
                pass
            _BASE = p
        _FB_DIR = _BASE / "feedback"
        try:
            _FB_DIR.mkdir(exist_ok=True)
        except Exception:
            pass
        _FB_FILE = _FB_DIR / "home_feedback_metrics.json"
        _FB_WRITE_OK = bool(_BASE and os.access(str(_BASE), os.W_OK))
        def _load_fb_store():
            if not _FB_WRITE_OK or not _FB_FILE.exists():
                return {"ratings": [], "counts": {"1":0,"2":0,"3":0,"4":0,"5":0}}
            try:
                return json.loads(_FB_FILE.read_text(encoding="utf-8"))
            except Exception:
                return {"ratings": [], "counts": {"1":0,"2":0,"3":0,"4":0,"5":0}}

        def _save_fb_store(data: dict):
            if not _FB_WRITE_OK:
                return  # 쓰기 불가면 저장 생략
            tmp = _FB_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, _FB_FILE)

        def _submit_rating():
            data = _load_fb_store()
            # aggregate
            data["counts"][str(_score)] = int(data["counts"].get(str(_score), 0)) + 1
            # log detail (anonymized)
            entry = {
                "ts_kst": _dt.datetime.now(_dt.timezone.utc).isoformat(),
                "score": int(_score),
                "tags": list(_tags),
                "text_len": len(st.session_state.get(fb_widget_key, "")),
            }
            data["ratings"].append(entry)
            # keep last 1000 entries
            if len(data["ratings"]) > 1000:
                data["ratings"] = data["ratings"][-1000:]
            # 세션 캐시 키 로컬 보장
            _counts_key = wkey("home_fb_counts_cache")
            _log_key = wkey("home_fb_log_cache")
            if _counts_key not in st.session_state:
                st.session_state[_counts_key] = {"1":0,"2":0,"3":0,"4":0,"5":0}
            if _log_key not in st.session_state:
                st.session_state[_log_key] = []
    
            _save_fb_store(data)
            # 세션 캐시 갱신
            st.session_state[_counts_key][str(_score)] = int(st.session_state[_counts_key].get(str(_score),0)) + 1
            st.session_state[_log_key].append(entry)
            if len(st.session_state[_log_key])>1000:
                st.session_state[_log_key] = st.session_state[_log_key][-1000:]
            if _FB_WRITE_OK:
                st.success("피드백 점수가 저장되었습니다. 고맙습니다!")
            else:
                st.info("쓰기 권한이 없어 점수는 세션에만 반영됩니다. (_BASE=/mnt/data)")

        # 표시: 현재 평균/표 수
        try:
            _data_preview = _load_fb_store()

            # 세션 캐시 키 보장
            _counts_key = wkey("home_fb_counts_cache")
            _log_key = wkey("home_fb_log_cache")
            if _counts_key not in st.session_state:
                st.session_state[_counts_key] = {"1":0,"2":0,"3":0,"4":0,"5":0}
            if _log_key not in st.session_state:
                st.session_state[_log_key] = []
            # 쓰기 불가면 세션 캐시 사용
            if not _FB_WRITE_OK:
                _data_preview = {
                    "counts": st.session_state.get(_counts_key, {"1":0,"2":0,"3":0,"4":0,"5":0}),
                    "ratings": st.session_state.get(_log_key, []),
                }
            _total = int(sum(int(v) for v in _data_preview["counts"].values()))
            _avg = 0.0
            if _total > 0:
                _avg = (
                    5*int(_data_preview["counts"].get("5",0)) +
                    4*int(_data_preview["counts"].get("4",0)) +
                    3*int(_data_preview["counts"].get("3",0)) +
                    2*int(_data_preview["counts"].get("2",0)) +
                    1*int(_data_preview["counts"].get("1",0))
                ) / _total
            col_avg, col_cnt = st.columns(2)
            with col_avg:
                st.metric("평균 점수", f"{_avg:.2f}")
            with col_cnt:
                st.metric("참여 수", f"{_total}")
        except Exception:
            pass

        st.button("점수 저장", key=wkey("btn_fb_rate_save"), disabled=bool(_synthetic_profile), on_click=_submit_rating)


    # ======= 홈: 피드백 끝 =======
# ======= 홈: 피드백 끝 =======

    st.markdown("---")
    


# LABS

def render_symptom_explain_peds(*, stool, fever, persistent_vomit, oliguria, cough, nasal, eye, abd_pain, ear_pain, rash, hives, migraine, hfmd, max_temp=None, sputum=None, wheeze=None):
    """선택된 증상에 대한 보호자 설명(가정 관리 팁 + 병원 방문 기준)을 상세 렌더."""
    import streamlit as st

    tips = {}

    fever_threshold = 38.5
    er_threshold = 39.0

    if fever != "없음":
        t = [
            "체온은 같은 부위에서 재세요(겨드랑이↔이마 혼용 금지).",
            "미온수(미지근한 물) 닦기, 얇은 옷 입히기.",
            "아세트아미노펜(APAP) 또는 이부프로펜(IBU) 복용 간격 준수(APAP ≥ 4시간, IBU ≥ 6시간).",
            "수분 섭취를 늘리고, 활동량은 줄여 휴식.",
        ]
        w = [
            f"체온이 **{fever_threshold}℃ 이상 지속**되거나, **{er_threshold}℃ 이상**이면 의료진 상담.",
            "경련, 지속 구토/의식저하, 발진 동반 고열이면 즉시 병원.",
            "3~5일 이상 발열 지속 시 진료 권장.",
        ]
        if max_temp is not None:
            try:
                mt = float(max_temp)
            except Exception:
                mt = None
            if mt is not None:
                if mt >= er_threshold:
                    w.insert(0, f"현재 최고 체온 **{mt:.1f}℃** → **즉시 병원 권고**.")
                elif mt >= fever_threshold:
                    w.insert(0, f"현재 최고 체온 **{mt:.1f}℃** → 해열/수분 보충 후 **면밀 관찰**.")
        tips["발열"] = (t, w)

    if cough != "없음" or nasal != "없음":
        t = [
            "가습·통풍·미온수 샤워 등으로 점액 배출을 돕기.",
            "코막힘 심하면 생리식염수 비강세척(소아는 분무형 권장).",
            "수면 시 머리 쪽을 약간 높여 주기.",
        ]
        w = [
            "숨이 차 보이거나, 입술이 퍼렇게 보이면 즉시 병원.",
            "기침이 2주 이상 지속되거나, 쌕쌕거림/흉통이 동반되면 진료.",
        ]
        if sputum and sputum in ["보통", "많음"]:
            t.append("생리식염수 분무/흡인기로 **가래 제거**를 보조하세요.")
        if wheeze and wheeze != "없음":
            w.insert(0, "쌕쌕거림이 들리면 **하기도 협착/천식 악화 가능** — 호흡곤란 시 즉시 병원.")
        tips["호흡기(기침/콧물/가래/천명)"] = (t, w)

    if stool != "없음" or persistent_vomit or oliguria:
        t = [
            "ORS 용액으로 5~10분마다 소량씩 자주 먹이기(토하면 10~15분 쉬고 재시도).",
            "기름진 음식·생야채·우유는 일시적으로 줄이기.",
            "항문 주위는 미온수 세정 후 완전 건조, 필요 시 보습막(연고) 얇게.",
        ]
        w = [
            "혈변/검은변, 심한 복통·지속 구토, **2시간 이상 소변 없음**이면 병원.",
            "탈수 의심(눈물 감소, 입마름, 축 처짐) 시 진료.",
        ]
        tips["장 증상(설사/구토/소변감소)"] = (t, w)

    if eye != "없음":
        t = [
            "눈곱은 끓였다 식힌 미온수로 안쪽→바깥쪽 방향 닦기(1회 1거즈).",
            "손 위생 철저, 수건/베개 공유 금지.",
        ]
        w = [
            "빛을 아파하거나, 눈이 붓고 통증 심할 때는 진료.",
            "농성 분비물과 고열 동반 시 병원.",
        ]
        tips["눈 증상"] = (t, w)

    if abd_pain:
        t = [
            "복부를 따뜻하게, 자극적인 음식(튀김/매운맛) 일시 제한.",
            "통증 위치/시간/연관성(식사/배변)을 기록해두기.",
        ]
        w = [
            "오른쪽 아랫배 지속 통증, 보행 시 악화, 구토·발열 동반 시 즉시 진료(충수염 감별).",
            "복부 팽만/혈변·검은변과 함께면 병원.",
        ]
        tips["복통"] = (t, w)

    if ear_pain:
        t = [
            "누우면 통증 악화 가능 → 머리 쪽 약간 높여 수면.",
            "코막힘 동반 시 비염 관리(생리식염수, 가습).",
        ]
        w = [
            "고열·구토 동반, 48시간 이상 통증 지속 시 진료.",
            "귀 뒤 붓고 심한 통증이면 즉시 병원.",
        ]
        tips["귀 통증"] = (t, w)

    if rash or hives:
        t = [
            "시원한 환경 유지, 땀/마찰 줄이기, 보습제 도포.",
            "알레르기 의심 음식·약물은 일시 중단 후 의료진과 상의.",
        ]
        w = [
            "얼굴·입술·혀 붓기, 호흡곤란, 전신 두드러기면 즉시 병원(아나필락시스 우려).",
            "수포/고열 동반 전신 발진은 진료.",
        ]
        tips["피부(발진/두드러기)"] = (t, w)

    if migraine:
        t = [
            "어두운 조용한 환경에서 휴식, 수분 보충.",
            "복용 중인 해열/진통제 간격 준수(중복 성분 주의).",
        ]
        w = [
            "갑작스런 '번개' 두통, 신경학적 이상(구음장애/편측마비/경련) 시 즉시 병원.",
            "두통이 점점 심해지고 구토/시야 이상이 동반되면 진료.",
        ]
        tips["두통/편두통"] = (t, w)

    if hfmd:
        t = [
            "입안 통증 시 차갑거나 미지근한 부드러운 음식 권장.",
            "수분 보충, 구강 위생(부드러운 양치) 유지.",
        ]
        w = [
            "침 흘림·음식·물 거부로 섭취 거의 못하면 병원.",
            "고열이 3일 이상 지속되거나 무기력 심하면 진료.",
        ]
        tips["수족구 의심"] = (t, w)

    try:
        anc_val = _try_float(st.session_state.get(wkey("labs_dict"), {}).get("ANC"))
    except Exception:
        anc_val = None
    if anc_val is not None and anc_val < 1000:
        t = [
            "생야채/껍질 과일은 피하고, **완전 가열** 후 섭취.",
            "남은 음식은 **2시간 이후 섭취 비권장**, 멸균·살균 식품 권장.",
        ]
        w = [
            "38.0℃ 이상 발열 시 바로 병원 연락, 38.5℃↑ 또는 39℃↑는 상위 조치.",
        ]
        tips["저호중구 음식 안전"] = (t, w)

    compiled = {}
    if tips:
        with st.expander("👪 증상별 보호자 설명", expanded=False):
            for k, (t, w) in tips.items():
                st.markdown(f"### {k}")
                if t:
                    st.markdown("**가정 관리 팁**")
                    for x in t:
                        st.markdown(f"- {x}")
                if w:
                    st.markdown("**병원 방문 기준**")
                    for x in w:
                        st.markdown(f"- {x}")
                st.markdown("---")
        compiled = tips

    st.session_state['peds_explain'] = compiled


def _normalize_abbr(k: str) -> str:
    k = (k or "").strip().upper().replace(" ", "")
    alias = {
        "TP": "T.P",
        "TB": "T.B",
        "WBC": "WBC",
        "HB": "Hb",
        "PLT": "PLT",
        "ANC": "ANC",
        "CRP": "CRP",
        "NA": "Na",
        "CR": "Cr",
        "GLU": "Glu",
        "CA": "Ca",
        "P": "P",
        "AST": "AST",
        "ALT": "ALT",
        "TBIL": "T.B",
        "ALB": "Alb",
        "BUN": "BUN",
        "UA": "UA", "URICACID": "UA", "LDH": "LDH", "ICA": "iCa", "MG": "Mg", "CL": "Cl", "HCO3": "HCO3",
    }
    return alias.get(k, k)

LAB_REF_ADULT = {
    "WBC": (4.0, 10.0),
    "Hb": (12.0, 16.0),
    "PLT": (150, 400),
    "ANC": (1500, 8000),
    "CRP": (0.0, 5.0),
    "Na": (135, 145),
    "Cr": (0.5, 1.2),
    "Glu": (70, 140),
    "Ca": (8.6, 10.2),
    "P": (2.5, 4.5),
    "T.P": (6.4, 8.3),
    "AST": (0, 40),
    "ALT": (0, 41),
    "T.B": (0.2, 1.2),
    "Alb": (3.5, 5.0),
    "BUN": (7, 20),
}
LAB_REF_PEDS = {
    "WBC": (5.0, 14.0),
    "Hb": (11.0, 15.0),
    "PLT": (150, 450),
    "ANC": (1500, 8000),
    "CRP": (0.0, 5.0),
    "Na": (135, 145),
    "Cr": (0.2, 0.8),
    "Glu": (70, 140),
    "Ca": (8.8, 10.8),
    "P": (4.0, 6.5),
    "T.P": (6.0, 8.0),
    "AST": (0, 50),
    "ALT": (0, 40),
    "T.B": (0.2, 1.2),
    "Alb": (3.8, 5.4),
    "BUN": (5, 18),
}
EXTRA_LABS = [("UA", "요산"), ("LDH", "젖산탈수소효소"), ("iCa", "이온화 칼슘"), ("Mg", "마그네슘"), ("Cl", "염소"), ("HCO3", "중탄산염")]
LAB_UNITS = {"CRP":" mg/L","WBC":" ×10³/µL", "PLT":" ×10³/µL", "ANC":" /µL", "UA":" mg/dL", "LDH":" U/L", "iCa":" mmol/L", "Mg":" mg/dL", "Cl":" mmol/L", "HCO3":" mmol/L", "K":" mmol/L", "Na":" mmol/L", "Ca":" mg/dL", "P":" mg/dL", "Cr":" mg/dL", "BUN":" mg/dL", "Glu":" mg/dL", "Hb":" g/dL", "Alb":" g/dL", "T.P":" g/dL", "T.B":" mg/dL", "AST":" U/L", "ALT":" U/L"}

def lab_ref(is_peds: bool):
    return LAB_REF_PEDS if is_peds else LAB_REF_ADULT

# Display-only screening references: do not alter clinical thresholds or lab_validate.
LAB_DISPLAY_EXTRA = {"K": (3.5, 5.5), "iCa": (1.12, 1.32), "Mg": (1.7, 2.4),
                     "Cl": (98, 107), "HCO3": (22, 29)}

def lab_display_range(abbr, is_peds, age, sex=None):
    # Mayo Clinic Laboratories serum URIC (8440) and LD (8344), completed years.
    if age is None or not 1 <= age <= 120 or (age < 18) != bool(is_peds):
        return None
    if abbr == "Hb" and 11<=age<18:
        from clinical_integration import adolescent_hb
        return adolescent_hb(age,sex)
    if abbr == "LDH":
        bands = [(4,160,370),(7,145,345),(10,143,290),(13,120,293),
                 (16,110,283),(18,105,233),(121,122,222)]
    elif abbr == "UA":
        if sex == "남성":
            bands = [(11,2.4,5.4),(12,2.7,5.9),(13,3.1,6.4),(14,3.4,6.9),
                     (15,3.7,7.4),(16,4,7.8),(121,3.7,8)]
        elif sex == "여성":
            bands = [(2,2.1,4.9),(3,2.1,5),(4,2.2,5.1),(5,2.3,5.2),(6,2.3,5.3),
                     (7,2.3,5.4),(9,2.3,5.5),(11,2.3,5.7),(12,2.3,5.8),(13,2.3,5.9),(121,2.7,6.1)]
        else:
            return None
    else:
        return lab_ref(is_peds).get(abbr) or LAB_DISPLAY_EXTRA.get(abbr)
    return next((lo,hi) for end,lo,hi in bands if age < end)


def lab_reference_caption(abbr, is_peds, age, sex=None):
    if age is None:
        return "비교 보류 · 프로필에 나이를 입력하세요."
    if age < 1:
        return "비교 보류 · 영아는 검사결과지의 월령별 범위를 확인하세요."
    if (age < 18) != bool(is_peds):
        return "비교 보류 · 나이와 소아 기준 설정을 확인하세요."
    rng = lab_display_range(abbr, is_peds, age, sex)
    if rng is None:
        if abbr == "Hb":return "비교 보류 · 혈색소 참고범위에 적용할 성별을 선택하세요."
        if abbr == "UA":
            return "비교 보류 · 요산 참고범위에 적용할 성별을 선택하세요."
        return "비교 보류 · 검사결과지의 참고범위를 확인하세요."
    if abbr in ("UA", "LDH") or (abbr=="Hb" and 11<=age<18):
        basis = " · " + sex if abbr in ("UA","Hb") else ""
        return f"간이 참고범위: {rng[0]:g} ~ {rng[1]:g}{LAB_UNITS[abbr]} (Mayo · 만 {int(age)}세{basis})"
    lo, hi = rng
    # K=5.5 is the existing warning boundary, not a normal inclusive upper limit.
    upper = f"< {hi:g}" if abbr == "K" else f"{hi:g}"
    return f"간이 참고범위: {lo:g} ~ {upper}{LAB_UNITS.get(abbr, '')} (연령·성별·검사실 기준 우선; 정상 확정 아님)"

def lab_display_status(abbr, value, is_peds, age, sex=None):
    """Display only; never changes clinical severity or validated values."""
    import math
    if value is None or value == "":
        return "미입력 또는 입력 확인 필요 — 판정 보류"
    if isinstance(value, bool):
        return "입력 확인 필요 — 판정 보류"
    try:
        n = float(value)
        if not math.isfinite(n) or n < 0: raise ValueError()
    except (TypeError, ValueError, OverflowError):
        return "입력 확인 필요 — 판정 보류"
    if age is None or age < 1 or (age < 18) != bool(is_peds):
        return ("참고범위 판정 보류 — 독립 응급 경보 별도 확인" if abbr in ("Ca", "P", "Hb", "AST", "ALT") else "연령별 기준 확인 — 판정 보류")
    rng = lab_display_range(abbr, is_peds, age, sex)
    if rng is None:
        return "검사실 기준 확인 — 판정 보류"
    lo, hi = rng
    if n < lo: return f"⬇️ 간이 기준보다 낮음 · 하한 {lo:g}{LAB_UNITS[abbr]}"
    if n > hi or (abbr == "K" and n == hi): return f"⬆️ 간이 기준보다 높음 · 상한 {hi:g}{LAB_UNITS[abbr]}"
    return "간이 범위 내 — 정상 확정 아님"


def lab_validate(abbr: str, val, is_peds: bool):
    rng = lab_ref(is_peds).get(abbr)
    if rng is None or val in (None, ""):
        return None
    try:
        v = float(val)
    except Exception:
        return "형식 오류"
    lo, hi = rng
    if v < lo:
        return f"⬇️ 기준치 미만({lo}~{hi})"
    if v > hi:
        return f"⬆️ 기준치 초과({lo}~{hi})"
    return "정상범위"


with t_labs:
    st.subheader("피수치 입력")
    st.caption("예: 'WBC: 4.5', 'Hb 12.3', 'PLT, 200', 'Na 140 mmol/L'…")

    auto_is_peds = bool(st.session_state.get(wkey("is_peds"), False))
    st.toggle("소아 기준 자동 적용(나이 기반)", value=True, key=wkey("labs_auto_mode"))
    if st.session_state.get(wkey("labs_auto_mode")):
        use_peds = auto_is_peds
    else:
        use_peds = st.checkbox("소아 기준(참조범위/검증)", value=auto_is_peds, key=wkey("labs_use_peds_manual"))

    order = [
        ("WBC", "백혈구"),
        ("Ca", "칼슘"),
        ("Glu", "혈당"),
        ("CRP", "CRP"),
        ("Hb", "혈색소"),
        ("P", "인(Phosphorus)"),
        ("T.P", "총단백"),
        ("Cr", "크레아티닌"),
        ("PLT", "혈소판"),
        ("Na", "나트륨"),
        ("K", "칼륨(mmol/L)"),
        ("AST", "AST"),
        ("T.B", "총빌리루빈"),
        ("ANC", "절대호중구"),
        ("Alb", "알부민"),
        ("ALT", "ALT"),
        ("BUN", "BUN"),
    ]
    order += EXTRA_LABS
    st.caption("결과지에 적힌 참고범위가 우선입니다. 아래는 항목별 간이 비교이며, 범위 안팎만으로 건강 상태나 응급도를 판단할 수 없습니다.")
    _lab_overview = st.container()
    _lab_groups = {"높음": [], "낮음": [], "범위 내": [], "비교 보류": []}
    with st.expander("📋 검사값 붙여넣기(자동 인식)", expanded=False):
        pasted = st.text_area("예: WBC: 4.5\nHb 12.3\nPLT, 200\nNa 140 mmol/L", height=120, key=wkey("labs_paste"))
        if st.button("붙여넣기 파싱 → 적용", key=wkey("parse_paste")):
            parsed = {}
            try:
                if pasted:
                    for line in str(pasted).splitlines():
                        s = line.strip()
                        if not s:
                            continue
                        parts = re.split(r'[:;\t=\u00b7\u2022]| {2,}', s, maxsplit=1)
                        parts = [p for p in parts if p.strip()]
                        if len(parts) >= 2:
                            k = _normalize_abbr(parts[0])
                            v = parts[1].strip()
                            if k in dict(order):
                                parsed[k] = v
                                continue
                        toks = s.split()
                        if len(toks) >= 2:
                            k = _normalize_abbr(toks[0])
                            v = " ".join(toks[1:])
                            if k in dict(order):
                                parsed[k] = v
                if parsed:
                    for abbr, _ in order:
                        if abbr in parsed:
                            st.session_state[wkey(abbr)] = str(parsed[abbr])
                    st.success(f"적용됨: {', '.join(list(parsed.keys())[:12])} ...")
                else:
                    st.info("인식 가능한 수치를 찾지 못했습니다. 줄마다 '항목 값' 형태인지 확인해주세요.")
            except Exception:
                st.error("파싱 중 예외가 발생했지만 앱은 계속 동작합니다. 입력 형식을 다시 확인하세요.")

    st.caption("PLT는 결과지 단위를 선택하고 원래 숫자를 입력하세요. WBC는 ×10³/µL, ANC는 /µL. CRP는 검사결과 단위를 선택하세요. 판정 및 보고서는 mg/L로 환산합니다.")
    plt_unit = st.selectbox("혈소판(PLT) 검사결과 단위", ["미확인", "×10³/µL", "/µL"], key=wkey("plt_input_unit_v1"), help="검사 결과지 단위를 선택하세요. 12 ×10³/µL와 12,000 /µL는 같은 수치입니다.")
    crp_unit = st.selectbox("CRP 검사결과 단위", ["미확인", "mg/L", "mg/dL"], key=wkey("crp_input_unit_v1"))
    ca_units = {k: st.selectbox(f"{k} 검사결과 단위", ["미확인", "mg/dL", "mmol/L", "mEq/L"], key=wkey(k + "_input_unit_v1"), index=1 if k == "Ca" else 2) for k in ("Ca", "iCa")}
    st.caption("칼슘 단위는 기존 입력 형식이 기본값입니다. 결과지와 일치하는지 확인하세요.")
    from data_integrity_guard import normalize_crp, validate_labs, calcium_normalize
    from renal_guard import confirmed_age
    reference_age = confirmed_age(st.session_state, wkey)
    ref_sex = st.selectbox("요산(UA)·11~17세 혈색소(Hb) 참고범위에 적용할 성별", ["미확인", "남성", "여성"], key=wkey("ua_ref_sex_v1"),
                           help="검사결과지의 성별 기준을 선택하세요. 요산과 11~17세 혈색소 비교에 쓰이며 eGFR 설정은 바뀌지 않습니다.")
    st.caption("만 1세 이상 혈청 기준 출처 · Mayo Clinic Laboratories [요산](https://www.mayocliniclabs.com/test-catalog/overview/8440) · [LDH](https://www.mayocliniclabs.com/test-catalog/overview/8344)")
    st.caption("11~17세 혈색소 · [Mayo HGB](https://www.mayocliniclabs.com/test-catalog/overview/801417)")
    cols = st.columns(4)
    values = {}
    input_errors = []
    for i, (abbr, kor) in enumerate(order):
        with cols[i % 4]:
            unit = LAB_UNITS.get(abbr, "")
            lab_key = wkey(abbr)
            # Text widgets require string session values, including pasted legacy values.
            if lab_key not in st.session_state:
                st.session_state[lab_key] = ""
            elif not isinstance(st.session_state[lab_key], str):
                raw = st.session_state[lab_key]
                st.session_state[lab_key] = "" if raw is None else str(raw)
            if abbr == "PLT":
                unit = " (단위 선택 필요)" if plt_unit == "미확인" else " " + plt_unit
            if abbr == "CRP": unit = " (" + crp_unit + ")"
            if abbr in ca_units: unit = " (" + ca_units[abbr] + ")"
            val = st.text_input(f"{abbr} — {kor}{unit}", key=lab_key)
            st.caption(lab_reference_caption(abbr, use_peds, reference_age, ref_sex))
            plt_error = None
            if abbr == "PLT" and str(val).strip():
                values[abbr], plt_error = normalize_platelet(val, plt_unit)
                if values[abbr] is not None:
                    st.caption(f"판정용 PLT: {values[abbr]:g} ×10³/µL")
            elif abbr == "CRP":
                values[abbr], plt_error = normalize_crp(val, crp_unit)
                if values[abbr] is not None: st.caption(f"판정용 CRP: {values[abbr]:g} mg/L")
            elif abbr in ca_units:
                result = calcium_normalize(val, ca_units[abbr], analyte=abbr)
                values[abbr] = result["value"]
                if result["status"] == "HOLD_UNIT": plt_error = f"원본 수치 {result['raw']} (단위 미확인)"
                if values[abbr] is not None: st.caption(f"판정용 {abbr}: {values[abbr]:g}{LAB_UNITS[abbr]}")
            else:
                values[abbr] = _try_float(val)
            checked, integrity_errors = validate_labs({abbr: values[abbr]})
            values[abbr] = checked[abbr]
            for error in integrity_errors:
                input_errors.append(error)
                st.warning(error)
            if str(val).strip() and values[abbr] is None:
                if abbr == "PLT" and plt_error == "혈소판 단위 미확인":
                    msg = "혈소판이 낮을 가능성이 있습니다. 검사 결과지의 단위를 확인해 주세요."
                else:
                    msg = f"{abbr} 입력 오류: {plt_error or '음수 또는 숫자 형식 오류'} — 임상 판정 제외"
                    if abbr == "CRP":
                        from safety_precision import crp_held_text
                        held = crp_held_text(val, crp_unit)
                        if held: msg = "CRP: " + held
                input_errors.append(msg)
                st.warning(msg)
            if str(val).strip():
                status = lab_display_status(abbr, values[abbr], use_peds, reference_age, ref_sex)
                group = ("낮음" if status.startswith("⬇") else "높음" if status.startswith("⬆")
                         else "범위 내" if status.startswith("간이 범위 내") else "비교 보류")
                _lab_groups[group].append(abbr)
                if group in ("높음", "낮음"):
                    st.markdown(f"**{status}**")
                elif group == "범위 내":
                    st.markdown("**간이 범위 내**")
                else:
                    st.caption(status)
    if any(_lab_groups.values()):
        with _lab_overview:
            st.markdown("#### 입력한 검사값 비교")
            for label, names in _lab_groups.items():
                if names:
                    st.markdown(f"**{label} {len(names)}개**　" + " · ".join(names))
            st.caption("미입력 항목은 제외했습니다. 응급도는 홈의 통합 평가를 확인하세요.")
    from emergency_engine import sanitize_labs
    st.session_state[wkey("lab_input_errors")] = input_errors
    labs_dict, _ = sanitize_labs(st.session_state.get(wkey("labs_dict"), {}))
    labs_dict.update(values)
    st.session_state[wkey("labs_dict")] = labs_dict
    from renal_guard import render_renal
    render_renal(st,wkey,st.session_state.get(wkey("age_years")),values.get("Cr"))
    st.markdown(f"**참조범위 기준:** {'소아' if use_peds else '성인'} / **ANC 분류:** {anc_band(values.get('ANC'))}")

# DX
with t_dx:

    # ---- DX label fallbacks (avoid NameError) ----
    try:
        DX_KO  # type: ignore
    except NameError:
        try:
            from onco_map import DX_KO as _DXK  # if module available
            DX_KO = _DXK
        except Exception:
            DX_KO = {}
    try:
        _dx_norm  # type: ignore
    except NameError:
        try:
            from onco_map import _norm as _dx_norm  # if module exposes it
        except Exception:
            _dx_norm = lambda s: s
    # ---- End fallbacks ----
    st.subheader("암 선택")
    if not ONCO:
        st.warning("onco_map 이 로드되지 않아 기본 목록이 비어있습니다. onco_map.py를 같은 폴더나 modules/ 에 두세요.")
    groups = sorted(ONCO.keys()) if ONCO else ["혈액암", "고형암"]
    group = st.selectbox("암 그룹", options=[None] + groups, index=0, key=wkey("onco_group_manual_v1"), format_func=lambda x: x or "미선택")
    diseases = (sorted(ONCO.get(group, {}).keys()) if ONCO else ["ALL", "AML", "Lymphoma", "Breast", "Colon", "Lung"]) if group else []
    if st.session_state.get(wkey("dx_manual_group_context")) != group:
        st.session_state.pop(wkey("onco_disease_manual_v1"), None)
        st.session_state[wkey("dx_manual_group_context")] = group
    # [PATCH] Shared diagnosis label formatter; keep original option values.
    def _format_dx_option(x):
        if x is None: return "미선택"
        formatter = getattr(_onco, "format_dx_label", None)
        if callable(formatter):
            return formatter(x)
        text = str(x)
        ko = DX_KO.get(_dx_norm(x)) or DX_KO.get(x)
        if any("\uac00" <= ch <= "\ud7a3" for ch in text) or not ko or str(ko).strip().casefold() == text.strip().casefold():
            return text
        return f"{ko} ({text})"
    disease = st.selectbox("의심/진단명", options=[None] + diseases, index=0, key=wkey("onco_disease_manual_v1"), format_func=_format_dx_option, disabled=not group)

    # Legacy route pin disabled: st.tabs executes hidden tabs too.
    if False:
        # ========= [PATCH A / t_dx] DX 라우트 고정 & last 보존 (idempotent) =========
        try:
            import streamlit as st
            ss = st.session_state
            ss["_home_intent"] = False  # 이 상호작용은 '홈' 의도가 아님
            _need_pin = (ss.get("_route") != "dx")
            if _need_pin:
                ss["_route"] = "dx"
            if not ss.get("_route_last") or ss.get("_route_last") == "home":
                ss["_route_last"] = "dx"
            if _need_pin:
                _qp_dx_synced = False
                try:
                    if st.query_params.get("route") != "dx":
                        st.query_params.update(route="dx")
                    _qp_dx_synced = True
                except Exception:
                    try:
                        if (st.experimental_get_query_params().get("route") or [""])[0] != "dx":
                            st.experimental_set_query_params(route="dx")
                        _qp_dx_synced = True
                    except Exception:
                        pass
                if _qp_dx_synced and not ss.get("_dx_pin_done", False):
                    ss["_dx_pin_done"] = True
                    st.rerun()
        except Exception:
            pass
        # ========= [END PATCH A] =========

    # ========= [PATCH B / t_dx] dx_display 안정화 (예외 방지) =========
    try:
        disease  # noqa: F821
    except NameError:
        try:
            disease = st.session_state[wkey("onco_disease_sel")]
        except Exception:
            disease = (st.session_state.get("onco_disease_sel")
                       or st.session_state.get("onco_disease_sel_candidate"))
    disp = None
    try:
        disp = dx_display(group, disease) if group and disease else "미선택"
    except Exception as _e:
        # Do not change navigation on a hidden tab error.
        if False:
            try:
                ss = st.session_state
                ss["_home_intent"] = False
                if ss.get("_route") != "dx":
                    ss["_route"] = "dx"
                if not ss.get("_route_last") or ss.get("_route_last") == "home":
                    ss["_route_last"] = "dx"
            except Exception:
                pass
        st.warning("⚠️ 진단 정보 표시 중 문제가 발생했어요. 진단/그룹 선택을 다시 확인해 주세요.")
    # ========= [END PATCH B] =========

    st.session_state["onco_group"] = group
    st.session_state["onco_disease"] = disease
    st.session_state["dx_disp"] = disp
    st.info(f"선택: {disp}")

    recs = (auto_recs_by_dx(group, disease, DRUG_DB) or {}) if group and disease else {}
    st.caption("약제 정보 조회용 초안: 치료 권고·병용요법이 아니며 임상 검토 및 국내 허가 확인이 필요합니다. 약제 목록은 완전하지 않습니다.")
    _dx_note = getattr(_onco, "DX_DRUG_INFO_NOTES", {}).get(disease)
    if _dx_note:
        st.info(_dx_note)
    if any(recs.values()):
        with st.expander("관련 약제 정보 (검토용, 선택)", expanded=False):
            for cat, arr in recs.items():
                if not arr:
                    continue
                st.write(f"- {cat}: " + ", ".join(arr))
    st.session_state["recs_by_dx"] = recs

# ---------- Chemo helpers ----------
def _to_set_or_empty(x):
    s = set()
    if not x:
        return s
    if isinstance(x, str):
        for p in re.split(r"[;,/]|\s+", x):
            p = p.strip().lower()
            if p:
                s.add(p)
    elif isinstance(x, (list, tuple, set)):
        for p in x:
            p = str(p).strip().lower()
            if p:
                s.add(p)
    elif isinstance(x, dict):
        for k, v in x.items():
            s.add(str(k).strip().lower())
            if isinstance(v, (list, tuple, set)):
                s |= {str(t).strip().lower() for t in v}
    return s

def _meta_for_drug(key):
    rec = DRUG_DB.get(key, {}) if isinstance(DRUG_DB, dict) else {}
    klass = str(rec.get("class", "")).strip().lower()
    tags = _to_set_or_empty(rec.get("tags")) | _to_set_or_empty(rec.get("tag")) | _to_set_or_empty(rec.get("properties"))
    if "qt" in tags or "qt_prolong" in tags or "qt-prolong" in tags:
        tags.add("qt_prolong")
    if "myelo" in tags or "myelosuppression" in tags:
        tags.add("myelosuppression")
    if "io" in tags or "immunotherapy" in tags or "pd-1" in tags or "pd-l1" in tags or "ctla-4" in tags:
        tags.add("immunotherapy")
    if "steroid" in tags or "corticosteroid" in tags:
        tags.add("steroid")
    inter = rec.get("interactions") or rec.get("ddi") or rec.get("drug_interactions")
    inter_list = []
    if isinstance(inter, str):
        inter_list = [s.strip() for s in re.split(r"[\n;,]", inter) if s.strip()]
    elif isinstance(inter, (list, tuple)):
        inter_list = [str(s).strip() for s in inter if str(s).strip()]
    warning = rec.get("warnings") or rec.get("warning") or rec.get("boxed_warning") or ""
    return {"class": klass, "tags": tags, "interactions": inter_list, "warning": warning, "raw": rec}

def check_chemo_interactions(keys):
    warns = []
    notes = []
    if not keys:
        return warns, notes
    metas = {k: _meta_for_drug(k) for k in keys}
    classes = {}
    for k, m in metas.items():
        if not m["class"]:
            continue
        classes.setdefault(m["class"], []).append(k)
    for klass, arr in classes.items():
        if len(arr) >= 2 and klass not in ("antiemetic", "hydration"):
            warns.append(f"동일 계열 **{klass}** 약물 중복({', '.join(arr)}) — 누적 독성 주의")
    qt_list = [k for k, m in metas.items() if "qt_prolong" in m["tags"]]
    if len(qt_list) >= 2:
        warns.append(f"**QT 연장 위험** 약물 다수 병용({', '.join(qt_list)}) — EKG/전해질 모니터링")
    myelo_list = [k for k, m in metas.items() if "myelosuppression" in m["tags"]]
    if len(myelo_list) >= 2:
        warns.append(f"**강한 골수억제 병용**({', '.join(myelo_list)}) — 감염/출혈 위험 ↑")
    if any("immunotherapy" in m["tags"] for m in metas.values()) and any("steroid" in m["tags"] for m in metas.values()):
        warns.append("**면역항암제 + 스테로이드** 병용 — 면역반응 저하 가능 (임상적 필요 시 예외)")
    for k, m in metas.items():
        for it in m["interactions"]:
            notes.append(f"- {k}: {it}")
        if m["warning"]:
            notes.append(f"- {k} [경고]: {m['warning']}")
    return warns, notes

def _aggregate_all_aes(meds, db):
    result = {}
    if not isinstance(meds, (list, tuple)) or not meds:
        return result
    ae_fields = [
        "ae",
        "ae_ko",
        "adverse_effects",
        "adverse",
        "side_effects",
        "side_effect",
        "warnings",
        "warning",
        "black_box",
        "boxed_warning",
        "toxicity",
        "precautions",
        "safety",
        "safety_profile",
        "notes",
    ]
    for k in meds:
        rec = db.get(k) if isinstance(db, dict) else None
        lines = []
        if isinstance(rec, dict):
            for field in ae_fields:
                v = rec.get(field)
                if not v:
                    continue
                if isinstance(v, str):
                    parts = []
                    for chunk in v.split("\n"):
                        for semi in chunk.split(";"):
                            parts.extend([p.strip() for p in semi.split(",")])
                    lines += [p for p in parts if p]
                elif isinstance(v, (list, tuple)):
                    tmp = []
                    for s in v:
                        for p in str(s).split(","):
                            q = p.strip()
                            if q:
                                tmp.append(q)
                    lines += tmp
        seen = set()
        uniq = []
        for s in lines:
            if s not in seen:
                uniq.append(s)
                seen.add(s)
        if isinstance(rec, dict):
            detail = rec.get("ae_detail") or {}
            if isinstance(detail, dict):
                for field, label in (("serious", "중증 독성"), ("call", "연락 필요")):
                    values = detail.get(field) or []
                    if isinstance(values, str): values = [values]
                    uniq.extend(f"{label}: {v}" for v in values)
            checks = rec.get("monitor") or []
            if isinstance(checks, str): checks = [checks]
            from ui_results import monitoring_label_ko, _filter_monitor_items
            uniq.extend(f"모니터링: {monitoring_label_ko(v)}" for v in _filter_monitor_items(checks))
        result[k] = uniq or ["부작용 정보 미등록 — 안전하다는 의미가 아닙니다."]
    return result
# CHEMO
with t_chemo:
    st.subheader("항암제 (전체 선택 / 진단 관련 정보)")
    with st.expander("항암 치료 시간축 (선택)", expanded=False):
        st.selectbox("치료 단계", ["미확인", "유도", "공고", "강화", "유지", "기타"], key=wkey("p12_phase"))
        st.text_input("치료 Day (프로토콜 기준)", key=wkey("p12_day"))
        st.text_input("최근 항암 투여 시각 (KST, YYYY-MM-DD HH:MM)", key=wkey("p12_last"))
        st.checkbox("TLS 관련 검사들이 동일 24시간 내 측정됨 (의료진 확인)", key=wkey("p12_same_day"))
        st.caption("치료 시간축은 참고 기록이며 항암 용량이나 TLS 확진에 사용하지 않습니다.")
    group = st.session_state.get("onco_group")
    disease = st.session_state.get("onco_disease")
    recs = st.session_state.get("recs_by_dx", {}) or {}

    rec_chemo = list(dict.fromkeys(recs.get("chemo", []))) if recs else []
    rec_target = list(dict.fromkeys(recs.get("targeted", []))) if recs else []
    recommended = rec_chemo + [x for x in rec_target if x not in rec_chemo]

    def _indicates(rec: dict, disease_name: str):
        if not isinstance(rec, dict) or not disease_name:
            return False
        keys = ["indications", "indication", "for", "dx", "uses"]
        s = " ".join([str(rec.get(k, "")) for k in keys])
        return (disease_name.lower() in s.lower()) if s else False

    # P0: diagnosis mappings are informational, never a selection gate.
    from onco_map import normalized_drug_options, reconcile_drug_labels, drug_identity_index, scoped_drug_options
    label_map = {k: display_label(k, DRUG_DB) for k in DRUG_DB.keys()} if DRUG_DB else {}
    _identity, _ = drug_identity_index(DRUG_DB, ONCO)
    recommended = list(dict.fromkeys(_identity.get(k, k) for k in recommended))
    if recommended:
        st.caption("진단 관련 약제 정보 (추천 처방 아님): " + ", ".join(label_map.get(k, k) for k in recommended))
    else:
        st.caption("진단 관련 약제 매핑 없음 — 전체 목록에서 선택할 수 있습니다.")
    _drug_widget_key = wkey("drug_pick_manual_v1")
    _show_all_drugs = st.checkbox("전체 등록 약제 보기", value=False, key=wkey("drug_show_all_v2"))
    _prior_drugs = list(st.session_state.get(_drug_widget_key) or [])
    if _synthetic_profile and st.session_state.get("__synthetic_drugs") is not None:
        _prior_drugs += list(st.session_state["__synthetic_drugs"])
    pool_keys = scoped_drug_options(DRUG_DB, ONCO, group, disease, _prior_drugs, _show_all_drugs)
    st.caption("기본: 진단 관련 약제 및 기존 선택 · 전체 보기에서 다른 약제 선택 가능 · 처방 권고 아님")
    if not DRUG_DB:
        st.error("약제 DB 로딩 실패 또는 비어 있음 — 약제 안전성 평가 제한")

    # 4) DB 누락 경고 + 임시 등록
    missing = [k for k in pool_keys if k not in DRUG_DB]
    if missing:
        st.warning("DB에 없는 추천/목록 약물이 있습니다: " + ", ".join(missing))
        if st.button("누락 약물 임시 등록(세션)", key=wkey("tmp_reg_missing")):
            for k in missing:
                if k not in DRUG_DB:
                    DRUG_DB[k] = {"class": "", "ae": ["(보강 필요)"], "tags": []}
            st.success("임시 등록 완료(세션 한정). 부작용/태그는 추후 보강하세요.")

    pool_labels = [label_map.get(k, str(k)) for k in pool_keys]
    unique_pairs = sorted(set(zip(pool_labels, pool_keys)), key=lambda x: x[0].lower())
    pool_labels_sorted = [p[0] for p in unique_pairs]
    # Keep profile-scoped selections across diagnosis changes; only reconcile unavailable options.
    _drug_widget_key = wkey("drug_pick_manual_v1")
    _drug_context_key = wkey("drug_pick_context")
    _drug_context = tuple(pool_labels_sorted)
    if st.session_state.get(_drug_context_key) != _drug_context:
        if _drug_widget_key in st.session_state:
            _old_drugs = list(st.session_state[_drug_widget_key] or [])
            _kept_drugs, _unresolved_drugs = reconcile_drug_labels(_old_drugs, DRUG_DB, ONCO)
            if _unresolved_drugs:
                st.warning("일부 기존 약제 항목을 현재 목록에서 찾을 수 없습니다. 실제 투여 약제를 다시 확인하세요.")
            st.session_state[_drug_widget_key] = _kept_drugs
        st.session_state[_drug_context_key] = _drug_context
    # All medication selections are explicit; diagnosis mappings are lookup options only.
    if _synthetic_profile and st.session_state.get("__synthetic_drugs") is not None:
        st.session_state[_drug_widget_key], _unresolved_synthetic = reconcile_drug_labels(st.session_state.pop("__synthetic_drugs"), DRUG_DB, ONCO)
        if _unresolved_synthetic:
            st.warning("가상환자 약제 매핑 확인 필요: " + ", ".join(map(str, _unresolved_synthetic)))
    _drug_defaults = []
    picked_labels = st.multiselect("투여/계획 약물 선택", options=pool_labels_sorted, default=_drug_defaults, key=_drug_widget_key)
    label_to_key = {lbl: key for lbl, key in unique_pairs}
    picked_keys = [label_to_key[lbl] for lbl in picked_labels if lbl in label_to_key]
    st.session_state["chemo_keys"] = picked_keys
    _outside_mapping = [k for k in picked_keys if k not in recommended]
    if _outside_mapping and group and disease:
        st.info("진단 관련 목록 외 선택: " + ", ".join(label_map.get(k, k) for k in _outside_mapping) + " — 실제 투여/계획 및 프로토콜 확인. 목록 외 선택 자체는 오류나 금기가 아닙니다.")
    if not picked_keys:
        st.caption("선택된 항암제가 없습니다.")

    # P1-TOXICITY-01: read-only, current-profile monitoring; no emergency changes.
    if picked_keys:
        from drug_toxicity import render as _render_toxicity
        _tox_labs = {k: st.session_state.get(wkey(k)) for k in
                     ("WBC", "ANC", "Hb", "PLT", "AST", "ALT", "T.B", "Cr", "BUN", "K", "Mg", "Ca", "P", "Na", "iCa", "Glu")}
        _tox_labs["PLT"], _ = normalize_platelet(_tox_labs["PLT"], st.session_state.get(wkey("plt_input_unit_v1")))
        _tox_labs, _ = sanitize_labs(_tox_labs)
        _tox_renal = renal_evaluate(renal_profile(st,wkey), confirmed_age(st.session_state,wkey), _tox_labs.get("Cr"))
        _render_toxicity(st, picked_keys, DRUG_DB, _tox_labs, _tox_renal,
                         [st.session_state.get(wkey(k)) for k in ("p12_phase", "p12_day", "p12_last")])

    if picked_keys:
        # 선택한 약물 DB 비어있으면 경고
        empty = [k for k in picked_keys if not isinstance(DRUG_DB.get(k), dict) or len(DRUG_DB.get(k)) == 0]
        if empty:
            st.error("선택 약물 중 DB 정보가 빈 값입니다: " + ", ".join(empty) + " — 부작용/경고 확인 불가.")

        st.markdown("### 선택 약물")
        for k in picked_keys:
            st.write("- " + label_map.get(k, str(k)))

        warns, notes = check_chemo_interactions(picked_keys)
        if warns:
            st.markdown("### ⚠️ 병용 주의/경고")
            for w in warns:
                st.error(w)
        if notes:
            st.markdown("### ℹ️ 참고(데이터베이스 기재)")
            for n in notes:
                st.info(n)

        ae_map = _aggregate_all_aes(picked_keys, DRUG_DB)
        st.markdown("### 항암제 부작용(전체)")
        # === [PATCH 2025-10-22 KST] Use shared renderer if available ===
        try:
            from ui_results import render_adverse_effects as _render_aes_shared
        except Exception:
            try:
                from ui_results_final import render_adverse_effects as _render_aes_shared
            except Exception:
                _render_aes_shared = None
        if _render_aes_shared is not None:
            try:
                _render_aes_shared(st, picked_keys, DRUG_DB)
                _used_shared_renderer = True
            except Exception:
                _used_shared_renderer = False
        else:
            _used_shared_renderer = False
        # === [PATCH] Diagnostics panel (Phase 28 ALT) ===
        try:
            from features_dev.diag_panel import render_diag_panel as _diag
            _diag(st)
        except Exception:
            pass
        # === [/PATCH] ===

        # === [PATCH] Diagnostics panel (Phase 28) ===
        try:
            from features.dev.diag_panel import render_diag_panel as _diag
            _diag(st)
        except Exception:
            pass
        # === [/PATCH] ===

        # === [PATCH] Lean legacy stubs attach (Phase 25) ===
        try:
            from features.app_legacy_stubs import initialize as _lgstub
            _lgstub(st)
        except Exception:
            pass
        # === [/PATCH] ===

        # === [PATCH] App shell & lean-mode (Phase 24) ===
        try:
            from features.app_shell import render_sidebar as _shell
            _shell(st)
        except Exception:
            pass
        try:
            from features.app_deprecator import apply_lean_mode as _lean
            _lean(st)
        except Exception:
            pass
        try:
            if st.session_state.get("_lean_mode", True):
                from features.app_router import render_modular_sections as _mod
                _mod(st, picked_keys, DRUG_DB)
        except Exception:
            pass
        # === [/PATCH] ===

        # === [/PATCH] ===

        if not _used_shared_renderer and ae_map:
            # --- Ara-C 제형 선택(IV/SC/HDAC) ---
            try:
                from ae_resolve import resolve_key, get_ae, get_checks
                from drug_db import display_label
                if ("Cytarabine" in ae_map) or ("Ara-C" in ae_map):
                    st.markdown("**Ara-C 제형 선택**")
                    picked_key = render_arac_wrapper("Ara-C 제형 선택", default="Cytarabine")
                    st.write(f"- **{display_label(picked_key)}**")
                    st.caption(get_ae(picked_key))
                    for _ln in get_checks(picked_key):
                        st.checkbox(_ln, key=wkey(f"chk_{picked_key}_{_ln}"))
                    st.divider()
            except Exception:
                pass

            for k, arr in ae_map.items():
                # --- ensure resolve_key is available (local guard) ---
                if "resolve_key" not in globals():
                    try:
                        from onco_map import _canon as resolve_key
                    except Exception:
                        def resolve_key(s):
                            s0 = (s or "").strip()
                            s1 = s0.upper().replace(" ", "").replace("−", "-")
                            if s1 in ("ARA-C","ARAC","CYTARABINE(ARA-C)"):
                                return "Cytarabine"
                            return s0 or s
                # --- /guard ---
                # Fallback must also show base Ara-C toxicity.
                st.write(f"- **{label_map.get(k, str(k))}**")
                if isinstance(arr, (list, tuple)):
                    for ln in arr:
                        st.write(f"  - {ln}")
                elif isinstance(arr, str) and arr.strip():
                    st.write(f"  - {arr}")
                else:
                    st.write("  - (부작용 정보 없음)")
        elif not _used_shared_renderer:
            st.write("- (DB에 상세 부작용 없음)")

_block_spurious_home()

# PEDS
with t_peds:
    _peds_alert = st.container()
    st.subheader("소아 증상 평가 + 보호자 설명 + 해열제 안내")
    render_peds_nav_md()
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        nasal = st.selectbox("콧물", ["없음", "투명", "진득", "누런"], key=wkey("p_nasal"))
    with c2:
        cough = st.selectbox("기침", ["없음", "조금", "보통", "심함"], key=wkey("p_cough"))
    with c3:
        stool = st.selectbox("설사", ["없음", "1~2회", "3~4회", "5~6회", "7회 이상"], key=wkey("p_stool"))
    with c4:
        fever = st.selectbox("발열", ["없음", "37~37.5 (미열)", "37.5~38", "38~38.5", "38.5~39", "39 이상"], key=wkey("p_fever"))
    with c5:
        eye = st.selectbox("눈꼽/결막", ["없음", "맑음", "노랑-농성", "양쪽"], key=wkey("p_eye"))
    # 추가: 변비 선택 (모바일 호환을 위해 독립 컨테이너)
    with st.container():
        constipation = st.selectbox("변비", ["없음","의심","3일 이상","배변 시 통증"], key=wkey("p_constipation"))

        # 변비 보호자 설명 + 해열제 참고 (peds_dose 연계)
        if constipation != "없음":
            with st.expander("변비 보호자 설명 + 해열제 참고", expanded=False):
                st.markdown("**가정 내 관리 요약**")
                st.write("- 물/수유를 연령에 맞게 **자주 제공**하세요.")
                st.write("- 과일·채소·전곡류 등 **식이섬유** 섭취를 늘려보세요.")
                st.write("- 식후 5~10분 **배변 루틴** 만들기(억지로 오래 앉히지 않기).")
                st.write("- 걷기·놀이 등 **활동량**을 늘립니다.")
                if constipation in ["3일 이상","배변 시 통증"]:
                    st.write("- **자두/배** 등 변 완화 식품을 소량 제공하고, **지속 시 진료**를 권합니다.")
                st.caption("※ 다음 경고 신호(혈변/검은변, 심한 복부팽만·복통, 고열, 담즙성 구토, 생후 1개월 미만, 체중감소/탈수)가 있으면 즉시 진료하세요.")

                with st.expander("해열/통증 완화 (참고: 의료진 상담 후)", expanded=False):
                    if False:  # P0 safety hold: retain legacy code for reviewed reactivation
                        try:
                            import peds_dose as PD
                            # 연령(개월) 추정: 앞서 입력한 값 재사용, 없으면 24개월 가정
                            # 가능하면 소아 변비 체크 섹션의 개월 입력 키를 먼저 참고
                            age_guess = 24
                            for age_key in ["peds_age_const", "peds_age_diarrhea", "peds_age_vomit"]:
                                try:
                                    age_guess = int(st.session_state.get(wkey(age_key), age_guess))
                                    break
                                except Exception:
                                    continue
                            # 선택적 체중 입력
                            weight_key = wkey("peds_w_const")
                            weight_val = st.session_state.get(weight_key, 0.0)
                            if not isinstance(weight_val, (int,float)) or weight_val <= 0:
                                weight_val = st.number_input("체중(kg, 선택)", min_value=0.0, max_value=80.0, value=0.0, step=0.5, key=weight_key)
                            apap_ml, estw1 = PD.acetaminophen_ml(age_guess, weight_val if weight_val>0 else None)
                            ibu_ml,  estw2 = PD.ibuprofen_ml(age_guess, weight_val if weight_val>0 else None)
                            disp_w = weight_val if weight_val>0 else estw1
                            st.caption(f"추정체중: {disp_w:.1f} kg (입력 없으면 월령 기반 추정)")
                            st.write(f"- 아세트아미노펜 시럽(160mg/5mL): **{apap_ml} mL** (6~8시간 간격)")
                            st.write(f"- 이부프로펜 시럽(100mg/5mL): **{ibu_ml} mL** (8시간 간격)")
                            st.caption("※ 금기/주의 질환에 따라 달라질 수 있으니, 반드시 의료진 지시에 따르세요.")
                        except Exception:
                            st.info("용량 계산 모듈이 준비되지 않았습니다.")
                    else:
                        __import__('antipyretic_guard').render_interval_reference(st)
    # 추가: 가래/쌕쌕거림(천명)
    g1, g2 = st.columns(2)
    with g1:
        sputum = st.selectbox("가래", ["없음", "조금", "보통", "많음"], key=wkey("p_sputum"))
    with g2:
        wheeze = st.selectbox("쌕쌕거림(천명)", ["없음", "조금", "보통", "심함"], key=wkey("p_wheeze"))
    d1, d2, d3 = st.columns(3)
    with d1:
        oliguria = st.checkbox("소변량 급감", key=wkey("p_oliguria"))
    with d2:
        persistent_vomit = st.checkbox("지속 구토(>6시간)", key=wkey("p_pvomit"))
    with d3:
        petechiae = st.checkbox("점상출혈", key=wkey("p_petechiae"))

    e1, e2, e3 = st.columns(3)
    with e1:
        abd_pain = st.checkbox("복통/배마사지 거부", key=wkey("p_abd_pain"))
    with e2:
        ear_pain = st.checkbox("귀 통증/만지면 울음", key=wkey("p_ear_pain"))
    with e3:
        rash = st.checkbox("가벼운 발진/두드러기", key=wkey("p_rash"))

    f1, f2, f3 = st.columns(3)
    with f1:
        hives = st.checkbox("두드러기·알레르기 의심(전신/입술부종 등)", key=wkey("p_hives"))
    with f2:
        migraine = st.checkbox("편두통 의심(한쪽·박동성·빛/소리 민감)", key=wkey("p_migraine"))
    with f3:
        hfmd = st.checkbox("수족구 의심(손발·입 병변)", key=wkey("p_hfmd"))
    # 추가: 증상 지속 기간(보고서/로직 활용 가능)
    duration = st.selectbox("증상 지속일수", ["선택 안 함", "1일", "2일", "3일 이상"], key=wkey("p_duration"))
    if duration == "선택 안 함":
        duration_val = None
    else:
        duration_val = duration

    # ANC 기반 음식 안전 가이드(저호중구 시)
    try:
        anc_val = _try_float(st.session_state.get(wkey("labs_dict"), {}).get("ANC"))
    except Exception:
        anc_val = None
    if anc_val is not None and anc_val < 1000:
        st.warning("🍽️ 저호중구 시 음식 안전: **생야채/생과일 껍질**은 피하고, **완전 가열** 후 섭취하세요. 남은 음식은 **2시간 이후 섭취 비권장**. 멸균·살균 식품 권장.")

    # 추가: 최고 체온(°C)와 레드 플래그 체크
    max_temp = st.number_input("최고 체온(°C)", min_value=34.0, max_value=43.5, value=None, step=0.1, format="%.1f", key=wkey("p_max_temp"))
    col_rf1, col_rf2, col_rf3, col_rf4 = st.columns(4)
    with col_rf1:
        red_seizure = st.checkbox("경련/의식저하", key=wkey("p_red_seizure"))
    with col_rf2:
        red_bloodstool = st.checkbox("혈변/검은변", key=wkey("p_red_blood"))
    with col_rf3:
        red_night = st.checkbox("야간/새벽 악화", key=wkey("p_red_night"))
    with col_rf4:
        red_dehydration = st.checkbox("탈수 의심(눈물↓·입마름)", key=wkey("p_red_dehyd"))

    from clinical_integration import PED_OBSERVATIONS, pediatric_observation_screen, pediatric_observation_status
    st.markdown("#### 보호자가 관찰한 위험 증상")
    st.caption("소아 모드 또는 확인된 소아 연령에서 통합 응급 평가에 반영합니다. 미선택은 미확인일 수 있습니다.")
    _obs_options = ['미확인', '없음', '있음']
    for _heading, _group in [('호흡·의식 (즉시 확인)', PED_OBSERVATIONS[:4]), ('섭취·구토·행동', PED_OBSERVATIONS[4:])]:
        st.markdown(f"**{_heading}**")
        _cols = st.columns(2)
        for _i, (_obs_key, _obs_label, _obs_grade) in enumerate(_group):
            with _cols[_i % 2]:
                st.radio(_obs_label, _obs_options, index=_obs_options.index(pediatric_observation_status(st.session_state, wkey, _obs_key)), key=wkey(_obs_key + '_status_v2'), horizontal=True)
    _unknown_obs = sum(pediatric_observation_status(st.session_state, wkey, k) == '미확인' for k, _, _ in PED_OBSERVATIONS)
    st.caption(f"보호자 관찰 항목 미확인: {_unknown_obs}/8 — 미확인은 증상 없음이 아닙니다.")

    # P0: symptom-first screening; never default to a green safety verdict.
    oncology_context = st.selectbox("현재 항암치료 중이거나 면역저하 상태인가요?", ["모름/미확인", "예", "아니오"], key=wkey("p_triage_oncology"))
    try:
        from emergency_engine import assess_pediatric
        risk_badge, risk_message, risk_reasons = assess_pediatric(
            fever=fever, max_temp=max_temp, anc=anc_val,
            age_years=confirmed_age(st.session_state, wkey),
            oncology=immune_history(st.session_state, wkey)[0],
            persistent_vomit=persistent_vomit, oliguria=oliguria, petechiae=petechiae,
            red_seizure=red_seizure, red_bloodstool=red_bloodstool,
            red_night=red_night, red_dehydration=red_dehydration,
            wheeze=wheeze, hives=hives, abd_pain=abd_pain,
            other_symptoms=any(v != "없음" for v in (nasal, cough, stool, eye, constipation, sputum)) or any((ear_pain, rash, migraine, hfmd)),
        )
    except Exception:
        risk_badge, risk_message, risk_reasons = "⚠️", "판정 불가: 의료진에게 증상을 확인하세요.", []
    _ped_floor, _ped_reasons = pediatric_observation_screen(st.session_state, wkey, {"ANC": anc_val}, st.session_state.get(wkey("cur_temp")))
    if _ped_floor >= 2:
        from safety_precision import location_action
        risk_badge, risk_message = "🚨", location_action(_ped_floor, st.session_state.get(wkey("patient_location_v1")))
    elif _ped_floor == 1 and risk_badge == "⚪":
        risk_badge, risk_message = "🟠", "의료진 상담 및 재평가 필요"
    risk_reasons = list(dict.fromkeys(risk_reasons + _ped_reasons))
    risk_text = f"{risk_badge} {risk_message}" + (" — " + " / ".join(risk_reasons) if risk_reasons else "")
    if risk_badge == "🚨":
        st.error(risk_text)
    elif risk_badge != "⚪":
        st.warning(risk_text)
    else:
        st.info(risk_text)
    st.caption("호흡곤란, 의식저하, 심한 증상 또는 이동이 어려운 경우 119. 항암치료 중 발열은 즉시 치료팀에 연락하세요.")

    # ORS(경구수분보충) 가이드 — 설사/지속구토/소변감소 시 노출
    if _ped_floor < 2 and risk_badge != "🚨" and not red_seizure and st.session_state.get(wkey("vital_avpu")) not in ("V", "P", "U") and ((stool != "없음") or persistent_vomit or oliguria or red_dehydration):
        with st.expander("🥤 ORS 경구 수분 보충 가이드", expanded=False):
            st.markdown("- 5~10분마다 소량씩, 구토가 멎으면 양을 서서히 늘립니다.")
            st.markdown("- 차가운 온도보다는 **미지근한 온도**가 흡수에 유리할 수 있습니다.")
            st.markdown("- 2시간 내 소변이 없거나, 입이 마르고 눈물이 잘 나오지 않으면 의료진과 상의하세요.")
            st.markdown("- 스포츠음료는 보충에 한계가 있으니, 가능하면 **ORS 용액**을 사용하세요.")


    score = {
        "장염 의심": 0,
        "상기도/독감 계열": 0,
        "결막염 의심": 0,
        "탈수/신장 문제": 0,
        "출혈성 경향": 0,
        "중이염/귀질환": 0,
        "피부발진/경미한 알레르기": 0,
        "복통 평가": 0,
        "알레르기 주의": 0,
        "편두통 의심": 0,
        "수족구 의심": 0,
        "하기도/천명 주의": 0,
        "가래 동반 호흡기": 0,
       "아데노바이러스 의심": 0,
    }

    
    # 아데노바이러스 의심 가중 (고열 + 결막 + 호흡기/장 증상)
    try:
        _mt = float(max_temp) if max_temp is not None else None
    except Exception:
        _mt = None
    if (_mt is not None and _mt >= 39.0) and (eye in ["노랑-농성","양쪽"]) and (cough in ["보통","심함"] or stool in ["1~2회","3~4회","5~6회","7회 이상"]):
        score["아데노바이러스 의심"] += 60
    elif (eye in ["노랑-농성","양쪽"]) and (cough in ["보통","심함"] or stool in ["1~2회","3~4회","5~6회","7회 이상"]):
        score["아데노바이러스 의심"] += 35
    if stool in ["3~4회", "5~6회", "7회 이상"]:
        score["장염 의심"] += {"3~4회": 40, "5~6회": 55, "7회 이상": 70}[stool]
    if fever in ["38~38.5", "38.5~39", "39 이상"]:
        score["상기도/독감 계열"] += 25
    if cough in ["조금", "보통", "심함"]:
        score["상기도/독감 계열"] += 20
    if sputum in ["조금", "보통", "많음"]:
        score["가래 동반 호흡기"] += {"조금": 10, "보통": 20, "많음": 30}[sputum]
    if wheeze in ["조금", "보통", "심함"]:
        score["하기도/천명 주의"] += {"조금": 25, "보통": 40, "심함": 60}[wheeze]
    if eye in ["노랑-농성", "양쪽"]:
        score["결막염 의심"] += 30
    if oliguria:
        score["탈수/신장 문제"] += 40
        score["장염 의심"] += 10
    if persistent_vomit:
        score["장염 의심"] += 25
        score["탈수/신장 문제"] += 15
        score["복통 평가"] += 10
    if petechiae:
        score["출혈성 경향"] += 60
    if ear_pain:
        score["중이염/귀질환"] += 35
    if rash:
        score["피부발진/경미한 알레르기"] += 25
    if abd_pain:
        score["복통 평가"] += 25
    if hives:
        score["알레르기 주의"] += 60
    if migraine:
        score["편두통 의심"] += 35
    if hfmd:
        score["수족구 의심"] += 40

    ordered = sorted(score.items(), key=lambda x: x[1], reverse=True)
    with st.expander("검증 전 내부 참고 점수 (진단·확률 아님)", expanded=False):
        st.caption("임상 검증되지 않은 규칙 가중치입니다. 질환 확률, 진단, 응급도 또는 안전 판정에 사용하지 않습니다.")
        st.write("• " + " / ".join([f"{k}: {v}" for k, v in ordered if v > 0]) if any(v > 0 for _, v in ordered) else "• 양성 가중치 없음")
    # 보호자 설명 렌더 + peds_notes 저장
    if _ped_floor < 2:
        render_caregiver_notes_peds(
        stool=stool, fever=fever, persistent_vomit=persistent_vomit, oliguria=oliguria,
        cough=cough, nasal=nasal, eye=eye, abd_pain=abd_pain, ear_pain=ear_pain,
        rash=rash, hives=hives, migraine=migraine, hfmd=hfmd, sputum=sputum, wheeze=wheeze, max_temp=max_temp
    )
    try:
        notes = build_peds_notes(
            stool=stool, fever=fever, persistent_vomit=persistent_vomit, oliguria=oliguria,
            cough=cough, nasal=nasal, eye=eye, abd_pain=abd_pain, ear_pain=ear_pain,
            rash=rash, hives=hives, migraine=migraine, hfmd=hfmd, sputum=sputum, wheeze=wheeze, duration=duration_val, score=None, max_temp=max_temp, red_seizure=red_seizure, red_bloodstool=red_bloodstool, red_night=red_night, red_dehydration=red_dehydration
        )
    except Exception:
        notes = ""
    # 변비 선택이 있으면 요약에 추가

    try:

        if 'constipation' in locals() and constipation != '없음':

            notes = (notes + "\n" if notes else "") + "[증상] 변비:" + str(constipation)

    except Exception:

        pass

    notes = risk_text + "\n" + "\n".join(label + ": " + pediatric_observation_status(st.session_state, wkey, k) for k, label, _ in PED_OBSERVATIONS) + "\n" + notes
    st.session_state["peds_notes"] = notes
    _peds_final_slot = st.container()
    with st.expander(f"{risk_badge} 소아 증상 요약(보고서용 저장됨)", expanded=False):
        st.text_area("요약 내용", value=notes, height=160, key=wkey("peds_notes_preview"))


    st.markdown("---")
    st.subheader("해열제 복용 간격 및 처방 검토")
    prev_wt = st.session_state.get(wkey("wt_peds"), 0.0)
    default_wt = _safe_float(prev_wt, 0.0)
    from renal_guard import positive
    from antipyretic_guard import render_review, render_interval_clock
    render_interval_clock(st,wkey)
    from anthropometric_guard import screen as anthropometric_screen
    _checked_body, _body_notes = anthropometric_screen(renal_profile(st,wkey), confirmed_age(st.session_state,wkey))
    wt = _checked_body["weight"]
    for _body_note in _body_notes:
        st.warning(_body_note)
    if _body_notes:
        wt = None  # no weight-based prescription review while body data are disputed
    st.caption(f"공통 프로필 실측 체중: {wt:g} kg" if wt else "실측 체중 미입력 — 사이드바에서 입력")
    if wt and confirmed_age(st.session_state, wkey) is not None and confirmed_age(st.session_state, wkey)<18:
        render_review(st,wkey,wt)
    st.session_state[wkey("wt_peds")] = wt
    if False:  # P0 safety hold: retain legacy code for reviewed reactivation
        try:
            ap_ml_1, ap_ml_max = acetaminophen_ml(wt)
            ib_ml_1, ib_ml_max = ibuprofen_ml(wt)
        except Exception:
            ap_ml_1, ap_ml_max, ib_ml_1, ib_ml_max = (0.0, 0.0, 0.0, 0.0)
        colA, colB = st.columns(2)
        with colA:
            st.write(f"아세트아미노펜 1회 권장량: **{ap_ml_1:.1f} mL** (최대 {ap_ml_max:.1f} mL)")
        with colB:
            st.write(f"이부프로펜 1회 권장량: **{ib_ml_1:.1f} mL** (최대 {ib_ml_max:.1f} mL)")
        st.caption("쿨다운: APAP ≥4h, IBU ≥6h. 중복 복용 주의.")


        # 3) 해열제 스케줄러 (KST·간격검증)
        st.markdown("#### 해열제 스케줄(KST, 간격 자동검증)")
        KST_TZ = _dt.timezone(_dt.timedelta(hours=9))
        apap_min_h = 4
        ibu_min_h = 6
        start = st.time_input("시작시간(한국시간)", value=_dt.datetime.now(tz=KST_TZ).time(), key=wkey("peds_sched_start_kst"))
        horizon_h = st.slider("표시 시간(시간 단위)", min_value=6, max_value=24, value=12, step=1, key=wkey("peds_sched_horizon"))
        try:
            base = _dt.datetime.combine(_dt.datetime.now(tz=KST_TZ).date(), start)
            plan = []
            last_apap = None
            last_ibu = None
            cur = base
            cur_drug = "APAP"
            end_dt = base + _dt.timedelta(hours=horizon_h)
            step = _dt.timedelta(minutes=30)
            while cur <= end_dt:
                can_apap = last_apap is None or (cur - last_apap).total_seconds() >= apap_min_h * 3600
                can_ibu  = last_ibu  is None or (cur - last_ibu ).total_seconds() >= ibu_min_h  * 3600
                if cur_drug == "APAP" and can_apap:
                    plan.append(("APAP", cur))
                    last_apap = cur
                    cur_drug = "IBU"
                    cur += _dt.timedelta(hours=3)
                    continue
                if cur_drug == "IBU" and can_ibu:
                    plan.append(("IBU", cur))
                    last_ibu = cur
                    cur_drug = "APAP"
                    cur += _dt.timedelta(hours=3)
                    continue
                cur += step
            st.caption("기준: APAP ≥ 4시간, IBU ≥ 6시간 (KST 기준)")
            if plan:
                for drug, t in plan:
                    st.write(f"- {drug} @ {t.strftime('%m/%d %H:%M')} (KST)")
            else:
                st.info("표시할 일정이 없습니다. 시작시간/표시시간을 조정해 보세요.")
        except Exception:
            st.info("시간 형식을 확인하세요.")
    else:
        st.caption("자동 용량 계산 및 교차복용 일정은 제공하지 않습니다.")
    st.markdown("---")
    st.subheader("보호자 체크리스트")


# PATCH: keep the entire pediatric quick section inside its dedicated tab.
with t_peds:
    st.markdown("---")
    st.markdown("## 👶 소아 퀵 섹션 (GI/호흡기)")
    st.caption("필요한 것만 펼쳐서 확인하세요. 아래 각 섹션은 보고서/해열제 계산과 연동됩니다.")

    # --- Anchors ---
    st.markdown('<div id="peds_constipation"></div>', unsafe_allow_html=True)
    st.markdown('<div id="peds_diarrhea"></div>', unsafe_allow_html=True)
    st.markdown('<div id="peds_vomit"></div>', unsafe_allow_html=True)
    st.markdown('<div id="peds_antipyretic"></div>', unsafe_allow_html=True)
    st.markdown('<div id="peds_ors"></div>', unsafe_allow_html=True)
    st.markdown('<div id="peds_respiratory"></div>', unsafe_allow_html=True)

    # --- 변비 ---
    with st.expander("🧻 변비 체크", expanded=False):
        try:
            render_section_constipation()
        except Exception:
            st.info("상세 변비 체크 모듈을 불러오지 못했습니다. 아래 요약 가이드를 참고하세요.")
            st.write("- 수분/수유 자주, 식이섬유(과일·채소·전곡), 식후 5~10분 배변 루틴")
            st.write("- 3일 이상/배변 시 통증/혈변/복부팽만/구토 동반 시 진료")

    # --- 설사 ---
    with st.expander("💦 설사 체크", expanded=False):
        try:
            render_section_diarrhea()
        except Exception:
            st.info("상세 설사 체크 모듈을 불러오지 못했습니다. 아래 요약 가이드를 참고하세요.")
            st.write("- ORS를 5~10분마다 소량씩, 기름진 음식·우유 일시 제한")
            st.write("- 혈변/검은변, 고열, 소변 감소·축 늘어짐 → 진료")

    # --- 구토 ---
    with st.expander("🤢 구토 체크", expanded=False):
        try:
            render_section_vomit()
        except Exception:
            st.info("상세 구토 체크 모듈을 불러오지 못했습니다. 아래 요약 가이드를 참고하세요.")
            st.write("- 10~15분마다 소량 수분, 초록/커피색/혈토 → 즉시 진료")

    # --- 해열제 ---
    with st.expander("🌡️ 해열제 가이드/계산", expanded=False):
        if False:  # P0 safety hold: retain legacy code for reviewed reactivation
            try:
                ap_ml_1, ap_ml_max = acetaminophen_ml(st.session_state.get(wkey("wt_peds"), 0.0))
                ib_ml_1, ib_ml_max = ibuprofen_ml(st.session_state.get(wkey("wt_peds"), 0.0))
            except Exception:
                ap_ml_1 = ap_ml_max = ib_ml_1 = ib_ml_max = 0.0
            st.write(f"- 아세트아미노펜(160mg/5mL): **{ap_ml_1:.1f} mL** (최대 {ap_ml_max:.1f} mL) — 최소 간격 **4h**")
            st.write(f"- 이부프로펜(100mg/5mL): **{ib_ml_1:.1f} mL** (최대 {ib_ml_max:.1f} mL) — 최소 간격 **6h**")
        else:
            __import__('antipyretic_guard').render_interval_reference(st)
    
    # --- P1-2: Antipyretic schedule chain (.ics + care hint) ---
    import datetime as _dt
    from zoneinfo import ZoneInfo as _ZoneInfo
    import tempfile as _tmp

    def _preferred_writable_base():
        # Try known writable locations in order
        for p in ["/mnt/data/care_log", "/mount/data/care_log", "/tmp/care_log"]:
            try:
                os.makedirs(p, exist_ok=True)
                test_fp = os.path.join(p, ".touch")
                with open(test_fp, "w", encoding="utf-8") as _f:
                    _f.write("ok")
                try:
                    os.remove(test_fp)
                except Exception:
                    pass
                return p
            except Exception:
                continue
        # Extreme fallback
        return _tmp.gettempdir()

    def _make_ics(title:str, start: _dt.datetime, minutes:int=0, description:str="") -> str:
        tzid = "Asia/Seoul"
        dtstart = start.strftime("%Y%m%dT%H%M%S")
        dtend = (start + _dt.timedelta(minutes=minutes)).strftime("%Y%m%dT%H%M%S") if minutes>0 else None
        uid = f"{dtstart}-{title.replace(' ','_')}@bloodmap"
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//BloodMap//Peds Antipyretic//KR",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{_dt.datetime.now(_ZoneInfo(tzid)).strftime('%Y%m%dT%H%M%S')}",
            f"DTSTART;TZID={tzid}:{dtstart}",
        ]
        if dtend:
            lines.append(f"DTEND;TZID={tzid}:{dtend}")
        lines += [
            f"SUMMARY:{title}",
            f"DESCRIPTION:{description}".replace("\n","\\n"),
            "END:VEVENT",
            "END:VCALENDAR",
            ""
        ]
        return "\n".join(lines)

    if False:  # P0 safety hold: retain legacy code for reviewed reactivation
        kst = _dt.datetime.now(_ZoneInfo("Asia/Seoul"))
        col1, col2 = st.columns(2)
        with col1:
            ap_given = st.number_input("APAP 실제 투여량(mL)", min_value=0.0, step=0.5, value=0.0, key=wkey("apap_given"))
            if st.button("APAP 기록 + 다음 복용 .ics", key=wkey("apap_log_ics"), disabled=bool(_synthetic_profile)):
                next_time = kst + _dt.timedelta(hours=4)
                ics_text = _make_ics("다음 해열제(APAP) 복용 가능", next_time, 0, "APAP 최소 간격 4시간 (KST).")
                base = _preferred_writable_base()
                fname = f"next_APAP_{kst.strftime('%Y%m%d_%H%M%S')}.ics"
                ics_path = os.path.join(base, fname)
                try:
                    with open(ics_path, "w", encoding="utf-8") as f:
                        f.write(ics_text)
                except Exception as _e:
                    st.warning(f"쓰기 권한 문제로 임시 다운로드만 제공합니다. ({type(_e).__name__})")
                st.success(f"다음 APAP 가능 시각: {next_time.strftime('%Y-%m-%d %H:%M')} (KST)")
                st.download_button("📅 .ics 내보내기 (APAP)", data=ics_text, file_name=fname, mime="text/calendar", key=wkey("apap_ics_dl"))
                st.session_state[wkey("apap_ml_24h")] = st.session_state.get(wkey("apap_ml_24h"), 0.0) + float(ap_given)
        with col2:
            ib_given = st.number_input("IBU 실제 투여량(mL)", min_value=0.0, step=0.5, value=0.0, key=wkey("ibu_given"))
            if st.button("IBU 기록 + 다음 복용 .ics", key=wkey("ibu_log_ics"), disabled=bool(_synthetic_profile)):
                next_time = kst + _dt.timedelta(hours=6)
                ics_text = _make_ics("다음 해열제(IBU) 복용 가능", next_time, 0, "IBU 최소 간격 6시간 (KST).")
                base = _preferred_writable_base()
                fname = f"next_IBU_{kst.strftime('%Y%m%d_%H%M%S')}.ics"
                ics_path = os.path.join(base, fname)
                try:
                    with open(ics_path, "w", encoding="utf-8") as f:
                        f.write(ics_text)
                except Exception as _e:
                    st.warning(f"쓰기 권한 문제로 임시 다운로드만 제공합니다. ({type(_e).__name__})")
                st.success(f"다음 IBU 가능 시각: {next_time.strftime('%Y-%m-%d %H:%M')} (KST)")
                st.download_button("📅 .ics 내보내기 (IBU)", data=ics_text, file_name=fname, mime="text/calendar", key=wkey("ibu_ics_dl"))
                st.session_state[wkey("ibu_ml_24h")] = st.session_state.get(wkey("ibu_ml_24h"), 0.0) + float(ib_given)

        # 24h 총량 소프트 배너(실제 하드 가드레일과 충돌 없이 알림만)
        ap24 = st.session_state.get(wkey("apap_ml_24h"), 0.0)
        ib24 = st.session_state.get(wkey("ibu_ml_24h"), 0.0)
        if ap24 > 0 or ib24 > 0:
            st.caption(f"24시간 누적(세션 기준): APAP {ap24:.1f} mL / IBU {ib24:.1f} mL")
    else:
        __import__('antipyretic_guard').render_interval_reference(st)

    # --- /P1-2 ---
    st.caption("※ 금기/주의 질환은 반드시 의료진 지시를 따르세요. 중복 복용 주의.")

    # --- ORS/탈수 ---
    with st.expander("🥤 ORS/탈수 가이드", expanded=False):
        with st.expander("🏠 ORS 집에서 만드는 법(WHO 권장 비율)", expanded=False):
            st.markdown("**재료 (1 L 기준)**")
            st.write("- 끓였다 식힌 물 **1 L**")
            st.write("- 설탕 **작은술 6스푼(평평하게)** ≈ 27 g")
            st.write("- 소금 **작은술 1/2 스푼(평평하게)** ≈ 2.5 g")
            st.markdown("**만드는 법/복용**")
            st.write("- 깨끗한 용기에 모두 넣고 완전히 녹을 때까지 저어주세요.")
            st.write("- **5~10분마다 소량씩** 마시고, **토하면 10~15분 쉬었다 재개**하세요.")
            st.write("- 맛은 '살짝 짠 단물(눈물맛)' 정도가 정상입니다. 너무 짜거나 달면 **물을 더** 넣어 희석하세요.")
            st.markdown("**주의**")
            st.write("- 과일주스·탄산·순수한 물만 대량 섭취는 피하세요(전해질 불균형 위험).")
            st.write("- **6개월 미만 영아/만성질환/신생아**는 반드시 의료진과 상의 후 사용하세요.")
            st.write("- 설탕 대신 꿀을 쓰지 마세요(영아 보툴리누스 위험).")

        st.write("- 5~10분마다 소량씩 자주, 토하면 10~15분 휴식 후 재개")
        st.write("- 2시간 이상 소변 없음/입마름/눈물 감소/축 늘어짐 → 진료")
        st.write("- 가능하면 스포츠음료 대신 **ORS** 용액 사용")

    # --- 가래/쌕쌕 ---
    with st.expander("🫁 가래/쌕쌕(천명) 가이드", expanded=False):
        st.write("- 생리식염수 분무/흡인, 수면 시 머리 살짝 높이기")
        st.write("- 쌕쌕/호흡곤란/청색증 → 즉시 응급평가")
        show_ck = st.toggle("체크리스트 열기", value=False, key=wkey("peds_ck"))
        if show_ck:
            colL, colR = st.columns(2)
            with colL:
                st.markdown("**🟢 집에서 해볼 수 있는 것**")
                st.write("- 충분한 수분 섭취(ORS/미온수)")
                st.write("- 해열제 올바른 간격 준수")
                st.write("- 생리식염수 비강 세척/흡인(콧물)")
                st.write("- 가벼운 옷/시원한 환경")
            with colR:
                st.markdown("**🔴 즉시 진료가 필요한 신호**")
                st.write("- 번개치는 두통, 시야 이상, 경련, 의식저하")
                st.write("- 호흡곤란/청색증/입술부종")
                st.write("- 소변량 급감·축 늘어짐(탈수)")
                st.write("- 피 섞인 변/검은 변, 점상출혈 지속")

# SPECIAL (notes + pitfalls)
def _annotate_special_notes(lines):
    import re  # PATCH: local dependency for interpretation annotations
    if not lines:
        return []
    notes_map = {
        r"procalcitonin|pct": "세균성 감염 지표 — 초기 6–24h, 신장기능/패혈증 단계 고려",
        r"d[- ]?dimer": "혈전/색전 의심 시 상승 — 고령·수술 후·임신 등에서 비특이적 상승",
        r"ferritin": "염증/HLH/철대사 이상 — 간질환·감염에서도 상승 가능",
        r"troponin": "심근 손상 — 신장기능 저하/빈맥/수술·패혈증에서도 경도 상승 가능",
        r"bnp|nt[- ]?pro[- ]?bnp": "심부전 가능성 — 연령·비만·신장기능·폐고혈압 영향",
        r"crp": "염증 비특이 — 절대치보다 **추세**가 중요",
        r"esr": "만성 염증성 지표 — 빈혈/임신/고령에서 상승",
        r"ldh": "용혈/종양부하/조직손상 — 비특이 지표",
        r"haptoglobin": "용혈 시 감소 — 간질환/급성기반응으로 변화",
        r"fibrinogen": "급성기 반응성으로 상승 — DIC 말기에 감소",
    }
    pitfalls = "※ 해석은 임상 맥락·시간축(발현 경과)·신장/간기능 영향을 반드시 함께 보세요."
    out = []
    for ln in lines:
        if ln.startswith(("검사값:", "입력 오류:")):
            out.append(ln)
            continue
        tagged = False
        for pat, note in notes_map.items():
            if re.search(pat, ln, flags=re.I):
                out.append(f"{ln} — [참고] {note}")
                tagged = True
                break
        if not tagged:
            out.append(ln)
    out.append(pitfalls)
    return out
# (migrated) 기존 소아 GI 섹션 호출은 t_peds 퀵 섹션으로 이동되었습니다.
with t_special:
    # PATCH: one render per run, inside the dedicated tab.
    st.subheader("🔬 특수검사")
    if SPECIAL_PATH:
        st.caption(f"special_tests 로드: {SPECIAL_PATH}")
    st.session_state["_bm_special_tab_ready"] = True
    # === SPECIAL TESTS SAFE CALL ===
    def __bm_try_get_wkey():
        try:
            return wkey
        except Exception:
            return lambda x: x
    _wkey = __bm_try_get_wkey()
    try:
        # === SPECIAL TESTS SAFE+ADAPTIVE CALL ===
        import inspect as _inspect
        def __bm_try_get_wkey():
            try:
                return wkey
            except Exception:
                return lambda x: x
        _wkey = __bm_try_get_wkey()

        # --- Context bridge: push normalized aliases into session_state ---
        ss = st.session_state
        _group = ss.get("onco_group") or ss.get("group") or ss.get("dx_group") or ss.get("암종") or ss.get("진단그룹") or ss.get("G")
        _disease = ss.get("onco_disease") or ss.get("disease") or ss.get("dx_disease") or ss.get("진단") or ss.get("D")
        _labs = next((ss.get(wkey(k)) for k in ("labs_dict", "_labs_df", "labs", "LABS", "input_labs") if ss.get(wkey(k)) is not None), None)
        # write back common aliases so special_tests.py (which may read different keys) can see consistent values
        for k, v in {
            "group": _group, "dx_group": _group, "암종": _group, "G": _group,
            "disease": _disease, "dx_disease": _disease, "진단": _disease, "D": _disease,
            "labs": _labs, "_labs_df": _labs, "LABS": _labs, "input_labs": _labs
        }.items():
            try:
                if v is not None:
                    ss[k] = v
            except Exception:
                pass
        # --- /Context bridge ---

        try:
            _ctx = {
                "group": _group,
                "disease": _disease,
                "labs": _labs,
                "ae_map": locals().get("ae_map", {}),
                "label_map": locals().get("label_map", {}),
            }
            _fn = special_tests_ui
            try:
                _sig = _inspect.signature(_fn)
            except Exception:
                _sig = None
            if _sig and "st" in _sig.parameters and "ctx" in _sig.parameters:
                lines = _fn(st, _ctx)
            elif _sig and "ctx" in _sig.parameters:
                lines = _fn(ctx=_ctx)
            elif _sig and "st" in _sig.parameters:
                lines = _fn(st)
            else:
                lines = _fn()
        except Exception as _e:
            import importlib
            st.error("특수검사 UI 실행 중 오류가 발생했습니다.")
            try:
                st.exception(_e)
            except Exception:
                st.write(str(_e))
            if st.button("특수검사 모듈 리로드", key=_wkey("special_reload")):
                try:
                    if "_sp" in globals() and _sp:
                        importlib.reload(_sp)
                except Exception:
                    pass
                st.rerun()
            lines = []

        # 빈 결과 안내 (조건 미충족 시 사용자 힌트)
        if not lines:
            with st.expander("ℹ️ 특수검사가 비어있나요? (열어서 확인)", expanded=False):
                st.markdown("- 특수검사 항목을 켜고 검사값을 입력하세요. 진단 선택은 필수가 아닙니다.")
                st.markdown("- 입력한 정량 검사값은 경고 기준 미만이어도 출력됩니다. 검사실 참고범위를 확인하세요.")
                st.markdown("- 모듈 버전 불일치 시 위의 **리로드**로 갱신")
                st.caption(f"컨텍스트: group={_group!r}, disease={_disease!r}, labs={'OK' if _labs is not None else 'None'}")
        # === /SPECIAL TESTS SAFE+ADAPTIVE CALL ===
    except Exception as _e:
        import importlib
        st.error("특수검사 UI 실행 중 오류가 발생했습니다.")
        try:
            st.exception(_e)
        except Exception:
            st.write(str(_e))
        if st.button("특수검사 모듈 리로드", key=_wkey("special_reload")):
            try:
                if "_sp" in globals() and _sp:
                    importlib.reload(_sp)
            except Exception:
                pass
            st.rerun()
        lines = []
    # === /SPECIAL TESTS SAFE CALL ===
    st.subheader("특수검사 해석")
    lines = _annotate_special_notes(lines or [])
    st.session_state["special_interpretations"] = lines
    if lines:
        for ln in lines:
            st.write("- " + ln)
    else:
        st.info("현재 표시할 해석이 없습니다. 검사값과 선택 항목을 확인하세요.")

# ---------- QR helper ----------
def treatment_timeline():
    from datetime import datetime
    phase = st.session_state.get(wkey("p12_phase"), "미확인")
    day = str(st.session_state.get(wkey("p12_day"), "")).strip()
    last = str(st.session_state.get(wkey("p12_last"), "")).strip()
    parts = ["치료 단계: " + phase] if phase != "미확인" else []
    if day: parts.append("치료 Day: " + (day if day.isascii() and day.isdigit() and len(day)<=4 else "입력 오류"))
    if last:
        try:
            parsed = datetime.strptime(last, "%Y-%m-%d %H:%M")
            parts.append("최근 항암(KST): " + parsed.strftime("%Y-%m-%d %H:%M") if parsed <= now_kst().replace(tzinfo=None) else "최근 항암: 미래 시각 오류")
        except ValueError: parts.append("최근 항암: 시각 형식 오류")
    return parts

def _report_present(value):
    return value is not None and str(value).strip() not in ("", "—", "미확인", "미입력", "미확인/선택 안 함", "(미선택)")


def _report_vitals(result):
    from bloodmap_vital_p0 import vital_summary
    return [line for line in vital_summary(result) if _report_present(line.split(": ", 1)[-1])]


def _report_renal(profile, age, cr):
    # Keep all findings and limitations when renal inputs exist; otherwise safety summary suffices.
    if not (_report_present(cr) or any(_report_present(profile.get(k)) for k in
            ("weight", "height", "baseline_weight", "baseline_cr", "cr_hours", "urine", "urine_hours"))):
        return []
    return renal_summary(renal_evaluate(profile, age, cr))


def _report_reasons(reasons):
    # Only exact known nonclinical history entries are compacted. Raw lock record is untouched.
    prefix = "이전 평가 기록(현재 소견과 다를 수 있음): "
    out = []
    for reason in reasons:
        if reason.startswith(prefix):
            entries = reason[len(prefix):].split(" / ")
            kept = [x for x in entries if not x.startswith(("핵심 검사 미평가/미확인:", "미평가/미확인:", "활력징후 미평가/미확인:", "통증 상세 문진 미확인:")) and x not in (
                "eGFR 산출 보류: 안정 신기능/연령/필수 입력 확인 필요", "AKI 미평가/평가 제한", "ISTH DIC 점수 미평가/평가 제한",
                "혈압 건강관리 참고: 안정 상태에서 반복 측정 (응급도 상승 근거 아님)",
                "혈압 건강관리 참고(성인 모드): 연령 확인 및 반복 측정 (응급도 상승 근거 아님)",
                "체온 37.5~37.9℃: 측정 부위·동반 증상 확인 및 안정 상태 재측정; 체온만으로 해열제 투여 결정 금지",
                "통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음",
                "통증 지속시간 미평가/미확인 — 짧은 통증으로 간주하지 않음",
                "통증 보고: 위치·발생 시간·동반 증상 확인")]
            reason = prefix + (" / ".join(dict.fromkeys(kept)) or "기존 경보 기록 보존 — 잠금 유지")
        if reason not in out:
            out.append(reason)
    return out


def _released_lock_history(state, key):
    """Report-only, profile-scoped; never contributes to current severity."""
    records = state.get(key("persistent_safety_lock_audit_v1"), []) or []
    lines = []
    for item in records[-5:]:
        prefix = "이전 평가 기록(현재 소견과 다를 수 있음): "
        causes = _report_reasons([prefix + " / ".join(item.get("reasons", []))])[0][len(prefix):]
        if causes == "기존 경보 기록 보존 — 잠금 유지": causes = "원본 감사 기록 참조"
        lines.append(f"해제된 경보 {display_triage(item.get('severity'), ['Safety Lock: 3등급(응급실)'] if item.get('ed_review') else [])} | 발생(UTC): {item.get('started')} | 해제(UTC): {item.get('released')} | 원인: {causes} | 해제 근거: {' '.join(str(item.get('reason', '')).split())}")
    return lines


def _report_partition(reasons):
    """Presentation only: unknown reasons remain visible, never discarded."""
    current, limits, history = [], [], []
    for reason in dict.fromkeys(reasons):
        if reason.startswith("이전 평가 기록(현재 소견과 다를 수 있음):"):
            history.append(reason)
        elif reason.startswith(("핵심 검사 미평가/미확인:", "미평가/미확인:",
                "활력징후 미평가/미확인:", "eGFR 산출 보류:",
                "AKI 미평가/평가 제한", "ISTH DIC 점수 미평가/평가 제한",
                "통증 정도 미평가/미확인", "통증 지속시간 미평가/미확인",
                "통증 상세 문진 미확인:")):
            limits.append(reason)
        else:
            current.append(reason)
    return current, limits, history


def _report_preview(level, reasons, vitals, pain, history_detail):
    # Use the same evaluated values as the export, never recalculate severity.
    st.markdown("### 현재 평가 요약")
    (st.error if severity_of(level) >= 2 else st.warning if severity_of(level) == 1 else st.info)(display_triage(level, reasons))
    current, limits, history = _report_partition(reasons)
    for reason in current:
        st.write(reason)
    if pain is not None:
        st.metric("통증 (NRS)", f"{pain}/10")
    if _report_present(history_detail):
        st.write(history_detail)
    if vitals:
        st.markdown("#### 입력된 활력징후")
        for start in range(0, len(vitals), 3):
            cols = st.columns(3)
            for col, line in zip(cols, vitals[start:start+3]):
                label, sep, value = line.partition(": ")
                col.metric(label if sep else "활력", value if sep else line)
    if history:
        with st.expander("이전 응급 경보 기록 (현재 소견과 구분)", expanded=False):
            for reason in history:
                st.write(reason)
    if limits:
        st.markdown("#### 평가 제한")
        for reason in limits:
            st.caption(reason)
    st.caption("입력 정보 기반 선별 결과이며 진단 또는 안전 보장이 아닙니다.")


def _build_hospital_summary(triage):
    labs = st.session_state.get(wkey("labs_dict"), {}) or {}
    temp = st.session_state.get(wkey("cur_temp"))
    hr = st.session_state.get(wkey("cur_hr"))
    group = st.session_state.get("onco_group", "") or "—"
    disease = st.session_state.get("onco_disease", "") or "—"
    meds = st.session_state.get("chemo_keys", []) or []
    sym_keys = [
        "sym_hematuria",
        "sym_melena",
        "sym_hematochezia",
        "sym_chest",
        "sym_dyspnea",
        "sym_confusion",
        "sym_oliguria",
        "sym_pvomit",
        "sym_petechiae",
        "sym_thunderclap",
        "sym_visual_change",
        "sym_abdominal_pain",
        "sym_right_lower_abdominal_pain",
        "sym_severe_abdominal_pain",
        "sym_abdominal_distension",
        "sym_diarrhea",
        "sym_no_stool_gas",
        "sym_bilious_vomit",
        "sym_chills",
        "sym_new_seizure",
        "sym_focal_weakness",
        "sym_swallowing_difficulty",
    ]
    sym_kor = ["혈뇨", "흑색변", "혈변", "흉통", "호흡곤란", "의식저하", "소변량 급감", "지속 구토", "점상출혈", "번개두통", "시야 이상", '복통', '오른쪽 아랫배 통증', '심하거나 빠르게 악화되는 복통', '복부팽만', '설사', '배변과 방귀가 모두 멈춤', '초록색 담즙성 구토', '오한', '새로 발생한 경련', '갑작스러운 한쪽 팔다리 힘 빠짐', '삼키기 어려움']
    from safety_precision import symptom_summary, crp_held_text
    sym_line = symptom_summary([nm for nm, kk in zip(sym_kor, sym_keys) if st.session_state.get(wkey(kk), False)], st.session_state.get(wkey("sym_pain_score")), st.session_state.get(wkey("pain_history_location")))
    _pain = st.session_state.get(wkey("sym_pain_score"))
    if sym_line == "선택된 증상 없음 (미확인 포함)": sym_line = ""
    if _pain is not None: sym_line += "; 통증 정도: " + f"{_pain}/10점"
    if _report_present(_pain_history_summary()): sym_line += "; 통증 상세: " + _pain_history_summary()
    sym_line = sym_line.lstrip("; ")
    if _clinical_history_summary() != "미확인": sym_line += "; 병력: " + _clinical_history_summary()
    if st.session_state.get(wkey("vital_avpu")) in ("V", "P", "U"):
        sym_line += "; 활력 평가상 의식저하"
    from clinical_integration import pediatric_report_summary
    ped_summary = pediatric_report_summary(st.session_state, wkey)
    pick = ["WBC", "Hb", "PLT", "ANC", "CRP", "Na", "K", "Ca", "Cr", "BUN", "AST", "ALT", "T.B", "Alb", "Glu", "P", "T.P"]
    pick += [k for k, _ in EXTRA_LABS]
    lab_parts = []
    for k in pick:
        v = labs.get(k)
        if v not in (None, ""):
            unit = LAB_UNITS.get(k, "")
            lab_parts.append(f"{k}:{v}{unit}")
        elif str(st.session_state.get(wkey(k), "") or "").strip():
            if k == "CRP":
                held = crp_held_text(st.session_state.get(wkey(k)), st.session_state.get(wkey("crp_input_unit_v1")))
                if held:
                    lab_parts.append(f"CRP:{held}")
                    continue
            if k in ("Ca", "iCa"):
                from safety_precision import calcium_held_text
                held = calcium_held_text(st.session_state.get(wkey(k)), st.session_state.get(wkey(k + "_input_unit_v1")), k)
                if held:
                    lab_parts.append(f"{k}:{held}")
                    continue
            lab_parts.append(f"{k}:혈소판 단위를 확인해 주세요. 정확한 수치는 아직 알 수 없습니다." if k == "PLT" and st.session_state.get(wkey("plt_input_unit_v1")) == "미확인" and normalize_platelet(st.session_state.get(wkey(k)), "미확인")[1] == "혈소판 단위 미확인" else (f"{k}:입력/단위 확인 필요" if k == "PLT" else f"{k}:입력 형식 오류"))
    labs_line = " | Labs:" + ", ".join(lab_parts) if lab_parts else ""
    meds_line = ", ".join(meds) if meds else "—"
    triage_level, triage_reasons, _ = triage
    from safety_precision import pain_action_context, action_priority, oncology_action_context
    triage_reasons = action_priority(triage_level, triage_reasons, st.session_state.get(wkey("patient_location_v1")), show_low=True, pain=pain_action_context(st.session_state, wkey), oncology=oncology_action_context(st.session_state, wkey))
    risk_line = " · ".join(dict.fromkeys(r for r in triage_reasons if not r.startswith("이전 평가 기록(현재 소견과 다를 수 있음):"))) or "입력 정보에 따른 제한적 평가"
    if any(r.startswith("이전 평가 기록(현재 소견과 다를 수 있음):") for r in triage_reasons):
        risk_line += " · 이전 경보 상세는 전체 보고서 참조 (잠금 유지)"
    if st.session_state.get(wkey("persistent_safety_lock_audit_v1")):
        risk_line += " · 해제된 과거 응급 경보 이력은 전체 보고서 참조 (현재 판정과 별개)"
    from emergency_engine import number, coagulation_screen
    # P0 QR hotfix: use the same module instance as the special-test UI.
    _critical_reader = getattr(_sp, "critical_inputs", None)
    critical = None
    if callable(_critical_reader):
        try:
            critical = _critical_reader()
        except Exception:
            critical = None
    _critical_unavailable = not isinstance(critical, dict)
    if _critical_unavailable:
        critical = {}
        risk_line += " · 특수검사 연동 오류: 응고/젖산 등 평가 누락 가능, 의료진 확인 필요"
    try:
        parts = _sp.report_parts(st.session_state)
    except Exception:
        parts = []
        _critical_unavailable = True
        risk_line += " · 특수검사 전체 전달 실패: 원본 보고서 확인 필요"
    _, score = coagulation_screen(labs, critical)
    if score is not None: parts.append(f"ISTH 참고 점수:{score}/8")
    special_line = "연동 오류 — 미평가 (특수검사 모듈 확인 필요)" if _critical_unavailable else (", ".join(parts) or "—")
    if st.session_state.get(wkey("vital_avpu")) in ("V", "P", "U") or st.session_state.get(wkey("sym_confusion")):
        oral = "의식저하: 음식·음료를 입으로 주지 마세요."
        if oral not in risk_line: risk_line = oral + " · " + risk_line
    renal_line = "; ".join(_report_renal(renal_profile(st,wkey),st.session_state.get(wkey("age_years")),labs.get("Cr")))
    from bloodmap_vital_p0 import vital_inputs, vital_screen, vital_summary
    _age = confirmed_age(st.session_state, wkey)
    vital_line = "; ".join(_report_vitals(vital_screen(vital_inputs(st,wkey),_age,hr,temp,{})))
    _age_text = _age_label(st.session_state, wkey)
    _mode = "소아" if st.session_state.get(wkey("is_peds"), False) else "성인"
    timeline_line = "; ".join(treatment_timeline()) or "미확인"
    fields = [("나이", _age_text), ("모드", _mode), ("환자 위치", st.session_state.get(wkey("patient_location_v1"))), ("활력", vital_line), ("신체/신장", renal_line), ("Dx", "/".join(x for x in (group,disease) if _report_present(x))), ("Sx", sym_line), ("소아 증상", ped_summary), ("Chemo", meds_line), ("치료 시간축", timeline_line), ("특수검사", special_line)]
    chunks = [f"{label}:{value}" for label,value in fields if _report_present(value)]
    if labs_line: chunks.append(labs_line.removeprefix(" | "))
    chunks.insert(0, f"응급도:{display_triage(triage_level, triage_reasons)} — {risk_line}")
    return ("가상환자 테스트 — 실제 진료 사용 금지 | " if _synthetic_profile else "") + " | ".join(chunks)

def _qr_payloads(text):
    """One plain-text QR; preserve the complete source in the existing export."""
    budget = 1800
    if len(text.encode('utf-8')) <= budget:
        return [text]
    notice = "[요약 QR: 일부 상세 정보 생략. 전체 보고서 반드시 확인. 미입력은 정상 아님.]"
    sections = text.split(" | ")
    prefix = []
    if sections[0].startswith("가상환자 테스트"):
        prefix.append(sections.pop(0))
    if not sections or not sections[0].startswith("응급도:"):
        return []  # Never invent a clinical summary from unstructured text.
    risks = sections.pop(0).split(" · ")
    required = [risks[0]] + [r for r in risks[1:] if r.startswith(("최종 행동 지침:", "Safety Lock:", "Hard Stop:", "현재 독립 평가:"))]
    selected = prefix + list(dict.fromkeys(required))
    def render(items):
        return "\n".join(items + [notice])
    if len(render(selected).encode('utf-8')) > budget:
        return []  # No QR rather than silently dropping mandatory safety text.
    clinical = [r for r in risks[1:] if r not in required and not r.startswith(("미평가", "핵심 검사 미평가", "eGFR 산출 보류", "AKI 미평가", "ISTH DIC 점수 미평가", "통증 상세 문진 미확인", "이전 평가 기록"))]
    priority = ("환자 위치:", "활력:", "Labs:", "특수검사:", "Sx:", "소아 증상:", "나이:", "모드:", "Dx:", "Chemo:")
    ordered = sorted(sections, key=lambda x: next((i for i,k in enumerate(priority) if x.startswith(k)), len(priority)))
    for item in clinical + ordered:
        # Keep individual observations intact, never cut a numeric value or sentence.
        if item in selected: continue
        if len(render(selected + [item]).encode('utf-8')) <= budget:
            selected.append(item)
        elif item.startswith(("Labs:", "특수검사:", "활력:", "Sx:")):
            label, value = item.split(":", 1)
            delimiter = ", " if label in ("Labs", "특수검사") else "; "
            for part in value.split(delimiter):
                entry = label + ":" + part
                if part.strip() and entry not in selected and len(render(selected + [entry]).encode('utf-8')) <= budget:
                    selected.append(entry)
    return [render(selected)]


def _qr_image_bytes(text: str) -> bytes:
    try:
        import qrcode
        img = qrcode.make(text, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=4)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return b""

# REPORT with side panel (tabs)
with t_report:
    st.subheader("보고서 (.md/.txt/.pdf) — 모든 항목 포함")

    labs = st.session_state.get(wkey("labs_dict"), {}) or {}
    group = st.session_state.get("onco_group", "")
    disease = st.session_state.get("onco_disease", "")
    meds = st.session_state.get("chemo_keys", [])
    diets = lab_diet_guides(labs, heme_flag=(group == "혈액암"))
    temp = st.session_state.get(wkey("cur_temp"))
    hr = st.session_state.get(wkey("cur_hr"))
    age_years = confirmed_age(st.session_state, wkey)
    is_peds = bool(st.session_state.get(wkey("is_peds"), False))

    sym_map = {
        "혈뇨": st.session_state.get(wkey("sym_hematuria"), False),
        "흑색변": st.session_state.get(wkey("sym_melena"), False),
        "혈변": st.session_state.get(wkey("sym_hematochezia"), False),
        "흉통": st.session_state.get(wkey("sym_chest"), False),
        "호흡곤란": st.session_state.get(wkey("sym_dyspnea"), False),
        "의식저하": st.session_state.get(wkey("sym_confusion"), False),
        "소변량 급감": st.session_state.get(wkey("sym_oliguria"), False),
        "지속 구토": st.session_state.get(wkey("sym_pvomit"), False),
        "점상출혈": st.session_state.get(wkey("sym_petechiae"), False),
        "번개치는 듯한 두통": st.session_state.get(wkey("sym_thunderclap"), False),
        "시야 이상/복시/암점": st.session_state.get(wkey("sym_visual_change"), False),
        '복통': st.session_state.get(wkey("sym_abdominal_pain"), False),
        '오른쪽 아랫배 통증': st.session_state.get(wkey("sym_right_lower_abdominal_pain"), False),
        '심하거나 빠르게 악화되는 복통': st.session_state.get(wkey("sym_severe_abdominal_pain"), False),
        '복부팽만': st.session_state.get(wkey("sym_abdominal_distension"), False),
        '설사': st.session_state.get(wkey("sym_diarrhea"), False),
        '배변과 방귀가 모두 멈춤': st.session_state.get(wkey("sym_no_stool_gas"), False),
        '초록색 담즙성 구토': st.session_state.get(wkey("sym_bilious_vomit"), False),
        '오한': st.session_state.get(wkey("sym_chills"), False),
        '새로 발생한 경련': st.session_state.get(wkey("sym_new_seizure"), False),
        '갑작스러운 한쪽 팔다리 힘 빠짐': st.session_state.get(wkey("sym_focal_weakness"), False),
        '삼키기 어려움': st.session_state.get(wkey("sym_swallowing_difficulty"), False),
    }
    _report_trace = {} if _synthetic_profile else None
    def _report_recheck():
        return emergency_level(
            labs or {},
            temp,
            hr,
            {
                "hematuria": sym_map["혈뇨"],
                "melena": sym_map["흑색변"],
                "hematochezia": sym_map["혈변"],
                "chest_pain": sym_map["흉통"],
                "dyspnea": sym_map["호흡곤란"],
                "confusion": sym_map["의식저하"],
                "oliguria": sym_map["소변량 급감"],
                "persistent_vomit": sym_map["지속 구토"],
                "petechiae": sym_map["점상출혈"],
                "thunderclap": sym_map["번개치는 듯한 두통"],
                "visual_change": sym_map["시야 이상/복시/암점"],
                'pain_score': st.session_state.get(wkey("sym_pain_score")),
                'abdominal_pain': sym_map['복통'],
                'right_lower_abdominal_pain': sym_map['오른쪽 아랫배 통증'],
                'severe_abdominal_pain': sym_map['심하거나 빠르게 악화되는 복통'],
                'abdominal_distension': sym_map['복부팽만'],
                'diarrhea': sym_map['설사'],
                'no_stool_gas': sym_map['배변과 방귀가 모두 멈춤'],
                'bilious_vomit': sym_map['초록색 담즙성 구토'],
                'chills': sym_map['오한'],
                'new_seizure': sym_map['새로 발생한 경련'],
                'focal_weakness': sym_map['갑작스러운 한쪽 팔다리 힘 빠짐'],
                'swallowing_difficulty': sym_map['삼키기 어려움'],
            },
            _trace=_report_trace,
        )
    level, reasons, contrib = _report_recheck()

    from clinical_integration import severity_of
    if _synthetic_profile and st.session_state.get('__synthetic_profile') == _synthetic_profile:
        from test_patient import authorized as _diag_authorized
        if _diag_authorized(st.session_state.get('__synthetic_admin_password', ''), st.secrets.get('ADMIN_PASS', '')):
            import clinical_integration as _diag_ci
            from emergency_engine import sanitize_labs as _diag_sanitize
            _diag_clean, _ = _diag_sanitize(labs)
            import hashlib as _diag_hashlib
            from pathlib import Path as _DiagPath
            _diag_actual, _ = _diag_ci.critical_electrolytes(_diag_clean)
            _diag_lines = ["P0-K-HIGH-DIAG03", f"Module: {_diag_ci.__file__}",
                           f"Module SHA256: {_diag_hashlib.sha256(_DiagPath(_diag_ci.__file__).read_bytes()).hexdigest()}",
                           f"Report K raw: {labs.get('K')!r}", f"Sanitized K: {_diag_clean.get('K')!r}",
                           f"Electrolyte screen: LEVEL {_diag_actual}", f"Report triage: {level}"]
            for _probe_k in (3.0, 4.5, 5.49, 5.5, 5.8, 5.99, 6.0, 6.5):
                _probe_level, _ = _diag_ci.critical_electrolytes({'K': _probe_k})
                _diag_lines.append(f"K={_probe_k:g} self-test: LEVEL {_probe_level}")
            _diag_lines.append("P0-ELECTROLYTE-PATH07")
            for _probe_name in ("Na", "K", "iCa", "Ca", "Mg", "P", "Cl", "HCO3"):
                _diag_lines.append(f"{_probe_name}: raw={labs.get(_probe_name)!r}, sanitized={_diag_clean.get(_probe_name)!r}")
            _diag_lines.extend(f"{k}: {v}" for k, v in (_report_trace or {}).items())
            with st.expander('P0-K-HIGH-DIAG03 — 관리자 진단', expanded=True):
                st.code("\n".join(_diag_lines))
    # RC13: one final integrated result, shared by all patient entry routes.
    from safety_precision import pain_action_context, action_priority, oncology_action_context
    _shared_actions = action_priority(level, reasons, st.session_state.get(wkey("patient_location_v1")), show_low=True, pain=pain_action_context(st.session_state, wkey), oncology=oncology_action_context(st.session_state, wkey))
    _immune_value, _immune_conflict = immune_history(st.session_state, wkey)
    _immune_text = "면역저하·항암치료 통합 병력 · " + {True:"있음",False:"없음",None:"미확인"}[_immune_value]
    _immune_slot.caption(_immune_text)
    _urgent = severity_of(level) >= 2
    for _slot, _route in ((_home_final_slot, "home"),
                          (_vital_alert if _urgent else _vital_final_slot, "vitals"),
                          (_pain_alert if _urgent else _pain_final_slot, "pain"),
                          (_peds_alert if _urgent else _peds_final_slot, "peds")):
        with _slot:
            st.markdown("### 최종 응급도 · 1등급이면 급하게 119나 응급실내원을 내원바라빈다 병원이면 내원중이시면 병원내부에서 문의부탁드립니다")
            (st.error if severity_of(level) >= 2 else st.warning if severity_of(level) == 1 else st.info)(display_triage(level, reasons))
            for _reason in _shared_actions:
                if _reason.startswith("최종 행동 지침:"):
                    st.write(_reason)
            st.caption("검증 중인 참고용 분류입니다. 미측정·미확인 항목은 정상으로 판단하지 않습니다.")
            if any(r.startswith("Safety Lock:") for r in reasons):
                st.caption("이전 응급 경보가 유지됩니다. 의료진 재평가가 필요합니다.")
            if _immune_conflict:
                st.warning(IMMUNE_CONFLICT)
            elif _route != "home" and _immune_value is not None:
                st.caption(_immune_text)
            with st.expander("의료진용 판정 근거 및 응급 경보 관리", expanded=False):
                for _reason in _shared_actions:
                    if not _reason.startswith("최종 행동 지침:"):
                        st.write(_reason)
                render_safety_lock_release(_route, _report_recheck)
    render_safety_lock_release("report", _report_recheck)
    _critical_report = severity_of(level) == 3
    _unsafe_swallow = st.session_state.get(wkey("vital_avpu")) in ("V", "P", "U") or bool(sym_map["의식저하"]) or ((is_peds or (age_years is not None and age_years < 18)) and any(pediatric_observation_status(st.session_state, wkey, k) == "있음" for k in ("p_obs_unresponsive", "p_obs_seizing")))
    from safety_precision import location_action, pain_action_context, action_priority, oncology_action_context
    reasons = action_priority(level, reasons, st.session_state.get(wkey("patient_location_v1")), show_low=True, pain=pain_action_context(st.session_state, wkey), oncology=oncology_action_context(st.session_state, wkey))
    if severity_of(level) >= 2:
        st.error(location_action(level, st.session_state.get(wkey("patient_location_v1")), oncology=oncology_action_context(st.session_state, wkey)) + " 보고서 작성이나 식이 조절로 지체하지 마세요.")
    elif severity_of(level) == 1:
        st.warning(reasons[0].removeprefix("최종 행동 지침: "))
    if _unsafe_swallow:
        st.error("의식저하: 음식·음료를 입으로 주지 마세요.")
    if is_peds:
        diets = [d.replace("기름진/튀김/술 피하기", "기름진 음식/튀김 피하기").replace("딱딱/자극 음식·술 피하고", "딱딱하거나 자극적인 음식 피하고") for d in (diets or [])]
    # P1: display only, using the same validated labs and reference status.
    from patient_summary import summarize as _patient_summary, render as _render_patient_summary
    _summary_names = list(LAB_UNITS)
    _summary_raw = {k: st.session_state.get(wkey(k)) for k in _summary_names}
    _summary_groups = _patient_summary(labs, _summary_raw, _summary_names,
        lambda k, v: lab_display_status(k, v, use_peds, reference_age, ref_sex))
    _render_patient_summary(st, _summary_groups, severity_of(level))
    col_report, col_side = st.columns([2, 1])

    # ---------- 오른쪽: 기록/그래프/내보내기 ----------
    with col_side:
        st.markdown("### 📊 기록/그래프 패널")

        hist = st.session_state.setdefault("_lab_history_by_profile", {}).setdefault(st.session_state.get("key", "guest#PIN"), [])

        tab_log, tab_plot, tab_export = st.tabs(["📝 기록", "📈 그래프", "⬇️ 내보내기"])

        with tab_log:
            cols_btn = st.columns([1, 1, 1])
            with cols_btn[0]:
                if st.button("➕ 현재 값을 기록에 추가", key=wkey("add_history_tab"), disabled=bool(_synthetic_profile)):
                    snap = {
                        "ts": now_kst().strftime("%Y-%m-%d %H:%M:%S"),
                        "temp": temp or "",
                        "hr": hr or "",
                        "labs": {k: ("" if labs.get(k) in (None, "") else labs.get(k)) for k in labs.keys()},
                        "mode": "peds" if bool(st.session_state.get(wkey("is_peds"), False)) else "adult",
                        "ref": lab_ref(bool(st.session_state.get(wkey("is_peds"), False))),
                    }
                    renal_snapshot = renal_evaluate(renal_profile(st,wkey),age_years,labs.get("Cr"))
                    snap["labs"].update({k:v for k,v in renal_snapshot.items() if k not in ("flags","notes") and v is not None})
                    weird = []
                    for k, v in (snap["labs"] or {}).items():
                        try:
                            fv = float(v)
                            if k == "Na" and not (110 <= fv <= 170):
                                weird.append(f"Na {fv}")
                            if k == "K" and not (1.0 <= fv <= 8.0):
                                weird.append(f"K {fv}")
                            if k == "Hb" and not (3.0 <= fv <= 25.0):
                                weird.append(f"Hb {fv}")
                            if k == "PLT" and fv > 0 and fv < 1:
                                weird.append(f"PLT {fv} (단위 확인)")
                        except Exception:
                            pass
                    hist.append(snap)
                    st.success("현재 값이 기록에 추가되었습니다.")
                    if weird:
                        st.warning("비정상적으로 보이는 값 감지: " + ", ".join(weird) + " — 단위/오타를 확인하세요.")
            with cols_btn[1]:
                if st.button("🗑️ 기록 비우기", key=wkey("clear_history")) and hist:
                    hist.clear()
                    st.warning("기록을 모두 비웠습니다.")
            with cols_btn[2]:
                st.caption(f"총 {len(hist)}건")

            if not hist:
                st.info("기록이 없습니다.")
            else:
                try:
                    import pandas as pd
                    rows = []
                    for h in hist[-10:]:
                        row = {
                            "시각": h.get("ts", ""),
                            "T(℃)": h.get("temp", ""),
                            "HR": h.get("hr", ""),
                            "WBC": (h.get("labs", {}) or {}).get("WBC", ""),
                            "Hb": (h.get("labs", {}) or {}).get("Hb", ""),
                            "PLT": (h.get("labs", {}) or {}).get("PLT", ""),
                            "ANC": (h.get("labs", {}) or {}).get("ANC", ""),
                            "CRP": (h.get("labs", {}) or {}).get("CRP", ""),
                        }
                        rows.append(row)
                    df = pd.DataFrame(rows)
                    st.dataframe(df, use_container_width=True, height=280)
                except Exception:
                    st.write(hist[-5:])

        with tab_plot:
            default_metrics = ["WBC", "Hb", "PLT", "ANC", "CRP", "Na", "Cr", "BUN", "AST", "ALT", "Glu"]
            all_metrics = sorted({*default_metrics, *list(labs.keys()), *(k for h in hist for k in (h.get("labs") or {}))})
            pick = st.multiselect("그래프 항목 선택", options=all_metrics, default=default_metrics[:4], key=wkey("chart_metrics_tab"))

            if not hist:
                st.info("기록이 없습니다. 먼저 '기록' 탭에서 추가하세요.")
            elif not pick:
                st.info("표시할 항목을 선택하세요.")
            else:
                x = [h.get("ts", "") for h in hist]
                if _HAS_MPL:
                    for m in pick:
                        y, band = [], None
                        for h in hist:
                            v = (h.get("labs", {}) or {}).get(m, "")
                            try:
                                v = _try_float(v)
                            except Exception:
                                v = None
                            y.append(v)
                        for h in reversed(hist):
                            ref = (h.get("ref") or {})
                            if m in ref:
                                band = ref[m]
                                break
                        if all(v is None for v in y):
                            continue
                        fig = plt.figure()
                        plt.plot(x, [vv if vv is not None else float("nan") for vv in y], marker="o")
                        plt.title(m)
                        plt.xlabel("기록 시각")
                        plt.ylabel(m)
                        plt.xticks(rotation=45, ha="right")
                        if band and isinstance(band, (tuple, list)) and len(band) == 2:
                            lo, hi = band
                            try:
                                plt.axhspan(lo, hi, alpha=0.15)
                            except Exception:
                                pass
                        plt.tight_layout()
                        st.pyplot(fig)
                else:
                    try:
                        import pandas as pd
                        df_rows = []
                        for i, h in enumerate(hist):
                            row = {"ts": x[i]}
                            for m in pick:
                                v = (h.get("labs", {}) or {}).get(m, None)
                                try:
                                    v = _try_float(v)
                                except Exception:
                                    v = None
                                row[m] = v
                            df_rows.append(row)
                        if df_rows:
                            df = pd.DataFrame(df_rows).set_index("ts")
                            for m in pick:
                                st.line_chart(df[[m]])
                        else:
                            st.info("표시할 데이터가 없습니다.")
                    except Exception:
                        st.warning("matplotlib/pandas 미설치 → 간단 표로 폴백합니다.")
                        for m in pick:
                            st.write(m, [(x[i], (hist[i].get("labs", {}) or {}).get(m, None)) for i in range(len(hist))])

        with tab_export:
            if not hist:
                st.info("기록이 없습니다.")
            else:
                since = st.text_input("시작 시각(YYYY-MM-DD)", value="")
                until = st.text_input("종료 시각(YYYY-MM-DD)", value="")

                def _in_range(ts):
                    if not ts:
                        return False
                    d = ts[:10]
                    if since and d < since:
                        return False
                    if until and d > until:
                        return False
                    return True

                sel = [h for h in hist if _in_range(h.get("ts", ""))] if (since or until) else hist

                output = io.StringIO()
                writer = csv.writer(output)
                all_keys = set()
                for h in sel:
                    all_keys |= set((h.get("labs", {}) or {}).keys())
                all_keys = sorted(all_keys)
                headers = ["ts", "temp", "hr"] + all_keys
                writer.writerow(headers)
                for h in sel:
                    row = [h.get("ts", ""), h.get("temp", ""), h.get("hr", "")]
                    for m in all_keys:
                        row.append((h.get("labs", {}) or {}).get(m, ""))
                    writer.writerow(row)
                st.download_button("CSV 다운로드", data=output.getvalue().encode("utf-8"), file_name="bloodmap_history.csv", mime="text/csv")
                st.caption("팁: 기간 필터를 지정해 필요한 구간만 내보낼 수 있습니다.")

    # ---------- 왼쪽: 보고서 본문 ----------
    with col_report:
        use_dflt = st.checkbox("기본(모두 포함)", True, key=wkey("rep_all"))
        colp1, colp2 = st.columns(2)
        with colp1:
            sec_profile = st.checkbox("프로필/활력/모드", True if use_dflt else False, key=wkey("sec_profile"))
            sec_symptom = st.checkbox("증상 체크 — (보고서에서 제외됨)", False, key=wkey("sec_symptom"))
            sec_symptom = False
            st.caption("응급도 안전 요약은 보고서 및 QR에 항상 포함됩니다.")
            sec_emerg = st.checkbox("응급도 상세 기여도/가중치 (미지원)", False, key=wkey("sec_emerg"), disabled=True)
            sec_emerg = False
            sec_dx = st.checkbox("진단명(암 선택)", True if use_dflt else False, key=wkey("sec_dx"))
        with colp2:
            sec_meds = st.checkbox("항암제 요약/부작용/병용경고", True if use_dflt else False, key=wkey("sec_meds"))
            sec_labs = st.checkbox("피수치 입력 항목", True if use_dflt else False, key=wkey("sec_labs"))
            if severity_of(level) >= 2 or _unsafe_swallow:
                sec_diet = False
                with st.expander("식이가이드 (응급 평가 후 참고)", expanded=False):
                    st.caption("응급 대응이 우선입니다. 현재 보고서에는 일반 식이 안내를 포함하지 않습니다.")
                    if not _unsafe_swallow:
                        for _diet in diets or []:
                            st.write("- " + _diet)
            else:
                sec_diet = st.checkbox("식이가이드", True if use_dflt else False, key=wkey("sec_diet"))
            sec_special = st.checkbox("특수검사 해석(각주)", True if use_dflt else False, key=wkey("sec_special"))

        from clinical_integration import plain_reasons
        from safety_precision import pain_action_context, action_priority, oncology_action_context
        from bloodmap_vital_p0 import vital_inputs, vital_screen
        _preview_reasons = _report_reasons(action_priority(level, plain_reasons(reasons), st.session_state.get(wkey("patient_location_v1")), show_low=True, pain=pain_action_context(st.session_state, wkey), oncology=oncology_action_context(st.session_state, wkey)))
        _preview_vitals = _report_vitals(vital_screen(vital_inputs(st,wkey),confirmed_age(st.session_state, wkey),hr,temp,{}))
        _report_preview(level, _preview_reasons, _preview_vitals, st.session_state.get(wkey("sym_pain_score")), _pain_history_summary())
        _released_history = _released_lock_history(st.session_state, wkey)
        if _released_history:
            with st.expander("해제된 응급 경보 이력 (현재 판정과 별개 · 최근 5건)"):
                for entry in _released_history: st.text(entry)
        st.markdown("### 🏥 병원 전달용 요약 + QR")
        qr_text = _build_hospital_summary((level, reasons, contrib))
        with st.expander("병원 전달용 텍스트 보기", expanded=False):
            st.code(qr_text, language="text")
        _payloads = _qr_payloads(qr_text)
        qr_png = _qr_image_bytes(_payloads[0]) if _payloads else b""
        if qr_png:
            if _payloads[0] != qr_text:
                st.warning("단일 QR 요약본입니다. 일부 상세 정보는 전체 보고서에서 반드시 확인하세요.")
                with st.expander("실제 QR 내용 확인"):
                    st.code(_payloads[0], language="text")
            st.image(qr_png, caption="병원 전달 QR (1개)", width=320)
            st.download_button("QR 이미지(.png) 다운로드", data=qr_png, file_name="bloodmap_hospital_qr.png", mime="image/png", key=wkey("hospital_qr_0"))
        else:
            st.error("안전한 단일 QR 생성 불가. 아래 전체 텍스트를 의료진에게 전달하세요.")
            st.code(qr_text, language="text")
        st.download_button("병원 전달 전체 텍스트 다운로드", data=qr_text.encode('utf-8'), file_name="bloodmap_hospital_summary.txt", mime="text/plain", key=wkey("hospital_summary_txt"))

        lines = []
        lines.append("# Bloodmap Report (Full)")
        lines.append("_보고서 빌드: RC16-T4 (참고용 분류 · 1등급이 가장 위급 · 임상 검증 전)_")
        if _synthetic_profile: lines.append("**가상환자 테스트 — 실제 진료 사용 금지**")
        lines.append(f"_생성 시각(KST): {now_kst().strftime('%Y-%m-%d %H:%M:%S')}_")
        lines.append("")
        lines.append("> In memory of Eunseo, a little star now shining in the sky.")
        lines.append("> This app is made with the hope that she is no longer in pain,")
        lines.append("> and resting peacefully in a world free from all hardships.")
        lines.append("")
        lines.append("---")
        lines.append("")

        # (제외됨) 증상 체크 섹션은 보고서에서 제거되었습니다.
        # P0: mandatory safety summary, independent of optional report sections.
        lines.append("## 응급도 평가 (안전 요약)")
        lines.append(f"- 판정: {display_triage(level, reasons)}")
        if any(r.startswith("Safety Lock:") for r in reasons):
            lines.append("- 최종 판정은 기존 응급 경보 잠금을 포함합니다. 현재 독립 평가와 구분하세요.")
        _pain = st.session_state.get(wkey("sym_pain_score"))
        if _pain is not None: lines.append(f"- 통증 정도: {_pain}/10점")
        if _report_present(_pain_history_summary()): lines.append("- 통증 상세: " + _pain_history_summary())
        lines.append("- 기본 병력: " + _clinical_history_summary())
        from clinical_integration import pediatric_report_summary
        _ped_report = pediatric_report_summary(st.session_state, wkey)
        if _ped_report: lines.append("- 소아 증상 및 보호자 관찰: " + _ped_report)
        if _report_present(st.session_state.get(wkey("patient_location_v1"))): lines.append("- 환자 위치: " + st.session_state.get(wkey("patient_location_v1")))
        if severity_of(level) >= 2:
            lines.append("- 보고서 작성이나 식이 조절로 응급 평가를 지체하지 마세요.")
        if _unsafe_swallow:
            lines.append("- 의식저하: 음식·음료를 입으로 주지 마세요.")
        from clinical_integration import plain_reasons
        from safety_precision import pain_action_context, action_priority, oncology_action_context
        _current, _limits, _history = _report_partition(_preview_reasons)
        for reason in _current:
            lines.append(f"- {reason}")
        if _limits:
            lines.append("\n### 평가 제한 사항")
            lines.extend(f"- {reason}" for reason in _limits)
        if _history:
            lines.append("\n### 이전 응급 경보 기록")
            lines.extend(f"- {reason}" for reason in _history)
        if _released_history:
            lines.append("\n### 해제된 응급 경보 이력 (현재 판정과 별개 · 최근 5건)")
            lines.extend(f"- {entry}" for entry in _released_history)
        lines.append("\n### 의료진용 상세 평가")
        _shown = set(_preview_reasons)
        for reason in _report_reasons(reasons):
            if reason not in _shown:
                lines.append(f"- {reason}")
        lines.append("- 입력 정보 기반 선별 결과이며 진단 또는 안전 보장이 아닙니다.")
        lines.append("")

        if sec_profile:
            lines.append("## 프로필/활력/모드")
            lines.append("- 환자 식별정보: 개인정보 보호를 위해 제외")
            if _report_present(_age_label(st.session_state, wkey)): lines.append(f"- 나이: {_age_label(st.session_state, wkey)}")
            lines.append(f"- 모드: {'소아' if is_peds else '성인'}")
            lines.append("")
        from bloodmap_vital_p0 import vital_inputs, vital_screen, vital_summary
        _vital_report = _report_vitals(vital_screen(vital_inputs(st,wkey),confirmed_age(st.session_state, wkey),hr,temp,{}))
        if _vital_report:
            lines.append("## 추가 활력징후")
            lines.extend("- "+x for x in _vital_report)
            lines.append("")
        _renal_report = _report_renal(renal_profile(st,wkey),age_years,labs.get("Cr"))
        if _renal_report:
            lines.append("## 신체정보 / 신장기능")
            lines.extend("- "+x for x in _renal_report)
            lines.append("")
        if sec_dx and (group or disease):
            lines.append("## 진단명(암)")
            if group: lines.append(f"- 그룹: {group}")
            if disease: lines.append(f"- 질환: {disease}")
            lines.append("")

        if sec_meds and (meds or treatment_timeline()):
            lines.append("## 항암제 요약")
            lines.extend("- " + x for x in treatment_timeline())
            if meds:
                for m in meds:
                    try:
                        lines.append(f"- {display_label(m, DRUG_DB)}")
                    except Exception:
                        lines.append(f"- {m}")
            lines.append("")

            warns, notes = check_chemo_interactions(meds)
            if warns:
                lines.append("### ⚠️ 병용 주의/경고")
                for w in warns:
                    lines.append(f"- {w}")
                lines.append("")
            if notes:
                lines.append("### ℹ️ 참고(데이터베이스 기재)")
                for n in notes:
                    lines.append(n)
                lines.append("")

            if meds:
                ae_map = _aggregate_all_aes(meds, DRUG_DB)
                if ae_map:
                    lines.append("## 항암제 부작용(전체)")
                    for k, arr in ae_map.items():
                        try:
                            nm = display_label(k, DRUG_DB)
                        except Exception:
                            nm = k
                        lines.append(f"- {nm}")
                        for ln in arr:
                            lines.append(f"  - {ln}")
                    lines.append("")

        if sec_labs:
            lab_lines = []
            all_labs = [
                ("WBC", "백혈구"),
                ("Ca", "칼슘"),
                ("Glu", "혈당"),
                ("CRP", "CRP"),
                ("Hb", "혈색소"),
                ("P", "인(Phosphorus)"),
                ("T.P", "총단백"),
                ("Cr", "크레아티닌"),
                ("PLT", "혈소판"),
                ("Na", "나트륨"),
        ("K", "칼륨(mmol/L)"),
                ("AST", "AST"),
                ("T.B", "총빌리루빈"),
                ("ANC", "절대호중구"),
                ("Alb", "알부민"),
                ("ALT", "ALT"),
                ("BUN", "BUN"),
            ]
            all_labs += EXTRA_LABS
            for abbr, kor in all_labs:
                v = labs.get(abbr) if isinstance(labs, dict) else None
                unit = LAB_UNITS.get(abbr, "")
                if v not in (None, ""):
                    lab_lines.append(f"- {abbr} ({kor}): {v}{unit} | {lab_reference_caption(abbr, use_peds, reference_age, ref_sex)} | {lab_display_status(abbr, v, use_peds, reference_age, ref_sex)}")
                elif str(st.session_state.get(wkey(abbr), "") or "").strip():
                    from safety_precision import crp_held_text
                    held = crp_held_text(st.session_state.get(wkey(abbr)), st.session_state.get(wkey("crp_input_unit_v1"))) if abbr == "CRP" else None
                    if abbr in ("Ca", "iCa"):
                        from safety_precision import calcium_held_text
                        held = calcium_held_text(st.session_state.get(wkey(abbr)), st.session_state.get(wkey(abbr + "_input_unit_v1")), abbr)
                    if held:
                        lab_lines.append(f"- {abbr} ({kor}): {held}")
                    elif abbr == "PLT" and st.session_state.get(wkey("plt_input_unit_v1")) == "미확인" and normalize_platelet(st.session_state.get(wkey(abbr)), "미확인")[1] == "혈소판 단위 미확인":
                        lab_lines.append(f"- {abbr} ({kor}): 혈소판 단위를 확인해 주세요. 정확한 수치는 아직 알 수 없습니다.")
                    else:
                        lab_lines.append(f"- {abbr} ({kor}): 입력/단위 확인 필요 — 정량적 판정 보류" if abbr == "PLT" else f"- {abbr} ({kor}): 입력 형식 오류 — 재확인 필요")
            if lab_lines:
                lines.append("## 피수치 (입력 항목)")
                lines.extend(lab_lines)
                if isinstance(labs, dict) and labs.get("ANC") not in (None, ""):
                    lines.append(f"- ANC 분류: {anc_band(labs.get('ANC'))}")
                lines.append("")

        if sec_diet:
            dlist = diets or []
            if dlist:
                lines.append("## 식이가이드(자동)")
                for d in dlist:
                    lines.append(f"- {d}")
                lines.append("")

        if sec_special:
            spec_lines = st.session_state.get("special_interpretations", [])
            if spec_lines:
                lines.append("## 특수검사 해석(각주 포함)")
                for ln in spec_lines:
                    lines.append(f"- {ln}")
                lines.append("")

        lines.append("---")
        lines.append("### 🏥 병원 전달용 텍스트 (전체 원본 · QR 요약과 구분)")
        lines.append(qr_text)
        lines.append("")

        md = "\n".join(lines)
        with st.expander("전체 보고서 / 의료진용 상세 평가", expanded=False):
            st.code(md, language="markdown")
        st.download_button("💾 보고서 .md 다운로드", data=md.encode("utf-8"), file_name="bloodmap_report.md", mime="text/markdown")
        txt_data = md.replace("**", "")
        st.download_button("📝 보고서 .txt 다운로드", data=txt_data.encode("utf-8"), file_name="bloodmap_report.txt", mime="text/plain")
        try:
            pdf_bytes = export_md_to_pdf(md)
            st.download_button("📄 보고서 .pdf 다운로드", data=pdf_bytes, file_name="bloodmap_report.pdf", mime="application/pdf")
        except Exception:
            st.caption("PDF 변환 모듈을 불러오지 못했습니다. .md 또는 .txt를 사용해주세요.")


# ---------------- Graph/Log Panel (separate tab) ----------------
def render_graph_panel():

    import os, io, datetime as _dt
    import pandas as pd
    import streamlit as st
    try:
        import matplotlib.pyplot as plt
    except Exception:
        plt = None

    st.markdown("### 📊 기록/그래프(파일 + 세션기록)")

    base_dir = "/mnt/data/bloodmap_graph"
    try:
        os.makedirs(base_dir, exist_ok=True)
    except Exception:
        pass

    # PIN 형식 확인은 소유권 인증이 아니므로 서버 전체 CSV 열람 금지.
    # 세션별 무작위 저장 ID로 신규 파일만 접근; 기존 파일은 수동 이관.
    import secrets
    from graph_io import save_encrypted, load_encrypted
    profile = st.session_state.get("key", "guest#PIN")
    ids = st.session_state.setdefault("_graph_storage_ids", {})
    if profile not in ids:
        ids[profile] = secrets.token_hex(32)
    storage_id = ids[profile]
    hist = st.session_state.setdefault("_lab_history_by_profile", {}).setdefault(profile, [])
    if st.button("현재 세션 기록 외부 저장", key=wkey("g2_save"), disabled=bool(_synthetic_profile)):
        rows = [{"ts": h.get("ts", ""), **(h.get("labs") or {})} for h in hist]
        if not rows:
            st.info("저장할 기록이 없습니다.")
        else:
            try:
                saved = save_encrypted(storage_id, pd.DataFrame(rows), base_dir=base_dir)
            except Exception:
                saved = None
            if saved:
                st.success("현재 세션 기록을 외부 저장했습니다.")
            else:
                st.error("외부 저장 실패: 기존 파일은 유지됩니다.")
    mode = st.radio("데이터 소스", ["세션 기록", "CSV 파일"], horizontal=True, key=wkey("g2_mode"))
    df = None
    if mode == "CSV 파일":
        uploaded = st.file_uploader("본인 기록 CSV 직접 불러오기", type=["csv"], key=wkey("g2_upload"))
        try:
            if uploaded is not None:
                if uploaded.size > 5 * 1024 * 1024:
                    raise ValueError("CSV size limit")
                df = pd.read_csv(uploaded, nrows=10001)
                if len(df) > 10000 or len(df.columns) > 256:
                    raise ValueError("CSV dimensions")
            else:
                import io
                payload = load_encrypted(storage_id, base_dir=base_dir)
                if payload is not None:
                    df = pd.read_csv(io.BytesIO(payload))
                else:
                    st.info("현재 세션 저장 파일이 없습니다. 기존 CSV는 직접 불러오세요.")
        except Exception:
            df = None
            st.error("CSV를 읽을 수 없습니다.")

    # 세션 기록 → DataFrame
    if mode == "세션 기록":
        if not hist:
            st.info("세션 기록이 없습니다. 보고서 옆 패널의 '기록' 탭에서 '현재 값을 기록에 추가'를 눌러보세요.")
        else:
            rows = []
            for h in hist:
                row = {"ts": h.get("ts", "")}
                labs = (h.get("labs") or {})
                for k, v in labs.items():
                    row[k] = v
                rows.append(row)
            if rows:
                df = pd.DataFrame(rows)
                try:
                    df["ts"] = pd.to_datetime(df["ts"])
                except Exception:
                    pass

    if df is None:
        return

    def _graph_timestamp(v):
        try:
            t = pd.Timestamp(v)
            return t.tz_localize("Asia/Seoul") if t.tzinfo is None else t
        except Exception:
            return pd.NaT

    # 시간축 정렬/정규화
    time_col = None
    for cand in ["ts", "date", "Date", "timestamp", "Timestamp", "time", "Time", "sample_time"]:
        if cand in df.columns:
            time_col = cand
            break
    if time_col is None:
        df["_ts"] = range(len(df))
        time_col = "_ts"
    else:
        try:
            df["_ts"] = pd.to_datetime(df[time_col].map(lambda v: _graph_timestamp(v)), utc=True, errors="coerce").dt.tz_convert("Asia/Seoul")
            time_col = "_ts"
        except Exception:
            pass

    # 항목 선택
    candidates = ["WBC", "Hb", "PLT", "CRP", "ANC", "Na", "Cr", "BUN", "AST", "ALT", "Glu", "weight_kg", "height_cm", "BSA_m2", "BMI", "eGFR", "urine_ml_kg_h", "AKI_stage"]
    cols_avail = [c for c in candidates if c in df.columns]
    if not cols_avail:
        cols_avail = [c for c in df.columns if c not in ["_ts", "ts", "date", "Date", "timestamp", "Timestamp", "time", "Time", "sample_time"]]

    picks = st.multiselect("그래프 항목 선택", options=cols_avail, default=cols_avail[:4], key=wkey("g2_cols"))

    # 기간 필터
    period = st.radio("기간", ("전체", "최근 7일", "최근 14일", "최근 30일"), horizontal=True, key=wkey("g2_period"))
    if period != "전체" and "datetime64" in str(df[time_col].dtype):
        days = {"최근 7일": 7, "최근 14일": 14, "최근 30일": 30}[period]
        cutoff = pd.Timestamp.now(tz="Asia/Seoul") - pd.Timedelta(days=days)
        try:
            mask = df[time_col] >= cutoff
            df = df[mask]
        except Exception:
            pass

    if not picks:
        st.info("표시할 항목을 선택하세요.")
        return

    # P1-TREND-01: read-only analysis of the current profile's selected records.
    from lab_trend import render_trends
    render_trends(st, df, picks, time_col, mode, wkey)

    # 플롯
    if plt is None:
        st.warning("matplotlib이 없어 간단 표로 대체합니다.")
        st.dataframe(df[[time_col] + picks].tail(50))
    else:
        for m_ in picks:
            try:
                y = df[m_].map(_try_float)
            except Exception:
                y = df[m_]
            fig, ax = plt.subplots()
            ax.plot(df[time_col], y, marker="o")
            ax.set_title(m_)
            ax.set_xlabel("시점")
            ax.set_ylabel(m_)
            fig.autofmt_xdate(rotation=45)
            st.pyplot(fig)
            plt.close(fig)

with t_graph:
    render_graph_panel()

# ===== [INLINE FEEDBACK – drop-in, no external file] =====
import os, tempfile
from datetime import datetime


# === SPECIAL TESTS IMPORT BRIDGE ===
try:
    import sys, importlib.util
    from pathlib import Path as _P
    _BM_BASES = [
        _P(__file__).parent,
        _P(__file__).parent / "modules",
        _P("/mnt/data"),
        _P("/mount/src/hoya12/bloodmap_app"),
    ]
    for _b in _BM_BASES:
        try:
            if str(_b) not in sys.path:
                sys.path.insert(0, str(_b))
        except Exception:
            pass

    def _bm_import_by_paths(mod_name, rels):
        # rels can include absolute or relative candidates
        def _load_fp(fp):
            spec = importlib.util.spec_from_file_location(mod_name, str(fp))
            if not spec or not spec.loader:
                return None
            m = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = m
            spec.loader.exec_module(m)
            return m
        # try explicit file paths
        for rel in rels:
            try:
                p = _P(rel) if str(rel).startswith("/") else None
                if p is None:
                    for base in _BM_BASES:
                        cand = base / rel
                        if cand.exists():
                            m = _load_fp(cand)
                            if m: 
                                return m, str(cand)
                else:
                    if p.exists():
                        m = _load_fp(p)
                        if m: 
                            return m, str(p)
            except Exception:
                continue
        # fallback to plain import
        try:
            m = __import__(mod_name)
            return m, getattr(m, "__file__", None)
        except Exception:
            return None, None

    # Resolve special_tests & UI symbol if missing
    if "special_tests_ui" not in globals():
        _sp, SPECIAL_PATH = _bm_import_by_paths("special_tests", [
            "special_tests.py",
            "modules/special_tests.py",
            "/mnt/data/special_tests.py"
        ])
        if _sp is not None:
            special_tests_ui = getattr(_sp, "special_tests_ui", None)
        else:
            SPECIAL_PATH = None
            special_tests_ui = None
except Exception:
    SPECIAL_PATH = None
    special_tests_ui = None
# === /SPECIAL TESTS IMPORT BRIDGE ===


# === CANONICAL DRUG KEY RESOLVER (patch) ===
try:
    from onco_map import _canon as resolve_key  # ex) "Ara-C" -> "Cytarabine"
except Exception:
    def resolve_key(s):
        s0 = (s or "").strip()
        s1 = s0.upper().replace(" ", "").replace("−","-")
        if s1 in ("ARA-C","ARAC","CYTARABINE(ARA-C)"):
            return "Cytarabine"
        return s0 or s
# === /CANONICAL DRUG KEY RESOLVER ===


import pandas as pd
import streamlit as st
try:
    from zoneinfo import ZoneInfo
    _KST = ZoneInfo("Asia/Seoul")
except Exception:
    _KST = None

def _kst_now():
    return datetime.now(_KST) if _KST else datetime.utcnow()

def _feedback_dir():
    for p in [
        os.environ.get("BLOODMAP_DATA_DIR"),
        os.path.join(os.path.expanduser("~"), ".bloodmap", "metrics"),
        os.path.join(tempfile.gettempdir(), "bloodmap_metrics"),
    ]:
        if not p: 
            continue
        try:
            os.makedirs(p, exist_ok=True)
            probe = os.path.join(p, ".probe")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return p
        except Exception:
            continue
    p = os.path.join(tempfile.gettempdir(), "bloodmap_metrics")
    os.makedirs(p, exist_ok=True)
    return p

_FB_DIR = _feedback_dir()
_FEEDBACK_CSV = os.path.join(_FB_DIR, "feedback.csv")

def _atomic_save_csv(df: pd.DataFrame, path: str) -> None:
    tmp = path + ".tmp"
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)

def _ensure_feedback_file() -> None:
    if not os.path.exists(_FEEDBACK_CSV):
        cols = ["ts_kst","name_or_nick","contact","category","rating","message","page"]
        _atomic_save_csv(pd.DataFrame(columns=cols), _FEEDBACK_CSV)

def set_current_tab_hint(name: str) -> None:
    st.session_state["_bm_current_tab"] = name

def render_feedback_box(default_category: str = "일반 의견", page_hint: str = "") -> None:
    _ensure_feedback_file()
    categories = ["버그 제보","개선 요청","기능 아이디어","데이터 오류 신고","일반 의견"]
    try:
        default_index = categories.index(default_category)
    except ValueError:
        default_index = categories.index("일반 의견")
    with st.form("feedback_form_sidebar", clear_on_submit=True):
        name = st.text_input("이름/별명 (선택)", key="fb_name")
        contact = st.text_input("연락처(이메일/카톡ID, 선택)", key="fb_contact")
        category = st.selectbox("분류", categories, index=default_index, key="fb_cat")
        rating = st.slider("전반적 만족도", 1, 5, 4, key="fb_rating")
        msg = st.text_area("메시지", placeholder="자유롭게 적어주세요.", key="fb_msg")
        if st.form_submit_button("보내기", use_container_width=True, disabled=bool(_synthetic_profile)):
            row = {
                "ts_kst": _kst_now().strftime("%Y-%m-%d %H:%M:%S"),
                "name_or_nick": (name or "").strip(),
                "contact": (contact or "").strip(),
                "category": category,
                "rating": int(rating),
                "message": (msg or "").strip(),
                "page": (page_hint or st.session_state.get("_bm_current_tab","")).strip(),
            }
            try:
                df = pd.read_csv(_FEEDBACK_CSV)
            except Exception:
                df = pd.DataFrame(columns=list(row.keys()))
            df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
            _atomic_save_csv(df, _FEEDBACK_CSV)
            st.success("고맙습니다! 피드백이 저장되었습니다. (KST 기준)")

def render_feedback_admin() -> None:
    pwd = st.text_input("관리자 비밀번호 (기존 방식)", type="password", key="fb_admin_pwd") if not _bloodmap_admin_authenticated() else ""
    import hmac
    try:
        admin_pw = st.secrets.get("ADMIN_PASS", "")
    except Exception:
        admin_pw = ""
    if not isinstance(admin_pw, str) or not admin_pw.strip():
        admin_pw = ""
    if _bloodmap_admin_authenticated() or (admin_pw and hmac.compare_digest(pwd.encode("utf-8"), admin_pw.encode("utf-8"))):
        if os.path.exists(_FEEDBACK_CSV):
            try:
                df = pd.read_csv(_FEEDBACK_CSV)
            except Exception:
                df = pd.DataFrame(columns=["ts_kst","name_or_nick","contact","category","rating","message","page"])
            st.dataframe(df, use_container_width=True)
            st.download_button("CSV 다운로드", data=df.to_csv(index=False), file_name="feedback.csv", mime="text/csv", use_container_width=True)
        else:
            st.info("아직 피드백이 없습니다.")
    else:
        st.caption("올바른 비밀번호를 입력하면 목록이 표시됩니다." if admin_pw else "ADMIN_PASS가 설정되지 않았습니다.")

def attach_feedback_sidebar(page_hint: str = "Sidebar") -> None:
    with st.sidebar:
        with st.expander("🔐 관리자 인증"):
            _bloodmap_admin_login()
        if _bloodmap_admin_authenticated():
            with st.expander("Clinical Precision 2.0 — 배포 무결성"):
                from safety_precision import verify_release
                from pathlib import Path
                result = verify_release(Path(__file__).resolve().parent)
                st.write(result)
        st.markdown("### 💬 의견 보내기")
        set_current_tab_hint(page_hint or "Sidebar")
        render_feedback_box(default_category="일반 의견", page_hint=page_hint or "Sidebar")
        st.markdown("---")
        render_feedback_admin()

# ← 이 줄은 파일 ‘맨 아래’에 있어야 합니다.
attach_feedback_sidebar(page_hint="Home")

def _ss_setdefault(k, v):
    try:
        st.session_state.setdefault(k, v)
    except Exception:
        if k not in st.session_state:
            st.session_state[k] = v
# === mobile stability init ===
_ss_setdefault('open_feedback_expander', False)
_ss_setdefault('visited_today_counted', False)
_ss_setdefault(wkey('home_fb_counts_cache'), {'1':0,'2':0,'3':0,'4':0,'5':0})
_ss_setdefault(wkey('home_fb_log_cache'), [])
# === end mobile stability init ===


# ===== [/INLINE FEEDBACK] =====
# ---- Tab auto-select (route sync hack) ----
def _select_tab_by_label(label: str):
    try:
        import streamlit as st
        st.markdown("""
        <script>
        (function(){
          const trySelect = () => {
            const tabs = window.parent.document.querySelectorAll('button[role="tab"]');
            for (const t of tabs) {
              if ((t.innerText || '').trim().startsWith(label)) { t.click(); return true; }
            }
            return false;
          };
          if (!trySelect()) { setTimeout(trySelect, 80); setTimeout(trySelect, 200); }
        })();
        </script>
        """, unsafe_allow_html=True)
    except Exception:
        pass

_label_by_route = {
    "home": "🏠 홈",
    "peds": "👶 소아 증상",
    "vitals": "🩺 활력징후",
    "pain": "📋 통증 및 증상",
    "dx": "🧬 암 선택",
    "chemo": "💊 항암제(진단 기반)",
    "labs": "🧪 피수치 입력",
    "special": "🔬 특수검사",
    "report": "📄 보고서",
    "graph": "📊 기록/그래프",
}
_cur_route = st.session_state.get("_route")
if False and _cur_route and _cur_route in _label_by_route and _cur_route != "home":  # legacy JS auto-click disabled
    _select_tab_by_label(_label_by_route[_cur_route])
# ---- End Tab auto-select ----




# === [PATCH 2025-10-25] DEV GUARD + STUB INJECTOR ===
def _is_dev() -> bool:
    """Developer mode gate.
    Enabled if any of:
      - env BLOODMAP_DEV == "1"
      - URL query param dev in {"1","true","yes"}
      - session_state['dev_beta'] True (shown only when dev qp/env is present)
    """
    import os
    try:
        import streamlit as st
    except Exception:
        return False
    if os.environ.get("BLOODMAP_DEV", "") == "1":
        return True
    try:
        q = st.query_params.get("dev")
    except Exception:
        try:
            q = (st.experimental_get_query_params().get("dev") or [""])[0]
        except Exception:
            q = ""
    if isinstance(q, list):
        q = q[0] if q else ""
    if str(q).lower() in ("1","true","yes","y"):
        return True
    return bool(st.session_state.get("dev_beta", False))

def _dev_inject_stubs():
    """When not in dev, inject empty placeholder modules so dev imports do nothing."""
    if _is_dev():
        return
    import sys, types
    names = [
        "features", "features_dev",
        "features.dev", "features_dev.diag_panel",
        "features.dev.diag_panel",
        "features.app_legacy_stubs",
        "features.app_shell",
        "features.app_deprecator",
        "features.app_router",
    ]
    for nm in names:
        if nm not in sys.modules:
            sys.modules[nm] = types.ModuleType(nm)

try:
    _dev_inject_stubs()
except Exception:
    pass

def _maybe_render_dev_panels(st):
    if not _is_dev():
        return
    # Diagnostics/dev-only panels (safe; errors suppressed)
    try:
        from features_dev.diag_panel import render_diag_panel as _diag
        _diag(st)
    except Exception:
        pass
    try:
        from features.dev.diag_panel import render_diag_panel as _diag
        _diag(st)
    except Exception:
        pass
    try:
        from features.app_legacy_stubs import initialize as _lgstub
        _lgstub(st)
    except Exception:
        pass
    try:
        from features.app_shell import render_sidebar as _shell
        _shell(st)
    except Exception:
        pass
    try:
        from features.app_deprecator import apply_lean_mode as _lean
        _lean(st)
    except Exception:
        pass
    try:
        if st.session_state.get("_lean_mode", True):
            from features.app_router import render_modular_sections as _mod
            _mod(st, st.session_state.get("chemo_keys", []), globals().get("DRUG_DB", {}))
    except Exception:
        pass

# Developer toggle block (append-only; not inside existing 'with' blocks)
try:
    import streamlit as st
    if _is_dev():
        with st.sidebar:
            with st.expander("🔧 Developer", expanded=False):
                st.toggle("개발자 모드(베타 패널)", value=bool(st.session_state.get("dev_beta", True)), key="dev_beta")
                st.caption("※ URL에 ?dev=1 또는 환경변수 BLOODMAP_DEV=1일 때만 보입니다.")
except Exception:
    pass
# === [/PATCH] ===



# === [PATCH 2025-10-25] BETA ON/OFF MODE ===
def _beta_enabled() -> bool:
    try:
        import streamlit as st
        return bool(st.session_state.get("_beta_enabled", False))
    except Exception:
        return False

def _set_beta(val: bool) -> None:
    try:
        import streamlit as st
        st.session_state["_beta_enabled"] = bool(val)
    except Exception:
        pass

# Expander protection installed once before rendering (P0 recovery).

# Sidebar toggle (always visible)
try:
    import streamlit as st
    with st.sidebar:
        st.toggle("베타 패널 표시", value=bool(st.session_state.get("_beta_enabled", False)), key="_beta_enabled")
        st.caption("이 스위치를 끄면 제목에 'β/베타/beta'가 포함된 패널은 숨겨집니다.")
except Exception:
    pass
# === [/PATCH] ===



# === [PATCH 2025-10-25] BETA PASSWORD GUARD ===
def _beta_pass_file() -> str:
    return "/mnt/data/.beta_password"

def _beta_hash(s: str) -> str:
    try:
        import hashlib
        return hashlib.sha256((s or "").encode("utf-8")).hexdigest()
    except Exception:
        return ""

def _beta_password_is_set() -> bool:
    try:
        import os
        if os.environ.get("BETA_PASSWORD"):
            return True
        return False
    except Exception:
        return False

def _beta_password_ok() -> bool:
    try:
        import os, streamlit as st
        if not bool(st.session_state.get("_beta_enabled", False)):
            return False
        # Check env password first
        env_pw = os.environ.get("BETA_PASSWORD")
        if env_pw:
            want = _beta_hash(env_pw)
        else:
            want = ""
        typed = st.session_state.get("_beta_pwd_input") or ""
        import hmac
        if want and hmac.compare_digest(_beta_hash(typed), want):
            st.session_state["_beta_pwd_ok"] = True
            return True
        st.session_state["_beta_pwd_ok"] = False
        return False
    except Exception:
        return False

def _beta_password_sidebar():
    # Renders password UI when beta toggle is ON. Allows first-time setup if not configured.
    try:
        import os, streamlit as st
        with st.sidebar:
            if not bool(st.session_state.get("_beta_enabled", False)):
                return
            st.markdown("**🔒 베타 패널 잠금**")
            if _beta_password_is_set():
                st.text_input("비밀번호 입력", type="password", key="_beta_pwd_input")
                if _beta_password_ok():
                    st.caption("✅ 인증됨 — 베타 패널이 표시됩니다.")
                else:
                    st.caption("❗ 비밀번호가 맞아야 베타 패널이 열립니다.")
            else:
                st.caption("서버 관리자가 BETA_PASSWORD를 설정해야 베타 패널을 열 수 있습니다.")
    except Exception:
        pass

# Password enforcement is handled by the unified early guard.

# Render password UI (append-only)
try:
    _beta_password_sidebar()
except Exception:
    pass
# === [/PATCH] ===



# === [PATCH 2025-10-25] BETA DENYLIST EXTENSION ===
# Labels to always treat as beta content when beta is OFF
_BETA_LABEL_DENYLIST = {
    "ER 원페이지 PDF (소아)",
    "내보내기(소아 요약)",
}

# Denylist enforcement is handled by the unified early guard.
# === [/PATCH] ===


def _load_local_module2(mod_name: str, candidates):
    """
    Try multiple candidate paths. Return (module, used_path) or (None, None).
    Does NOT break older _load_local_module usage elsewhere.
    """
    import importlib.util, sys
    from pathlib import Path
    def _try(fp: Path):
        try:
            spec = importlib.util.spec_from_file_location(mod_name, str(fp))
            if not spec or not spec.loader:
                return None, None
            m = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = m
            spec.loader.exec_module(m)
            return m, str(fp)
        except Exception:
            return None, None
    base_candidates = []
    for c in (candidates if isinstance(candidates, (list, tuple)) else [candidates]):
        c = str(c)
        fps = []
        if c.startswith("/"):
            fps = [Path(c)]
        else:
            fps = [
                Path(__file__).parent / c,
                Path(__file__).parent / "modules" / c,
                Path("/mount/src/hoya12/bloodmap_app") / c,
                Path("/mount/src/hoya12/bloodmap_app/modules") / c,
                Path("/mnt/data") / c,
            ]
        for fp in fps:
            base_candidates.append(fp)
    for fp in base_candidates:
        if fp.exists():
            m, used = _try(fp)
            if m:
                return m, used
    return None, None


# P0-TEST-PATIENT-02: laboratory rendered before profile widgets.
