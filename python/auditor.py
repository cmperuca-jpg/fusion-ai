from pathlib import Path
from collections import defaultdict
from paths import FUSION_ERP
from fusion_scanner import iter_files


def audit_pwa(root: Path = FUSION_ERP):
    targets = [
        'public/manifests/manifest-aluno.webmanifest',
        'public/manifests/manifest-professor.webmanifest',
        'public/manifests/manifest-sistema.webmanifest'
    ]
    lines = ['AUDITORIA PWA - Fusion ERP', '']
    for rel in targets:
        p = root / rel
        lines.append(f'{rel}: ' + ('OK' if p.exists() else 'FALTANDO'))
        if p.exists():
            txt = p.read_text(encoding='utf-8', errors='ignore')
            for key in ['name','short_name','id','start_url','scope','icons']:
                lines.append(f'  - {key}: ' + ('encontrado' if f'"{key}"' in txt else 'não encontrado'))
    sw = list(root.rglob('*service*worker*.js')) + list(root.rglob('sw.js'))
    lines.append('')
    lines.append(f'Service workers encontrados: {len(sw)}')
    for item in sw[:20]:
        lines.append(f'  - {item.relative_to(root).as_posix()}')
    lines.append('')
    lines.append('Critério de separação: cada PWA deve ter id, name, short_name, start_url e scope únicos.')
    return '\n'.join(lines)


def audit_duplicates(root: Path = FUSION_ERP):
    by_name = defaultdict(list)
    for f in iter_files(root):
        by_name[f.name].append(f.relative_to(root).as_posix())
    lines = ['ARQUIVOS COM NOMES REPETIDOS', '']
    found = False
    for name, paths in sorted(by_name.items()):
        if len(paths) > 1:
            found = True
            lines.append(f'{name}:')
            for p in paths[:30]:
                lines.append(f'  - {p}')
    if not found:
        lines.append('Nenhum nome repetido encontrado nos arquivos analisados.')
    return '\n'.join(lines)


def audit_all():
    return audit_pwa() + '\n\n' + audit_duplicates()
