"""Read-only record comparisons; never feeds emergency decisions."""
import math
import pandas as pd


def compare_records(df, picks, time_col):
    if time_col not in df or pd.api.types.is_numeric_dtype(df[time_col]):
        return []
    times = pd.to_datetime(df[time_col], errors='coerce', utc=True)
    rows = []
    for name in picks:
        if name not in df or name == time_col:
            continue
        values = pd.to_numeric(df[name], errors='coerce')
        data = pd.DataFrame({'time': times, 'value': values}).dropna()
        data = data[data.value.map(lambda x: math.isfinite(x) and x >= 0)]
        # Ambiguous duplicate timestamps must not determine a direction.
        data = data[~data.time.duplicated(keep=False)].sort_values('time')
        if len(data) < 2:
            continue
        a, b = data.iloc[-2], data.iloc[-1]
        rows.append({'검사': name, '이전 기록': float(a.value), '최근 기록': float(b.value),
                     '변화량': round(float(b.value-a.value), 8),
                     '기록 간격(시간)': round((b.time-a.time).total_seconds()/3600, 2)})
    return rows


def render_trends(st, df, picks, time_col, mode, wkey):
    st.markdown('#### 최근 두 기록 비교')
    st.caption('기록 시각은 채혈 시각과 다를 수 있습니다. 변화 방향은 호전·악화를 뜻하지 않습니다.')
    if mode != '세션 기록':
        if not st.checkbox('CSV의 검사 단위와 검체가 서로 비교 가능한지 확인했습니다.', key=wkey('trend_csv_confirm_v1')):
            st.info('비교 조건 확인 전에는 변화량을 표시하지 않습니다.')
            return
    rows = compare_records(df, picks, time_col)
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.info('비교 가능한 서로 다른 시각의 기록이 두 개 이상 필요합니다.')


# Legacy QA/API compatibility. Read-only; no emergency decisions.
import re
from datetime import datetime, timezone

_TREND_FIELDS = frozenset("WBC Hb PLT ANC CRP Na K Ca Cr AST ALT Alb Glu P T.P UA LDH iCa Mg Cl HCO3 BUN TB DB GGT ALP".split())

def number(value):
    if isinstance(value, bool) or type(value).__name__ == 'bool_':
        return None
    if isinstance(value, str):
        value = value.strip()
        if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|\.[0-9]+', value):
            return None
        value = value.replace(',', '')
    try:
        n = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return n if math.isfinite(n) and n >= 0 else None


def analyze(records, field, time_col='ts'):
    if field not in _TREND_FIELDS:
        return None
    points = {}
    for row in records:
        v = number(row.get(field))
        raw = row.get(time_col)
        if v is None or not isinstance(raw, (str, datetime)):
            continue
        try:
            t = datetime.fromisoformat(raw.replace('Z', '+00:00')) if isinstance(raw, str) else raw
            # Unknown timezone cannot safely be compared with a known one.
            if t.tzinfo is None or t.utcoffset() is None:
                return None
            t = t.astimezone(timezone.utc)
        except (ValueError, TypeError, OverflowError):
            continue
        if t in points and points[t] != v:
            return None
        points[t] = v
    ordered = sorted(points.items())
    if len(ordered) < 2:
        return None
    (ta, a), (tb, b) = ordered[-2:]
    delta = b - a
    days = (tb-ta).total_seconds()/86400
    pct = delta/a*100 if a else None
    per_day = delta/days
    if not math.isfinite(per_day) or (pct is not None and not math.isfinite(pct)):
        return None
    direction = '상승' if delta > 0 else '감소' if delta < 0 else '변화 없음'
    if len(ordered) >= 3:
        c = ordered[-3][1]
        if c < a < b:
            direction = '연속 상승 (최근 3회)'
        elif c > a > b:
            direction = '연속 감소 (최근 3회)'
    return {'direction': direction, 'delta': delta, 'pct': pct,
            'per_day': per_day, 'count': len(ordered), 'previous': a,
            'latest': b, 'days': days}
