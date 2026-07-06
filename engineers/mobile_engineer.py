import json
import re
import shutil
import difflib
from datetime import datetime
from pathlib import Path

from core.paths import FUSION_ERP, BACKUPS, REPORTS, SEARCH_INDEX
from core.storage import read_json

LAST_STATE = REPORTS / 'last_mobile_engineering.json'
MOBILE_CSS = Path('public/assets/css/fusion-mobile-engine.css')
LINK_HREF = '/assets/css/fusion-mobile-engine.css'

PRIORITY_PAGES = [
    Path('public/pages/portal-aluno/index.html'),
    Path('public/pages/professor-painel/index.html'),
    Path('public/pages/login/index.html'),
]

ENGINE_CSS = r'''/* Fusion AI Mobile Engine v1.4.0
   Correções globais seguras para reduzir estouro lateral em telas pequenas.
   Este arquivo é aditivo: não remove estilos existentes. */

:root {
  --fusion-mobile-safe-gap: 12px;
}

html,
body {
  max-width: 100%;
  overflow-x: hidden;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

img,
video,
canvas,
svg,
iframe {
  max-width: 100%;
  height: auto;
}

table {
  max-width: 100%;
}

.fusion-mobile-scroll,
.table-wrap,
.table-responsive,
.tabela-wrap,
.tabela-responsiva {
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

@media (max-width: 768px) {
  body {
    min-width: 0 !important;
  }

  .container,
  .content,
  .main,
  .page,
  .panel,
  .card,
  .modal,
  .modal-content,
  .drawer,
  .sidebar,
  .layout,
  .grid,
  .row {
    max-width: 100% !important;
  }

  .modal,
  .modal-content,
  dialog {
    width: calc(100vw - 24px) !important;
    max-width: calc(100vw - 24px) !important;
    margin-left: auto !important;
    margin-right: auto !important;
  }

  input,
  select,
  textarea,
  button {
    max-width: 100%;
  }

  button,
  .btn,
  [role="button"] {
    min-height: 40px;
    touch-action: manipulation;
  }
}

@media (max-width: 480px) {
  .hide-mobile,
  .desktop-only {
    display: none !important;
  }

  .mobile-stack,
  .actions,
  .toolbar,
  .button-row {
    flex-wrap: wrap !important;
    gap: var(--fusion-mobile-safe-gap);
  }

  .mobile-stack > *,
  .actions > *,
  .toolbar > *,
  .button-row > * {
    max-width: 100%;
  }
}
'''


def _now():
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def _read_text(path: Path):
    return path.read_text(encoding='utf-8', errors='ignore')


def _write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _find_html_pages(root: Path):
    pages_root = root / 'public' / 'pages'
    if not pages_root.exists():
        return []
    pages = sorted(pages_root.glob('*/index.html'))
    priority = [root / p for p in PRIORITY_PAGES if (root / p).exists()]
    rest = [p for p in pages if p not in priority]
    return priority + rest


def _has_mobile_link(text: str):
    return LINK_HREF in text


def _inject_mobile_link(text: str):
    if _has_mobile_link(text):
        return text
    link = f'<link rel="stylesheet" href="{LINK_HREF}">\n'
    if '</head>' in text:
        return text.replace('</head>', link + '</head>', 1)
    if '</HEAD>' in text:
        return text.replace('</HEAD>', link + '</HEAD>', 1)
    return link + text


def _risk_notes(text: str, ext: str):
    low = text.lower()
    notes = []
    if ext == '.html' and 'name="viewport"' not in low and "name='viewport'" not in low:
        notes.append('HTML sem meta viewport')
    if re.search(r'width\s*:\s*\d{3,4}px', low):
        notes.append('largura fixa em px')
    if re.search(r'min-width\s*:\s*\d{3,4}px', low):
        notes.append('min-width fixo')
    if '100vw' in low:
        notes.append('100vw pode gerar overflow')
    if '<table' in low:
        notes.append('tabela pode estourar mobile')
    if 'position: absolute' in low:
        notes.append('position absolute exige revisão')
    if 'overflow-x: hidden' not in low and ext in ('.css', '.html') and any(k in low for k in ['modal', 'sidebar', 'drawer', 'painel', 'portal']):
        notes.append('sem contenção evidente de overflow-x')
    return notes


