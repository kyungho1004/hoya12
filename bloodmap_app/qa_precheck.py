"""Read-only offline source preflight. Run: python qa_precheck.py."""
import ast
import hashlib
from pathlib import Path
from qa_regression import REQUIRED

def precheck(root=None):
    root=Path(root) if root is not None else Path(__file__).resolve().parent
    issues=[]; hashes={}; checked=[]
    for name in sorted(set(REQUIRED)|{'drug_toxicity','synthetic_cases','test_patient','qa_regression','qa_test_patient'}):
        path=root/(name+'.py')
        try:
            data=path.read_bytes(); ast.parse(data,filename=str(path))
            digest=hashlib.sha256(data).hexdigest()
            if digest in hashes: issues.append(f'{name}: duplicate of {hashes[digest]}')
            hashes[digest]=name; checked.append(name)
        except (OSError,SyntaxError,ValueError) as exc:
            issues.append(f'{name}: {exc}')
    optional_missing=[n for n in ('pdf_export','peds_dose') if not any((root/p/(n+'.py')).is_file() for p in ('','modules'))]
    return {'ok':not issues,'checked':checked,'issues':issues,'additional_modules_missing':optional_missing}

if __name__=='__main__':
    import json
    result=precheck(); print(json.dumps(result,ensure_ascii=False,indent=2)); raise SystemExit(0 if result['ok'] else 1)
