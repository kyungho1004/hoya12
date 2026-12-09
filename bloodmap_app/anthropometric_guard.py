"""Conservative input plausibility screen, NOT growth percentiles or diagnostic cutoffs.
Bounds are provisional engineering safeguards; extreme true measurements need clinician review.
"""
from emergency_engine import number

# age upper bound (years), broad height cm and weight kg screening bands.
BANDS = ((1/12, 25, 65, .2, 7), (.5, 35, 85, .5, 13),
         (1, 45, 100, 2, 18), (3, 55, 115, 3, 22),
         (5, 65, 135, 5, 40), (10, 80, 175, 8, 90),
         (15, 95, 205, 12, 150), (18, 110, 230, 15, 250),
         (121, 100, 270, 20, 500))

def screen(p, age):
    age = number(age) if p.get('age_confirm') else None
    valid = {k: number(p.get(k)) for k in ('weight','height','baseline_weight')}
    notes = []
    def hold(k, why):
        notes.append(f'신체정보 입력 확인 필요: {k}={p.get(k)!s} — {why}; 관련 계산 보류')
        valid[k] = None
    for k, lo, hi in (('weight', .2, 500), ('height', 20, 270), ('baseline_weight', .2, 500)):
        raw = p.get(k)
        if raw is not None and str(raw).strip() and (valid[k] is None or not lo <= valid[k] <= hi):
            hold(k, '단위 또는 실측값 확인')
    if age is None or not 0 <= age <= 120:
        for k in ('weight','height','baseline_weight'):
            if valid[k] is not None: hold(k, '연령 미확인')
    else:
        _, hl, hh, wl, wh = next(b for b in BANDS if age < b[0])
        if valid['height'] is not None and not hl <= valid['height'] <= hh:
            hold('height', '연령 대비 극단적 신장 선별')
        for k in ('weight','baseline_weight'):
            if valid[k] is not None and not wl <= valid[k] <= wh:
                hold(k, '연령 대비 극단적 체중 선별')
        w,h = valid['weight'],valid['height']
        if w is not None and h is not None:
            bmi = w/(h/100)**2
            # Engineering review trigger, not WHO BMI-for-age or infant BMI diagnosis.
            lo,hi = (8,25) if age < 5 else (8,45) if age < 18 else (8,100)
            if not lo <= bmi <= hi:
                hold('weight', '신장/체중 조합 재확인 필요')
                hold('height', '신장/체중 조합 재확인 필요')
    return valid, notes
