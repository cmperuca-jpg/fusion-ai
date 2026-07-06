import re
from core.paths import SEARCH_INDEX
from core.storage import read_json

STOPWORDS = {
    'para','como','com','que','uma','um','por','onde','qual','quais','isso','essa','esse','voce','você','preciso','melhorar','sistema','geral','inicio','começar','fazer','verificar'
}


def tokens(text: str):
    words = re.findall(r'[A-Za-zÀ-ÿ0-9_\-/\.]{3,}', text.lower())
    return [w for w in words if w not in STOPWORDS]


def search_project_context(query: str, limit: int = 5, max_chars: int = 5200):
    data = read_json(SEARCH_INDEX, {})
    docs = data.get('docs', [])
    if not docs:
        return 'Índice de conteúdo vazio. Execute /scan antes de pedir análise do projeto.'
    q_tokens = tokens(query)
    scored = []
    for doc in docs:
        hay = ' '.join([
            doc.get('relative_path',''),
            doc.get('module',''),
            doc.get('ext',''),
            doc.get('text','')[:12000]
        ]).lower()
        score = 0
        for tok in q_tokens:
            if tok in hay:
                score += 1
            if tok in doc.get('relative_path','').lower():
                score += 3
            if tok in doc.get('module','').lower():
                score += 2
        if any(k in query.lower() for k in ['mobile','celular','responsivo','responsividade']):
            if doc.get('ext') in ('.css', '.html', '.js'):
                score += 2
            if any(f.get('type','').startswith('mobile') for f in doc.get('findings', [])):
                score += 5
        if any(k in query.lower() for k in ['pwa','manifest','service worker','service-worker']):
            if doc.get('ext') in ('.webmanifest', '.json', '.js'):
                score += 2
            if any('pwa' in f.get('type','') or 'service_worker' in f.get('type','') for f in doc.get('findings', [])):
                score += 6
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    parts = []
    used = 0
    for score, doc in scored[:limit]:
        text = doc.get('text','')[:850]
        block = (
            f"Arquivo: {doc.get('relative_path')}\n"
            f"Módulo: {doc.get('module')} | Ext: {doc.get('ext')} | Score: {score}\n"
            f"Símbolos: {doc.get('symbols', {})}\n"
            f"Trecho:\n{text}\n"
        )
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)
    if not parts:
        return 'Nenhum arquivo relevante encontrado no índice para este pedido.'
    return '\n---\n'.join(parts)
