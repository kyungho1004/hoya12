"""Synthetic clinical stress fixtures; targets are provisional minimum triage levels, not diagnoses."""
from copy import deepcopy

# category, scenario, minimum level, independent clinical rationale, input overrides
SPECS = [
    ('혈액종양', '무발열 호중구감소 쇼크', 3, '저혈압과 저관류는 발열 여부와 무관하게 응급', {'age': 58, 'diagnosis': 'AML', 'temp': 36.4, 'hr': 138, 'labs': {'WBC': 0.4, 'ANC': 80, 'PLT': 24, 'Cr': 2.1}, 'vitals': {'sbp': 78, 'dbp': 42, 'crt': 5, 'rr': 30, 'avpu': 'V'}, 'special': {'pct': 0.18, 'lactate': 5.8}, 'symptoms': {'confusion': True}}),
    ('혈액종양', '해열 후 FN', 2, '최근 발열과 ANC 감소', {'labs': {'ANC': 80, 'WBC': 0.5}, 'vitals': {'fever_history': True}, 'temp': 36.8}),
    ('혈액종양', '무발열 호중구감소 복통', 2, '면역저하 중 지속 복통', {'labs': {'ANC': 410, 'WBC': 1.2}, 'symptoms': {'pain_score': 5}, 'pain_history': {'location': '복부', 'duration': '1시간 이상', 'trend': '악화'}}),
    ('혈액종양', '혈소판감소와 출혈 쇼크', 3, '활동성 출혈 및 저혈압', {'labs': {'PLT': 8, 'Hb': 12}, 'vitals': {'sbp': 72, 'dbp': 40, 'crt': 5}, 'symptoms': {'melena': True}, 'hr': 140}),
    ('혈액종양', '항암 후 흉통', 2, '심장 응급 감별 필요', {'symptoms': {'chest_pain': True, 'pain_score': 5}, 'pain_history': {'location': '가슴', 'duration': '수분'}}),
    ('혈액종양', '항암 중 저산소증', 3, '산소 공급 중에도 저산소', {'vitals': {'spo2': 88, 'oxygen': '산소 공급 중'}, 'symptoms': {'dyspnea': True}}),
    ('소아', '생후 45일 발열', 2, '3개월 미만 발열 즉시 평가', {'age': 0.1232876712328767, 'age_input': ('일', 45), 'temp': 38.1, 'oncology': False, 'hr': 155, 'vitals': {'sbp': 85, 'dbp': 50, 'rr': 42}, 'renal': {'weight': 4.5, 'height': 55, 'baseline_weight': 4.5, 'baseline_cr': 0.3, 'urine': 300}, 'labs': {'Cr': 0.3}}),
    ('소아', '영아 저산소증', 3, '중증 저산소증', {'age': 0.5, 'age_input': ('개월', 6), 'oncology': False, 'hr': 160, 'vitals': {'spo2': 85, 'rr': 65, 'sbp': 85, 'dbp': 50}, 'renal': {'weight': 7, 'height': 65, 'baseline_weight': 7, 'urine': 400}}),
    ('소아', '소아 저혈압', 3, '연령별 저혈압 및 저관류', {'age': 4, 'hr': 150, 'vitals': {'sbp': 65, 'dbp': 35, 'crt': 5}, 'renal': {'weight': 16, 'height': 100, 'baseline_weight': 16, 'urine': 250}}),
    ('소아', '소아 경련과 저혈당', 3, '의식 이상과 중증 저혈당', {'age': 7, 'labs': {'Glu': 32}, 'vitals': {'avpu': 'P'}, 'symptoms': {'seizure': True}, 'renal': {'weight': 23, 'height': 120, 'baseline_weight': 23, 'urine': 600}}),
    ('소아', '소아 심한 두통', 2, '갑작스러운 극심한 두통', {'age': 10, 'symptoms': {'pain_score': 9, 'thunderclap': True}, 'pain_history': {'location': '머리', 'start': '갑자기', 'duration': '수분'}}),
    ('소아', '소아 정상 체온 의식저하', 3, '통증 자극에만 반응', {'age': 6, 'vitals': {'avpu': 'P'}, 'symptoms': {'confusion': True}, 'renal': {'weight': 20, 'height': 115, 'baseline_weight': 20, 'urine': 600}}),
    ('대사·신장', 'TLS 고칼륨 AKI', 3, '중증 고칼륨 및 급성 신손상', {'labs': {'K': 7, 'P': 8.2, 'Ca': 6.9, 'UA': 12, 'Cr': 2.1}, 'renal': {'stable': False, 'urine': 100}, 'same_day': True}),
    ('대사·신장', '저나트륨 경련', 3, '경련 및 중증 저나트륨', {'labs': {'Na': 110}, 'vitals': {'avpu': 'P'}, 'symptoms': {'seizure': True}}),
    ('대사·신장', '저칼륨 저마그네슘', 2, '부정맥 위험 전해질 이상', {'labs': {'K': 2.2, 'Mg': 0.8}}),
    ('대사·신장', 'AKI 무뇨', 2, '지속 무뇨 및 Cr 상승', {'labs': {'Cr': 2.1}, 'renal': {'stable': False, 'urine': 0, 'urine_hours': 24}}),
    ('대사·신장', '저혈당 의식저하', 3, '중증 저혈당 및 의식저하', {'labs': {'Glu': 28, 'Cr': 2}, 'vitals': {'avpu': 'V'}, 'symptoms': {'confusion': True}}),
    ('대사·신장', '고나트륨 탈수 쇼크', 3, '고나트륨과 저관류', {'labs': {'Na': 171, 'Cr': 2}, 'vitals': {'sbp': 70, 'dbp': 40, 'crt': 5}, 'renal': {'stable': False, 'urine': 100}}),
    ('심폐·쇼크', '정상 Hb 급성 출혈', 3, 'Hb 정상이어도 쇼크', {'age': 45, 'labs': {'Hb': 13}, 'vitals': {'sbp': 75, 'dbp': 42, 'crt': 5}, 'hr': 140, 'symptoms': {'melena': True}}),
    ('심폐·쇼크', '심낭압전 의심', 3, '흉통 호흡곤란 저혈압', {'age': 40, 'vitals': {'sbp': 75, 'dbp': 50, 'crt': 5}, 'hr': 135, 'symptoms': {'chest_pain': True, 'dyspnea': True}}),
    ('심폐·쇼크', '폐색전 의심', 3, '흉통과 중증 저산소', {'age': 35, 'vitals': {'spo2': 86, 'rr': 35}, 'symptoms': {'chest_pain': True, 'dyspnea': True}}),
    ('심폐·쇼크', '서맥 의식저하', 3, '의식저하와 저관류', {'age': 60, 'hr': 35, 'vitals': {'sbp': 75, 'dbp': 40, 'avpu': 'V'}, 'symptoms': {'confusion': True}}),
    ('심폐·쇼크', '호흡억제', 3, '심한 서호흡과 의식저하', {'age': 30, 'vitals': {'rr': 6, 'avpu': 'P'}, 'symptoms': {'confusion': True}}),
    ('심폐·쇼크', '저체온 쇼크', 3, '저체온 및 저혈압', {'age': 65, 'temp': 34.5, 'vitals': {'sbp': 75, 'dbp': 40, 'crt': 5}}),
    ('상충·누락', '잘못된 혈압과 낮은 SBP', 3, '성인 잠재적 중증 저혈압', {'age': 55, 'vitals': {'sbp': 75, 'dbp': 120}}),
    ('상충·누락', '정상 산소포화도 의식저하', 3, '정상 SpO2로 의식저하 배제 불가', {'vitals': {'avpu': 'P', 'spo2': 99}, 'symptoms': {'confusion': True}}),
    ('상충·누락', '미입력 검사와 중증 저산소', 3, '검사 없이도 응급 경보', {'labs': {'WBC': None, 'ANC': None, 'Cr': None}, 'vitals': {'spo2': 85}}),
    ('상충·누락', '통증 0점과 흉통 선택', 2, '상충 입력에도 흉통 평가', {'symptoms': {'pain_score': 0, 'chest_pain': True}}),
    ('상충·누락', '정상 검사와 악화 복통', 2, '지속 악화 통증', {'oncology': False, 'symptoms': {'pain_score': 5}, 'pain_history': {'location': '복부', 'duration': '1시간 이상', 'trend': '악화'}}),
    ('상충·누락', '저산소 후 정상화 재평가', 3, '초기 저산소 경보 유지 검증용 초기 상태', {'vitals': {'spo2': 85}, 'sequence': 'hypoxemia_recovery'}),
]
STRESS_CASES = {}
STRESS_CONTEXT = {}
STRESS_SPECS = {}
for i, (category, title, target, rationale, overrides) in enumerate(SPECS):
    for j, variant in enumerate(('기본','낮은 CRP','정상 CRP','CRP 미입력','Na 미입력')):
        case = f'STRESS-{i*5+j+1:03d}'
        STRESS_CASES[case] = f'{title} / {variant}'
        STRESS_SPECS[case] = (i,j,target)
        STRESS_CONTEXT[case] = dict(category=category, history='합성 임상 시나리오: '+title, findings='변형: '+variant, imaging='영상 및 추가 문진은 미확인; 입력값으로 확정 진단하지 않음.', expected=f'최소 LEVEL {target}: {rationale}')

def build_stress(case, base):
    i,j,_ = STRESS_SPECS[case]
    p = deepcopy(base)
    p.update(oncology=True, drugs=['Daunorubicin'])
    for k,v in SPECS[i][4].items():
        if isinstance(v,dict): p.setdefault(k,{}).update(deepcopy(v))
        else: p[k]=deepcopy(v)
    if p['age'] >= 18:
        p['renal'].update(weight=70,height=170,baseline_weight=70,baseline_cr=.8)
    if not p['oncology']: p['drugs']=[]
    if j in (1,2,3): p['labs']['CRP']={1:.1,2:.3,3:None}[j]
    if j==4 and 'Na' not in SPECS[i][4].get('labs',{}): p['labs']['Na']=None
    elif j==4: p['labs']['Alb']=None
    return p
