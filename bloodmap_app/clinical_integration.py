"""P0 conservative integration; no new diagnostic thresholds or treatment orders."""
import re

LABELS = ('⚪ LEVEL 0 — 평가 제한 / 안전 보장 아님', '🟧 LEVEL 1 — 주의 및 재평가', '🚨 LEVEL 2 — 응급', '🚨 LEVEL 3 — 중환자 고위험')

def severity_of(level):
    m = re.search(r'LEVEL\s+([0-3])\b', str(level))
    if m: return int(m.group(1))
    if str(level).startswith('🚨'): return 2
    if str(level).startswith('🟧') and '평가 제한' not in level: return 1
    return 0

def integrate(level, reasons, labs, temp, hr, symptoms, st, wkey):
    severity = severity_of(level)
    reasons = list(reasons)
    labs = labs or {}
    symptoms = symptoms or {}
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
    def hard():
        from emergency_engine import assess
        return assess(labs, temp, symptoms, {'예':True,'아니오':False}.get(st.session_state.get(wkey('p_triage_oncology'))))
    flags = run('증상/FN', hard, [])
    if flags: raise_to(2, ['Hard Stop: '+f for f in flags])
    def special():
        from special_tests import critical_inputs
        return critical_inputs()
    critical = run('특수검사 입력', special, {})
    def coag():
        from emergency_engine import coagulation_screen
        return coagulation_screen(labs, critical)
    cf, score = run('응고/DIC', coag, ([], None))
    if cf: raise_to(2, ['Hard Stop: '+f for f in cf])
    def renal_eval():
        from renal_guard import profile, evaluate
        return evaluate(profile(st,wkey), st.session_state.get(wkey('age_years')), labs.get('Cr'))
    renal = run('신기능/AKI', renal_eval, {})
    aki = renal.get('AKI_stage')
    if aki: raise_to(2 if aki>=2 else 1, renal.get('flags', []))
    def vitals():
        from bloodmap_vital_p0 import vital_inputs, vital_screen
        from emergency_engine import number
        age = st.session_state.get(wkey('age_years')) if st.session_state.get(wkey('p1_age_confirm')) else None
        a,t = number(labs.get('ANC')),number(temp)
        fn = a is not None and a<500 and t is not None and t>=38
        return vital_screen(vital_inputs(st,wkey),age,hr,temp,symptoms,critical.get('lactate'),aki,any('DIC' in f for f in cf),fn)
    v = run('활력징후', vitals, {})
    raise_to(v.get('severity',0),v.get('notes',[]))
    def electrolytes():
        from alerts import _calc_banners
        return _calc_banners(labs)
    for title, detail in run('전해질 경보', electrolytes, []):
        if any(x in title for x in ('나트륨','칼륨','칼슘')): raise_to(2,[title+': '+detail])
    if aki is None: reasons.append('AKI 미평가/평가 제한')
    if score is None: reasons.append('ISTH DIC 점수 미평가/평가 제한')
    if failures: raise_to(1,['평가 오류: '+', '.join(failures)+' — 정상 판정 불가; 의료진 확인 필요'])
    if severity>=1: reasons=[r for r in reasons if not r.startswith('입력된 정보에서 고위험 신호 미검출')]
    if severity==3: reasons.append('생명 위협 가능: 즉시 119 또는 의료기관 내 응급/소생 평가. ICU/PICU 협진 고려.')
    elif severity==2: reasons.append('즉시 의료진 연락 및 응급 평가; 심한 증상 또는 이동 곤란 시 119')
    return LABELS[severity],list(dict.fromkeys(reasons))
