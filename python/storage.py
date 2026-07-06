import json
from datetime import datetime
from pathlib import Path
from paths import MEMORY, INDEX, REPORTS


def read_json(path: Path, fallback):
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return fallback


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def add_memory(note: str):
    data = read_json(MEMORY, {"project_notes": [], "learned_corrections": []})
    data.setdefault('project_notes', []).append({
        'date': datetime.now().isoformat(timespec='seconds'),
        'note': note
    })
    write_json(MEMORY, data)
    return data


def save_report(title: str, content: str):
    REPORTS.mkdir(parents=True, exist_ok=True)
    safe = ''.join(c if c.isalnum() or c in '-_' else '_' for c in title.lower())[:60]
    path = REPORTS / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{safe}.txt"
    path.write_text(content, encoding='utf-8')
    return path
