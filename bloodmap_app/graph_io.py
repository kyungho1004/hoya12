
# graph_io.py - 그래프/수치 외부저장 래퍼 (패치 방식)
from __future__ import annotations
import os, json, csv, hashlib, tempfile

BASE_DIR = "/mnt/data/bloodmap_graph"

def _ensure_dir(path=BASE_DIR):
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        pass
    return path

def _safe_uid(uid):
    if not isinstance(uid, str) or not uid.strip():
        raise ValueError("A nonempty storage identifier is required")
    return hashlib.sha256(uid.encode('utf-8')).hexdigest()


def _atomic_write(path, writer):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    os.close(fd)
    try:
        writer(tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def save(uid, fig=None, df=None, base_dir=BASE_DIR):
    """기존 저장 로직을 건드리지 않고 '추가 저장'만 수행.
    - fig: plotly/matplotlib 등 무엇이든 허용(없어도 됨)
    - df: pandas-like (to_csv 지원) 또는 list[dict]
    반환: (json_path or None, csv_path or None)
    """
    _ensure_dir(base_dir)
    uid_s = _safe_uid(uid)
    json_path = os.path.join(base_dir, f"{uid_s}.json")
    csv_path  = os.path.join(base_dir, f"{uid_s}.labs.csv")

    json_ok = csv_ok = None
    # fig 저장: plotly figure면 to_dict 사용, 아니면 skip
    try:
        if fig is not None:
            try:
                import plotly.graph_objects as go  # noqa: F401
                data = fig.to_dict()
            except Exception:
                data = None
            if data is not None:
                from plotly.utils import PlotlyJSONEncoder
                def write_json(path):
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False, cls=PlotlyJSONEncoder)
                _atomic_write(json_path, write_json)
                json_ok = json_path
    except Exception:
        pass

    # df 저장
    try:
        if df is not None:
            if hasattr(df, "to_csv"):
                _atomic_write(csv_path, lambda path: df.to_csv(path, index=False, encoding="utf-8-sig"))
                csv_ok = csv_path
            elif isinstance(df, list) and df and isinstance(df[0], dict):
                # best-effort CSV
                keys = sorted({k for r in df for k in r.keys()})
                def write_csv(path):
                    with open(path, "w", newline="", encoding="utf-8-sig") as f:
                        w = csv.DictWriter(f, fieldnames=keys)
                        w.writeheader()
                        for r in df:
                            w.writerow(r)
                _atomic_write(csv_path, write_csv)
                csv_ok = csv_path
    except Exception:
        pass

    return json_ok, csv_ok

def load(uid, base_dir=BASE_DIR):
    """외부 저장 파일을 best-effort로 불러오기 (없으면 (None, None))."""
    _ensure_dir(base_dir)
    uid_s = _safe_uid(uid)
    json_path = os.path.join(base_dir, f"{uid_s}.json")
    csv_path  = os.path.join(base_dir, f"{uid_s}.labs.csv")
    data = None
    try:
        if os.path.exists(json_path):
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
    except Exception:
        data = None
    csv_ok = csv_path if os.path.exists(csv_path) else None
    return data, csv_ok


def save_encrypted(uid, df, base_dir=BASE_DIR):
    """Session-scoped encrypted CSV; never fall back to plaintext."""
    from secure_storage import seal
    path = os.path.join(base_dir, _safe_uid(uid) + ".labs.csv.enc")
    payload = df.to_csv(index=False).encode("utf-8-sig")
    encrypted = seal(payload, uid)
    os.makedirs(base_dir, mode=0o700, exist_ok=True)
    _atomic_write(path, lambda tmp: __import__("pathlib").Path(tmp).write_bytes(encrypted))
    return path


def load_encrypted(uid, base_dir=BASE_DIR):
    from secure_storage import unseal
    from pathlib import Path
    path = Path(base_dir) / (_safe_uid(uid) + ".labs.csv.enc")
    if not path.exists():
        return None
    return unseal(path.read_bytes(), uid)
