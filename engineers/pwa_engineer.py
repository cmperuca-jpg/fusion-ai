import json
import re
import shutil
import difflib
from datetime import datetime
from pathlib import Path

from core.paths import FUSION_ERP, BACKUPS, REPORTS

LAST_STATE = REPORTS / 'last_pwa_engineering.json'

CANONICAL = {
    'aluno': {
        'file': Path('public/manifests/manifest-aluno.webmanifest'),
        'legacy': [Path('public/manifest-aluno.webmanifest')],
        'name': 'Fusion ERP Aluno',
        'short_name': 'Aluno',
        'id': '/pwa/aluno',
        'scope': '/pages/portal-aluno/',
        'start_url': '/pages/portal-aluno/',
        'description': 'Portal do Aluno - Fusion ERP',
    },
    'professor': {
        'file': Path('public/manifests/manifest-professor.webmanifest'),
        'legacy': [Path('public/manifest-professor.webmanifest')],
        'name': 'Fusion ERP Professor',
        'short_name': 'Professor',
        'id': '/pwa/professor',
        'scope': '/pages/professor-painel/',
        'start_url': '/pages/professor-painel/',
        'description': 'Portal do Professor - Fusion ERP',
    },
    'sistema': {
        'file': Path('public/manifests/manifest-sistema.webmanifest'),
        'legacy': [
            Path('public/manifest-sistema.webmanifest'),
            Path('public/manifest.webmanifest'),
            Path('public/manifests/manifest.webmanifest'),
        ],
        'name': 'Fusion ERP Sistema',
        'short_name': 'Sistema',
        'id': '/pwa/sistema',
        'scope': '/pages/login/',
        'start_url': '/pages/login/',
        'description': 'Sistema Fusion ERP',
    },
}

HTML_MANIFEST_TARGETS = {
    Path('public/pages/portal-aluno/index.html'): '/manifests/manifest-aluno.webmanifest',
    Path('public/pages/professor-painel/index.html'): '/manifests/manifest-professor.webmanifest',
    Path('public/pages/login/index.html'): '/manifests/manifest-sistema.webmanifest',
}

