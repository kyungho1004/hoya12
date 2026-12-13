"""P0 conservative integration; no new diagnostic thresholds or treatment orders."""
import re

TRIAGE_RUNTIME_REVISION = "RC8"

LABELS = ('⚪ LEVEL 0 — 평가 제한 / 안전 보장 아님', '🟧 LEVEL 1 — 주의 및 재평가', '🚨 LEVEL 2 — 응급', '🚨 LEVEL 3 — 중환자 고위험')

def severity_of(level):
    m = re.search(r'LEVEL\s+([0-3])\b', str(level))
    if m: return int(m.group(1))
    if str(level).startswith('🚨'): return 2
    if str(level).startswith('🟧') and '평가 제한' not in level: return 1
    return 0

def renal_risk_screen(labs, age, symptoms):
    """Conservative app screening, not KDIGO staging or a validated triage rule."""
    from emergency_engine import number
    cr, bun, age = (number(labs.get('Cr')), number(labs.get('BUN')), number(age))
    # Existing app reference upper limits; broad pediatric range is not age-specific.
    upper = 0.8 if age is not None and 1 <= age < 18 else 1.2
    severity, notes = 0, []
    if cr is not None and age is not None and 10 <= age < 18 and cr < .3:
        severity = 1
        notes.append('소아 Cr 낮은 값: 연령·근육량·단위 및 검사실 기준 확인; 신기능 정상 확정 아님')
    if cr is not None and cr > 0 and cr >= 2 * upper:
        severity = 2
        notes.append('현저한 Cr 상승(mg/dL 기준): 기저값 없이도 즉시 의료진 평가 필요; AKI 병기 확정 아님')
    elif cr is not None and cr > upper:
        severity = 1
        notes.append('Cr 상승 가능: 연령별 검사실 참고범위 및 단위 확인, 의료진 상담')
    if bun is not None and bun >= 60:
        severity = max(severity, 1)
        notes.append('BUN 현저 상승(mg/dL 기준): 원인 및 신기능 확인 필요')
        if cr is not None and cr > upper:
            severity = 2
    if symptoms.get('oliguria') is True:
        severity = max(severity, 2)
        notes.append('소변량 급감: 즉시 의료진 평가; 정확한 측정량 없이 AKI 병기 확정 불가')
    return severity, notes

def glucose_risk_screen(labs, symptoms, avpu=None):
    """Conservative low-glucose screen in mg/dL, not a diagnosis."""
    from emergency_engine import number
    raw = labs.get('Glu')
    if raw is None or str(raw).strip() == '':
        return 0, []
    glucose = number(raw)
    if glucose is None:
        return 1, ['혈당 입력 오류: mg/dL 단위 및 수치 확인; 임상 판정 제외']
    if glucose >= 250:
        return 2, [f'고혈당 경보: Glu {glucose:g} mg/dL — 즉시 의료진 평가; 케톤·혈액가스·전해질·탈수 확인. DKA/HHS 확진 아님; 인슐린 임의 증량 금지.']
    if glucose > 140:
        return 1, [f'고혈당 주의: Glu {glucose:g} mg/dL — 식사 시점 및 검사실 기준 확인, 치료팀 상담.']
    if glucose >= 70:
        return 0, []
    notes = [f'저혈당 경보: Glu {glucose:g} mg/dL (<70); 즉시 대응 및 의료진 평가 필요']
    if glucose < 54:
        notes.append('임상적으로 중요한 저혈당 (<54 mg/dL): 긴급 평가 필요')
    if avpu in ('V', 'P', 'U') or symptoms.get('confusion') or symptoms.get('seizure') or symptoms.get('swallowing_difficulty'):
        notes.append('저혈당과 의식저하/경련/삼킴 장애 동반: 즉시 119 및 소생 평가; 음식·음료를 입으로 주지 마세요.')
        return 3, notes
    notes.append('완전히 깨어 있고 안전하게 삼킬 수 있을 때만 기존 저혈당 대응 지침에 따라 빠르게 흡수되는 당을 섭취하고 15분 후 재측정하세요. 영유아는 의료진 지침을 우선하세요. 의식 또는 삼킴 상태가 불확실하면 경구 섭취 금지; 응급 도움을 요청하세요.')
    return 2, notes

def tls_risk_screen(labs, age, aki=None, same_day=False):
    """Pattern screen only; not Cairo-Bishop diagnosis. K mmol/L, P/Ca mg/dL."""
    from emergency_engine import number
    k,p,ca = (number(labs.get(x)) for x in ('K','P','Ca'))
    age = number(age)
    p_limit = 4.5 if age is not None and age >= 18 else 6.5
    hits = []
    if k is not None and k >= 6: hits.append(f'K {k:g}')
    if p is not None and p >= p_limit: hits.append(f'P {p:g}')
    if ca is not None and ca <= 7: hits.append(f'총 Ca {ca:g}')
    ua = number(labs.get('UA'))
    if ua is not None and ua >= 8: hits.append(f'요산 {ua:g} mg/dL')
    if len(hits) < 2: return 0, []
    notes = ['TLS 가능 대사 이상 조합: '+', '.join(hits)+' — 종양용해증후군 감별 및 즉시 의료진 평가; 확진 아님. 요산, 검사 단위·시간축, 항암 시점 및 이온화 칼슘 확인 필요.']
    if same_day: notes.append('동일 24시간 검사 확인됨: TLS 감별 참고; 치료 전후 시간축 및 임상 원인 확인 필요')
    else: notes.append('TLS 검사 동시성 미확인: 서로 다른 시점의 검사로 확진 불가')
    if aki in (2,3): notes.append('TLS 가능 대사 이상과 AKI 동반: 즉시 응급 평가')
    return 2, notes

def platelet_risk_screen(labs, raw, unit):
    """Risk-only screening; never supply inferred PLT to quantitative scores."""
    from emergency_engine import number
    confirmed = number(labs.get('PLT'))
    if confirmed is not None:
        if confirmed < 20:
            return 2, [f'중증 저혈소판증 경보: PLT {confirmed:g} ×10³/µL; 즉시 의료진 평가']
        if confirmed < 150:
            return 1, [f'저혈소판증: PLT {confirmed:g} ×10³/µL; 치료팀 및 검사실 참고범위 확인']
        return 0, []
    n = number(raw)
    if n is None or unit not in (None, '미확인'):
        return 0, []
    candidates = (n, n / 1000)
    if min(candidates) < 20:
        return 2, [f'혈소판 단위 미확인(입력 {n:g}): 저혈소판증 및 중증 저혈소판증 가능성; 즉시 원본 검사 단위 확인 및 의료진 연락. 확정 수치 및 ISTH 계산에는 사용하지 않음.']
    if min(candidates) < 150:
        return 1, [f'혈소판 단위 미확인(입력 {n:g}): 저혈소판증 가능성; 검사 단위 및 의료진 확인. 확정 수치 및 ISTH 계산에는 사용하지 않음.']
    return 1, ['혈소판 단위 미확인: 정상 판정 불가; 원본 검사 단위 확인 필요']

