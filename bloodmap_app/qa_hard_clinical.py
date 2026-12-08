"""Offline challenge comparison; mismatches are review findings, not automatic clinical failures."""
import csv, re
from pathlib import Path
from test_patient import fixture, input_values, evaluate_case
from hard_clinical_cases import SPECS, HARD_CONTEXT
from qa_clinical_e2e import source_functions
from onco_map import build_onco_map
from drug_db import ensure_onco_drug_db, display_label

def run():
    db={}; ensure_onco_drug_db(db); onco=build_onco_map(); rows=[]
    for case,spec in SPECS.items():
        p=fixture(case); fields,_=input_values(case,onco,db,display_label)
        state={'key':case, **{case+':'+k:v for k,v in fields.items()}}
        env=source_functions(state); labs=dict(p['labs'])
        labs['PLT'],err=env['normalize_platelet'](fields['PLT'],fields['plt_input_unit_v1']); assert not err
        level,notes,_=env['emergency_level'](labs,fields['cur_temp'],fields['cur_hr'],p['symptoms'])
        actual=int(re.search(r'LEVEL\s+([0-3])\b',level).group(1)); target=spec[-1]
        synthetic=evaluate_case(p)['severity']
        rows.append(dict(case=case,category=HARD_CONTEXT[case]['category'],scenario=spec[2],variant=f'{spec[4]}={spec[5]}',target=target,report=actual,synthetic=synthetic,status='match' if actual==target else 'under' if actual<target else 'over',notes=' | '.join(notes)))
    assert len(rows)==100
    path=Path(__file__).with_name('hard_clinical_results.csv')
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    from collections import Counter
    print(Counter(r['status'] for r in rows)); print('route differences',sum(r['report']!=r['synthetic'] for r in rows))
if __name__=='__main__': run()
