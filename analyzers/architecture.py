from collections import Counter, defaultdict
from core.paths import INDEX, SEARCH_INDEX
from core.storage import read_json


def _load():
    return read_json(INDEX, {}), read_json(SEARCH_INDEX, {})


def architecture_map():
    index, search = _load()
    files = index.get('files', [])
    docs = search.get('docs', [])
    if not files:
        return 'Índice vazio. Execute /scan primeiro.'

    by_module = defaultdict(list)
    ext_counter = Counter()
    route_rows = []
    pwa_files = []
    mobile_files = []

    for f in files:
        by_module[f.get('module', 'Sistema')].append(f)
        ext_counter[f.get('ext') or '(sem extensão)'] += 1
        rel = f.get('relative_path', '')
        low = rel.lower()
        if 'manifest' in low or 'service-worker' in low or f.get('ext') == '.webmanifest':
            pwa_files.append(rel)
        if any(x in low for x in ['mobile', 'portal-aluno', 'professor-painel']) or f.get('ext') in ('.css', '.html'):
            if any(t in low for t in ['mobile', 'portal-aluno', 'professor', 'aluno', 'style', 'css']):
                mobile_files.append(rel)

    for doc in docs:
        symbols = doc.get('symbols', {})
        for route in symbols.get('routes', [])[:30]:
            route_rows.append((route, doc.get('relative_path')))

    lines = []
    lines.append('Mapa de arquitetura do Fusion ERP')
    lines.append(f'Total de arquivos: {len(files)}')
    lines.append(f'Arquivos com conteúdo indexado: {len(docs)}')
    lines.append('')
    lines.append('Módulos detectados:')
    for module, items in sorted(by_module.items(), key=lambda x: len(x[1]), reverse=True):
        exts = Counter((i.get('ext') or '(sem extensão)') for i in items)
        lines.append(f'- {module}: {len(items)} arquivos | {dict(exts.most_common(8))}')
    lines.append('')
    lines.append('Extensões principais:')
    for ext, total in ext_counter.most_common(12):
        lines.append(f'- {ext}: {total}')
    lines.append('')
    lines.append('Rotas detectadas:')
    if route_rows:
        for route, rel in route_rows[:80]:
            lines.append(f'- {route} -> {rel}')
    else:
        lines.append('- Nenhuma rota Express detectada no índice.')
    lines.append('')
    lines.append('Arquivos PWA relevantes:')
    for rel in pwa_files[:80]:
        lines.append(f'- {rel}')
    if len(pwa_files) > 80:
        lines.append(f'- ... mais {len(pwa_files)-80}')
    lines.append('')
    lines.append('Arquivos mobile/interface relevantes:')
    for rel in mobile_files[:100]:
        lines.append(f'- {rel}')
    if len(mobile_files) > 100:
        lines.append(f'- ... mais {len(mobile_files)-100}')
    return '\n'.join(lines)


def module_report(query: str):
    index, search = _load()
    if not index.get('files'):
        return 'Índice vazio. Execute /scan primeiro.'
    q = query.lower().strip()
    docs = search.get('docs', [])
    selected = []
    for doc in docs:
        hay = ' '.join([doc.get('relative_path',''), doc.get('module',''), doc.get('text','')[:3000]]).lower()
        if q in hay or all(tok in hay for tok in q.split() if len(tok) > 2):
            selected.append(doc)
    if not selected:
        return f'Nenhum módulo/arquivo encontrado para: {query}'
    lines = [f'Relatório do módulo/pesquisa: {query}', f'Arquivos relacionados: {len(selected)}', '']
    for doc in selected[:60]:
        symbols = doc.get('symbols', {})
        lines.append(f'- {doc.get("relative_path")} | {doc.get("module")} | {doc.get("ext")}')
        funcs = symbols.get('functions', [])[:8]
        routes = symbols.get('routes', [])[:8]
        imports = symbols.get('imports', [])[:8]
        if routes:
            lines.append(f'  rotas: {routes}')
        if funcs:
            lines.append(f'  funções: {funcs}')
        if imports:
            lines.append(f'  imports: {imports}')
    return '\n'.join(lines)


def route_report():
    _, search = _load()
    docs = search.get('docs', [])
    if not docs:
        return 'Índice vazio. Execute /scan primeiro.'
    rows = []
    for doc in docs:
        for r in doc.get('symbols', {}).get('routes', []):
            rows.append((r, doc.get('relative_path')))
    if not rows:
        return 'Nenhuma rota Express detectada no índice atual.'
    lines = ['Mapa de rotas detectadas:']
    for route, rel in sorted(rows)[:200]:
        lines.append(f'- {route} -> {rel}')
    return '\n'.join(lines)


def impact_report(query: str):
    _, search = _load()
    docs = search.get('docs', [])
    if not docs:
        return 'Índice vazio. Execute /scan primeiro.'
    q_tokens = [t for t in query.lower().replace('/', ' ').replace('-', ' ').split() if len(t) > 2]
    scored = []
    for doc in docs:
        text = ' '.join([doc.get('relative_path',''), doc.get('module',''), doc.get('text','')[:12000]]).lower()
        score = sum(text.count(t) for t in q_tokens)
        if any(t in doc.get('relative_path','').lower() for t in q_tokens):
            score += 8
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return f'Nenhum impacto encontrado para: {query}'
    lines = [f'Análise de impacto: {query}', 'Arquivos mais relacionados:']
    for score, doc in scored[:40]:
        sy = doc.get('symbols', {})
        lines.append(f'- score {score}: {doc.get("relative_path")} | {doc.get("module")}')
        if sy.get('imports'):
            lines.append(f'  imports: {sy.get("imports", [])[:6]}')
        if sy.get('routes'):
            lines.append(f'  rotas: {sy.get("routes", [])[:6]}')
    lines.append('')
    lines.append('Regra de segurança: antes de editar, solicitar os arquivos raiz do módulo ou operar em cópia com backup.')
    return '\n'.join(lines)
