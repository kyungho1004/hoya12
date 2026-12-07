"""Synthetic boundary catalogue. Expected screen results are policy tests, not clinical certification."""
from copy import deepcopy
EXTRA={}
def add(title, changes, kind, expected):
    key=f'TEST{101+len(EXTRA):03d}'
    EXTRA[key]=(title,changes,kind,expected)
def sweep(title, field, values, kind):
    for value, expected in values:
        add(f'{title} {value}',{field:value},kind,expected)
# 30 ANC, 30 platelets, 30 FN, 40 AKI, 40 electrolytes, 30 DIC,
# 30 vital, 30 TLS, 31 glucose = 291.
sweep('ANC 경계','labs.ANC',[(v,2 if v<500 else 1 if v<1500 else 0) for v in [0,1,10,25,50,75,100,150,200,250,300,350,400,450,480,490,495,498,499,500,501,502,505,510,550,600,750,999,1000,1500]],'anc')
sweep('PLT 경계','labs.PLT',[(v,2 if v<20 else 1 if v<150 else 0) for v in [0,1,2,5,8,10,12,15,18,19,19.9,20,20.1,21,25,30,40,49,50,75,99,100,125,149,149.9,150,150.1,151,200,400]],'plt')
for a in [50,499,500,501,1500]:
    for t,h in [(37.0,False),(36.8,True),(37.9,False),(38,False),(38.1,False),(39,True)]:
        add(f'FN ANC {a} BT {t} 이력 {h}',{'labs.ANC':a,'temp':t,'vitals.fever_history':h},'fn',a<500 and (t>=38 or h))
for c,stage in [(0.61,0),(.7,0),(.8,0),(.89,0),(.9,1),(.91,1),(1,1),(1.19,1),(1.2,2),(1.21,2),(1.5,2),(1.79,2),(1.8,3),(1.81,3),(2,3),(2.1,3),(2.5,3),(3,3),(4,3),(5,3)]:
    add(f'AKI Cr {c}',{'labs.Cr':c,'renal.stable':False},'aki',stage)
for hours in [6,12,24,48]:
    for rate in [0,.1,.29,.4,.6]:
        stage=3 if (rate==0 and hours>=12) or (rate<.3 and hours>=24) else 2 if rate<.5 and hours>=12 else 1 if rate<.5 else 0
        add(f'AKI UO {rate} × {hours}h',{'renal.urine':rate*38*hours,'renal.urine_hours':hours,'renal.stable':False},'aki',stage)
for field, vals in [('K',[(v,3 if v>=6.5 else 2 if v>=6 or v<2.8 else 1 if v<3.5 or v>=5.5 else 0) for v in [1,2,2.49,2.5,2.51,2.8,3,5.9,5.99,6,6.01,6.2,6.49,6.5,6.51,7]]),('Na',[(v,3 if v<=110 or v>=170 else 2 if v<130 or v>=150 else 1 if v<135 or v>145 else 0) for v in [110,119,119.9,120,120.1,125,130,155,159.9,160,161,170]]),('iCa',[(v,2 if v<.9 or v>=1.6 else 1 if v<1.12 or v>1.32 else 0) for v in [.5,.8,.89,.9,.91,1,1.1,1.2,1.5,1.59,1.6,1.7]])]:
    sweep(field+' 경계','labs.'+field,vals,'electrolyte')
for plt,ps in [(8,2),(49,2),(50,1),(99,1),(100,0)]:
    for delta,pts in [(2,0),(3,1),(6,2)]:
        for fib,fs in [(65,1),(100,0)]:
            add(f'ISTH PLT {plt} PT+{delta} Fib {fib}',{'labs.PLT':plt,'special':dict(inr=1.1,aptt=30,fib=fib,dd=15,pt=12+delta,control=12,uln=.5,unit='FEU',category='strong',context=True)},'dic',ps+pts+fs+3)
for field,vals in [('spo2',[(v,3 if v<90 else 2 if v<94 else 0) for v in [80,85,89,90,91,92,93,94,95,96]]),('sbp',[(v,3 if v<90 else 0) for v in [70,75,80,85,89,90,91,92,93,94]]),('rr',[(v,3 if v<=8 or v>=50 else 1 if not 18<=v<=25 else 0) for v in [5,8,9,17,18,25,26,40,49,50]])]:
    sweep('활력 '+field,'vitals.'+field,vals,'vital')
for k in [5.9,6,6.5,6.8,7]:
    for ph,ca,ua in [(4.2,9.1,4.2),(6.5,9.1,4.2),(6.49,7,4.2),(4.2,6.9,8),(8,9.1,7.99),(4.2,9.1,8)]:
        add(f'TLS K{k} P{ph} Ca{ca} UA{ua}',{'labs.K':k,'labs.P':ph,'labs.Ca':ca,'labs.UA':ua,'same_day':True},'tls',2 if sum([k>=6,ph>=6.5,ca<=7,ua>=8])>=2 else 0)
for g in [20,30,40,50,53,53.9,54,55,60,65,68,69,69.9,70,70.1]:
    for avpu in ['A','V']:
        add(f'혈당 {g} AVPU {avpu}',{'labs.Glu':g,'vitals.avpu':avpu},'glucose',0 if g>=70 else 3 if avpu=='V' else 2)
