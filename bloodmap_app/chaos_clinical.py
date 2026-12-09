"""Isolated, reproducible metamorphic tests. No patient state or writes."""
import random
from types import SimpleNamespace

def run_suite(seed=42, count=100):
    from clinical_integration import assess_patient, severity_of, persistent_safety_lock
    from emergency_engine import sanitize_labs
    rng = random.Random(seed)
    failures=[]; under=over=errors=0
    for i in range(count):
        age=rng.choice([2,12,35,55,75]); child=age==2
        v=dict(sbp=95 if child else 115,dbp=60 if child else 75,spo2=98,rr=28 if child else 18,crt=1.5,avpu='A',oxygen='실내공기')
        hr=110 if child else 80
        labs=dict(K=4.1,Na=138,Ca=9.2,iCa=1.2,ANC=3500,Glu=95,Hb=13,PLT=220,WBC=7,Alb=4,**{'T.P':7})
        t=36.8; symptoms={'pain_score':0}; expected=(0,1)
        mode=i%10
        if mode==0: t=rng.choice([3.65,365,3.68,368,'abc'])
        elif mode==1: labs['K']=rng.choice([65,120,680]); expected=(0,1)
        elif mode==2: labs['K']=rng.choice([6.5,6.8,12]); expected=(3,3)
        elif mode==3: t=3.65; v['spo2']=85; expected=(3,3)
        elif mode==4: t=28; expected=(3,3)
        elif mode==5: labs['K']=120; v['spo2']=85; expected=(3,3)
        elif mode==6: labs['Alb']=8; labs['T.P']=6; expected=(1,3)
        elif mode==7: labs['K']=rng.choice(['NaN','inf',-1,'abc']); expected=(1,1)
        elif mode==8: v['rr']=rng.choice([40,45,60]); v['spo2']=85; expected=(3,3)
        else: labs['K']=6.49; expected=(2,3)
        state={'age_years':age,'p_triage_oncology':'아니오',**{'vital_'+k:x for k,x in v.items()}}
        case=dict(index=i,mode=mode,age=age,hr=hr,temp=t,vitals=v,labs=labs,expected=expected)
        try:
            level, notes,_=assess_patient(labs,t,hr,symptoms,st=SimpleNamespace(session_state=state),wkey=lambda k:k,get_weights=lambda:{})
            n=severity_of(level)
            persistent_safety_lock(state,lambda k:k,level,notes,labs,t,hr,symptoms)
            if n<expected[0]: under+=1
            elif n>expected[1]: over+=1
            elif mode in (0,1,7) and 'persistent_safety_lock_v1' in state: errors+=1
            elif mode in (1,7) and sanitize_labs(labs)[0]['K'] is not None: errors+=1
            else: continue
            failures.append(dict(case,actual=n,notes=notes))
        except Exception as exc:
            errors+=1; failures.append(dict(case,error=type(exc).__name__))
    return dict(seed=seed,count=count,passed=count-len(failures),under=under,over=over,errors=errors,failures=failures)

if __name__=='__main__':
    import json
    print(json.dumps(run_suite(),ensure_ascii=False,indent=2))