DEFAULT_ICONS = [
    {'src': '/assets/pwa/icon-192.png', 'sizes': '192x192', 'type': 'image/png'},
    {'src': '/assets/pwa/icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
]


def _now():
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def _read_text(path: Path):
    return path.read_text(encoding='utf-8', errors='ignore')


def _write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _load_json(path: Path):
    try:
        return json.loads(_read_text(path))
    except Exception:
        return {}


def _dump_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + '\n'


def _manifest_patch(kind, root):
    spec = CANONICAL[kind]
    path = root / spec['file']
    data = _load_json(path) if path.exists() else {}

    data['name'] = spec['name']
    data['short_name'] = spec['short_name']
    data['id'] = spec['id']
    data['scope'] = spec['scope']
    data['start_url'] = spec['start_url']
    data['description'] = data.get('description') or spec['description']
    data['display'] = data.get('display') or 'standalone'
    data['theme_color'] = data.get('theme_color') or '#111827'
    data['background_color'] = data.get('background_color') or '#111827'

    icons = data.get('icons')
    if not isinstance(icons, list) or not icons:
        data['icons'] = DEFAULT_ICONS

    return path, _dump_json(data)


def _patch_html_manifest(text, manifest_href):
    pattern = re.compile(r'<link[^>]+rel=["\']manifest["\'][^>]*>', re.IGNORECASE)
    repl = f'<link rel="manifest" href="{manifest_href}">'
    if pattern.search(text):
        return pattern.sub(repl, text, count=1)
    insert = f'  {repl}\n'
    if '</head>' in text:
        return text.replace('</head>', insert + '</head>', 1)
    return insert + text


def _collect_changes(root):
    changes = []
    for kind in CANONICAL:
        path, new_text = _manifest_patch(kind, root)
        old_text = _read_text(path) if path.exists() else ''
        if old_text != new_text:
            changes.append({
                'type': 'write',
                'path': str(path),
                'rel': str(path.relative_to(root)),
                'old': old_text,
                'new': new_text,
                'reason': f'Ajustar manifesto PWA {kind}: id, scope, start_url e metadados separados.'
            })

        for legacy in CANONICAL[kind]['legacy']:
            legacy_path = root / legacy
            if legacy_path.exists():
                changes.append({
                    'type': 'archive',
                    'path': str(legacy_path),
                    'rel': str(legacy_path.relative_to(root)),
                    'old': _read_text(legacy_path),
                    'new': '',
                    'reason': 'Arquivar manifesto duplicado fora de public/manifests.'
                })

    for rel, href in HTML_MANIFEST_TARGETS.items():
        path = root / rel
        if not path.exists():
            continue
        old_text = _read_text(path)
        new_text = _patch_html_manifest(old_text, href)
        if old_text != new_text:
            changes.append({
                'type': 'write',
                'path': str(path),
                'rel': str(path.relative_to(root)),
                'old': old_text,
                'new': new_text,
                'reason': f'Garantir referência ao manifesto correto: {href}'
            })
    return changes


def _format_plan(changes):
    if not changes:
        return 'Nenhuma alteração PWA necessária.'
    lines = [
        'Plano de correção PWA v1.3.0',
        '',
        'Modo seguro: dry-run não altera arquivos.',
        'Ao aplicar, a Fusion AI cria backup antes de editar.',
        '',
        f'Total de alterações previstas: {len(changes)}',
        ''
    ]
    for i, ch in enumerate(changes, 1):
        lines.append(f'{i}. {ch["type"].upper()} {ch["rel"]}')
        lines.append(f'   Motivo: {ch["reason"]}')
    lines.extend(['', 'Próximos comandos:', '/corrigir-pwa --aplicar', '/testar-pwa', '/diff', '/rollback'])
    return '\n'.join(lines)


def corrigir_pwa_dry_run():
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    return _format_plan(_collect_changes(FUSION_ERP))


def _backup_files(root, changes):
    stamp = _now()
    backup_dir = BACKUPS / f'pwa_{stamp}'
    backup_dir.mkdir(parents=True, exist_ok=True)
    backed = []
    for ch in changes:
        src = Path(ch['path'])
        dst = backup_dir / ch['rel']
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            backed.append({'rel': ch['rel'], 'backup': str(dst)})
    return backup_dir, backed


def corrigir_pwa_aplicar():
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    changes = _collect_changes(FUSION_ERP)
    if not changes:
        return 'Nenhuma alteração PWA necessária.'

    backup_dir, backed = _backup_files(FUSION_ERP, changes)
    archived_dir = backup_dir / '_arquivados_manifestos_duplicados'
    applied = []

    for ch in changes:
        path = Path(ch['path'])
        if ch['type'] == 'write':
            _write_text(path, ch['new'])
            applied.append(ch)
        elif ch['type'] == 'archive' and path.exists():
            archived = archived_dir / ch['rel']
            archived.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, archived)
            path.unlink()
            applied.append(ch)

    LAST_STATE.parent.mkdir(parents=True, exist_ok=True)
    LAST_STATE.write_text(json.dumps({
        'timestamp': _now(),
        'project': str(FUSION_ERP),
        'backup_dir': str(backup_dir),
        'applied': [{'type': x['type'], 'rel': x['rel'], 'reason': x['reason']} for x in applied],
        'backed': backed,
    }, ensure_ascii=False, indent=2), encoding='utf-8')

    lines = ['Correção PWA aplicada com backup.', '', f'Backup: {backup_dir}', f'Arquivos alterados/arquivados: {len(applied)}', '']
    lines.extend(f'- {ch["type"].upper()} {ch["rel"]}' for ch in applied)
    lines.extend(['', 'Próximos testes:', '/testar-pwa', '/diff'])
    return '\n'.join(lines)


