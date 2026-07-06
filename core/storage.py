import json
from datetime import datetime
from pathlib import Path
from .paths import MEMORY, REPORTS, INDEX, SEARCH_INDEX, LOGS


def ensure_parent(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)


def read_json(path: Path, default):
    try:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return default


def write_json(path: Path, data):
    ensure_parent(path)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')


def add_memory(text: str):
    data = read_json(MEMORY, {"rules": [], "project_notes": []})
    data.setdefault('project_notes', []).append({
        'created_at': datetime.now().isoformat(timespec='seconds'),
        'text': text
    })
    write_json(MEMORY, data)


def save_report(name: str, content: str):
    REPORTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    path = REPORTS / f'{stamp}_{name}.txt'
    path.write_text(content, encoding='utf-8')
    log_event(f'report saved: {path}')
    return path


def save_index(data):
    write_json(INDEX, data)
    return INDEX


def save_search_index(data):
    write_json(SEARCH_INDEX, data)
    return SEARCH_INDEX


def log_event(message: str):
    LOGS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().isoformat(timespec='seconds')
    with (LOGS / 'fusion_ai.log').open('a', encoding='utf-8') as f:
        f.write(f'[{stamp}] {message}\n')