def _collect_findings(root: Path):
    findings = []
    search = read_json(SEARCH_INDEX, {})
    docs = search.get('docs') or []
    for d in docs:
        rel = d.get('relative_path') or ''
        ext = d.get('ext') or Path(rel).suffix.lower()
        if ext not in ('.html', '.css', '.js', '.mjs'):
            continue
        text = d.get('text') or ''
        notes = _risk_notes(text, ext)
        if notes:
            findings.append({
                'rel': rel,
                'module': d.get('module', 'Sistema'),
                'notes': notes[:6],
            })
    if not findings:
        for path in list(root.glob('public/pages/*/index.html')) + list(root.glob('public/assets/css/*.css')):
            text = _read_text(path)
            notes = _risk_notes(text, path.suffix.lower())
            if notes:
                findings.append({'rel': str(path.relative_to(root)), 'module': 'Sistema', 'notes': notes[:6]})
    return findings


def _collect_changes(root: Path):
    changes = []
    css_path = root / MOBILE_CSS
    old_css = _read_text(css_path) if css_path.exists() else ''
    if old_css != ENGINE_CSS:
        changes.append({
            'type': 'write',
            'path': str(css_path),
            'rel': str(MOBILE_CSS),
            'old': old_css,
            'new': ENGINE_CSS,
            'reason': 'Criar CSS global aditivo para reduzir estouro lateral e melhorar controles em telas pequenas.'
        })

    for page in _find_html_pages(root):
        old = _read_text(page)
        new = _inject_mobile_link(old)
        if old != new:
            changes.append({
                'type': 'write',
                'path': str(page),
                'rel': str(page.relative_to(root)),
                'old': old,
                'new': new,
                'reason': f'Carregar {LINK_HREF} para correções mobile globais.'
            })
    return changes


def _format_plan(changes, findings):
    lines = [
        'Plano Mobile Engine v1.4.0',
        '',
        'Modo seguro: dry-run não altera arquivos.',
        'Ao aplicar, a Fusion AI cria backup antes de editar.',
        '',
        f'Achados mobile detectados: {len(findings)}',
        f'Alterações previstas: {len(changes)}',
        ''
    ]
    if findings:
        lines.append('Principais achados:')
        for f in findings[:80]:
            lines.append(f'- {f["rel"]} [{f.get("module", "Sistema")}] -> ' + '; '.join(f['notes']))
        lines.append('')
    if changes:
        lines.append('Plano de alteração:')
        for i, ch in enumerate(changes, 1):
            lines.append(f'{i}. {ch["type"].upper()} {ch["rel"]}')
            lines.append(f'   Motivo: {ch["reason"]}')
    else:
        lines.append('Nenhuma alteração automática necessária.')
    lines.extend(['', 'Próximos comandos:', '/mobile --aplicar', '/testar-mobile', '/diff', '/rollback'])
    return '\n'.join(lines)


def mobile_dry_run():
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    findings = _collect_findings(FUSION_ERP)
    changes = _collect_changes(FUSION_ERP)
    return _format_plan(changes, findings)


def _backup_files(root: Path, changes):
    stamp = _now()
    backup_dir = BACKUPS / f'mobile_{stamp}'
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


