"""BloodMap Phase 1: conservative triage overlay, not a diagnostic engine.
Thresholds require clinical approval before production deployment.
"""
import math
import re

SYMPTOM_KEYS = ('hematuria','melena','hematochezia','chest_pain','dyspnea','confusion','oliguria','persistent_vomit','petechiae','thunderclap','visual_change')

def parse_lab_number(value):
    """Strict scalar: dot decimal, comma thousands; no implicit unit conversion."""
    if value is None or isinstance(value, bool):
        return None
    raw = str(value).strip()
    if not re.fullmatch(r'[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?|[+-]?\.[0-9]+(?:[eE][+-]?[0-9]+)?', raw):
        return None
    try:
        n = float(raw.replace(',', ''))
        return n if math.isfinite(n) else None
    except (ValueError, OverflowError):
        return None


def number(value):
    n = parse_lab_number(value)
    return n if n is not None and n >= 0 else None


def assess(labs, temp, symptoms, oncology=None):
    labs, symptoms = labs or {}, symptoms or {}
    a, t = number(labs.get('ANC')), number(temp)
    flags = []
    for key, reason in (
        ('confusion', '의식저하/혼돈'),
        ('seizure', '경련'),
        ('thunderclap', '갑작스러운 극심한 두통'),
        ('dyspnea', '호흡곤란'),
        ('chest_pain', '흉통'),
    ):
        if symptoms.get(key) is True:
            flags.append(reason)
    if a is not None and a < 500 and t is not None and t >= 38.0:
        flags.append('발열 + ANC<500: 발열성 호중구감소증 의심')
    if oncology is True and t is not None and t >= 38:
        flags.append('항암치료/면역저하 중 발열: 즉시 치료팀 연락 및 응급 평가')
    if symptoms.get('oliguria') is True and symptoms.get('persistent_vomit') is True:
        flags.append('소변량 급감 + 지속 구토: 중증 탈수 등 평가 필요')
    if symptoms.get('melena') is True or symptoms.get('hematochezia') is True:
        flags.append('흑색변/혈변: 위장관 출혈 평가 필요')
    if symptoms.get('visual_change') is True and symptoms.get('confusion') is True:
        flags.append('시야 이상 + 의식 변화')
    return flags

def overlay(level, reasons, contrib, labs, temp, symptoms, oncology=None):
    flags = assess(labs, temp, symptoms, oncology)
    if flags:
        return '🚨 응급', list(reasons) + ['Hard Stop: ' + f for f in flags] + ['즉시 응급실 평가; 심한 증상 또는 이동이 어려우면 119'], contrib
    if level.startswith('🟢'):
        return '🟧 평가 제한', list(reasons) + ['입력된 정보에서 고위험 신호 미검출; 미입력·미확인 정보 및 검사 시점에 따라 위험을 배제할 수 없음'], contrib
    return level, reasons, contrib


def assess_pediatric(*, fever, max_temp, anc=None, age_years=None, oncology=None,
                     persistent_vomit=False, oliguria=False, petechiae=False,
                     red_seizure=False, red_bloodstool=False, red_night=False,
                     red_dehydration=False, wheeze="없음", hives=False,
                     abd_pain=False, other_symptoms=False):
    """Conservative screening, not a validated pediatric triage score."""
    t = number(max_temp)
    age = number(age_years)
    a = number(anc)
    fever38 = fever in ("38~38.5", "38.5~39", "39 이상") or (t is not None and t >= 38)
    emergency, urgent = [], []
    for condition, reason in (
        (red_seizure, "경련/의식저하"), (red_bloodstool, "혈변/검은변"),
        (persistent_vomit and (oliguria or red_dehydration), "지속 구토와 탈수 위험"),
        (wheeze == "심함", "심한 쌕쌕거림"),
        (hives and (wheeze != "없음" or persistent_vomit), "알레르기와 호흡기/구토 증상"),
        (petechiae and fever38, "발열과 점상출혈"),
        (fever38 and (oncology is True or (a is not None and a < 500)), "항암치료/중증 호중구감소와 발열"),
        (fever38 and age is not None and age < 0.25, "생후 3개월 미만 발열 가능"),
    ):
        if condition: emergency.append(reason)
    for condition, reason in (
        (persistent_vomit, "6시간 이상 지속 구토"), (oliguria, "소변량 급감"),
        (red_dehydration, "탈수 의심"), (petechiae, "점상출혈"),
        (hives, "전신 두드러기/입술부종 가능"), (red_night, "야간 악화"),
        (wheeze != "없음", "쌕쌕거림"), (abd_pain, "복통"),
        (fever38, "38℃ 이상 발열"),
    ):
        if condition: urgent.append(reason)
    if emergency:
        return "🚨", "즉시 의료진 연락 및 응급 평가 필요", emergency + urgent
    if urgent:
        return "🟠", "오늘 중 의료진 상담·진료 필요 (악화 시 즉시 응급 평가)", urgent
    if other_symptoms or fever != "없음":
        return "🟡", "증상 관찰 및 필요 시 의료진 상담 — 안전 판정 아님", []
    return "⚪", "평가 제한: 입력된 정보만으로 안전 여부를 판단할 수 없습니다.", []


def coagulation_screen(labs, special):
    """Conservative screening only; PLT in 10^3/uL, fibrinogen mg/dL."""
    special = special or {}
    p = number((labs or {}).get('PLT'))
    i,a,f,d,pt,control,uln,lc = [number(special.get(k)) for k in ('inr','aptt','fib','dd','pt','control','uln','lactate')]
    unit = special.get('unit')
    category = special.get('category')
    dd_high = d is not None and uln is not None and uln > 0 and unit in ('FEU','DDU') and d > uln
    prolonged = (i is not None and i >= 1.5) or (a is not None and a >= 40) or (pt is not None and control is not None and control > 0 and pt-control >= 3)
    low_fib = f is not None and f < 150
    flags = []
    if p is not None and p < 50 and prolonged and (low_fib or dd_high):
        flags.append('소모성 응고장애/DIC 가능성: 혈소판 감소 + 응고시간 연장 + 추가 응고 이상; 즉시 평가 필요')
    if lc is not None and lc >= 4:
        flags.append('Lactate ≥4 mmol/L: 고위험, 즉시 응급 평가 필요')
    score = None
    if (p is not None and f is not None and pt is not None and pt > 0 and control is not None and control > 0 and d is not None and uln is not None and uln > 0 and unit in ('FEU','DDU') and category in ('none','moderate','strong') and ((d <= uln) == (category == 'none')) and special.get('context') is True):
        delta = pt-control
        score = (2 if p < 50 else 1 if p < 100 else 0) + {'none':0,'moderate':2,'strong':3}[category] + (2 if delta >= 6 else 1 if delta >= 3 else 0) + (1 if f < 100 else 0)
        if score >= 5:
            flags.append('ISTH overt DIC 참고 점수 ≥5: DIC 가능성 즉시 평가 필요')
    return flags, score
