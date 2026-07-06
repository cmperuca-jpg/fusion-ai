import re
import hashlib
from pathlib import Path
from collections import Counter, defaultdict
from core.paths import FUSION_ERP, CONFIG
from core.storage import read_json, save_index, save_search_index, log_event

SKIP_DIRS = {'node_modules', '.git', 'dist', 'build', '.venv', '__pycache__', '.next', 'coverage'}
ROUTE_RE = re.compile(r"(?:app\.(?:get|post|put|delete|patch)|router\.(?:get|post|put|delete|patch))\s*\(\s*['\"]([^'\"]+)", re.I)
FUNC_RE = re.compile(r"(?:function\s+([A-Za-z0-9_$]+)\s*\(|(?:const|let|var)\s+([A-Za-z0-9_$]+)\s*=\s*(?:async\s*)?\(|export\s+(?:async\s+)?function\s+([A-Za-z0-9_$]+))")
CLASS_RE = re.compile(r"class\s+([A-Za-z0-9_$]+)")
IMPORT_RE = re.compile(r"(?:import\s+.*?from\s+['\"]([^'\"]+)['\"]|require\(['\"]([^'\"]+)['\"]\))")


def should_skip(path: Path):
    return any(part in SKIP_DIRS for part in path.parts)


def read_text_safe(path: Path, max_kb: int):
    try:
        if path.stat().st_size > max_kb * 1024:
            return ''
        return path.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return ''


def classify_module(rel: str):
    low = rel.lower().replace('\\', '/')
    if 'portal-aluno' in low or '/aluno' in low:
        return 'Portal Aluno'
    if 'professor' in low:
        return 'Portal Professor'
    if 'mobile' in low:
        return 'Mobile'
    if 'manifest' in low or 'service-worker' in low or low.endswith('.webmanifest'):
        return 'PWA'
    if 'treino' in low or 'treinos' in low:
        return 'Treinos'
    if 'financeiro' in low or 'pagamento' in low or 'mensalidade' in low:
        return 'Financeiro'
    if 'matricula' in low or 'aluno' in low:
        return 'Matrículas/Alunos'
    return 'Sistema'


def extract_symbols(text: str, ext: str):
    symbols = {
        'routes': ROUTE_RE.findall(text)[:60],
        'functions': [x for tup in FUNC_RE.findall(text) for x in tup if x][:80],
        'classes': CLASS_RE.findall(text)[:40],
        'imports': [(a or b) for a, b in IMPORT_RE.findall(text)][:80]
    }
    if ext in ('.html', '.css'):
        symbols['ids'] = re.findall(r'id=["\']([^"\']+)["\']', text)[:60]
        symbols['classes_html'] = re.findall(r'class=["\']([^"\']+)["\']', text)[:60]
    return symbols


def file_findings(path: Path, rel: str, ext: str, text: str):
    low = text.lower()
    findings = []
    if 'manifest' in path.name.lower() or ext == '.webmanifest':
        findings.append({'type': 'pwa_manifest_candidate', 'path': str(path)})
    if 'service-worker' in path.name.lower() or path.name.lower() in ('sw.js', 'serviceworker.js'):
        findings.append({'type': 'service_worker_candidate', 'path': str(path)})
    if '@media' in text or 'viewport' in low or 'mobile' in low:
        findings.append({'type': 'mobile_relevant_file', 'path': str(path)})
    if any(x in low for x in ['width: 1200', 'min-width:', 'overflow-x', '100vw', 'position: absolute']):
        findings.append({'type': 'mobile_risk', 'path': str(path)})
    if '<table' in low:
        findings.append({'type': 'mobile_table_review', 'path': str(path)})
    if 'register(' in low and 'serviceworker' in low:
        findings.append({'type': 'service_worker_registration', 'path': str(path)})
    return findings


def scan_project():
    cfg = read_json(CONFIG, {})
    allowed = set(cfg.get('scan_allowed_ext', []))
    max_kb = int(cfg.get('scan_max_file_kb', 512))
    if not FUSION_ERP.exists():
        return {'ok': False, 'message': f'Projeto não encontrado em: {FUSION_ERP}. Use /projeto primeiro.'}

    files = []
    search_docs = []
    ext_counter = Counter()
    module_counter = Counter()
    findings = []

    for path in FUSION_ERP.rglob('*'):
        if not path.is_file() or should_skip(path):
            continue
        rel = path.relative_to(FUSION_ERP).as_posix()
        ext = path.suffix.lower()
        ext_counter[ext or '(sem extensão)'] += 1
        module = classify_module(rel)
        module_counter[module] += 1
        item = {
            'path': str(path),
            'relative_path': rel,
            'name': path.name,
            'ext': ext,
            'module': module,
            'size': path.stat().st_size
        }
        if ext in allowed:
            text = read_text_safe(path, max_kb)
            if text:
                digest = hashlib.sha1(text.encode('utf-8', errors='ignore')).hexdigest()
                item['sha1'] = digest
                item['preview'] = text[:2200]
                item['symbols'] = extract_symbols(text, ext)
                item_findings = file_findings(path, rel, ext, text)
                findings.extend(item_findings)
                search_docs.append({
                    'path': str(path),
                    'relative_path': rel,
                    'module': module,
                    'ext': ext,
                    'size': item['size'],
                    'sha1': digest,
                    'text': text[:12000],
                    'symbols': item['symbols'],
                    'findings': item_findings
                })
        files.append(item)

    by_name = defaultdict(list)
    by_hash = defaultdict(list)
    for f in files:
        by_name[f['name']].append(f['path'])
        if f.get('sha1'):
            by_hash[f['sha1']].append(f['path'])
    duplicates = {name: paths for name, paths in by_name.items() if len(paths) > 1}
    exact_duplicates = {sha: paths for sha, paths in by_hash.items() if len(paths) > 1}

    data = {
        'ok': True,
        'version': 'scanner-v2',
        'project_root': str(FUSION_ERP),
        'total_files': len(files),
        'indexed_content_files': len(search_docs),
        'totals_by_ext': dict(ext_counter),
        'totals_by_module': dict(module_counter),
        'duplicates': duplicates,
        'exact_duplicates': exact_duplicates,
        'findings': findings,
        'files': files
    }
    save_index(data)
    save_search_index({'ok': True, 'version': 'search-index-v1', 'docs': search_docs})
    log_event(f'scan completed: {len(files)} files, {len(search_docs)} content indexed')
    return data