def critical_electrolytes(labs, aki=None, tls=False, age=None):
    """Conservative emergency screening; not a validated ICU score."""
    from emergency_engine import number
    k,ica,na = (number(labs.get(x)) for x in ('K','iCa','Na'))
    severity, notes = 0, []
    if k is not None and k >= 6:
        severity = 3 if k >= 6.5 else 2
        notes.append(f'고칼륨혈증 K {k:g} mmol/L: 즉시 응급 평가 및 심전도/심장 모니터링; 검체 용혈 확인으로 평가를 지연하지 마세요. 자가 교정 금지.')
    elif k is not None and k >= 5.5:
        severity = max(severity, 1)
        notes.append(f'고칼륨혈증 주의 K {k:g} mmol/L: 치료팀에 신속히 연락하여 재검 및 심전도 필요성 평가; 증상 또는 심전도 이상 시 즉시 응급 평가. 임의 교정 금지.')
    if ica is not None and ica < 0.9:
        severity = max(severity,2)
        notes.append(f'중증 이온화 칼슘 저하 iCa {ica:g} mmol/L: 즉시 응급 평가 및 심전도 확인 필요')
    if ica is not None and ica >= 1.6:
        severity = max(severity,2)
        notes.append(f'현저한 이온화 칼슘 상승 iCa {ica:g} mmol/L: 즉시 의료진 평가 필요')
    # Conservative screening reference band; confirm age/lab range and pH.
    if ica is not None and (0.9 <= ica < 1.12 or 1.32 < ica < 1.6):
        severity = max(severity, 1)
        notes.append(f'이온화 칼슘 이상 주의 iCa {ica:g} mmol/L: 치료팀에 신속히 연락하여 재검, 연령별 참고범위 및 pH 확인; 임의 교정 금지. 증상 또는 심전도 이상 시 즉시 응급 평가.')
    if k is not None and k < 2.8:
        severity=max(severity,2); notes.append('중증 저칼륨혈증: 즉시 응급 평가 및 심전도 확인 필요')
    elif k is not None and k < 3.5:
        severity=max(severity,1)
        notes.append(f'저칼륨혈증 K {k:g} mmol/L: 치료팀에 신속히 연락하여 재검 및 교정 필요성 평가; 음식만으로 교정하거나 칼륨제를 임의 복용하지 마세요.')
    # Conservative BloodMap triage policy; not a validated sodium severity score.
    if na is not None:
        if na <= 110 or na >= 170:
            severity=max(severity,3)
            notes.append(f'극심한 나트륨 이상 Na {na:g} mmol/L: 생명 위협 가능; 즉시 응급 평가 및 긴급 재검, 검체 확인으로 평가 지연 금지; 자가 교정 금지')
        elif na < 130 or na >= 150:
            severity=max(severity,2)
            notes.append(f'중증 나트륨 이상 Na {na:g} mmol/L: 즉시 응급 평가 및 재검, 신경학적 증상과 수분 상태 평가; 자가 교정 금지')
        elif na < 135 or na > 145:
            severity=max(severity,1)
            notes.append(f'나트륨 이상 주의 Na {na:g} mmol/L: 치료팀에 신속히 연락하여 재검 및 수분 상태 평가; 자가 교정 금지')
    # Provisional safety screening bands, not validated age-specific reference intervals.
    # Preserve existing emergency floors; never infer corrected calcium or blood pH.
    age = number(age)
    child = age is not None and 1 <= age < 18
    adult = age is not None and age >= 18
    bands = {
        'Ca': (7.0, 8.8 if child else 8.6, 10.8 if child else 10.2, 12.5, 'mg/dL', '총칼슘', '알부민·이온화 칼슘'),
        'Mg': (1.2, 1.7, 2.4, 4.8, 'mg/dL', '마그네슘', '신기능·심전도'),
        'P': (1.0, 4.0 if child else 2.5, 6.5 if child else 4.5, 10.0, 'mg/dL', '인', '신기능·칼슘'),
        'Cl': (80, 98, 107, 120, 'mmol/L', '염소', '나트륨·수분 상태·산염기'),
        'HCO3': (10, 22, 29, 40, 'mmol/L', '중탄산염', '혈액가스·pH·pCO2·검체 종류'),
    }
    for key, (low, lo, hi, high, unit, label, context) in bands.items():
        value = number(labs.get(key))
        if value is None:
            continue
        # Unknown age/infancy: broad reference band, no adult normality claim.
        if key in ('Ca', 'P') and not (child or adult):
            lo, hi = (8.6, 10.8) if key == 'Ca' else (2.5, 6.5)
            notes.append(f'{label}: 연령별 참고범위 미확인; 정상 여부 확정 불가')
        if key == 'P' and not (child or adult) and 4.5 < value < high:
            notes.append(f'인 {value:g} mg/dL: 성인 기준 상승 가능; 연령·신기능·칼슘 및 채혈 시점 확인. 단독 TLS 확진 불가.')
        if value <= low or value >= high:
            severity = max(severity, 2)
            notes.append(f'{label} 현저 이상 {key} {value:g} {unit}: 즉시 응급 평가 및 재검; {context} 확인; 자가 교정 금지')
        elif value < lo or value > hi:
            severity = max(severity, 1)
            notes.append(f'{label} 이상 주의 {key} {value:g} {unit}: 치료팀에 신속히 연락하여 재검; 연령별 참고범위 및 {context} 확인; 자가 교정 금지')
    if tls and aki == 3 and k is not None and k >= 6:
        severity=3; notes.append('TLS 가능성과 AKI 3단계 및 고칼륨혈증 동반: 생명 위협 가능, 즉시 응급 평가 및 심장 모니터링')
    return severity, notes

def fever_context(labs, temp, recent_fever, oncology):
    """Keep measured temperature separate from reported recent fever."""
    from emergency_engine import number
    a, t = number((labs or {}).get('ANC')), number(temp)
    current = t is not None and 38 <= t <= 45
    history = recent_fever is True
    fn = a is not None and a < 500 and (current or history)
    notes = []
    if history and not current:
        if fn:
            notes.append('최근 24시간 38℃ 이상 발열 + ANC<500: 해열 후에도 발열성 호중구감소증 의심; 즉시 응급 평가')
        if oncology is True:
            notes.append('항암치료/면역저하 중 최근 24시간 발열: 현재 체온과 관계없이 즉시 치료팀 연락 및 응급 평가')
    return fn, notes


def neutropenia_risk_screen(labs):
    """BloodMap conservative safety floor, not a diagnosis of FN."""
    from emergency_engine import number
    anc = number(labs.get('ANC'))
    if anc is not None and 0 <= anc < 500:
        return 2, ['중증 호중구감소(ANC<500): 발열 여부와 별개로 치료팀에 즉시 연락하여 평가 필요; FN 확진 아님']
    if anc is not None and anc < 1500:
        return 1, [f'호중구감소 주의 ANC {anc:g}/µL: 연령별 참고범위 및 치료팀 확인; 발열 시 즉시 연락.']
    return 0, []

def adolescent_hb(age, sex):
    # Mayo Clinic Laboratories HGB 801417, g/dL.
    if age is None or not 11 <= age < 18: return None
    if sex == "여성": return (11.9,14.8)
    if sex == "남성": return (12.4,15.7) if age < 15 else (13.3,16.9)
    return None

def additional_lab_screen(labs, age=None, sex=None):
    """Provisional app screening bands; clinical approval required, not diagnostic criteria."""
    from emergency_engine import number
    age = number(age)
    child = age is not None and 1 <= age < 18
    severity, notes = 0, []
    # Broad screening bands, not neonatal or age-specific reference intervals.
    rules = {
        'Hb': (11 if child else 12, 15 if child else 16, 7, None, '빈혈', 'g/dL'),
        'WBC': (5 if child else 4, 14 if child else 10, 1, 100, '백혈구 이상', '×10³/µL'),
        'PLT': (None, 450 if child else 400, None, None, '혈소판 상승', '×10³/µL'),
        'AST': (None, 50 if child else 40, None, 1000, 'AST 상승', 'U/L'),
        'ALT': (None, 40 if child else 41, None, 1000, 'ALT 상승', 'U/L'),
        'T.B': (None, 1.2, None, 20, '빌리루빈 상승', 'mg/dL'),
        'Alb': (3.8 if child else 3.5, 5.4 if child else 5.0, None, None, '알부민 저하', 'g/dL'),
        'T.P': (6.0 if child else 6.4, 8.0 if child else 8.3, None, None, '총단백 이상', 'g/dL'),
        # CRP 5 is inclusive per existing app reference; unit must be confirmed.
        'CRP': (None, 5, None, None, '염증수치 상승', '단위 확인'),
        'UA': (None, 8, None, None, '요산 상승', 'mg/dL'),
        'LDH': (None, 1000, None, None, 'LDH 현저 상승', 'U/L'),
    }
    hb_band = adolescent_hb(age,sex)
    if hb_band:
        rules['Hb'] = (*hb_band, *rules['Hb'][2:])
    for key,(lo,hi,critical_lo,critical_hi,label,unit) in rules.items():
        n = number(labs.get(key))
        if n is None: continue
        urgent = (critical_lo is not None and n < critical_lo) or (critical_hi is not None and n >= critical_hi)
        abnormal = (lo is not None and n < lo) or (hi is not None and n > hi) or (key == 'UA' and n == 8) or (key == 'LDH' and n == 1000)
        if urgent or abnormal:
            if key == 'Hb' and hi is not None and n > hi: label = '혈색소 상승'
            if key == 'Alb' and hi is not None and n > hi: label = '알부민 상승'
            severity = max(severity, 2 if urgent else 1)
            notes.append(f'{label} {key} {n:g} {unit}: '+('즉시 의료진 평가' if urgent else '치료팀에 신속히 문의 및 재검')+'; 연령·검사실 기준 및 임상 상태 확인. 확진 아님.')
    return severity, notes

