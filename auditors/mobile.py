import re
from collections import Counter
from core.storage import read_json
from core.paths import INDEX, SEARCH_INDEX


def audit_mobile():
    index = read_json(INDEX, {})
    search = read_json(SEARCH_INDEX, {})
    if not index.get('ok'):
        return 'Índice não encontrado. Execute /scan antes de /mobile.'
    docs = search.get('docs', [])
    lines = ['AUDITORIA MOBILE V1.0.1 - Fusion ERP']
    risks = []
    module_counter = Counter()
    for d in docs:
        ext = d.get('ext')
        text = (d.get('text') or '')
        low = text.lower()
        if ext not in ('.html', '.css', '.js', '.mjs'):
            continue
        notes = []
        if 'width: 1200' in low or re.search(r'width\s*:\s*\d{3,4}px', low):
            notes.append('largura fixa em px')
        if 'min-width' in low:
            notes.append('min-width pode gerar rolagem horizontal')
        if '100vw' in low:
            notes.append('100vw pode gerar overflow')
        if 'position: absolute' in low:
            notes.append('position:absolute exige revisão em mobile')
        if '<table' in low:
            notes.append('tabela exige adaptação responsiva')
        if ext == '.html' and 'name="viewport"' not in low and "name='viewport'" not in low:
            notes.append('HTML sem viewport')
        if ext in ('.css', '.html') and '@media' not in low and any(k in low for k in ['portal-aluno', 'professor', 'painel', 'modal', 'sidebar', 'menu']):
            notes.append('arquivo visual sem media query no trecho indexado')
        if notes:
            module_counter[d.get('module', 'Sistema')] += 1
            risks.append((len(notes), d.get('relative_path'), d.get('module'), notes))
    risks.sort(reverse=True)
    lines.append(f'Arquivos com risco mobile: {len(risks)}')
    lines.append(f'Riscos por módulo: {dict(module_counter)}')
    lines.append('')
    for _, path, module, notes in risks[:120]:
        lines.append(f'- {path} [{module}] -> ' + '; '.join(notes))
    lines.append('\nPrioridade sugerida: 1) CSS global/mobile, 2) Portal Aluno, 3) Portal Professor, 4) modais, 5) tabelas e menus.')
    return '\n'.join(lines)
