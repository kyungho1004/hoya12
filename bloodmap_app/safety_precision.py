"""2.0 phase 1: bounded session evidence and release integrity, no clinical inference."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json


def capture_episode(record, severity, labs, reasons, *, vitals=None):
    episodes = list(record.get('episodes', []))
    snapshot = {'severity': severity, 'labs': {k:v for k,v in labs.items() if v is not None},
                'reasons': list(dict.fromkeys(reasons))[:100], 'specimen_time': None}
    if vitals is not None:
        snapshot['vitals'] = dict(vitals)
    if episodes and all(episodes[-1].get(k) == v for k,v in snapshot.items()):
        return
    snapshot['evaluated_at'] = datetime.now(timezone.utc).isoformat()
    episodes.append(snapshot)
    record['episodes'] = episodes[-30:]


def verify_release(root):
    root = Path(root)
    result = {'release': 'RC16', 'ok': False, 'modules': {}}
    try:
        manifest = json.loads((root / 'clinical_release.json').read_text(encoding='utf-8'))
        required = {'app.py','clinical_integration.py','special_tests.py','emergency_engine.py','bloodmap_vital_p0.py','renal_guard.py','safety_precision.py','patient_summary.py','lab_trend.py','data_integrity_guard.py'}
        if manifest.get('release') != result['release'] or set(manifest['sha256']) != required:
            raise ValueError('manifest inventory')
        for name, expected in manifest['sha256'].items():
            actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
            result['modules'][name] = {'match': actual == expected, 'sha256': actual}
        result['ok'] = all(x['match'] for x in result['modules'].values())
    except (OSError, ValueError, TypeError, KeyError):
        result['error'] = 'manifest or module unavailable/invalid'
    return result


LOCATION_OPTIONS = ('미확인', '자택·병원 외부', '의료기관 내부')


def location_action(level, location=None, *, oncology=None):
    from clinical_integration import severity_of
    n = int(level) if type(level) is int and 0 <= level <= 3 else severity_of(level)
    inside = location == LOCATION_OPTIONS[2]
    outside = location == LOCATION_OPTIONS[1]
    if n == 3:
        return ('즉시 의료진을 호출하세요. 응급·소생 평가가 필요합니다.' if inside else
                '즉시 119에 신고하세요. 직접 운전하지 마세요.' if outside else
                '병원 밖이면 즉시 119 신고(직접 운전 금지), 병원 안이면 즉시 의료진 호출 및 응급·소생 평가.')
    if n == 2:
        return ('즉시 담당 의료진에게 알리고 응급 평가를 받으세요.' if inside else
                '지금 바로 응급실로 가세요. 증상이 심하거나 안전한 이동이 어렵다면 119에 신고하세요.' if outside else
                '병원 밖이면 지금 바로 응급실로 가세요. 증상이 심하거나 안전한 이동이 어렵다면 119 신고. 병원 안이면 즉시 의료진에게 알리세요.')
    if n == 1:
        return ('담당 의료진에게 알리고 재평가를 받으세요.' if inside else
                ('치료팀에 상담하고 재평가를 받으세요.' if oncology is True else '가까운 병·의원에 상담하고 재평가를 받으세요.') + ' 증상이 심해지면 즉시 응급 평가를 받으세요.')
    return '입력 정보만으로 안전을 보장할 수 없습니다. 기존 진료 계획을 따르고 새 증상이 있으면 의료진에게 알리세요.'


def pain_action_context(state, wkey):
    from emergency_engine import number
    score = number(state.get(wkey("sym_pain_score")))
    if score not in range(1, 11):
        return None
    return tuple(state.get(wkey("pain_history_" + k)) for k in ("location", "worse", "duration", "trend", "pattern"))


def _pain_advice(pain, location, oncology, urgent):
    site, trigger, duration, trend, pattern = pain
    inside = location == LOCATION_OPTIONS[2]
    today = (duration in ("계속 지속", "1시간 이상") or trend == "악화"
             or pattern == "계속 아픔" or trigger == "호흡·기침")
    when = "신속히 " if urgent else "오늘 중 " if today else ""
    if inside:
        return "담당 의료진에게 지금 통증을 알리고 대면 평가를 받으세요. 통증이 심해지거나 숨이 차거나 식은땀이 나면 즉시 의료진을 호출하세요."
    advice = when + ("치료팀에 연락해 대면 진료를 받으세요." if oncology else "가까운 병·의원에서 대면 진료를 받으세요.")
    signs = ["통증이 갑자기 심해지거나", "새로 숨이 차거나", "식은땀과 창백함이 함께 나타나면"]
    advice += " " + " ".join(signs) + " 즉시 응급실에서 평가받으세요."
    if trigger == "호흡·기침":
        advice += " 기침할 때 피가 나오면 즉시 진료를 받으세요."
    if site == "등·허리":
        advice += " 다리에 새로 힘이 빠지거나 소변·대변 조절이 어려워지면 즉시 응급실로 가세요."
    elif site == "복부":
        advice += " 혈변이 나오거나 배가 딱딱하게 굳으면 즉시 응급실로 가세요."
    return advice + " 심한 호흡곤란, 실신, 의식 변화 또는 식은땀을 동반한 흉통이 있으면 즉시 119에 신고하세요."


def action_priority(level, reasons, location=None, *, show_low=False, oncology=None, pain=None):
    """Presentation only: preserve raw evidence and all conditional safety advice."""
    from clinical_integration import severity_of
    n = int(level) if type(level) is int and 0 <= level <= 3 else severity_of(level)
    # A retained lock is an independent minimum action floor. Legacy locks
    # use 2/3; rendered locks use 4/5. Historical notes are not active locks.
    import re
    for reason in reasons:
        match = re.match(r'Safety Lock: LEVEL ([2345])\b', reason)
        if str(reason).startswith(('Safety Lock: 1등급', 'Safety Lock: 2등급')):
            n = max(n, 3 if reason.startswith('Safety Lock: 1등급') else 2)
        if str(reason).startswith("Safety Lock: 3등급(응급실)"):
            n = max(n,2)
        if match:
            n = max(n, 3 if match.group(1) in ('3', '5') else 2)
    out = []
    if n >= 2 or (show_low and n == 1):
        out.append('최종 행동 지침: ' + location_action(n, location, oncology=oncology))
    if n == 1 and show_low and any(r.startswith(('병력·증상 통합:', '가중치 상승:')) for r in reasons):
        out[0] = '최종 행동 지침: 신속히 대면 진찰을 받으세요. 증상이 악화되거나 실신·심한 호흡곤란이 생기면 즉시 응급 평가를 받으세요.' if location != LOCATION_OPTIONS[2] else '최종 행동 지침: 담당 의료진에게 신속히 알리고 대면 평가를 받으세요.'
    if n == 1 and show_low and pain:
        out[0] = '최종 행동 지침: ' + _pain_advice(pain, location, oncology, display_triage(n, reasons).startswith('3등급'))
    for r in reasons:
        if n==1 and show_low and pain and r=="통증 안전 경보: 지속되는 통증: 오늘 중 치료팀 상담·재평가":
            r="통증 안전 경보: 통증이 지속되어 재평가가 필요합니다."
        if n == 1 and show_low and pain and r.startswith('통증 감별 안내:'):
            r = r.removesuffix(' — 오늘 중 대면 진료 권고')
        if n == 1 and show_low and pain and r == '통증 안전 경보: 지속 또는 악화되는 통증: 오늘 중 치료팀 상담·재평가':
            r = '통증 안전 경보: 통증이 지속되거나 악화되어 재평가가 필요합니다.'
        if r.startswith('최종 행동 지침:'):
            continue
        if n >= 2 and r in (
            '즉시 의료진 연락 및 응급 평가; 심한 증상 또는 이동 곤란 시 119',
            '즉시 의료진 연락 및 응급 평가',
            '생명 위협 가능: 병원 밖에서는 즉시 119 신고. 의료기관에서는 즉시 응급/소생 평가.',
        ):
            continue
        if n >= 2 and r == '생명 위협 가능: 즉시 119 또는 의료기관 내 응급/소생 평가. ICU/PICU 협진 고려.':
            r = '신속한 응급 평가 필요; 중환자실 입실 여부는 담당 의료진이 별도로 판단합니다.'
        if n >= 2 and r.startswith('생명 위협 가능: 병원 밖에서는 즉시 119 신고. 검사 입력을 기다리지 마세요.'):
            r = '검사 입력으로 응급 평가를 지연하지 마세요. 중환자실 입실 여부는 별도 임상 판단입니다.'
        if n >= 2 and location == LOCATION_OPTIONS[2] and not r.startswith('이전 평가 기록'):
            r = r.replace('즉시 119 및 소생 평가', '즉시 의료진 호출 및 소생 평가').replace('즉시 119 또는 의료기관 내 응급 평가', '즉시 의료진 호출 및 응급 평가').replace('즉시 119 및 응급 평가', '즉시 의료진 호출 및 응급 평가').replace('즉시 119', '즉시 의료진 호출').replace('및 119 필요', '및 의료진 호출 필요')
        if n >= 2 and not r.startswith('이전 평가 기록'):
            # Only known unconditional lower-priority phrases; retain clinical facts.
            r = r.removesuffix(' — 오늘 중 대면 진료 권고') if r.startswith('통증 감별 안내:') else r
            r = r.replace('오늘 중 치료팀 상담·재평가', '최종 응급 행동 지침에 따라 평가')
            r = r.replace('치료팀에 신속히 문의', '최종 응급 행동 지침에 따라 의료진 문의')
            r = r.replace('치료팀에 신속히 연락하여 재검', '최종 응급 행동 지침에 따라 의료진 연락 및 재검')
        if r.startswith('Safety Lock: LEVEL '):
            r = re.sub(r'^Safety Lock: LEVEL ([2345])\b', lambda m: 'Safety Lock: ' + ('1등급' if m.group(1) in ('3','5') else '2등급'), r)
        if r not in out: out.append(r)
    return sorted(out, key=reason_priority) if n >= 2 else out


def reason_priority(reason):
    """Conservative display categories, not clinical severity scores. Unknown text stays visible."""
    if reason.startswith("최종 행동 지침:"): return 0
    if reason.startswith("이전 평가 기록"): return 5
    if reason.startswith(("현재 독립 평가:", "Safety Lock:")): return 3
    if reason.startswith(("CRP: 원본 수치", "CRP 입력 오류", "핵심 검사 미평가", "미평가/미확인:", "ISTH DIC 점수 미평가", "혈액 응고 상태를 평가하려면", "AKI 미평가", "iCa 미평가", "통증 정도 미평가", "통증 상세 문진 미확인")): return 4
    if reason.startswith(("SpO₂ <90%:", "산소 공급 중에도 SpO₂", "연령별 수축기 저혈압:", "의식 저하:", "맥박/호흡 0 입력:", "말초 관류 저하 조합:", "호흡곤란과 저산소혈증 동반", "FN·DIC·AKI 동반:", "고 Lactate와 동반 위험 소견:")): return 1
    return 2


def symptom_summary(selected, score, location):
    from emergency_engine import number
    result = list(dict.fromkeys(selected))
    n = number(score)
    if n is not None and 0 < n <= 10 and n == int(n):
        label = {'복부':'복통', '가슴':'흉통', '머리':'두통', '목':'목 통증', '등·허리':'등·허리 통증', '팔·다리':'팔·다리 통증', '전신':'전신 통증'}.get(location)
        if label and label not in result: result.append(label + ' (통증 문진)')
    return ', '.join(result) or '선택된 증상 없음 (미확인 포함)'


def crp_held_text(raw, unit):
    from emergency_engine import number
    from data_integrity_guard import normalize_crp
    n = number(raw)
    if n is not None and normalize_crp(raw, unit)[0] is None and unit not in ('mg/L','mg/dL'):
        # Numeric-only representation avoids injecting arbitrary text into exports.
        return f'원본 수치 {n:g} (단위 미확인) — 해석 보류; 임상 판정 제외'
    return None


def calcium_held_text(raw, unit, analyte):
    from data_integrity_guard import calcium_normalize
    from emergency_engine import number
    result = calcium_normalize(raw, unit, analyte=analyte)
    if result['status'] == 'HOLD_UNIT':
        return f"원본 수치 {number(raw):g} (단위 미확인) — 해석 보류; 임상 판정 제외"
    return None


def oncology_action_context(state, wkey):
    # Wording only; absent diagnosis does not establish absence of cancer.
    from clinical_integration import immune_history
    return bool(state.get("chemo_keys") or state.get("onco_disease") or immune_history(state,wkey)[0])


def independent_reason(reasons, current):
    return [r for r in reasons if not r.startswith("현재 독립 평가:")] + [f"현재 독립 평가: {display_triage(current, [r for r in reasons if not r.startswith('Safety Lock:')])} (기존 잠금 적용 전)"]


def display_triage(level, reasons=()):
    """RC16 presentation mapping; legacy clinical floors and lock storage unchanged."""
    from clinical_integration import severity_of
    n = level if type(level) is int and 0 <= level <= 3 else severity_of(level)
    import re
    for reason in reasons:
        match = re.match(r'Safety Lock: LEVEL ([2345])\b', str(reason))
        if str(reason).startswith(('Safety Lock: 1등급', 'Safety Lock: 2등급')):
            n = max(n, 3 if reason.startswith('Safety Lock: 1등급') else 2)
        if str(reason).startswith("Safety Lock: 3등급(응급실)"):
            n = max(n,2)
        if match:
            n = max(n, 3 if match.group(1) in ('3', '5') else 2)
    urgent_review = any(str(r).startswith(('병력·증상 통합:', '가중치 상승:')) for r in reasons)
    if n == 0: return '5등급 — 평가 제한 / 안전 보장 아님'
    if n == 1: return '3등급 — 신속 평가' if urgent_review else '4등급 — 주의 및 재평가'
    if n == 2:
        from clinical_integration import ED_REVIEW
        locks=[str(x) for x in reasons if str(x).startswith("Safety Lock:")]
        if (not locks and ED_REVIEW in reasons) or (locks and all(x.startswith("Safety Lock: 3등급(응급실)") for x in locks)):
            return "3등급 — 지금 응급실 평가"
        return '2등급 — 응급 평가' 
    return '1등급 — 즉각 응급 평가'
