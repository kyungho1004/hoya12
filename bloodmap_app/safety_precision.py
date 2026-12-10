"""2.0 phase 1: bounded session evidence and release integrity, no clinical inference."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json


def capture_episode(record, severity, labs, reasons):
    episodes = list(record.get('episodes', []))
    snapshot = {'severity': severity, 'labs': {k:v for k,v in labs.items() if v is not None},
                'reasons': list(dict.fromkeys(reasons))[:100], 'specimen_time': None}
    if episodes and all(episodes[-1].get(k) == v for k,v in snapshot.items()):
        return
    snapshot['evaluated_at'] = datetime.now(timezone.utc).isoformat()
    episodes.append(snapshot)
    record['episodes'] = episodes[-30:]


def verify_release(root):
    root = Path(root)
    result = {'release': 'Clinical Precision 2.0 / phase 2', 'ok': False, 'modules': {}}
    try:
        manifest = json.loads((root / 'clinical_release.json').read_text(encoding='utf-8'))
        required = {'app.py','clinical_integration.py','special_tests.py','emergency_engine.py','bloodmap_vital_p0.py','renal_guard.py','safety_precision.py','patient_summary.py','lab_trend.py'}
        if manifest.get('release') != result['release'] or set(manifest['sha256']) != required:
            raise ValueError('manifest inventory')
        for name, expected in manifest['sha256'].items():
            actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
            result['modules'][name] = {'match': actual == expected, 'sha256': actual}
        result['ok'] = all(x['match'] for x in result['modules'].values())
    except (OSError, ValueError, TypeError, KeyError):
        result['error'] = 'manifest or module unavailable/invalid'
    return result


def action_priority(level, reasons):
    """Presentation only: preserve raw evidence and all conditional safety advice."""
    from clinical_integration import severity_of
    n = severity_of(level)
    out = []
    if n >= 2:
        out.append('최종 행동 지침: ' + ('즉시 119 또는 의료기관 내 응급/소생 평가' if n == 3 else '즉시 의료진 연락 및 응급 평가; 심한 증상 또는 이동 곤란 시 119'))
    for r in reasons:
        if n >= 2 and not r.startswith('이전 평가 기록'):
            # Only known unconditional lower-priority phrases; retain clinical facts.
            r = r.replace('오늘 중 치료팀 상담·재평가', '최종 응급 행동 지침에 따라 평가')
            r = r.replace('치료팀에 신속히 문의', '최종 응급 행동 지침에 따라 의료진 문의')
            r = r.replace('치료팀에 신속히 연락하여 재검', '최종 응급 행동 지침에 따라 의료진 연락 및 재검')
        if r not in out: out.append(r)
    return out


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
