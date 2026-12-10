"""Adult acid-base screening, not a diagnosis or treatment calculator."""
from math import isfinite, log10

def num(x):
    try:
        n=float(x)
        return n if isfinite(n) and not isinstance(x,bool) else None
    except (TypeError, ValueError, OverflowError): return None

def evaluate(labs, gas, *, age=None, confirmed=False):
    labs=labs or {}; gas=gas or {}; notes=[]; alerts=[]; level=0
    def flag(n,msg):
        nonlocal level
        level=max(level,n); alerts.append(msg)
    def read(source,key,lo,hi):
        raw=source.get(key); v=num(raw)
        if raw is None or str(raw).strip()=='': return None
        if v is None or not lo<=v<=hi:
            flag(1,f'산염기 {key} 입력·단위 확인; 계산 제외'); return None
        return v
    na=read(labs,'Na',70,220); cl=read(labs,'Cl',40,180)
    h=read(labs,'HCO3',1,80); alb=read(labs,'Alb',.1,8)
    ph=read(gas,'gas_ph',6,8); co=read(gas,'pco2',5,200); gh=read(gas,'gas_hco3',1,80)
    arterial=str(gas.get('gas_type','')).strip().lower() in ('동맥','동맥혈','arterial','abg')
    if h is not None and h<=10 or gh is not None and gh<=10:
        flag(2,'산염기: 중탄산염 현저 감소 — 즉시 응급 평가 및 재검')
    if ph is not None and (ph<=7.1 or ph>=7.6):
        flag(3,'산염기: 극심한 pH 이상 가능 — 검체·원본 확인 및 즉시 응급 평가')
    if not any(x is not None for x in (h,ph,co,gh)): return level,notes,alerts
    if num(age) is None or not 18<=num(age)<=120:
        notes.append('산염기 공식 보류: 성인 연령 확인 필요; 소아는 연령별 기준 적용')
        return level,notes,alerts
    if not confirmed:
        notes.append('산염기 공식 보류: 동일 시점·단위 및 검체 확인 필요')
        return level,notes,alerts
    ag=cag=None
    if None not in (na,cl,h):
        ag=na-cl-h; notes.append(f'Anion Gap (K 제외): {ag:.2f} mmol/L — 검사실 기준 우선')
        if alb is not None:
            cag=ag+2.5*(4-alb); notes.append(f'알부민 보정 AG: {cag:.2f} mmol/L')
        else: notes.append('알부민 보정 AG 보류: Alb 필요')
    else: notes.append('AG 보류: Na·Cl·혈청 HCO3 필요')
    if not arterial or None in (ph,co,gh):
        notes.append('Winter/Delta ratio 보류: 동맥혈 pH·pCO2·HCO3 필요'); return level,notes,alerts
    if abs(ph-(6.1+log10(gh/(.03*co))))>.08 or (h is not None and abs(h-gh)>5):
        flag(1,'산염기 검체/수치 불일치: pH·pCO2·HCO3 및 채혈 시점 확인')
        notes.append('Winter/Delta ratio 보류: 검사값 불일치'); return level,notes,alerts
    if ph<7.35 and gh<22:
        notes.append('대사성 산증 양상 가능 — 임상 확인 필요')
        expected=1.5*gh+8; lo,hi=expected-2,expected+2
        notes.append(f'Winter 예상 PaCO2: {lo:.1f}–{hi:.1f} mmHg; '+('동반 호흡성 산증 가능' if co>hi else '동반 호흡성 알칼리증 가능' if co<lo else '예상 보상 범위 내'))
        if cag is not None and cag>12 and h is not None and h<22:
            ratio=(cag-12)/(24-h)
            notes.append(f'Delta ratio: {ratio:.2f} (간이 AG 12/HCO3 24 기준; 검사실 기준 우선) — '+('추가 정상 AG 산증 가능' if ratio<.8 else '동반 대사성 알칼리증 또는 기존 HCO3 상승 가능' if ratio>2 else '고 AG 산증 양상 가능'))
        else: notes.append('Delta ratio 보류: 보정 AG 상승 및 혈청 HCO3 감소 확인 필요')
    else: notes.append('Winter/Delta ratio 보류: 대사성 산증 양상 미확인; 혼합 장애 배제 불가')
    return level,notes,alerts