def home_symptom_screen(labs, symptoms, temp=None, oncology=None):
    """Conservative symptom triage; provisional policy, not a diagnosis."""
    from emergency_engine import number
    s = symptoms or {}
    level, notes = 0, []
    def add(n, text):
        nonlocal level
        level = max(level, n)
        notes.append(text)
    pain = any(s.get(k) is True for k in ('abdominal_pain','right_lower_abdominal_pain','severe_abdominal_pain'))
    raw_pain = s.get('pain_score')
    score = number(raw_pain) if not isinstance(raw_pain, bool) else None
    if raw_pain is not None and (score is None or score > 10 or score != int(score)):
        add(1, '통증 정도 입력 확인 필요: 0~10점 정수로 입력')
        score = None
    if score is not None and score > 0:
        # RC7: mild score alone is an advisory, not an acute severity floor.
        add(1 if score >= 4 else 0, '통증 보고: 위치·발생 시간·동반 증상 확인')
        if score >= 7:
            add(2, '심한 통증 보고: 신속한 응급 평가 필요')
    if pain and score == 0:
        add(1, '복통 선택과 통증 0점이 상충: 현재 증상 재확인')
    anc, temperature = number(labs.get('ANC')), number(temp)
    if temperature is not None and not 20 <= temperature <= 45: temperature = None
    if pain:
        add(1, '복통: 치료팀에 신속히 문의; 위치·강도·지속시간 및 동반 증상 확인')
    if s.get('right_lower_abdominal_pain') or s.get('severe_abdominal_pain'):
        add(2, '국소 또는 심한 복통: 급성 복부 질환 가능, 즉시 응급 평가')
    if pain and anc is not None and anc < 500:
        add(2, '중증 호중구감소와 복통: 발열이 없어도 호중구감소성 장염 등 감염 가능, 즉시 응급 평가')
    if pain and (oncology is True or (temperature is not None and temperature >= 38)):
        add(2, '암 치료 환자 또는 발열 동반 복통: 즉시 치료팀 연락 및 응급 평가')
    if s.get('abdominal_distension') or s.get('diarrhea') or s.get('chills'):
        add(1, '복부팽만·설사·오한 중 선택된 증상: 치료팀에 신속히 문의')
    if s.get('chills') and (oncology is True or (anc is not None and anc < 500)):
        add(2, '암 치료 또는 중증 호중구감소 중 오한: 감염 가능, 즉시 응급 평가')
    if s.get('bilious_vomit') or (s.get('no_stool_gas') and (pain or s.get('abdominal_distension') or s.get('persistent_vomit'))):
        add(2, '담즙성 구토 또는 장폐색 의심 증상 조합: 즉시 응급 평가')
    elif s.get('no_stool_gas'):
        add(1, '배변·방귀 중단: 치료팀에 신속히 문의')
    if s.get('new_seizure') or s.get('focal_weakness'):
        add(3, '새 경련 또는 갑작스러운 편측 근력저하: 즉시 119 또는 의료기관 내 응급 평가')
    return level, notes


IMMUNE_CONTEXT = "항암치료 중 또는 면역력이 떨어진 상태"
IMMUNE_CONFLICT = "면역저하·항암치료 응답이 서로 다릅니다. 안전을 위해 ‘있음’을 반영했습니다. 홈, 통증 및 증상, 소아 증상의 응답을 확인하세요."

def immune_history(state, wkey):
    """Patient-scoped affirmative evidence wins. An unchecked home option is unknown."""
    pain = state.get(wkey("hx_immune"))
    child = state.get(wkey("p_triage_oncology"))
    home = state.get(wkey("public_risk_context")) or ()
    yes = pain == "있음" or child == "예" or IMMUNE_CONTEXT in home
    no = pain == "없음" or child == "아니오"
    return (True if yes else False if no else None), bool(yes and no)


def integrate(level, reasons, labs, temp, hr, symptoms, st, wkey):
    severity = severity_of(level)
    reasons = list(reasons)
    from emergency_engine import sanitize_labs
    labs, input_errors = sanitize_labs(labs)
    if input_errors:
        severity = max(severity, 1)
        reasons.extend(input_errors)
    # Do not discard either measurement: preserve emergency floors despite discordance.
    from emergency_engine import number
    anc, wbc = number(labs.get('ANC')), number(labs.get('WBC'))
    if anc is not None and wbc is not None and anc > wbc * 1000:
        severity = max(severity, 1)
        reasons.append('ANC/WBC 조합 재확인 필요: ANC(/µL)가 WBC(×10³/µL) 환산값을 초과합니다. 단위·채혈 시점·원본 확인; 기존 응급 경보 유지.')
    alb, tp = number(labs.get('Alb')), number(labs.get('T.P'))
    if alb is not None and tp is not None and alb > tp:
        severity = max(severity, 1)
        reasons.append('Alb/총단백 조합 오류: 알부민이 총단백을 초과합니다. 동일 검체·단위·채혈 시점 확인; 기존 응급 경보 유지.')
    ica, ca = number(labs.get('iCa')), number(labs.get('Ca'))
    from data_integrity_guard import calcium_pair_status
    if calcium_pair_status(ca, ica) == 'POSSIBLE_DISCORDANCE':
        severity = max(severity, 2)
        reasons.append('Ca/iCa 조합 재확인 필요: 환산 이온화 칼슘이 총칼슘을 초과하는 불일치 후보입니다(검체·시점 미확인). 동일 검체·채혈 시점·단위 확인 및 즉시 의료진 평가; 자동 단위 보정 금지, 기존 응급 경보 유지.')
    # Optional paired tests are not prerequisites for independent screening.
    if ca is not None and ica is not None and 1.12 <= ica <= 1.32 and (ca <= 7 or ca >= 12.5):
        reasons.append('Ca/iCa 해석 불일치: 총칼슘 현저 이상과 iCa 간이 범위 내 소견 동반; 동일 검체·시점·단위·pH·알부민 확인. 기존 응급 경보 유지.')
    missing = [k for k in ('K','Na','Hb','ANC','PLT','Glu') if labs.get(k) is None]
    if missing:
        reasons.append('핵심 검사 미평가/미확인: '+', '.join(missing)+' — 정상 여부 확정 불가')
    if ca is not None and (ca <= 7 or ca >= 12.5) and ica is None:
        reasons.append('iCa 미평가: 총칼슘 독립 평가 유지; 필요 시 의료진이 추가 검사 결정.')
    for k in ('Alb','T.P','Hb','Cr'):
        if labs.get(k) == 0:
            severity = max(severity, 1)
            reasons.append(f'{k} 0 입력 재확인 필요: 검체·단위·원본 확인; 기존 위험 경보 유지')
    from renal_guard import confirmed_age
    symptoms = symptoms or {}
    if symptoms.get('hematuria') is True:
        severity = max(severity, 1)
        reasons.append('혈뇨: 치료팀에 신속히 문의; 다량 출혈·혈괴·배뇨 불가 또는 어지럼 동반 시 즉시 응급 평가')
    if symptoms.get('swallowing_difficulty') is True:
        severity = max(severity, 1)
        reasons.append('삼킴 장애: 신속한 의료진 평가; 안전하게 삼킬 수 없으면 경구 섭취 금지. 호흡곤란 또는 침도 삼키지 못하면 즉시 응급 평가')
    failures = []
    def run(name, fn, default):
        try: return fn()
        except Exception:
            failures.append(name)
            return default
    def raise_to(n, messages):
        nonlocal severity
        severity = max(severity, n)
        reasons.extend(messages)
    raise_to(*run("홈 추가 증상", lambda: home_symptom_screen(labs, symptoms, temp, immune_history(st.session_state, wkey)[0]), (0, [])))
    raise_to(*neutropenia_risk_screen(labs))
    plt_severity, plt_notes = run('혈소판 위험 선별', lambda: platelet_risk_screen(labs, st.session_state.get(wkey('PLT')), st.session_state.get(wkey('plt_input_unit_v1'))), (0, []))
    raise_to(plt_severity, plt_notes)
    if any(r.startswith('중증 저혈소판증 경보:') for r in plt_notes):
        reasons = [r for r in reasons if r != '혈소판 <20k']
    def hard():
        from emergency_engine import assess
        return assess(labs, temp, symptoms, immune_history(st.session_state, wkey)[0])
    flags = run('증상/FN', hard, [])
    fn, fever_notes = fever_context(labs, temp, st.session_state.get(wkey('vital_fever_history')), immune_history(st.session_state, wkey)[0])
    if fever_notes: raise_to(2, ['Hard Stop: '+f for f in fever_notes])
    if flags: raise_to(2, ['Hard Stop: '+f for f in flags])
    def special():
        from special_tests import critical_inputs
        # Support both legacy and state-aware special-test APIs.
        from inspect import signature, Parameter
        params = signature(critical_inputs).parameters
        if 'state' in params or any(p.kind == Parameter.VAR_KEYWORD for p in params.values()):
            return critical_inputs(raw=True, state=st.session_state)
        return critical_inputs(raw=True)
    critical = run('특수검사 입력', special, {})
    def special_risk():
        from special_tests import risk_screen
        return risk_screen(st.session_state, labs)
    raise_to(*run('특수검사 통합', special_risk, (0, [])))
    def coag():
        from emergency_engine import coagulation_screen
        return coagulation_screen(labs, critical)
    cf, score = run('응고/DIC', coag, ([], None))
    if cf: raise_to(2, ['Hard Stop: '+f for f in cf])
    def renal_eval():
        from renal_guard import profile, evaluate
        return evaluate(profile(st,wkey), confirmed_age(st.session_state, wkey), labs.get('Cr'))
    renal = run('신기능/AKI', renal_eval, {})
    aki = renal.get('AKI_stage')
    if aki: raise_to(2 if aki>=2 else 1, renal.get('flags', []))
    renal_age = confirmed_age(st.session_state, wkey)
    raise_to(*run("추가 혈액검사", lambda: additional_lab_screen(labs, renal_age, st.session_state.get(wkey("ua_ref_sex_v1"))), (0, [])))
    renal_severity, renal_notes = run('신기능 이상 선별', lambda: renal_risk_screen(labs, renal_age, symptoms), (0, []))
    if aki:
        renal_notes = [r.replace('기저값 없이도 즉시 의료진 평가 필요; AKI 병기 확정 아님', '즉시 의료진 평가 필요; AKI 단계는 별도 KDIGO 평가 참조') for r in renal_notes]
    raise_to(renal_severity, renal_notes)
    def vitals():
        from bloodmap_vital_p0 import vital_inputs, vital_screen
        from emergency_engine import number
        age = confirmed_age(st.session_state, wkey)
        return vital_screen(vital_inputs(st,wkey),age,hr,temp,symptoms,critical.get('lactate'),aki,any('DIC' in f for f in cf),fn)
    v = run('활력징후', vitals, {})
    raise_to(v.get('severity',0),v.get('notes',[]))
    # Advisory only: no new clinical severity threshold or medication instruction.
    values = v.get('values', {})
    bt, rr, crt = (values.get(k) for k in ('temp', 'rr', 'crt'))
    if bt is not None and 37.5 <= bt < 38:
        reasons.append('체온 37.5~37.9℃: 측정 부위·동반 증상 확인 및 안정 상태 재측정; 체온만으로 해열제 투여 결정 금지')
    if renal_age is not None and renal_age >= 18 and rr is not None and rr > 20 and crt is not None and crt > 2:
        reasons.append('복합 활력징후 재평가: 호흡수 증가와 CRT 지연 동반; 통증·감염 가능성·말초 관류 및 활력 변화 확인. 쇼크/패혈증 확정 아님')

    glucose_severity, glucose_notes = run('저혈당', lambda: glucose_risk_screen(labs, symptoms, st.session_state.get(wkey('vital_avpu'))), (0, []))
    raise_to(glucose_severity, glucose_notes)
    tls_severity, tls_notes = run("TLS 위험 선별", lambda: tls_risk_screen(labs, renal_age, aki, st.session_state.get(wkey("p12_same_day"), False)), (0, []))
    raise_to(tls_severity, tls_notes)
    es, en = run('중증 전해질', lambda: critical_electrolytes(labs, aki, tls_severity >= 2, age=renal_age), (0, []))
    raise_to(es, en)
    k, mg = number(labs.get('K')), number(labs.get('Mg'))
    ic = number(labs.get('iCa'))
    if k is not None and k >= 5.5 and ic is not None and ic <= 0.9:
        raise_to(2, ['칼륨 상승·이온화 칼슘 감소 동반: 즉시 의료진 평가, ECG/QTc·Mg·pH·검체 확인'])
    ld = number(labs.get('LDH'))
    if ld is not None and ld < 100: raise_to(1, ['LDH 감소 가능: 단위 및 연령별 검사실 기준 확인'])
    if k is not None and mg is not None and mg < 1.7 and (k < 3.5 or k >= 5.5):
        reasons.append('칼륨·마그네슘 복합 이상: 부정맥 위험 평가, 심전도/QTc 및 심장 모니터링 필요성 확인; ECG/QTc는 이 판정에서 확인되지 않음')
        if aki in (2, 3):
            reasons.append('AKI 동반 전해질 이상: 교정 전 신기능 및 반복 검사 확인, 의료진 감독하 교정; 자가 교정 금지')
    for note in renal.get('notes', []):
        if note.startswith('eGFR 산출 보류:'):
            reasons.append(note)  # Missing prerequisites are not a clinical abnormality.
        elif '입력 확인 필요' in note or '조합 재확인 필요' in note: raise_to(1, [note])
    def check_coag():
        from emergency_engine import validate_coag_inputs
        return validate_coag_inputs(critical)
    _, coag_errors = run('응고 입력 검증', check_coag, ({}, []))
    if coag_errors: raise_to(1, coag_errors)
    def electrolytes():
        from alerts import _calc_banners
        return _calc_banners(labs)
    for title, detail in run('전해질 경보', electrolytes, []):
        if any(x in title for x in ('나트륨','칼륨','칼슘')): raise_to(2,[title+': '+detail])
    if aki is None: reasons.append('AKI 미평가/평가 제한')
    if score is None: reasons.append('ISTH DIC 점수 미평가/평가 제한')
    if failures: raise_to(2,['평가 오류: '+', '.join(failures)+' — 정상 판정 불가; 의료진 확인 필요'])
    if severity>=1: reasons=[r for r in reasons if not r.startswith('입력된 정보에서 고위험 신호 미검출')]
    if severity==3: reasons.append('생명 위협 가능: 즉시 119 또는 의료기관 내 응급/소생 평가. ICU/PICU 협진 고려.')
    elif severity==2: reasons.append('즉시 의료진 연락 및 응급 평가; 심한 증상 또는 이동 곤란 시 119')
    if any(r.startswith("혈소판 단위 미확인(입력") for r in reasons):
        reasons = [r for r in reasons if r != "혈소판이 낮을 가능성이 있습니다. 검사 결과지의 단위를 확인해 주세요."]
    return LABELS[severity],list(dict.fromkeys(reasons))


