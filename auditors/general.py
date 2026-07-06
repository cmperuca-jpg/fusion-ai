from collections import Counter
from core.paths import INDEX
from core.storage import read_json


def audit_all():
    index = read_json(INDEX, {})
    if not index.get('ok'):
        return 'Índice não encontrado. Execute /scan antes de /auditar.'
    lines = ['AUDITORIA GERAL V1.0.1 - Fusion ERP']
    lines.append(f"Projeto: {index.get('project_root')}")
    lines.append(f"Total de arquivos: {index.get('total_files')}")
    lines.append(f"Arquivos com conteúdo indexado: {index.get('indexed_content_files', 0)}")
    lines.append(f"Por extensão: {index.get('totals_by_ext')}")
    lines.append(f"Por módulo: {index.get('totals_by_module', {})}")
    lines.append(f"Arquivos com nomes duplicados: {len(index.get('duplicates', {}))}")
    lines.append(f"Arquivos exatamente duplicados: {len(index.get('exact_duplicates', {}))}")
    fcounter = Counter(f.get('type') for f in index.get('findings', []))
    lines.append(f'Achados por tipo: {dict(fcounter)}')
    lines.append('\nTop achados:')
    for finding in index.get('findings', [])[:120]:
        lines.append(f"- {finding.get('type')}: {finding.get('path')}")
    return '\n'.join(lines)


def audit_duplicates():
    index = read_json(INDEX, {})
    if not index.get('ok'):
        return 'Índice não encontrado. Execute /scan antes de /duplicados.'
    lines = ['DUPLICADOS - Fusion ERP']
    lines.append('Nomes repetidos:')
    dups = index.get('duplicates', {})
    if not dups:
        lines.append('- Nenhum nome duplicado encontrado.')
    for name, paths in list(dups.items())[:200]:
        lines.append(f'\n{name}')
        for p in paths:
            lines.append(f'  - {p}')
    lines.append('\nArquivos exatamente iguais:')
    exact = index.get('exact_duplicates', {})
    if not exact:
        lines.append('- Nenhum duplicado exato encontrado.')
    for sha, paths in list(exact.items())[:120]:
        lines.append(f'\nSHA1 {sha}')
        for p in paths:
            lines.append(f'  - {p}')
    return '\n'.join(lines)
