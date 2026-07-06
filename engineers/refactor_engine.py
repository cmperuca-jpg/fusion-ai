import json
import re
import shutil
import difflib
from datetime import datetime
from pathlib import Path

from core.paths import FUSION_ERP, BACKUPS, REPORTS, SEARCH_INDEX
from core.storage import read_json, log_event

LAST_STATE = REPORTS / 'last_refactor_engineering.json'

MODULE_ALIASES = {
    'portal aluno': ['portal-aluno', 'portal_aluno', 'aluno'],
    'portal-aluno': ['portal-aluno', 'portal_aluno', 'aluno'],
    'professor': ['professor-painel', 'portal-professor', 'professor'],
    'portal professor': ['professor-painel', 'portal-professor', 'professor'],
    'financeiro': ['financeiro', 'pagamentos', 'mensalidades', 'recebimentos', 'caixa'],
    'treinos': ['treinos', 'treinos-v3', 'treinos-v4', 'modelos-treino'],
    'pwa': ['manifest', 'pwa', 'service-worker', 'sw.js'],
    'avaliacao': ['avaliacoes', 'avaliacao'],
    'avaliações': ['avaliacoes', 'avaliacao'],
    'matriculas': ['matriculas', 'alunos'],
    'matrículas': ['matriculas', 'alunos'],
}

REFACTOR_CSS_TEMPLATE = '''/* Fusion AI Refactor Engine v1.5.0
   Módulo: {module_name}
   Correções direcionadas e aditivas. Não remove estilos originais. */

html,
body {{
  max-width: 100%;
  overflow-x: hidden;
}}

*,
*::before,
*::after {{
  box-sizing: border-box;
}}

img,
video,
canvas,
svg,
iframe {{
  max-width: 100%;
  height: auto;
}}

.{slug}-refactor-safe,
.fusion-refactor-safe {{
  max-width: 100%;
}}

@media (max-width: 768px) {{
  body {{
    min-width: 0 !important;
  }}

  main,
  .main,
  .page,
  .content,
  .container,
  .fusion-shell,
  .portal-shell,
  .dashboard,
  .panel,
  .card,
  .section,
  .grid,
  .row {{
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
  }}

  table {{
    display: block;
    width: 100%;
    max-width: 100%;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }}

  thead,
  tbody,
  tr {{
    max-width: 100%;
  }}

  .actions,
  .toolbar,
  .button-row,
  .form-actions,
  .filters,
  .cards,
  .kpis {{
    flex-wrap: wrap !important;
    gap: 10px;
  }}

  input,
  select,
  textarea,
  button,
  .btn {{
    max-width: 100%;
  }}

  button,
  .btn,
  [role="button"] {{
    min-height: 40px;
    touch-action: manipulation;
  }}

  .modal,
  .modal-content,
  dialog,
  .popup,
  .drawer {{
    width: calc(100vw - 24px) !important;
    max-width: calc(100vw - 24px) !important;
    min-width: 0 !important;
    margin-left: auto !important;
    margin-right: auto !important;
  }}
}}
'''


def _now():
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def _slug(name: str):
    s = name.strip().lower()
    s = s.replace('ç', 'c').replace('ã', 'a').replace('á', 'a').replace('à', 'a').replace('â', 'a')
    s = s.replace('é', 'e').replace('ê', 'e').replace('í', 'i').replace('ó', 'o').replace('ô', 'o').replace('ú', 'u')
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s or 'modulo'


def _read_text(path: Path):
    return path.read_text(encoding='utf-8', errors='ignore')


def _write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _module_terms(query: str):
    q = query.strip().lower()
    terms = [q, q.replace(' ', '-'), q.replace('-', ' '), q.replace(' ', '_')]
    for key, vals in MODULE_ALIASES.items():
        if q == key or q in vals:
            terms.extend(vals)
    return sorted({t for t in terms if t})


def _load_docs():
    data = read_json(SEARCH_INDEX, {})
    return data.get('docs', [])


def _score_doc(doc, terms):
    rel = doc.get('relative_path', '').lower()
    module = doc.get('module', '').lower()
    score = 0
    for term in terms:
        t = term.lower()
        if t in rel:
            score += 5
        if t in module:
            score += 3
    if doc.get('ext') in ('.html', '.css', '.js', '.mjs'):
        score += 1
    if rel.startswith('public/pages/'):
        score += 2
    return score


def _select_module_docs(module_name: str):
    docs = _load_docs()
    if not docs:
        return []
    terms = _module_terms(module_name)
    scored = []
    for doc in docs:
        score = _score_doc(doc, terms)
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda x: (x[0], x[1].get('relative_path', '')), reverse=True)
    result = []
    seen = set()
    for _, doc in scored:
        rel = doc.get('relative_path')
        if rel and rel not in seen:
            seen.add(rel)
            result.append(doc)
    return result[:60]


def _list_html_pages(docs):
    pages = []
    for d in docs:
        rel = d.get('relative_path', '')
        if d.get('ext') == '.html' and rel.startswith('public/pages/'):
            pages.append(rel)
    return pages


