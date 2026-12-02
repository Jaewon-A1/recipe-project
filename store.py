"""영수증 기록 저장/불러오기. data/<id>.json + 원본 이미지 사본."""
import json
import os
import shutil
import uuid
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def _path(rec_id, base=None):
    return os.path.join(base or DATA_DIR, f"{rec_id}.json")


def save(record, image_path=None, base=None):
    """기록을 저장하고 id를 돌려준다. record['id']가 있으면 덮어쓴다."""
    base = base or DATA_DIR
    os.makedirs(base, exist_ok=True)
    rec = dict(record)
    if not rec.get("id"):
        # Windows 시계 해상도가 거칠어 시각만으로는 id가 겹칠 수 있으므로 무작위 접미사를 붙인다.
        rec["id"] = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8]
    if image_path and os.path.isfile(image_path):
        ext = os.path.splitext(image_path)[1].lower()
        dest = os.path.join(base, f"{rec['id']}{ext}")
        if os.path.abspath(image_path) != os.path.abspath(dest):
            shutil.copyfile(image_path, dest)
        rec["image"] = os.path.basename(dest)
    rec["saved_at"] = datetime.now().isoformat(timespec="seconds")
    with open(_path(rec["id"], base), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
    return rec["id"]


def load(rec_id, base=None):
    with open(_path(rec_id, base), encoding="utf-8") as f:
        return json.load(f)


def image_path(record, base=None):
    name = record.get("image")
    if not name:
        return None
    p = os.path.join(base or DATA_DIR, name)
    return p if os.path.isfile(p) else None


def delete(rec_id, base=None):
    """기록 파일과 이미지 사본을 지운다."""
    base = base or DATA_DIR
    try:
        rec = load(rec_id, base)
    except (OSError, json.JSONDecodeError):
        rec = {}
    img = image_path(rec, base)
    if img:
        os.remove(img)
    p = _path(rec_id, base)
    if os.path.isfile(p):
        os.remove(p)


def list_records(base=None):
    """저장된 기록을 최근 저장 순으로 돌려준다."""
    base = base or DATA_DIR
    if not os.path.isdir(base):
        return []
    out = []
    for name in os.listdir(base):
        if name.endswith(".json"):
            try:
                out.append(load(name[:-5], base))
            except (OSError, json.JSONDecodeError):
                continue
    return sorted(out, key=lambda r: r.get("saved_at", ""), reverse=True)