add('혈당 71',{'labs.Glu':71},'glucose',0)
# Preserve the first cohort for repeatable historical regression.
LEGACY_EXTRA = EXTRA.copy()
EXTRA = {}
def add_v2(title, changes, kind, expected):
    key = f'TEST{401+len(EXTRA):03d}'
    EXTRA[key] = (title, changes, kind, expected)

# 120 electrolyte cases: 5 analytes × 2 ages × 12 boundaries.
for age in (12, 45):
    for field, (a,b,c,d) in {'Ca':(7,8.8 if age==12 else 8.6,10.8 if age==12 else 10.2,12.5),'Mg':(1.2,1.7,2.4,4.8),'P':(1,4 if age==12 else 2.5,6.5 if age==12 else 4.5,10),'Cl':(80,98,107,120),'HCO3':(10,22,29,40)}.items():
        for value, expected in zip((a-.01,a,a+.01,b-.01,b,b+.01,c-.01,c,c+.01,d-.01,d,d+.01),(2,2,1,1,0,0,0,0,1,1,2,2)):
            add_v2(f'{age}세 {field} {value:g}', {'age':age,'labs.'+field:round(value,3)},'electrolyte',expected)
# 60 hepatic cases: explicit screening expectations, not diagnostic criteria.
for age in (12,45):
    for field, hi, critical in [('AST',50 if age==12 else 40,1000),('ALT',40 if age==12 else 41,1000),('T.B',1.2,20)]:
        for value, expected in zip((hi-.1,hi,hi+.1,hi+1,critical/2,critical-.1,critical,critical+.1,critical+10,critical*2),(0,0,1,1,1,1,2,2,2,2)):
            add_v2(f'{age}세 {field} {value:g}',{'age':age,'labs.'+field:round(value,3)},'additional',expected)
# 40 glucose cases: 20 values × two consciousness states.
for avpu in ('A','V'):
    for value, expected in [(35,2),(53.8,2),(54.2,2),(69.8,2),(70,0),(100,0),(139.9,0),(140,0),(140.1,1),(150,1),(180,1),(199,1),(200,1),(249,1),(249.9,1),(250,2),(250.1,2),(300,2),(600,2),(900,2)]:
        add_v2(f'혈당 {value} AVPU {avpu}',{'labs.Glu':value,'vitals.avpu':avpu},'glucose',3 if value<70 and avpu=='V' else expected)
# 40 new K/Na/iCa combination cases; expected maximum independent of engine.
for k,ks in [(2.79,2),(2.81,1),(3.51,0),(5.51,1),(6.51,3)]:
    for na,ns in [(109.9,3),(129.9,2),(135.1,0),(150.1,2)]:
        for ca,cs in [(0.899,2),(1.321,1)]:
            add_v2(f'복합 K{k} Na{na} iCa{ca}',{'labs.K':k,'labs.Na':na,'labs.iCa':ca},'electrolyte',max(ks,ns,cs))
# 40 renal + electrolyte cases, with explicit AKI expectations.
for cr,stage in [(0.92,1),(1.22,2),(1.82,3),(2.2,3),(0.75,0)]:
    for k in (2.7,3.2,5.8,6.7):
        for mg in (1.1,2.0):
            add_v2(f'AKI Cr{cr} K{k} Mg{mg}',{'labs.Cr':cr,'labs.K':k,'labs.Mg':mg,'renal.stable':False},'aki',stage)
assert len(EXTRA)==300
ALL_EXTRA = {**LEGACY_EXTRA, **EXTRA}

def build_extra(case,base):
    p=deepcopy(base)
    for path,value in ALL_EXTRA[case][1].items():
        parts=path.split('.',1); target=p
        for part in parts[:-1]: target=target[part]
        target[parts[-1]]=deepcopy(value)
    if case in EXTRA and p['age'] >= 18:
        p['renal'].update(weight=70,height=175,baseline_weight=70,urine=1800)
        p['vitals'].update(rr=16,sbp=120,dbp=75)
        p['hr']=80
    return p
def check(case,p):
    from clinical_integration import neutropenia_risk_screen,platelet_risk_screen,fever_context,critical_electrolytes,tls_risk_screen,glucose_risk_screen
    from emergency_engine import coagulation_screen
    from renal_guard import evaluate
    from bloodmap_vital_p0 import vital_screen
    l=p['labs']; v=p['vitals']; kind=ALL_EXTRA[case][2]
    if kind=='additional':
        from clinical_integration import additional_lab_screen
        return additional_lab_screen(l,p['age'])[0]
    if kind=='anc': return neutropenia_risk_screen(l)[0]
    if kind=='plt': return platelet_risk_screen(l,l['PLT'],'×10³/µL')[0]
    if kind=='fn': return fever_context(l,p['temp'],v['fever_history'],True)[0]
    if kind=='aki': return evaluate(p['renal'],p['age'],l['Cr'])['AKI_stage']
    if kind=='electrolyte': return critical_electrolytes(l,age=p['age'])[0]
    if kind=='dic': return coagulation_screen(l,p['special'])[1]
    if kind=='vital': return vital_screen(v,p['age'],p['hr'],p['temp'],p['symptoms'])['severity']
    if kind=='tls': return tls_risk_screen(l,p['age'],0,p['same_day'])[0]
    if kind=='glucose': return glucose_risk_screen(l,p['symptoms'],v['avpu'])[0]
    raise ValueError(kind)