def plain_reason(reason):
    """Display only: preserve original clinical reasons for hospital handoff."""
    r = str(reason)
    if r.startswith('혈소판 단위 미확인(입력'):
        if '중증' in r:
            return '혈소판이 매우 낮을 가능성이 있습니다. 출혈 위험이 있으므로 즉시 의료진에게 연락하고 검사 결과지의 단위를 확인하세요.'
        return '혈소판이 낮을 가능성이 있습니다. 검사 결과지의 단위를 확인하고 의료진에게 문의하세요.'
    if r.startswith('중증 저혈소판증 경보'):
        return '혈소판이 매우 낮습니다. 출혈 위험이 있으므로 즉시 의료진의 평가를 받으세요. (' + r.split(': ',1)[-1] + ')'
    if r.startswith('저혈소판증:'):
        return '혈소판이 낮습니다. 치료팀에 문의하세요. (' + r.split(': ',1)[-1] + ')'
    if r.startswith('TLS 가능 대사 이상 조합:'):
        return '암세포가 급격히 파괴되면서 혈액 속 여러 수치에 위험한 변화가 생겼을 수 있습니다. 즉시 응급 평가를 받으세요. (종양용해증후군 의심)'
    if r.startswith('KDIGO AKI 3단계'):
        return '신장 기능이 심하게 저하된 상태가 의심됩니다. 즉시 의료진의 평가를 받으세요. (급성 신손상 3단계 가능)'
    if r.startswith('현저한 Cr 상승'):
        return '신장 기능을 확인하는 크레아티닌 수치가 매우 높습니다. 즉시 의료진의 평가를 받으세요.'
    if r.startswith('고칼륨혈증 주의 K'):
        return r
    if r.startswith('고칼륨혈증 K'):
        return '혈액 속 칼륨이 매우 높습니다. 즉시 응급 평가와 심전도 검사 및 심장 박동 감시가 필요합니다. 검체 확인으로 평가를 지연하지 마세요. 자가 교정 금지.'
    if r.startswith('중증 이온화 칼슘 저하'):
        return '혈액 속 실제로 작용하는 칼슘이 매우 낮습니다. 즉시 응급 평가와 심전도 검사가 필요합니다.'
    if r.startswith('TLS 가능성과 AKI 3단계'):
        return '여러 검사 이상과 심한 신장 손상이 함께 나타나 생명을 위협할 수 있습니다. 즉시 응급 평가를 받으세요.'
    if r.startswith('🚨 칼륨 이상'):
        return '🚨 혈액 속 칼륨 수치가 위험한 범위입니다. 심장 박동에 문제가 생길 수 있으므로 즉시 의료진의 평가를 받으세요.'
    if r.startswith('🚨 칼슘 이상'):
        return '🚨 혈액 속 칼슘 수치가 위험한 범위입니다. 신경과 근육에 문제가 생길 수 있으므로 의료진의 평가를 받으세요.'
    if r.startswith('🚨 나트륨 이상'):
        return '🚨 혈액 속 나트륨 수치가 위험한 범위입니다. 즉시 의료진의 평가를 받으세요. 자가 교정 금지.'
    if r == 'ISTH DIC 점수 미평가/평가 제한':
        return '혈액 응고 상태를 평가하려면 추가 정보가 필요합니다.'
    if r == 'AKI 미평가/평가 제한':
        return '갑작스러운 신장 기능 저하 여부를 확인하려면 추가 정보가 필요합니다.'
    if r.startswith('TLS 검사 동시성 미확인'):
        return '검사들이 같은 시간대에 시행됐는지 확인되지 않아 종양용해증후군을 확정할 수 없습니다.'
    if r.startswith('TLS 가능 대사 이상과 AKI 동반'):
        return '혈액 속 여러 수치 이상과 신장 기능 저하가 함께 나타났습니다. 즉시 응급 평가를 받으세요.'
    if r.startswith('저혈당 경보:'):
        return '혈당이 낮습니다. 즉시 대응하고 의료진의 평가를 받으세요. (' + r.split(': ',1)[-1] + ')'
    if r in ('ANC<500','ANC 500~999'):
        return '감염을 막아주는 호중구가 부족합니다. (' + r + ')'
    if r == '혈소판 <20k':
        return '혈소판이 매우 낮습니다. (20,000/µL 미만)'
    return r

