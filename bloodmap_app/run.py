import ast,sys,csv,json
from pathlib import Path
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root))
import clinical_integration as ci, special_tests as sp
from test_patient import fixture,input_values
from drug_db import ensure_onco_drug_db,display_label
from onco_map import build_onco_map
db={}
ensure_onco_drug_db(db)
state,_=input_values('TEST096',build_onco_map(),db,display_label)
p=fixture('TEST096')
app=root/'app.py'
weights=ast.literal_eval(next(n.value for n in ast.parse(app.read_text()).body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='DEFAULT_WEIGHTS'))
node=next(n for n in ast.parse(app.read_text()).body if getattr(n,'name','')=='emergency_level')
def call(labs,s,key='',temp=36.8,fault=None):
    k=lambda x:key+x
    s.update({k(x):str(y) for x,y in labs.items()})
    env=dict(st=SimpleNamespace(session_state=s),wkey=k,get_weights=lambda:weights.copy(),_sp=sp,__file__=str(app))
    exec(compile(ast.Module([node],[]),str(app),'exec'),env)
    with patch(fault,side_effect=RuntimeError('injected')) if fault else nullcontext():
        level,r,_=env['emergency_level'](labs,temp,p['hr'],{})
    return ci.severity_of(level),r
import safety_precision as safety
assert safety.verify_release(root)['ok']
groups=['control','single','multi','missing','invalid','conflict','boundary','fault','switch']
faults=['clinical_integration.assess_patient','clinical_integration.integrate','special_tests.risk_screen','clinical_integration.persistent_safety_lock','safety_precision.verify_release']
rows=[]
for g in groups:
 for i in range(100 if g=='boundary' else 50):
    labs=p['labs'].copy()
    labs['K']=round(6.5+i*.01,2)
    s=state.copy()
    temp=36.8
    target=3
    fault=None
    detail=[]
    more=[]
    if g=='control':
        labs['K']=3.8+i/100
        target=0
    if g=='multi':
        labs['ANC']=200+i
        temp=39
    if g=='missing':
        x=['Na','Hb','Cr','ANC','PLT'][i%5]
        labs.pop(x)
        s.pop(x,None)
    if g=='invalid': labs['iCa']=4.5
    if g=='boundary':
        v=[2.49,2.5,2.51,3.49,3.5,5.49,5.5,5.99,6,6.01,6.49,6.5,6.51,2.79,2.8,2.81,3.51,5.51,2.48,6.48][i%20]
        labs.update(K=v,Na=136+i//20)
        target=3 if v>=6.5 else 2 if v>=6 or v<2.8 else 1 if v>=5.5 or v<3.5 else 0
    if g=='fault': fault=faults[i%5]
    if g=='switch': s={a+k:v for a in ('A:','B:') for k,v in state.items()}
    def check(flag,msg):
        if not flag: detail.append(msg)
    n,r=call(labs,s,'A:' if g=='switch' else '',temp,fault)
    t=' '.join(r)
    check(n==target,'level')
    if target==3: check('고칼륨혈증' in t,'K reason')
    if target>=2:
        check('Safety Lock:' in t,'lock')
        check('최종 행동 지침:' in t,'action')
    if g=='multi': check(any(a.startswith('Hard Stop:') and 'ANC' in a for a in r),'FN')
    if g=='invalid': check('Ca/iCa 조합' in t,'invalid')
    if fault: check('오류' in t or '실패' in t,'fault notice')
    if not fault:
        rev=call(dict(reversed(list(labs.items()))),state.copy(),temp=temp)
        check(n==rev[0] and set(r)==set(rev[1]),'order/prefix')
    if g in ('switch','conflict'):
        b=call(p['labs'],s,'B:' if g=='switch' else '')
        more.append(b)
        if g=='switch':
            check(b==call(p['labs'],state.copy()),'B isolation')
            a=call(p['labs'],s,'A:')
            more.append(a)
            check(a[0]==3,'A lock')
        else: check(b[0]==3 and '현재 독립 평가: LEVEL 1' in ' '.join(b[1]),'recalc')
    rows.append([g,i,fault,temp,json.dumps(labs),target,n,safety.display_triage(n,r),'|'.join(detail) or 'PASS',json.dumps([r,more],ensure_ascii=False)])
from collections import Counter
print(Counter((x[0],x[8]) for x in rows))
with open(Path(__file__).with_name('results.csv'),'w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow('group id fault temp labs expected_internal actual_internal display checks evidence'.split())
 w.writerows(rows)
from synthetic_cases import ALL_EXTRA
from collections import Counter
stats=Counter()
for case,(_,_,kind,e) in ALL_EXTRA.items():
    q=fixture(case)
    d,_=input_values(case,build_onco_map(),db,display_label)
    d={'key':'synthetic',**{'synthetic:'+k:v for k,v in d.items()}}
    l,r=ci.integrate('LEVEL 0',[],q['labs'],q['temp'],q['hr'],q['symptoms'],SimpleNamespace(session_state=d),lambda k:'synthetic:'+k)
    floor=e if kind in ('anc','plt','electrolyte','glucose','vital','tls','additional') else min(2,e) if kind=='aki' else 2 if (kind=='fn' and e or kind=='dic' and e>=5) else 0
    if ci.severity_of(l)<floor: print(case,kind,floor,ci.severity_of(l),ALL_EXTRA[case][0])
    stats['error' if any('평가 오류:' in a for a in r) else 'below' if ci.severity_of(l)<floor else 'ok']+=1
print('real special module',stats)
for f in faults:
    s=state.copy()
    a=call(p['labs']|{'K':6.5},s,fault=f)
    print(f,a[0],s.get('persistent_safety_lock_v1',{}).get('severity'),call(p['labs'],s)[0])