def _risk_summary(doc):
    text = doc.get('text', '')
    low = text.lower()
    risks = []
    if re.search(r'\b(width|min-width)\s*:\s*\d{3,4}px', text, re.I):
        risks.append('largura/min-width fixo em px')
    if '100vw' in low:
        risks.append('100vw pode gerar overflow')
    if '<table' in low:
        risks.append('tabela pode estourar no mobile')
    if 'position: absolute' in low:
        risks.append('position absolute requer revisão mobile')
    if 'overflow-x' not in low and doc.get('ext') in ('.html', '.css'):
        risks.append('sem contenção evidente de overflow-x')
    return risks


def listar_modulos():
    docs = _load_docs()
    if not docs:
        return 'Índice vazio. Execute /scan antes.'
    counts = {}
    for d in docs:
        mod = d.get('module', 'Sistema')
        counts[mod] = counts.get(mod, 0) + 1
    lines = ['Módulos detectados no índice:', '']
    for k, v in sorted(counts.items(), key=lambda x: x[0]):
        lines.append(f'- {k}: {v} arquivo(s) indexado(s)')
    lines.append('')
    lines.append('Exemplos:')
    lines.append('/refatorar-modulo portal-aluno --dry-run')
    lines.append('/refatorar-modulo professor --dry-run')
    lines.append('/testar-modulo portal-aluno')
    return '\n'.join(lines)


def _patch_html_link(text, href):
    if href in text:
        return text
    link = f'<link rel="stylesheet" href="{href}">\n'
    if '</head>' in text:
        return text.replace('</head>', link + '</head>', 1)
    return link + text


def _collect_changes(module_name: str):
    docs = _select_module_docs(module_name)
    slug = _slug(module_name)
    css_rel = f'public/assets/css/fusion-refactor-{slug}.css'
    css_path = FUSION_ERP / css_rel
    css_text = REFACTOR_CSS_TEMPLATE.format(module_name=module_name, slug=slug)

    changes = []
    old_css = _read_text(css_path) if css_path.exists() else ''
    if old_css != css_text:
        changes.append({
            'type': 'write',
            'rel': css_rel,
            'path': str(css_path),
            'old': old_css,
            'new': css_text,
            'reason': f'Criar CSS direcionado para o módulo {module_name}.'
        })

    html_pages = _list_html_pages(docs)
    href = '/' + css_rel.replace('public/', '').replace('\\', '/')
    for rel in html_pages:
        path = FUSION_ERP / rel
        if not path.exists():
            continue
        old = _read_text(path)
        new = _patch_html_link(old, href)
        if old != new:
            changes.append({
                'type': 'write',
                'rel': rel,
                'path': str(path),
                'old': old,
                'new': new,
                'reason': f'Carregar CSS de refatoração direcionada: {href}'
            })

    return docs, changes


def refatorar_modulo_dry_run(module_name: str):
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    docs, changes = _collect_changes(module_name)
    if not docs:
        return f'Nenhum arquivo encontrado para o módulo: {module_name}\nExecute /scan e tente /modulos.'

    lines = [
        'Refactor Engine v1.5.0 — dry-run',
        '',
        f'Módulo solicitado: {module_name}',
        f'Arquivos analisados: {len(docs)}',
        f'Alterações previstas: {len(changes)}',
        '',
        'Principais arquivos e riscos:',
    ]
    shown = 0
    for d in docs:
        risks = _risk_summary(d)
        if risks:
            lines.append(f'- {d.get("relative_path")} -> ' + '; '.join(risks))
            shown += 1
        if shown >= 35:
            break
    if shown == 0:
        lines.append('- Nenhum risco forte detectado pelo analisador local.')

    lines.append('')
    lines.append('Plano de alteração:')
    for i, ch in enumerate(changes, 1):
        lines.append(f'{i}. {ch["type"].upper()} {ch["rel"]}')
        lines.append(f'   Motivo: {ch["reason"]}')
    lines.append('')
    lines.append('Para aplicar: /refatorar-modulo ' + module_name + ' --aplicar')
    lines.append('Para validar: /testar-modulo ' + module_name)
    lines.append('Para revisar alterações: /diff')
    lines.append('Para desfazer: /rollback')
    return '\n'.join(lines)


def _backup_files(changes):
    stamp = _now()
    backup_dir = BACKUPS / f'refactor_{stamp}'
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