def plain_reasons(reasons):
    result = list(dict.fromkeys(plain_reason(r) for r in reasons))
    if any(r.startswith("혈소판이 매우 낮을 가능성이") for r in result):
        result = [r for r in result if r != "혈소판이 낮을 가능성이 있습니다. 검사 결과지의 단위를 확인해 주세요."]
    if any(r.startswith("혈액 속 칼륨이 매우 높습니다") for r in result):
        result = [r for r in result if not r.startswith("🚨 혈액 속 칼륨 수치가 위험한 범위입니다")]
    if any(r.startswith("혈액 속 실제로 작용하는 칼슘이 매우 낮습니다") for r in result):
        result = [r for r in result if not r.startswith("🚨 혈액 속 칼슘 수치가 위험한 범위입니다")]
    if any(r.startswith("신장 기능이 심하게 저하된 상태") for r in result):
        result = [r for r in result if not r.startswith("신장 기능을 확인하는 크레아티닌 수치가 매우 높습니다")]
    for r in reasons:
        if any(x in r for x in ("자가 교정 금지", "임의 교정 금지", "경구 섭취 금지", "입으로 주지 마세요", "임의 복용하지", "임의 증량 금지")) and r not in result:
            result.append(r)
    return result


# RC12 provisional symptom/history screening; clinical validation required.
HISTORY_FIELDS = (
    ('trauma','최근 다치거나 몸에 무리가 간 적',('없음','있음')),
    ('trauma_time','외상 시점',('오늘','2~7일 전','1~4주 전','1개월 이상 전')),
    ('mechanism','손상 기전',('낙상','교통사고','충돌','압궤','무거운 물건 들기','무리한 운동','기타')),
    ('site','손상 부위',('머리·목','가슴','복부','등·척추','사지','여러 부위','기타')),
    ('major_trauma','큰 충격·고위험 외상',('없음','있음')),
    ('surgery','최근 수술·시술',('없음','있음')),
    ('surgery_time','수술·시술 시점',('오늘','2~7일 전','1~4주 전','1개월 이상 전')),
    ('surgery_site','수술·시술 부위',('머리·목','가슴','복부','척추','사지','기타')),
    ('anticoag','항응고제·항혈소판제 복용',('없음','있음')),
    ('immobile','최근 장기간 움직이지 못함',('없음','있음')),
    ('cardiac','심혈관질환 병력',('없음','있음')),
    ('immune','면역저하·항암치료',('없음','있음')),
    ('infection','최근 감염·입원',('없음','있음')),
    ('allergy','약물·기타 알레르기 병력',('없음','있음')),
    ('syncope','현재 또는 이번 증상 중 실신',('없음','있음')),
    ('sweat','현재 식은땀·창백',('없음','있음')),
    ('breath','현재 심한 호흡곤란',('없음','있음')),
    ('bleed','현재 멈추지 않는 심한 출혈',('없음','있음')),
    ('neuro','현재 새로 발생한 마비·감각 이상',('없음','있음')),
    ('bladder','새로 발생한 배뇨·배변 조절 장애',('없음','있음')),
)

def history_screen(state, wkey, symptoms, pain, temp, *, adult_review=False):
    from emergency_engine import number
    h = {k: state.get(wkey('hx_'+k)) for k,_,_ in HISTORY_FIELDS}
    h['immune'] = {True:'있음', False:'없음', None:None}[immune_history(state, wkey)[0]]
    yes = lambda k: h.get(k) == '있음'
    n, notes = 0, []
    def add(level, message):
        nonlocal n
        n = max(n, level)
        notes.append('병력·증상 통합: '+message)
    score = number(symptoms.get('pain_score'))
    active = score is not None and 0 < score <= 10
    loc = pain.get('location') if active else None
    chest = loc == '가슴' or symptoms.get('chest_pain') is True
    back = loc == '등·허리'
    abd = loc == '복부' or symptoms.get('abdominal_pain') is True
    radiation = pain.get('radiation') if active else None
    sudden = active and pain.get('start') == '갑자기'
    pleuritic = active and pain.get('worse') == '호흡·기침'
    t = number(temp)
    fever = t is not None and 38 <= t <= 45
    if any(yes(k) for k in ('breath','bleed','neuro')):
        add(3,'심한 호흡곤란·심한 출혈·새 신경학적 이상 중 확인된 위험 증상: 즉시 응급 평가')
    if yes('syncope'):
        add(3 if chest or back or abd or yes('trauma') else 2,'이번 증상 중 실신: 즉시 응급 평가')
    if yes('major_trauma'):
        add(3,'고위험 외상: 즉시 응급 평가')
    if yes('trauma'):
        if h['site'] in ('머리·목','가슴','복부','등·척추','여러 부위') and (active or yes('anticoag')):
            add(2,'외상 후 통증 또는 출혈 위험: 내부 손상 감별 필요')
        elif active: add(1,'외상 후 통증: 대면 진찰 필요')
    if yes('surgery') and (fever or chest or symptoms.get('dyspnea') is True or (active and score >= 7)):
        add(2,'수술·시술력과 발열/흉통/호흡곤란/심한 통증: 수술 시점 및 합병증 확인')
    if (yes('immobile') or yes('surgery')) and (pleuritic or symptoms.get('dyspnea') is True):
        add(2,'부동·수술력과 호흡 관련 증상: 혈전색전증 등 감별 필요')
    if yes('immune') and fever: add(2,'면역저하와 발열: 즉시 치료팀 연락 및 응급 평가')
    if chest and sudden and radiation == '예 — 등':
        add(2,'갑작스러운 흉통과 등 방사통: 급성 대동맥증후군 등 감별 필요')
    if chest and yes('sweat'): add(2,'흉통과 식은땀·창백: 급성 심혈관질환 감별 필요')
    if abd and radiation == '예 — 등':
        add(2 if sudden and score >= 7 else 1,'복통과 등 방사통: 복부·혈관 질환 감별, 신속한 대면 진찰 필요')
    if pleuritic and (chest or back or abd):
        message = '호흡·기침 연관 통증: 흉벽·흉막·복부 원인 감별 필요'
        # RC16 provisional display rule. Preserve the floor and same-day review.
        negatives = ('trauma','surgery','syncope','sweat','breath','bleed','neuro','bladder')
        if (adult_review and back and not chest and not abd and score in (1, 2, 3)
                and pain.get('start') == '서서히' and not fever and not n
                and not symptoms.get('dyspnea')
                and all(h.get(k) == '없음' for k in negatives)
                and not any(yes(k) for k in ('immune','cardiac','infection','anticoag','immobile'))):
            n = max(n, 1)
            notes.append('통증 감별 안내: ' + message + ' — 오늘 중 대면 진료 권고')
        else:
            add(1, message)
    if back and fever and active and score >= 7:
        add(2,'고열과 심한 등·허리 통증: 감염성 척추·흉부 질환 등 감별 필요')
    if back and yes('bladder'): add(2,'등·허리 통증과 새 배뇨·배변 장애: 척추 신경 압박 감별 필요')
    if active and pain.get('onset') == '방금' and pain.get('duration') in ('1시간 이상','30분~1시간'):
        notes.append('문진 재확인: 발생 시점과 한 번의 지속시간이 상충할 수 있음 — 응급 평가 지연 금지')
    return n, notes

def pain_duration_screen(labs, symptoms, history, temp=None, oncology=None, vital_severity=0):
    """Provisional conservative triage policy; not a validated duration cutoff.
    Duration describes one episode, not elapsed time since onset.
    Historical details alone must not reactivate resolved pain.
    """
    from emergency_engine import number
    s, h = symptoms or {}, history or {}
    score = number(s.get('pain_score'))
    if score is None or score > 10 or score != int(score):
        score = None
    active = (score is not None and score > 0) or any(s.get(k) is True for k in (
        'chest_pain', 'abdominal_pain', 'right_lower_abdominal_pain', 'severe_abdominal_pain', 'thunderclap'))
    if not active:
        return 0, []
    level, notes = 0, []
    def add(n, message):
        nonlocal level
        level = max(level, n)
        notes.append('통증 안전 경보: ' + message)
    # Do not infer current location from historical details when score is absent/zero.
    location = h.get('location') if score is not None and score > 0 else None
    chest = location == '가슴' or s.get('chest_pain') is True
    abdomen = location == '복부' or any(s.get(k) is True for k in ('abdominal_pain', 'right_lower_abdominal_pain', 'severe_abdominal_pain'))
    duration, pattern, trend = (h.get(k) for k in ('duration', 'pattern', 'trend'))
    prolonged = duration in ('1시간 이상', '계속 지속') or pattern == '계속 아픔'
    half_hour = duration == '30분~1시간' or prolonged
    worsening = trend == '악화'
    moderate = score is not None and score >= 4
    anc, t = number((labs or {}).get('ANC')), number(temp)
    if t is not None and not 20 <= t <= 45: t = None
    high_risk = oncology is True or (anc is not None and anc < 500)
    if score == 0:
        add(1, '현재 통증 0점과 선택한 증상이 상충합니다. 현재 증상을 재확인하세요.')
    if chest or s.get('thunderclap') is True or (location == '머리' and h.get('start') == '갑자기' and score is not None and score >= 7):
        add(2, '흉통 또는 갑작스러운 극심한 두통: 지속시간과 관계없이 즉시 응급 평가')
    if score is not None and score >= 7:
        add(2, '심한 통증: 지속시간과 관계없이 즉시 응급 평가')
    if prolonged or worsening:
        add(1, ('지속되는 통증' if prolonged and trend=='비슷함' else '지속 또는 악화되는 통증') + ': 오늘 중 치료팀 상담·재평가')
    if moderate and half_hour and worsening:
        add(2, '중등도 이상 통증이 30분 이상 또는 지속되며 악화: 즉시 응급 평가')
    if abdomen and (high_risk or (t is not None and t >= 38) or (moderate and prolonged)):
        add(2, '복통과 면역저하·발열 또는 지속되는 중등도 이상 통증: 즉시 응급 평가')
    if high_risk and (worsening or (moderate and prolonged)):
        add(2, '항암치료 또는 중증 호중구감소 중 ' + ('지속되는 통증' if trend=='비슷함' else '악화/지속되는 통증') + ': 즉시 치료팀 연락 및 응급 평가')
    if vital_severity >= 2:
        add(vital_severity, '현재 통증과 고위험 활력징후 동반: 즉시 응급 평가')
    if duration not in ('수초', '수분', '30분 미만', '30분~1시간', '1시간 이상', '계속 지속'):
        notes.append('통증 지속시간 미평가/미확인 — 짧은 통증으로 간주하지 않음')
    return level, notes


