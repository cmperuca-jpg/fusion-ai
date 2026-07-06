import json
from pathlib import Path
from datetime import datetime
from paths import FUSION_ERP, INDEX
from storage import write_json

TEXT_EXTS = {'.js','.mjs','.html','.css','.json','.txt','.md','.env','.example'}
IGNORE_DIRS = {'node_modules','.git','dist','build','.next','coverage','backups'}


def iter_files(root: Path):
    for path in root.rglob('*'):
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix.lower() in TEXT_EXTS:
            yield path


def scan_project(root: Path = FUSION_ERP):
    if not root.exists():
        return {"ok": False, "message": f"Projeto não encontrado em {root}", "files": []}
    files = []
    totals = {}
    for file in iter_files(root):
        rel = file.relative_to(root).as_posix()
        ext = file.suffix.lower() or '[sem_ext]'
        totals[ext] = totals.get(ext, 0) + 1
        try:
            text = file.read_text(encoding='utf-8', errors='ignore')
        except Exception:
            text = ''
        files.append({
            'path': rel,
            'ext': ext,
            'size': file.stat().st_size,
            'lines': text.count('\n') + 1 if text else 0,
            'signals': detect_signals(text, rel)
        })
    data = {
        'ok': True,
        'root': str(root),
        'scanned_at': datetime.now().isoformat(timespec='seconds'),
        'total_files': len(files),
        'totals_by_ext': totals,
        'files': files
    }
    write_json(INDEX, data)
    return data


def detect_signals(text: str, rel: str):
    signals = []
    lower = text.lower()
    if 'service-worker' in lower or 'serviceworker' in lower:
        signals.append('pwa/service-worker')
    if 'manifest' in lower or rel.endswith('.webmanifest'):
        signals.append('pwa/manifest')
    if 'localstorage' in lower:
        signals.append('localStorage')
    if 'fetch(' in lower:
        signals.append('fetch/api')
    if 'router' in lower or '.routes.' in rel:
        signals.append('routes')
    if 'financeiro' in lower or 'mensalidade' in lower:
        signals.append('financeiro')
    if 'treino' in lower or 'exercicio' in lower:
        signals.append('treinos')
    if 'professor' in lower:
        signals.append('portal-professor')
    if 'aluno' in lower:
        signals.append('portal-aluno')
    return signals