def refatorar_modulo_aplicar(module_name: str):
    if not FUSION_ERP.exists():
        return f'Projeto Fusion ERP não encontrado em: {FUSION_ERP}\nUse /projeto antes.'
    docs, changes = _collect_changes(module_name)
    if not docs:
        return f'Nenhum arquivo encontrado para o módulo: {module_name}\nExecute /scan e tente /modulos.'
    if not changes:
        return 'Nenhuma alteração necessária para este módulo.'

    backup_dir, backed = _backup_files(changes)
    applied = []
    for ch in changes:
        _write_text(Path(ch['path']), ch['new'])
        applied.append({'type': ch['type'], 'rel': ch['rel'], 'reason': ch['reason']})

    LAST_STATE.parent.mkdir(parents=True, exist_ok=True)
    LAST_STATE.write_text(json.dumps({
        'timestamp': _now(),
        'engine': 'refactor',
        'module': module_name,
        'project': str(FUSION_ERP),
        'backup_dir': str(backup_dir),
        'applied': applied,
        'backed': backed,
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    log_event(f'refactor applied for {module_name}: {len(applied)} files')

    lines = [
        'Refatoração direcionada aplicada com backup.',
        '',
        f'Módulo: {module_name}',
        f'Backup: {backup_dir}',
        f'Arquivos alterados: {len(applied)}',
        '',
    ]
    for item in applied:
        lines.append(f'- {item["type"].upper()} {item["rel"]}')
    lines.append('')
    lines.append('Próximos comandos:')
    lines.append('/testar-modulo ' + module_name)
    lines.append('/diff')
    lines.append('/rollback')
    return '\n'.join(lines)


def testar_modulo(module_name: str):
    docs = _select_module_docs(module_name)
    if not docs:
        return f'Nenhum arquivo encontrado para o módulo: {module_name}. Execute /scan.'
    slug = _slug(module_name)
    css_rel = f'public/assets/css/fusion-refactor-{slug}.css'
    css_path = FUSION_ERP / css_rel
    href = '/' + css_rel.replace('public/', '')

    lines = ['Teste Refactor Engine v1.5.0', '', f'Módulo: {module_name}', '']
    ok = True
    if css_path.exists():
        text = _read_text(css_path)
        lines.append(f'OK CSS direcionado: {css_rel}')
        for rule in ['@media (max-width: 768px)', 'overflow-x: hidden', 'max-width: 100%', 'box-sizing: border-box']:
            if rule in text:
                lines.append(f'  OK regra: {rule}')
            else:
                ok = False
                lines.append(f'  ERRO regra ausente: {rule}')
    else:
        ok = False
        lines.append(f'ERRO CSS direcionado não encontrado: {css_rel}')

    html_pages = _list_html_pages(docs)
    lines.append('')
    lines.append('HTMLs do módulo:')
    for rel in html_pages[:30]:
        path = FUSION_ERP / rel
        text = _read_text(path) if path.exists() else ''
        if href in text:
            lines.append(f'- OK link: {rel}')
        else:
            ok = False
            lines.append(f'- ERRO link ausente: {rel}')

    risks = []
    for d in docs:
        r = _risk_summary(d)
        if r:
            risks.append((d.get('relative_path'), r))
    lines.append('')
    lines.append(f'Riscos ainda detectados no índice atual: {len(risks)}')
    lines.append('Observação: rode /scan após aplicar para atualizar o índice antes de interpretar este número.')
    for rel, r in risks[:25]:
        lines.append(f'- {rel} -> ' + '; '.join(r))

    lines.append('')
    lines.append('Resultado: módulo refatorado corretamente.' if ok else 'Resultado: há pendências no módulo.')
    return '\n'.join(lines)


def mostrar_diff_refactor():
    if not LAST_STATE.exists():
        return 'Nenhum estado de refatoração encontrado. Execute /refatorar-modulo nome --aplicar primeiro.'
    state = json.loads(LAST_STATE.read_text(encoding='utf-8'))
    backup_dir = Path(state['backup_dir'])
    lines = ['Diff da última refatoração direcionada', '', f'Módulo: {state.get("module")}', f'Backup usado: {backup_dir}', '']
    for item in state.get('applied', []):
        rel = item['rel']
        current = FUSION_ERP / rel
        old = backup_dir / rel
        old_text = _read_text(old).splitlines() if old.exists() else []
        new_text = _read_text(current).splitlines() if current.exists() else []
        lines.append(f'--- {rel}')
        diff = list(difflib.unified_diff(old_text, new_text, fromfile='backup/' + rel, tofile='atual/' + rel, lineterm=''))
        if not diff:
            lines.append('Sem diferença textual.')
        else:
            lines.extend(diff[:220])
            if len(diff) > 220:
                lines.append('... diff truncado ...')
        lines.append('')
    return '\n'.join(lines)


def rollback_refactor():
    if not LAST_STATE.exists():
        return 'Nenhum backup de refatoração conhecido para restaurar.'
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
    # Remove arquivos novos criados sem versão anterior.
    backed_rels = {x['rel'] for x in state.get('backed', [])}
    for item in state.get('applied', []):
        rel = item['rel']
        if rel not in backed_rels:
            dst = FUSION_ERP / rel
            if dst.exists():
                dst.unlink()
                restored.append(rel + ' (removido por rollback)')
    return 'Rollback de refatoração concluído.\n\nArquivos restaurados:\n- ' + '\n- '.join(restored) if restored else 'Rollback executado, mas nenhum arquivo foi restaurado.'
