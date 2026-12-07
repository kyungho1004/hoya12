
# alerts.py - 위험 배너/경보 모듈 (패치 방식, 삭제 금지 원칙)
from __future__ import annotations

def _safe_get(d, key, default=None):
    try:
        return (d or {}).get(key, default)
    except Exception:
        return default

def _coerce_float(x, default=None):
    from emergency_engine import number
    n = number(x)
    return default if n is None else n


def _is_recent_red_flag(care_log, minutes=30):
    import datetime as dt
    kst = dt.timezone(dt.timedelta(hours=9))
    now = dt.datetime.now(dt.timezone.utc)
    if not isinstance(care_log, (list, tuple)):
        return False
    for e in reversed(care_log):
        if not isinstance(e, dict):
            continue
        try:
            t = next((e[k] for k in ('time', 'ts', 'timestamp', 'ts_kst') if e.get(k) is not None), None)
            if isinstance(t, (int, float)) and not isinstance(t, bool):
                stamp = dt.datetime.fromtimestamp(t, dt.timezone.utc)
            elif isinstance(t, str):
                stamp = dt.datetime.fromisoformat(t.replace('Z', '+00:00'))
            elif isinstance(t, dt.datetime):
                stamp = t
            else:
                continue
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=kst)
            if 0 <= (now - stamp).total_seconds() <= minutes * 60:
                if any(k in str(e).lower() for k in ('🚨', '고열', '응급', 'shock', 'seizure', '경련', '호흡곤란')):
                    return True
        except (ValueError, TypeError, OverflowError, OSError):
            continue
    return False


def _calc_banners(labs):
    # labs dict에서 최소한의 응급 기준만 확인 (Na, K, Ca, ANC, CRP 등)
    # 상세 임계치는 앱 기존 규칙에 위임. 여기서는 보수적 경고만 띄움.
    flags = []
    na = _coerce_float(_safe_get(labs, "Na"))
    k  = _coerce_float(_safe_get(labs, "K"))
    ca = _coerce_float(_safe_get(labs, "Ca_corr") or _safe_get(labs, "Ca"))
    anc = _coerce_float(_safe_get(labs, "ANC"))
    crp = _coerce_float(_safe_get(labs, "CRP"))
    temp = _coerce_float(_safe_get(labs, "Temp"))

    if anc is not None and anc < 500:
        flags.append(("🚨 호중구감소(ANC<500)", "감염 위험이 매우 높습니다. 38.0℃ 이상이면 즉시 병원 연락."))
    if temp is not None and temp >= 38.5:
        flags.append(("🚨 고열", "항암치료 중이면 즉시 치료팀 연락. 해열제로 평가를 지연하지 마세요."))
    if na is not None and (na < 125 or na > 155):
        flags.append(("🚨 나트륨 이상", "신경학적 증상 위험. 수분/이뇨/투석 여부 점검 필요. 자가 교정 금지."))
    if k is not None and (k < 2.8 or k >= 6.0):
        flags.append(("🚨 칼륨 이상", "심장 부정맥 위험. 즉시 응급 평가 및 심전도 확인; 자가 교정 금지."))
    if ca is not None and (ca <= 7.0 or ca >= 12.5):
        flags.append(("🚨 칼슘 이상", "신경/근육 증상 위험. 즉시 응급 평가 및 재검; 자가 교정 금지."))
    if crp is not None and crp >= 10:
        flags.append(("⚠️ 염증 상승(CRP)", "임상 증상 동반 시 감염 평가 고려."))

    return flags

def render_risk_banner(st, labs=None, care_log=None, now_kst=None):
    """앱 어디서든 호출 가능한 위험 배너.
    - 인자 없으면 session_state에서 best-effort로 가져와서 표시만 함.
    - 앱 기존 규칙과 충돌하지 않도록, '표시만' 추가 (삭제/대체 없음).
    """
    try:
        ss = st.session_state
        if labs is None:
            labs = ss.get("latest_labs") or ss.get("labs") or {}
        if care_log is None:
            care_log = ss.get("care_log") or []
        flags = _calc_banners(labs)
        recent = _is_recent_red_flag(care_log, minutes=30)
        if recent:
            st.error("🚨 최근 30분 내 응급성 기록이 감지되었습니다. 지금 상태를 다시 확인해 주세요.")
        for title, msg in flags:
            if title.startswith("🚨"):
                st.error(f"**{title}** · {msg}")
            else:
                st.warning(f"**{title}** · {msg}")
    except Exception:
        # 표시 실패는 조용히 무시 (앱 유지)
        st.warning("위험 배너 평가 실패: 의료진에게 상태를 확인하세요.")
