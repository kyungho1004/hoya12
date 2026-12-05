"""BloodMap Phase 1: conservative triage overlay, not a diagnostic engine.
Thresholds require clinical approval before production deployment.
"""
import math

SYMPTOM_KEYS = ('hematuria','melena','hematochezia','chest_pain','dyspnea','confusion','oliguria','persistent_vomit','petechiae','thunderclap','visual_change')

def number(value):
    try:
        if isinstance(value, bool):
            return None
        n = float(str(value).strip().replace(',', '.'))
        return n if math.isfinite(n) and n >= 0 else None
    except (ValueError, TypeError):
        return None

def assess(labs, temp, symptoms):
    labs, symptoms = labs or {}, symptoms or {}
    a, t = number(labs.get('ANC')), number(temp)
    flags = []
    for key, reason in (
        ('confusion', '의식저하/혼돈'),
        ('thunderclap', '갑작스러운 극심한 두통'),
        ('dyspnea', '호흡곤란'),
        ('chest_pain', '흉통'),
    ):
        if symptoms.get(key) is True:
            flags.append(reason)
    if a is not None and a < 500 and t is not None and t >= 38.0:
        flags.append('발열 + ANC<500: 발열성 호중구감소증 의심')
    if symptoms.get('oliguria') is True and symptoms.get('persistent_vomit') is True:
        flags.append('소변량 급감 + 지속 구토: 중증 탈수 등 평가 필요')
    if symptoms.get('melena') is True or symptoms.get('hematochezia') is True:
        flags.append('흑색변/혈변: 위장관 출혈 평가 필요')
    if symptoms.get('visual_change') is True and symptoms.get('confusion') is True:
        flags.append('시야 이상 + 의식 변화')
    return flags

def overlay(level, reasons, contrib, labs, temp, symptoms):
    flags = assess(labs, temp, symptoms)
    if flags:
        return '🚨 응급', list(reasons) + ['Hard Stop: ' + f for f in flags] + ['즉시 응급실 평가; 심한 증상 또는 이동이 어려우면 119'], contrib
    if level.startswith('🟢'):
        return '🟧 평가 제한', list(reasons) + ['입력된 정보에서 고위험 신호 미검출; 미입력·미확인 정보 및 검사 시점에 따라 위험을 배제할 수 없음'], contrib
    return level, reasons, contrib