# Provisional pediatric observation rules for validation-only beta.
PED_OBSERVATIONS = (
    ('p_obs_breath', '숨쉬기 매우 힘듦/가슴이 심하게 들어감', 3),
    ('p_obs_cyanosis', '입술 또는 혀가 파래짐', 3),
    ('p_obs_unresponsive', '깨우기 어렵거나 반응이 없음', 3),
    ('p_obs_seizing', '현재 경련 중', 3),
    ('p_obs_bile', '초록색 담즙성 구토', 2),
    ('p_obs_drink', '수유 또는 물을 거의 못 먹음', 2),
    ('p_obs_lethargy', '평소보다 현저히 처짐', 2),
    ('p_obs_cry', '달래도 계속 심하게 울음', 1),
)


def pediatric_observation_status(state, wkey, key):
    """Explicit tri-state, with conservative legacy checkbox migration."""
    value = state.get(wkey(key + '_status_v2'))
    if value in ('있음', '없음', '미확인'):
        return value
    return '있음' if state.get(wkey(key)) is True else '미확인'


def pediatric_report_summary(state, wkey):
    """Read current profile inputs, not cached UI text or unvalidated scores."""
    from renal_guard import confirmed_age
    age = confirmed_age(state, wkey)
    if not (age < 18 if age is not None else state.get(wkey('is_peds')) is True):
        return ''
    get = lambda k: state.get(wkey(k))
    parts = []
    for key, label in (('p_nasal','콧물'),('p_cough','기침'),('p_stool','설사'),('p_fever','발열'),('p_eye','눈꼽/결막'),('p_constipation','변비'),('p_sputum','가래'),('p_wheeze','쌕쌕거림'),('p_duration','지속일수'),('p_max_temp','최고 체온(℃)'),('p_triage_oncology','항암/면역저하')):
        value = get(key)
        if key == "p_triage_oncology":
            value = {True:"예",False:"아니오",None:None}[immune_history(state, wkey)[0]]
        if value not in (None, '', '없음', '선택 안 함', '모름/미확인'):
            parts.append(f'{label}:{value}')
    for key,label in (('p_oliguria','소변량 급감'),('p_pvomit','지속 구토'),('p_petechiae','점상출혈'),('p_abd_pain','복통'),('p_ear_pain','귀 통증'),('p_rash','발진'),('p_hives','두드러기/알레르기'),('p_migraine','편두통 의심 증상'),('p_hfmd','수족구 의심 증상'),('p_red_seizure','경련/의식저하'),('p_red_blood','혈변/검은변'),('p_red_night','야간 악화'),('p_red_dehyd','탈수 의심')):
        if get(key) is True: parts.append(label)
    for key,label,_ in PED_OBSERVATIONS:
        parts.append(f'{label}:{pediatric_observation_status(state,wkey,key)}')
    return '; '.join(parts) + ' — 일반 증상 미선택은 부재 확정 아님'


def pediatric_observation_screen(state, wkey, labs, temp):
    from renal_guard import confirmed_age
    from emergency_engine import assess_pediatric, number
    age = confirmed_age(state, wkey)
    if not (age < 18 if age is not None else state.get(wkey('is_peds')) is True):
        return 0, []
    get = lambda k, default=None: state.get(wkey(k), default)
    selected = [(label, grade) for key, label, grade in PED_OBSERVATIONS if pediatric_observation_status(state, wkey, key) == '있음']
    floor = max((grade for _, grade in selected), default=0)
    notes = ['소아 관찰 증상: '+label for label, _ in selected]
    if get('p_red_seizure') is True:
        floor = max(floor, 2)
    fever = get('p_fever', '없음')
    temps = [number(x) for x in (temp, get('p_max_temp'))]
    peak = max((x for x in temps if x is not None and 20 <= x <= 45), default=None)
    badge, _, reasons = assess_pediatric(fever=fever, max_temp=peak, anc=labs.get('ANC'), age_years=age,
        oncology=immune_history(state, wkey)[0],
        **{name: get(key, False) is True for name,key in (
            ('persistent_vomit','p_pvomit'),('oliguria','p_oliguria'),('petechiae','p_petechiae'),
            ('red_seizure','p_red_seizure'),('red_bloodstool','p_red_blood'),('red_night','p_red_night'),
            ('red_dehydration','p_red_dehyd'),('hives','p_hives'),('abd_pain','p_abd_pain'))},
        wheeze=get('p_wheeze','없음'), other_symptoms=any(get(k,'없음') not in ('없음',None) for k in ('p_nasal','p_cough','p_stool','p_eye','p_constipation','p_sputum')) or any(get(k) is True for k in ('p_ear_pain','p_rash','p_migraine','p_hfmd')))
    floor = max(floor, {'🚨':2,'🟠':1,'🟡':1}.get(badge,0))
    notes.extend('소아 증상 평가: '+r for r in reasons)
    if badge == '🟡' and not reasons: notes.append('소아 증상 보고: 경과 및 동반 증상 재평가 필요')
    if selected or reasons or badge == '🟡':
        notes.append('소아 증상 선별 기준: 임상 검증 전, 미선택은 증상 부재 확정 아님')
    return floor, notes


# T4: presentation distinction only. Referral, hard stops and lock eligibility stay intact.
ED_REVIEW = "진료 경로: 항암·면역저하 중 지속되는 등·허리 통증으로 지금 응급실 평가 필요"

def stable_back_review(state, wkey, pain, symptoms, v, temp, hr):
    from emergency_engine import number
    if not (pain.get("location")=="등·허리" and pain.get("start")=="서서히"
            and pain.get("trend")=="비슷함" and pain.get("onset")=="2~7일 전"
            and pain.get("duration")=="계속 지속" and pain.get("pattern")=="계속 아픔"
            and number(symptoms.get("pain_score")) in (1,2,3,4)): return False
    if any(x is True for k,x in symptoms.items() if k!="pain_score"): return False
    if any(state.get(wkey("hx_"+k))=="있음" for k in
           ("trauma","major_trauma","surgery","immobile","cardiac","infection","anticoag",
            "syncope","sweat","breath","bleed","neuro","bladder")): return False
    if v.get("avpu")!="A" or v.get("oxygen")!="실내공기" or v.get("fever_history"):return False
    def within(x,lo,hi):
        value=number(x)
        return value is not None and lo<=value<=hi
    return (within(temp,36,37.9) and within(hr,60,100)
            and within(v.get("rr"),12,24) and within(v.get("spo2"),95,100)
            and within(v.get("sbp"),100,139) and within(v.get("dbp"),60,89)
            and number(v.get("sbp"))>number(v.get("dbp")) and within(v.get("crt"),0.1,2))

