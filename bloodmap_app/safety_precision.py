"""2.0 phase 1: bounded session evidence and release integrity, no clinical inference."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json


def capture_episode(record, severity, labs, reasons):
    episodes = list(record.get('episodes', []))
    snapshot = {'severity': severity, 'labs': {k:v for k,v in labs.items() if v is not None},
                'reasons': list(dict.fromkeys(reasons))[:100], 'specimen_time': None}
    if episodes and all(episodes[-1].get(k) == v for k,v in snapshot.items()):
        return
    snapshot['evaluated_at'] = datetime.now(timezone.utc).isoformat()
    episodes.append(snapshot)
    record['episodes'] = episodes[-30:]


def verify_release(root):
    root = Path(root)
    result = {'release': 'Clinical Precision 2.0 / phase 1', 'ok': False, 'modules': {}}
    try:
        manifest = json.loads((root / 'clinical_release.json').read_text(encoding='utf-8'))
        required = {'app.py','clinical_integration.py','special_tests.py','emergency_engine.py','bloodmap_vital_p0.py','renal_guard.py','safety_precision.py','patient_summary.py','lab_trend.py'}
        if manifest.get('release') != result['release'] or set(manifest['sha256']) != required:
            raise ValueError('manifest inventory')
        for name, expected in manifest['sha256'].items():
            actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
            result['modules'][name] = {'match': actual == expected, 'sha256': actual}
        result['ok'] = all(x['match'] for x in result['modules'].values())
    except (OSError, ValueError, TypeError, KeyError):
        result['error'] = 'manifest or module unavailable/invalid'
    return result