def testar_pwa():
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'

    lines = ['Teste PWA v1.3.0', '']
    ok = True
    ids, scopes, starts, names = {}, {}, {}, {}

    for kind, spec in CANONICAL.items():
        rel = spec['file']
        path = FUSION_ERP / rel
        lines.append(f'[{kind}] {rel}')
        if not path.exists():
            ok = False
            lines.append('  ERRO: manifesto não encontrado.')
            continue
        data = _load_json(path)
        for key, expected in [('id', spec['id']), ('scope', spec['scope']), ('start_url', spec['start_url']), ('name', spec['name'])]:
            value = data.get(key)
            if value == expected:
                lines.append(f'  OK {key}: {value}')
            else:
                ok = False
                lines.append(f'  ERRO {key}: esperado {expected}, encontrado {value}')
        icons = data.get('icons')
        if isinstance(icons, list) and icons:
            lines.append(f'  OK icons: {len(icons)} item(ns)')
        else:
            ok = False
            lines.append('  ERRO icons: vazio ou inválido')
        ids.setdefault(data.get('id'), []).append(str(rel))
        scopes.setdefault(data.get('scope'), []).append(str(rel))
        starts.setdefault(data.get('start_url'), []).append(str(rel))
        names.setdefault(data.get('name'), []).append(str(rel))
        lines.append('')

    for label, mapping in [('id', ids), ('scope', scopes), ('start_url', starts), ('name', names)]:
        dups = [(value, files) for value, files in mapping.items() if value and len(files) > 1]
        if dups:
            ok = False
            lines.append(f'Duplicidades em {label}:')
            for value, files in dups:
                lines.append(f'- {value}: {files}')
            lines.append('')

    legacy_found = []
    for spec in CANONICAL.values():
        for legacy in spec['legacy']:
            if (FUSION_ERP / legacy).exists():
                legacy_found.append(str(legacy))
    if legacy_found:
        ok = False
        lines.append('Manifestos duplicados ainda encontrados:')
        lines.extend(f'- {x}' for x in legacy_found)
        lines.append('')

    lines.append('Resultado: PWA separado corretamente.' if ok else 'Resultado: ainda há pendências PWA.')
    return '\n'.join(lines)


def mostrar_diff():
    if not LAST_STATE.exists():
        return 'Nenhum estado anterior encontrado. Execute /corrigir-pwa --aplicar primeiro.'
    state = json.loads(LAST_STATE.read_text(encoding='utf-8'))
    backup_dir = Path(state['backup_dir'])
    lines = ['Diff da última correção PWA', '', f'Backup usado: {backup_dir}', '']
    for item in state.get('applied', []):
        rel = item['rel']
        current = FUSION_ERP / rel
        old = backup_dir / rel
        lines.append(f'--- {rel}')
        if item['type'] == 'archive' and not current.exists():
            lines.append('Arquivo arquivado/removido do local original.')
            lines.append('')
            continue
        old_text = _read_text(old).splitlines() if old.exists() else []
        new_text = _read_text(current).splitlines() if current.exists() else []
        diff = list(difflib.unified_diff(old_text, new_text, fromfile='backup/' + rel, tofile='atual/' + rel, lineterm=''))
        lines.extend(diff[:220] if diff else ['Sem diferença textual.'])
        if len(diff) > 220:
            lines.append('... diff truncado ...')
        lines.append('')
    return '\n'.join(lines)


def rollback_ultimo_backup():
    if not LAST_STATE.exists():
        return 'Nenhum backup conhecido para restaurar.'
    state = json.loads(LAST_STATE.read_text(encoding='utf-8'))
    backup_dir = Path(state['backup_dir'])
    if not backup_dir.exists():
        return f'Backup não encontrado: {backup_dir}'
    restored = []
    for item in state.get('backed', []):
        rel = item['rel']
        src = backup_dir / rel
        dst = FUSION_ERP / rel
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored.append(rel)
    for item in state.get('applied', []):
        if item['type'] == 'archive' and item['rel'] not in restored:
            archived = backup_dir / '_arquivados_manifestos_duplicados' / item['rel']
            dst = FUSION_ERP / item['rel']
            if archived.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(archived, dst)
                restored.append(item['rel'])
    return 'Rollback concluído.\n\nArquivos restaurados:\n- ' + '\n- '.join(restored) if restored else 'Rollback executado, mas nenhum arquivo foi restaurado.'