def safety_contract(labs, temp, hr, symptoms, st, wkey):
    """Independent symptom floor and missing-data audit; no persistent severity lock."""
    from emergency_engine import number, assess
    from renal_guard import confirmed_age
    from bloodmap_vital_p0 import vital_inputs, vital_screen
    state = st.session_state
    symptoms = dict(symptoms or {})
    location = state.get(wkey('pain_history_location'))
    start = state.get(wkey('pain_history_start'))
    score = number(symptoms.get('pain_score'))
    # History may describe resolved pain: only promote location when current pain is reported.
    if score is not None and 0 < score <= 10:
        if location == '가슴': symptoms['chest_pain'] = True
        if location == '복부': symptoms['abdominal_pain'] = True
        if location == '머리' and start == '갑자기' and score >= 7:
            symptoms['thunderclap'] = True
    oncology, conflict = immune_history(state, wkey)
    flags = assess(labs, temp, symptoms, oncology)
    _, fever_notes = fever_context(labs, temp, state.get(wkey('vital_fever_history')), oncology)
    n, notes = home_symptom_screen(labs, symptoms, temp, oncology)
    if conflict: notes.append(IMMUNE_CONFLICT)
    if flags or fever_notes:
        n = max(n, 2)
        notes.extend('Hard Stop: '+x for x in flags + fever_notes)
    v = vital_inputs(st, wkey)
    result = vital_screen(v, confirmed_age(state, wkey), hr, temp, symptoms)
    n = max(n, result.get('severity', 0))
    ped_floor, ped_notes = pediatric_observation_screen(state, wkey, labs, temp)
    n = max(n, ped_floor)
    notes.extend(ped_notes)
    notes.extend(result.get('notes', []))
    history = {k: state.get(wkey('pain_history_'+k)) for k in ('onset','duration','start','location','pattern','trend')}
    history.update({k: state.get(wkey('pain_history_'+k)) for k in ('worse','relief','radiation')})
    age = confirmed_age(state, wkey)
    anc = number((labs or {}).get('ANC'))
    adult_review = (v.get('adult_mode') is True and (age is None or age >= 18)
                    and oncology is not True and (anc is None or anc >= 500)
                    and result.get('severity', 0) == 0 and not ped_floor and not flags and not fever_notes)
    stable = (n < 2 and not conflict and not ped_floor and stable_back_review(state,wkey,history,symptoms,v,temp,hr))
    hx_floor, hx_notes = history_screen(state, wkey, symptoms, history, temp, adult_review=adult_review)
    if (stable and hx_floor==1 and history.get("worse")=="호흡·기침"
            and v.get("adult_mode") is True and (age is None or age>=18)
            and oncology is not True and (anc is None or anc>=1500)
            and not state.get("chemo_keys") and not state.get("onco_disease")):
        hx_notes=[x.replace("병력·증상 통합: 호흡·기침 연관 통증", "통증 감별 안내: 호흡·기침 연관 통증") for x in hx_notes]
        hx_notes.append("통증 재평가: 지속되는 등·허리 통증입니다. 미확인 위험 증상과 안정 시 호흡수를 확인하세요.")
    if age is not None and age>=18 and history.get("location")=="등·허리" and history.get("worse")=="호흡·기침" and score and number(hr) is not None and number(hr)>100:
        hx_notes.append("통증 재평가: 심박수도 상승해 있습니다. 안정 상태에서 심박수와 호흡수를 다시 확인하고 진료를 미루지 마세요.")
    if history.get("location")=="등·허리" and history.get("radiation")=="예 — 등" and score:
        hx_notes.append("문진 재확인: 통증 시작 부위와 퍼지는 부위가 겹칩니다. 다른 부위로 퍼지는지 확인하세요.")
    n = max(n, hx_floor)
    notes.extend(hx_notes)
    pain_floor, pain_notes = pain_duration_screen(labs, symptoms, history, temp, oncology, result.get('severity', 0))
    if (stable and age is not None and 13<=age<18 and n<2 and pain_floor==2
            and oncology is True and anc is not None and anc>=1500 and score==4
            and history.get("worse")=="호흡·기침"):
        notes.append(ED_REVIEW)
        if number(labs.get("K")) is None:
            notes.append("칼륨 미확인: 원본 수치와 단위를 치료팀에 알리세요. 확인을 위해 응급 평가를 지연하지 마세요.")
    n = max(n, pain_floor)
    notes.extend(pain_notes)
    missing = [label for label, value in [('체온', temp), ('심박수', hr), ('혈압(수축기)', v.get('sbp')), ('혈압(이완기)', v.get('dbp')), ('SpO₂', v.get('spo2')), ('호흡수', v.get('rr'))] if number(value) is None]
    if missing: notes.append('활력징후 미평가/미확인: '+', '.join(missing)+' — 정상 여부 확정 불가')
    if score is None or score > 10 or score != int(score):
        notes.append('통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음')
    elif score > 0:
        absent = [label for key, label in [('onset','발생 시점'),('duration','지속시간'),('start','발생 양상'),('location','위치')] if not state.get(wkey('pain_history_'+key))]
        if absent: notes.append('통증 상세 문진 미확인: '+', '.join(absent))
    return n, notes, symptoms


CLINICAL_POLICY_VERSION = "P0-INTEGRATION-20261210-R2"

def assess_patient(labs: dict, temp_c, hr, symptoms: dict, *, st, wkey, get_weights, _trace=None):
    from emergency_engine import sanitize_labs, number as _try_float
    symptoms = dict(symptoms or {})
    labs, input_errors = sanitize_labs(labs)
    if _trace is not None:
        _trace["sanitized K"] = labs.get("K")
    a = _try_float((labs or {}).get("ANC"))
    p = _try_float((labs or {}).get("PLT"))
    c = _try_float((labs or {}).get("CRP"))
    h = _try_float((labs or {}).get("Hb"))
    t = _try_float(temp_c)
    if t is not None and not 20 <= t <= 45: t = None
    heart = _try_float(hr)

    W = get_weights()
    reasons = []
    contrib = []

    def add(name, base, wkey):
        w = W.get(wkey, 1.0)
        s = base * w
        contrib.append({"factor": name, "base": base, "weight": w, "score": s})
        reasons.append(name)

    if a is not None and a < 500:
        add("ANC<500", 3, "w_anc_lt500")
    elif a is not None and a < 1000:
        add("ANC 500~999", 2, "w_anc_500_999")
    if t is not None and t >= 38.5:
        add("고열 ≥38.5℃", 2, "w_temp_ge_38_5")
    elif t is not None and t >= 38.0:
        add("발열 38.0~38.4℃", 1, "w_temp_38_0_38_4")
    if p is not None and p < 20:
        add("혈소판 <20k", 2, "w_plt_lt20k")
    if h is not None and h < 7.0:
        add("중증 빈혈(Hb<7)", 1, "w_hb_lt7")
    if c is not None and c >= 10:
        add("CRP ≥10", 1, "w_crp_ge10")
    from renal_guard import confirmed_age
    age = confirmed_age(st.session_state, wkey)
    # Pediatric HR is assessed by the independent age-specific vital screen.
    if heart and heart > 130 and (age is None or age >= 18):
        add("빈맥(HR>130)" if age is not None else "HR>130: 연령 확인 필요", 1, "w_hr_gt130")

    if symptoms.get("hematuria"):
        add("혈뇨", 1, "w_hematuria")
    if symptoms.get("melena"):
        add("흑색변", 2, "w_melena")
    if symptoms.get("hematochezia"):
        add("혈변", 2, "w_hematochezia")
    if symptoms.get("chest_pain"):
        add("흉통", 2, "w_chest_pain")
    if symptoms.get("dyspnea"):
        add("호흡곤란", 2, "w_dyspnea")
    if symptoms.get("confusion"):
        add("의식저하/혼돈", 3, "w_confusion")
    if symptoms.get("oliguria"):
        add("소변량 급감", 2, "w_oliguria")
    if symptoms.get("persistent_vomit"):
        add("지속 구토", 2, "w_persistent_vomit")
    if symptoms.get("petechiae"):
        add("점상출혈", 2, "w_petechiae")
    if symptoms.get("thunderclap"):
        add("번개치는 듯한 두통(Thunderclap)", 3, "w_thunderclap")
    if symptoms.get("visual_change"):
        add("시야 이상/복시/암점", 2, "w_visual_change")

    risk = sum(item["score"] for item in contrib)
    # Custom sensitivity alone must not create a persistent emergency lock.
    # All independent floors below still apply, even with zero weights.
    weighted_only = risk >= 5 and sum(item["base"] for item in contrib) < 5
    if weighted_only:
        reasons.append("가중치 상승: 신속한 대면 평가 필요")
    level = "🚨 응급" if risk >= 5 and not weighted_only else ("🟧 주의" if risk >= 2 else "🟢 안심")
    # P0 integration: each independent evaluator fails closed.
    from clinical_integration import integrate
    input_errors = list(dict.fromkeys(input_errors + st.session_state.get(wkey("lab_input_errors"), [])))
    if input_errors:
        reasons.extend(input_errors)
        if level.startswith("🟢"): level = "🟧 주의"
    floor = severity_of(level)
    safety_notes = []
    try:
        safety_floor, safety_notes, symptoms = safety_contract(labs, temp_c, hr, symptoms, st, wkey)
        floor = max(floor, safety_floor)
    except Exception:
        floor = max(floor, 2)
        safety_notes.append('독립 안전 평가 오류: 정상 판정 불가; 의료진 확인 필요')
    try:
        level, reasons = integrate(level, reasons, labs, temp_c, hr, symptoms, st, wkey)
        if _trace is not None:
            _trace["integrate result"] = level
            _trace["integrate K warning"] = any("고칼륨혈증" in r for r in reasons)
    except Exception as exc:
        if _trace is not None:
            _trace["integration error type"] = type(exc).__name__
        level = LABELS[max(2, severity_of(level))]
        reasons.append("통합 평가 오류: 일부 위험을 확인하지 못했습니다. 정상 판정 불가; 의료진 확인 필요")
    from emergency_engine import enforce_electrolyte_floor
    from renal_guard import confirmed_age
    if severity_of(level)>=2:
        safety_notes=[x for x in safety_notes if x!=ED_REVIEW]
    reasons.extend(safety_notes)
    level = LABELS[max(floor, severity_of(level))]
    level, reasons = enforce_electrolyte_floor(level, reasons, labs, confirmed_age(st.session_state, wkey), _trace)
    if ED_REVIEW in reasons and (severity_of(level)!=2 or any(
            x.startswith(('전해질 안전 검증 오류','전해질 정책 버전 불일치')) for x in reasons)):
        reasons = [x for x in reasons if x!=ED_REVIEW]
    if _trace is not None:
        _trace['independent safety floor'] = floor
        _trace['clinical policy'] = CLINICAL_POLICY_VERSION
        _trace['final independent level'] = severity_of(level)
    return level, reasons, contrib