def mobile_aplicar():
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    changes = _collect_changes(FUSION_ERP)
    if not changes:
        return 'Nenhuma alteração mobile necessária.'
    backup_dir, backed = _backup_files(FUSION_ERP, changes)
    applied = []
    for ch in changes:
        if ch['type'] == 'write':
            _write_text(Path(ch['path']), ch['new'])
            applied.append(ch)
    LAST_STATE.parent.mkdir(parents=True, exist_ok=True)
    LAST_STATE.write_text(json.dumps({
        'timestamp': _now(),
        'engine': 'mobile',
        'project': str(FUSION_ERP),
        'backup_dir': str(backup_dir),
        'applied': [{'type': x['type'], 'rel': x['rel'], 'reason': x['reason']} for x in applied],
        'backed': backed,
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['Correção Mobile aplicada com backup.', '', f'Backup: {backup_dir}', f'Arquivos alterados: {len(applied)}', '']
    lines.extend(f'- {ch["type"].upper()} {ch["rel"]}' for ch in applied)
    lines.extend(['', 'Próximos testes:', '/testar-mobile', '/diff'])
    return '\n'.join(lines)


def testar_mobile():
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    lines = ['Teste Mobile Engine v1.4.0', '']
    ok = True
    css_path = FUSION_ERP / MOBILE_CSS
    if css_path.exists():
        css = _read_text(css_path)
        lines.append(f'OK CSS mobile: {MOBILE_CSS}')
        for token in ['overflow-x: hidden', 'box-sizing: border-box', '@media (max-width: 768px)', 'max-width: 100%']:
            if token in css:
                lines.append(f'  OK regra: {token}')
            else:
                ok = False
                lines.append(f'  ERRO regra ausente: {token}')
    else:
        ok = False
        lines.append(f'ERRO CSS mobile não encontrado: {MOBILE_CSS}')

    lines.append('')
    for rel in PRIORITY_PAGES:
        path = FUSION_ERP / rel
        lines.append(f'[{rel}]')
        if not path.exists():
            lines.append('  Aviso: página não encontrada.')
            continue
        text = _read_text(path)
        if LINK_HREF in text:
            lines.append(f'  OK link mobile: {LINK_HREF}')
        else:
            ok = False
            lines.append(f'  ERRO link mobile ausente: {LINK_HREF}')
        if 'name="viewport"' in text.lower() or "name='viewport'" in text.lower():
            lines.append('  OK viewport')
        else:
            ok = False
            lines.append('  ERRO viewport ausente')
        lines.append('')

    remaining = _collect_findings(FUSION_ERP)
    lines.append(f'Achados mobile restantes no índice atual: {len(remaining)}')
    if remaining:
        lines.append('Observação: rode /scan novamente após aplicar para atualizar o índice antes de interpretar este número.')
        for f in remaining[:30]:
            lines.append(f'- {f["rel"]} -> ' + '; '.join(f['notes']))
    lines.append('')
    lines.append('Resultado: Mobile Engine aplicado corretamente.' if ok else 'Resultado: ainda há pendências mobile básicas.')
    return '\n'.join(lines)


def mostrar_diff_mobile():
    if not LAST_STATE.exists():
        return 'Nenhum estado mobile encontrado. Execute /mobile --aplicar primeiro.'
    state = json.loads(LAST_STATE.read_text(encoding='utf-8'))
    backup_dir = Path(state['backup_dir'])
    lines = ['Diff da última correção Mobile', '', f'Backup usado: {backup_dir}', '']
    for item in state.get('applied', []):
        rel = item['rel']
        current = FUSION_ERP / rel
        old = backup_dir / rel
        lines.append(f'--- {rel}')
        old_text = _read_text(old).splitlines() if old.exists() else []
        new_text = _read_text(current).splitlines() if current.exists() else []
        diff = list(difflib.unified_diff(old_text, new_text, fromfile='backup/' + rel, tofile='atual/' + rel, lineterm=''))
        lines.extend(diff[:240] if diff else ['Sem diferença textual.'])
        if len(diff) > 240:
            lines.append('... diff truncado ...')
        lines.append('')
    return '\n'.join(lines)


def rollback_mobile():
    if not LAST_STATE.exists():
        return 'Nenhum backup mobile conhecido para restaurar.'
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
        rel = item['rel']
        dst = FUSION_ERP / rel
        if rel not in restored and dst.exists() and not (backup_dir / rel).exists():
            dst.unlink()
            restored.append(rel + ' (removido, não existia no backup)')
    return 'Rollback Mobile concluído.\n\nArquivos restaurados:\n- ' + '\n- '.join(restored) if restored else 'Rollback Mobile executado, mas nenhum arquivo foi restaurado.'
