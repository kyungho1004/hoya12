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