# RC10: narrow, fail-closed eligibility for clinician-reviewed isolated hypoxemia.
def _isolated_hypoxemia_episode(reasons, clean, vitals, age):
    from emergency_engine import number
    if clean or not vitals.get("adult_mode") or (age is not None and age < 18):
        return False
    o = number(vitals.get("spo2"))
    if o is None or not 0 <= o < 90 or vitals.get("oxygen") != "실내공기":
        return False
    exact = {
        "SpO₂ <90%: 중증 저산소혈증 위험",
        "통증 보고: 위치·발생 시간·동반 증상 확인",
        "혈압 건강관리 참고(성인 모드): 연령 확인 및 반복 측정 (응급도 상승 근거 아님)",
        "eGFR 산출 보류: 안정 신기능/연령/필수 입력 확인 필요",
        "AKI 미평가/평가 제한", "ISTH DIC 점수 미평가/평가 제한",
        "생명 위협 가능: 즉시 119 또는 의료기관 내 응급/소생 평가. ICU/PICU 협진 고려.",
        "통증 안전 경보: 현재 통증과 고위험 활력징후 동반: 즉시 응급 평가",
        "통증 지속시간 미평가/미확인 — 짧은 통증으로 간주하지 않음",
        "통증 정도 미평가/미확인 — 통증 없음으로 간주하지 않음",
        "체온 37.5~37.9℃: 측정 부위·동반 증상 확인 및 안정 상태 재측정; 체온만으로 해열제 투여 결정 금지",
    }
    prefixes = ("핵심 검사 미평가/미확인:", "미평가/미확인:", "통증 상세 문진 미확인:")
    return ("SpO₂ <90%: 중증 저산소혈증 위험" in reasons
            and all(r in exact or r.startswith(prefixes) for r in reasons))


def _lock_input_digest(state, wkey):
    """Bind eligibility to the patient and clinical widget inputs, not UI/auth state."""
    import hashlib, json
    prefix = wkey("")
    global_keys = {"key", "onco_group", "onco_disease", "chemo_keys"}
    clinical_prefixes = ("public_risk_context", "hx_", "vital_", "sym_", "pain_", "p1_", "p_obs_", "p_triage_", "age_", "stx_", "cur_", "lab_", "labs_", "is_peds", "patient_location", "plt_", "crp_", "Ca_", "iCa_")
    lab_names = {"K","Na","Ca","iCa","Mg","P","Cl","HCO3","ANC","Hb","PLT","Glu","WBC","CRP","Cr","BUN","AST","ALT","T.B","T.P","Alb","UA","LDH"}
    values = {}
    for k in state.keys():
        if not isinstance(k, str): continue
        local = k[len(prefix):] if k.startswith(prefix) else None
        if k in global_keys or (local is not None and (local in lab_names or local.startswith(clinical_prefixes))):
            values[k] = state.get(k)
    values["profile_weights"] = (state.get("weights") or {}).get(state.get("key", "guest#PIN"), {})
    return hashlib.sha256(json.dumps([prefix, values], sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


# P0 persistent safety lock: profile-scoped session state, never a diagnosis.
def persistent_safety_lock(state, wkey, level, reasons, labs, temp, hr, symptoms):
    from datetime import datetime, timezone
    from emergency_engine import sanitize_labs, number
    from bloodmap_vital_p0 import vital_inputs, vital_screen
    from renal_guard import confirmed_age
    from types import SimpleNamespace
    key = wkey("persistent_safety_lock_v1")
    record = dict(state.get(key) or {})
    current = severity_of(level)
    clean, errors = sanitize_labs(labs)
    prior = int(record.get("severity", 0))
    raw_v = vital_inputs(SimpleNamespace(session_state=state), wkey)
    age = confirmed_age(state,wkey)
    if current >= 2:
        # Store bounded snapshots separately from current labs; never feed history into assessment.
        from safety_precision import capture_episode
        isolated = _isolated_hypoxemia_episode(reasons, clean, raw_v, age) and not errors
        record["isolated_hypoxemia"] = bool(isolated and (not prior or record.get("isolated_hypoxemia") is True))
        capture_episode(record, current, clean, reasons, vitals=dict(raw_v, hr=hr, temp=temp))
        record["ed_review"] = (current==2 and ED_REVIEW in reasons and (not prior or record.get("ed_review") is True))
        record["severity"] = max(prior, current)
        record["required_labs"] = sorted(set(record.get("required_labs", [])) | {k for k,v in clean.items() if v is not None})
        # Latest causes first; include lower/equal severity episodes too.
        record["reasons"] = list(dict.fromkeys(list(reasons) + record.get("reasons", [])))[:100]
        if not prior:
            record["started"] = datetime.now(timezone.utc).isoformat()
    if record.get("severity", 0) < 2:
        return level, reasons
    v = vital_screen(raw_v, age, hr, temp, symptoms)
    raw_score = (symptoms or {}).get("pain_score")
    score = number(raw_score)
    record["current"] = current
    from anthropometric_guard import screen as body_screen
    from renal_guard import profile
    _, body_errors = body_screen(profile(SimpleNamespace(session_state=state), wkey), confirmed_age(state,wkey))
    optional = {"crt", "확인된 연령"} if (record.get("isolated_hypoxemia") is True
        and raw_v.get("adult_mode") and (age is None or age >= 18)
        and raw_v.get("oxygen") == "실내공기" and raw_v.get("avpu") == "A"
        and number(raw_v.get("spo2")) is not None and 94 <= number(raw_v.get("spo2")) <= 100) else set()
    record["release_missing_vitals"] = sorted(set(v["missing"]) - optional)
    record["release_optional_missing"] = sorted(set(v["missing"]) & optional)
    # Only genuinely absent pain scores qualify; invalid values never qualify.
    pain_optional = bool(optional and raw_score is None and current == 0)
    if pain_optional:
        record["release_optional_missing"].append("통증 정도")
    pain_valid = not isinstance(raw_score, bool) and score is not None and 0 <= score <= 10 and score == int(score)
    record["ready"] = bool(current < 2 and v["severity"] == 0 and not record["release_missing_vitals"]
        and (pain_valid or pain_optional)
        and not errors and not body_errors and not state.get(wkey("lab_input_errors"))
        and all(clean.get(k) is not None for k in record.get("required_labs", [])))
    record["missing_recheck_labs"] = sorted(k for k in record.get("required_labs", []) if clean.get(k) is None)
    record["input_digest"] = _lock_input_digest(state, wkey)
    state[key] = record
    locked = record["severity"]
    lock_status = "최초 활성화" if not prior else "상향" if locked > prior else "유지"
    lock_label = "3등급(응급실)" if record.get("ed_review") and locked==2 else f"LEVEL {locked}"
    notes = list(reasons) + [f"현재 독립 평가: LEVEL {current} (기존 잠금 적용 전)", f"Safety Lock: {lock_label} 응급 경보 {lock_status} — 현재 입력만으로 해제 불가."]
    if current < locked:
        notes.append("이전 평가 기록(현재 소견과 다를 수 있음): " + " / ".join(record.get("reasons", [])))
    notes.append("응급 경보에 대한 의료진 평가를 지연하지 마세요." if locked == 2 else "생명 위협 가능: 병원 밖에서는 즉시 119 신고. 의료기관에서는 즉시 응급/소생 평가.")
    return LABELS[max(current, locked)], list(dict.fromkeys(notes))


def release_persistent_safety_lock(state, wkey, *, confirmed, reason):
    from datetime import datetime, timezone
    key = wkey("persistent_safety_lock_v1")
    record = state.get(key) or {}
    if not (confirmed is True and isinstance(reason, str) and reason.strip() and record.get("severity", 0) >= 2
            and record.get("ready") is True and record.get("current", 3) < 2
            and record.get("input_digest") == _lock_input_digest(state, wkey)):
        return False
    audit_key = wkey("persistent_safety_lock_audit_v1")
    audit = list(state.get(audit_key, []))
    audit.append({"released": datetime.now(timezone.utc).isoformat(), "started": record.get("started"),
                  "severity": record["severity"], "ed_review": record.get("ed_review",False), "reason": reason.strip()[:500],
                  "episodes": record.get("episodes", []), "required_labs": record.get("required_labs", []),
                  "release_optional_missing": record.get("release_optional_missing", []), "reasons": record.get("reasons", [])})
    state[audit_key] = audit[-100:]
    state.pop(key, None)
    return True
