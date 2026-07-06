import json
from core.paths import INDEX, SEARCH_INDEX
from core.storage import read_json


def _parse_manifest(text):
    try:
        return json.loads(text)
    except Exception:
        return {}


def audit_pwa():
    index = read_json(INDEX, {})
    search = read_json(SEARCH_INDEX, {})
    if not index.get('ok'):
        return 'Índice não encontrado. Execute /scan antes de /pwa.'
    docs = search.get('docs', [])
    manifests = [d for d in docs if d.get('ext') == '.webmanifest' or 'manifest' in d.get('relative_path','').lower()]
    sw = [d for d in docs if 'service-worker' in d.get('relative_path','').lower() or d.get('relative_path','').lower().endswith('/sw.js')]
    lines = ['AUDITORIA PWA V2 - Fusion ERP']
    lines.append(f'Manifestos encontrados: {len(manifests)}')
    used_scopes = {}
    used_start = {}
    used_names = {}
    for d in manifests:
        m = _parse_manifest(d.get('text',''))
        path = d.get('relative_path')
        name = m.get('name') or '(sem name)'
        short = m.get('short_name') or '(sem short_name)'
        scope = m.get('scope') or '(sem scope)'
        start = m.get('start_url') or '(sem start_url)'
        app_id = m.get('id') or '(sem id)'
        icons = m.get('icons') or []
        used_scopes.setdefault(scope, []).append(path)
        used_start.setdefault(start, []).append(path)
        used_names.setdefault(name, []).append(path)
        lines.append(f'- {path} | name={name} | short={short} | id={app_id} | scope={scope} | start_url={start} | icons={len(icons)}')
        missing = [k for k, v in [('name', name), ('short_name', short), ('scope', scope), ('start_url', start), ('id', app_id)] if str(v).startswith('(sem')]
        if missing:
            lines.append(f'  Atenção: campos ausentes: {", ".join(missing)}')
    lines.append(f'\nService workers encontrados: {len(sw)}')
    for d in sw:
        text = d.get('text','')
        cache_markers = []
        for marker in ['CACHE_NAME', 'caches.open', 'skipWaiting', 'clients.claim', 'install', 'fetch']:
            if marker in text:
                cache_markers.append(marker)
        lines.append(f'- {d.get("relative_path")} | marcadores: {", ".join(cache_markers) if cache_markers else "sem marcadores principais"}')
    lines.append('\nConflitos prováveis:')
    conflict = False
    for label, group in [('scope', used_scopes), ('start_url', used_start), ('name', used_names)]:
        for value, paths in group.items():
            if value and not value.startswith('(sem') and len(paths) > 1:
                conflict = True
                lines.append(f'- {label} repetido: {value} -> {paths}')
    if not conflict:
        lines.append('- Nenhum conflito direto de name/scope/start_url encontrado nos manifestos indexados.')
    lines.append('\nRegra: Portal Aluno, Portal Professor e Sistema precisam de id, scope, start_url, ícones e cache separados.')
    return '\n'.join(lines)
