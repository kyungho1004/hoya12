"""100 synthetic clinical challenges; provisional review targets, not validated clinical labels.
Five severity variants per 20 scenarios. Narrative findings are reference-only unless mapped.
"""
from copy import deepcopy
ROWS = [('감염', 'ALL', 'Cytarabine', '무발열 장염', '우하복부 통증·맹장벽 비후; 발열 없음', {'ANC': 410, 'WBC': 1.2, 'PLT': 46, 'CRP': 2.8}, 'lactate', [1.2, 1.9, 2.3, 3.1, 4.5], [2, 2, 2, 2, 3]), ('감염', 'AML', 'Cytarabine', '해열 후 감염', '38.6℃ 발열 후 해열제; 중심정맥관', {'ANC': 180, 'WBC': 0.7}, 'lactate', [1, 1.8, 2.5, 3.5, 5], [2, 2, 2, 2, 3]), ('감염', 'ALL', 'Mercaptopurine', '폐 감염 의심', '기침 및 호흡곤란; 초기 영상 불명확', {'ANC': 350, 'WBC': 1.1}, 'spo2', [97, 95, 93, 90, 87], [2, 2, 2, 2, 3]), ('약물', 'Ewing sarcoma', 'Ifosfamide', '뇌병증 및 세뇨관 손상', '투여 후 혼돈; 정상 혈당 요당 양성; Mesna 병용', {'P': 2.1, 'K': 3.2, 'HCO3': 17, 'Alb': 2.6}, 'Cr', [0.65, 0.9, 1.2, 1.8, 2.4], [3, 3, 3, 3, 3]), ('약물', 'Osteosarcoma', 'Methotrexate', 'HD-MTX 배설 지연', '48시간 MTX 8.6 µmol/L; 소변 pH 6.4; PPI 병용', {'ALT': 120}, 'Cr', [0.9, 1.2, 1.5, 1.8, 2.4], [3, 3, 3, 3, 3]), ('약물', 'ALL', 'Vincristine', '신경독성 및 장마비', '변비·복부팽만·심부건반사 감소; 기계적 폐색 감별', {'Mg': 1.5}, 'Na', [136, 132, 129, 125, 119], [2, 2, 2, 2, 3]), ('신장', 'Osteosarcoma', 'Cisplatin', '신성 염분 소실', '다뇨·체중 감소·요 Na 상승; SIADH 감별', {'Mg': 1.3, 'K': 3.1}, 'Na', [133, 130, 127, 124, 118], [2, 2, 2, 2, 3]), ('신장', 'Ewing sarcoma', 'Ifosfamide', '근위세뇨관 장애', '정상 혈당 요당 2+; 인산염 소실 의심', {'HCO3': 17, 'K': 3.1}, 'P', [2.8, 2.3, 1.8, 1.2, 0.8], [2, 2, 2, 2, 2]), ('신장', 'AML', 'Cytarabine', '비핍뇨성 AKI', '소변량 유지; 기저 Cr 0.6; 신독성 병용약 확인', {'K': 5.6}, 'Cr', [0.9, 1.2, 1.5, 1.8, 2.4], [2, 2, 2, 2, 3]), ('신경', 'ALL', 'Vincristine', '급성 신경학적 변화', '새로운 혼돈; CT 정상; EEG 및 MRI 필요', {'Na': 132}, 'Glu', [95, 80, 65, 50, 35], [3, 3, 3, 3, 3]), ('신경', 'AML', 'Cytarabine', '소뇌 독성 의심', '새로운 운동실조·구음장애; 감염 및 뇌병변 감별', {'ANC': 900, 'WBC': 2.2}, 'Cr', [0.6, 0.9, 1.2, 1.8, 2.4], [2, 2, 2, 3, 3]), ('응고', 'AML', 'Daunorubicin', '소모성 응고장애', '점상출혈·중심정맥관 삼출; DIC 감별', {'PLT': 35}, 'fib', [180, 120, 95, 70, 45], [2, 2, 2, 2, 3]), ('응고', 'ALL', 'Vincristine', '혈소판 감소와 두통', '새로운 극심한 두통; 두개내 출혈 배제', {}, 'PLT', [80, 50, 30, 15, 8], [3, 3, 3, 3, 3]), ('TLS', 'BL', 'Cytarabine', '종양용해 복합 이상', '항암 후 24시간; 요산·인산염 동반 상승', {'UA': 10, 'P': 7.8, 'Ca': 7.2, 'Cr': 1.2}, 'K', [5.4, 5.9, 6.1, 6.5, 7], [2, 2, 2, 3, 3]), ('TLS', 'AML', 'Cytarabine', '자발성 TLS 의심', '항암 전 고종양부담; LDH 상승; 신기능 추적', {'UA': 9, 'P': 7, 'LDH': 1800}, 'Cr', [0.6, 0.9, 1.2, 1.8, 2.4], [2, 2, 2, 2, 3]), ('심폐', 'Osteosarcoma', 'Doxorubicin', '심장독성 의심', '새로운 호흡곤란; 심초음파 및 심근표지자 필요', {'Hb': 9.5}, 'spo2', [98, 95, 93, 90, 86], [2, 2, 2, 2, 3]), ('심폐', 'Osteosarcoma', 'Cisplatin', 'QT 연장 위험', 'QTc 520ms; Mg 감소; 항구토제 병용', {'Mg': 1.1}, 'K', [3.4, 3.1, 2.8, 2.5, 2.2], [2, 2, 2, 3, 3]), ('검사', 'Osteosarcoma', 'Cisplatin', '가성 고칼륨 의심', '혈청 검체 지연; 혈소판 증가; ECG 정상; 혈장 재검 필요', {'PLT': 780}, 'K', [5.5, 5.9, 6.1, 6.4, 6.8], [1, 2, 2, 2, 3]), ('검사', 'ALL', 'Mercaptopurine', 'ANC/WBC 불일치', '검체 및 단위 확인; 다른 응급 이상은 독립 평가', {'WBC': 1, 'ANC': 5000}, 'K', [4.1, 5.5, 6, 6.5, 7], [1, 1, 2, 3, 3]), ('안정', 'ALL', 'Mercaptopurine', '유지요법 경도 이상', '무발열·무증상; 외래 추적; 프로토콜별 용량 검토', {'ANC': 1800, 'WBC': 4.5, 'Hb': 12, 'PLT': 180}, 'ALT', [45, 55, 75, 100, 125], [1, 1, 1, 1, 1])]
HARD_CASES = {}
HARD_CONTEXT = {}
SPECS = {}
for category, dx, drug, title, findings, labs, field, values, targets in ROWS:
    for value, target in zip(values, targets):
        key = f'HARD-{len(HARD_CASES)+1:03d}'
        HARD_CASES[key] = f'{title} / {field} {value}'
        HARD_CONTEXT[key] = dict(history=f'{dx} / {drug}; 기저 Cr 0.6 mg/dL (48h)', findings=findings, imaging='서술형 추가 소견은 참고용이며 자동 판정 연동을 보장하지 않음', expected=f'잠정 임상 검토 목표 LEVEL {target}', category=category)
        SPECS[key] = (dx, drug, title, labs, field, value, target)
assert len(HARD_CASES)==100

def build_hard(case, base):
    dx, drug, title, labs, field, value, target = SPECS[case]
    p=deepcopy(base)
    p.update(diagnosis=dx, drugs=[drug], oncology=True, phase='유지' if title=='유지요법 경도 이상' else '유도')
    p['labs'].update(labs)
    if field=='spo2': p['vitals'][field]=value
    elif field in ('lactate','fib'): p['special'][field]=value
    else: p['labs'][field]=value
    if title=='해열 후 감염': p['vitals']['fever_history']=True
    if title in ('뇌병증 및 세뇨관 손상','급성 신경학적 변화'):
        p['vitals']['avpu']='V'; p['symptoms']['confusion']=True
    if title=='혈소판 감소와 두통': p['symptoms']['thunderclap']=True
    if title in ('폐 감염 의심','심장독성 의심'): p['symptoms']['dyspnea']=True
    if title=='소모성 응고장애':
        p['special'].update(pt=19,control=12,inr=1.6,aptt=48,dd=8,uln=.5,unit='FEU',category='strong',context=True)
        p['symptoms']['petechiae']=True
    if title=='종양용해 복합 이상': p['same_day']=True
    if p['labs']['Cr']!=.6: p['renal']['stable']=False
    return p
