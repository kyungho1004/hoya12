"""Read-only numerical trends; no clinical severity or treatment inference."""
from datetime import datetime, timezone, timedelta
from math import isfinite
import re

METRICS = {'WBC','Hb','PLT','ANC','CRP','Na','K','Ca','P','Cr','BUN','AST','ALT','Glu','Alb','TP','TB','UA','LDH','iCa','Mg','Cl','HCO3','weight_kg','eGFR','urine_ml_kg_h'}
KST = timezone(timedelta(hours=9))

def number(value):
    if isinstance(value, bool): return None
    s = str(value).strip()
    if not re.fullmatch(r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?', s): return None
    try: n = float(s.replace(',', ''))
    except (ValueError, OverflowError): return None
    return n if isfinite(n) and n >= 0 else None

def timestamp(value):
    try:
        t = datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return (t if t.tzinfo else t.replace(tzinfo=KST)).astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError): return None

def analyze(rows, metric, time_col):
    if metric not in METRICS: return None
    points = {}; rejected = 0; conflicts = set()
    for row in rows:
        t = timestamp(row.get(time_col)); v = number(row.get(metric))
        if t is None or v is None:
            rejected += 1; continue
        if t in points and points[t] != v: conflicts.add(t)
        points[t] = v
    # Conflicting same-time values make the latest pair ambiguous: withhold.
    if conflicts or len(points) < 2: return None
    ordered = sorted(points.items()); (a,x),(b,y) = ordered[-2:]
    hours = (b-a).total_seconds()/3600
    delta = y-x
    pct = None if x == 0 else delta/x*100
    rate = delta/hours
    if not all(isfinite(z) for z in (delta,rate,rate*24)) or (pct is not None and not isfinite(pct)): return None
    last = [v for _,v in ordered[-3:]]
    direction = '상승' if y>x else '하락' if y<x else '변화 없음'
    if len(last)==3 and last[0]<last[1]<last[2]: direction='연속 상승 (최근 3회)'
    if len(last)==3 and last[0]>last[1]>last[2]: direction='연속 하락 (최근 3회)'
    return dict(previous=x,current=y,delta=delta,pct=pct,hours=hours,per_hour=rate,per_day=rate*24,direction=direction,count=len(points),rejected=rejected,previous_time=a.astimezone(KST).isoformat(),current_time=b.astimezone(KST).isoformat())

def render_trends(st, df, picks, time_col, mode, wkey):
    with st.expander('📈 검사 수치 추세 분석', expanded=False):
        st.caption('기록 시각 기준 변화량입니다. 실제 채혈 시각과 다를 수 있으며, 상승·하락은 악화·회복 판정이 아닙니다. 응급 경보와 별개입니다.')
        if time_col not in df.columns or not str(df[time_col].dtype).startswith('datetime64'):
            st.info('유효한 검사 기록 시각이 필요합니다.'); return
        if not st.checkbox('동일 환자·동일 검사 단위이며 기록 시각을 확인했습니다.',key=wkey('trend_confirm_'+mode)):
            return
        rows=df.to_dict('records'); results=[]
        for metric in picks:
            if metric not in METRICS: continue
            r=analyze(rows,metric,time_col)
            if r is None:
                st.caption(f'{metric}: 유효한 서로 다른 시각의 기록 2개 이상 필요 (동일 시각 값 충돌 시 보류).'); continue
            results.append({'항목':metric,'이전':r['previous'],'최근':r['current'],'증감량':r['delta'],'증감률 (%)':r['pct'],'간격 (시간)':r['hours'],'시간당 변화':r['per_hour'],'24시간 환산 변화':r['per_day'],'방향':r['direction'],'유효 시점':r['count'],'제외 행':r['rejected'],'이전 시각':r['previous_time'],'최근 시각':r['current_time']})
        if results: st.dataframe(results)
        else: st.info('분석 가능한 선택 항목이 없습니다.')
        st.caption('24시간 환산은 관측 구간의 평균 변화율이며 미래 예측이 아닙니다. 이전 값이 0이면 증감률을 표시하지 않습니다. 누락·비정상 형식은 제외합니다.')
