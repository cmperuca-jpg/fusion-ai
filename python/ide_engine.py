import difflib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from paths import FUSION_ERP, BACKUPS, REPORTS, MEMORY

LAST_STATE = REPORTS / 'last_ide_engine.json'
SAFE_EXTS = {'.css', '.html', '.js', '.mjs', '.json', '.webmanifest', '.md', '.txt'}
MAX_READ = 220


def _now():
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def _resolve(rel: str) -> Path:
    rel = rel.strip().strip('"').strip("'")
    if not rel:
        raise ValueError('Caminho vazio.')
    p = Path(rel)
    if p.is_absolute():
        path = p.resolve()
    else:
        path = (FUSION_ERP / p).resolve()
    root = FUSION_ERP.resolve()
    if root not in path.parents and path != root:
        raise ValueError('Caminho fora do projeto Fusion ERP.')
    return path


def _rel(path: Path) -> str:
    return str(path.resolve().relative_to(FUSION_ERP.resolve()))


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8', errors='ignore')


def _write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _backup(paths):
    stamp = _now()
    backup_dir = BACKUPS / f'ide_{stamp}'
    backup_dir.mkdir(parents=True, exist_ok=True)
    backed = []
    for path in paths:
        if path.exists():
            dst = backup_dir / _rel(path)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dst)
            backed.append({'rel': _rel(path), 'backup': str(dst)})
    return backup_dir, backed


def _save_state(action, backup_dir, changes, backed):
    REPORTS.mkdir(parents=True, exist_ok=True)
    LAST_STATE.write_text(json.dumps({
        'engine': 'ide_engine',
        'timestamp': _now(),
        'action': action,
        'project': str(FUSION_ERP),
        'backup_dir': str(backup_dir),
        'changes': changes,
        'backed': backed,
    }, ensure_ascii=False, indent=2), encoding='utf-8')


def abrir_arquivo(relpath: str, start=1, limit=MAX_READ):
    path = _resolve(relpath)
    if not path.exists():
        return f'Arquivo não encontrado: {_rel(path)}'
    if path.suffix.lower() not in SAFE_EXTS:
        return f'Extensão não suportada para leitura textual segura: {path.suffix}'
    lines = _read(path).splitlines()
    start = max(1, int(start or 1))
    end = min(len(lines), start + int(limit or MAX_READ) - 1)
    out = [f'Arquivo: {_rel(path)}', f'Linhas: {len(lines)}', f'Exibindo: {start}-{end}', '']
    for idx in range(start, end + 1):
        out.append(f'{idx:04d}: {lines[idx-1]}')
    if end < len(lines):
        out.append('')
        out.append(f'Arquivo truncado. Use /abrir {_rel(path)} {end + 1} para continuar.')
    return '\n'.join(out)


def _css_findings(text):
    findings = []
    for m in re.finditer(r'(?P<prop>width|min-width|max-width)\s*:\s*(?P<num>\d{2,5})px\s*;', text):
        line = text.count('\n', 0, m.start()) + 1
        prop = m.group('prop')
        num = int(m.group('num'))
        if prop in ('width', 'min-width') and num >= 320:
            findings.append((line, m.group(0), f'{prop} fixo em {num}px'))
    for m in re.finditer(r'width\s*:\s*100vw\s*;', text):
        line = text.count('\n', 0, m.start()) + 1
        findings.append((line, m.group(0), '100vw pode gerar overflow horizontal'))
    if 'box-sizing: border-box' not in text:
        findings.append((1, '', 'sem box-sizing global evidente'))
    if '@media' not in text:
        findings.append((1, '', 'sem media query evidente'))
    return findings


def _html_findings(text):
    findings = []
    if 'name="viewport"' not in text and "name='viewport'" not in text:
        findings.append((1, '', 'HTML sem meta viewport'))
    if '<table' in text.lower() and ('overflow-x' not in text and 'table-responsive' not in text and 'tabela-responsiva' not in text):
        line = text.lower().find('<table')
        line = text.count('\n', 0, line) + 1 if line >= 0 else 1
        findings.append((line, '<table', 'tabela pode estourar no mobile'))
    if 'fusion-mobile-engine.css' not in text and 'fusion-refactor' not in text:
        findings.append((1, '', 'sem CSS mobile/refactor carregado'))
    return findings


def _js_findings(text):
    findings = []
    patterns = [r'\.style\.width\s*=\s*["\']\d{2,5}px["\']', r'width\s*:\s*["\']\d{2,5}px["\']', r'innerHTML\s*=']
    for pat in patterns:
        for m in re.finditer(pat, text):
            line = text.count('\n', 0, m.start()) + 1
            findings.append((line, m.group(0), 'JS com largura fixa ou HTML dinâmico que pode afetar mobile'))
    return findings


def analisar_arquivo(relpath: str):
    path = _resolve(relpath)
    if not path.exists():
        return f'Arquivo não encontrado: {_rel(path)}'
    text = _read(path)
    ext = path.suffix.lower()
    if ext == '.css':
        findings = _css_findings(text)
    elif ext == '.html':
        findings = _html_findings(text)
    elif ext in ('.js', '.mjs'):
        findings = _js_findings(text)
    else:
        findings = []
    lines = [f'Análise de arquivo v2.0', '', f'Arquivo: {_rel(path)}', f'Tamanho: {len(text)} caracteres', f'Achados: {len(findings)}', '']
    for line, snippet, msg in findings[:80]:
        prefix = f'Linha {line}: ' if line else ''
        lines.append(f'- {prefix}{msg}' + (f' | {snippet}' if snippet else ''))
    if not findings:
        lines.append('Nenhum achado técnico simples detectado.')
    return '\n'.join(lines)


def _patch_css_text(text):
    original = text
    changes = []

    def repl_width(m):
        num = int(m.group('num'))
        indent = m.group('indent') or ''
        if num < 320:
            return m.group(0)
        changes.append(f'width:{num}px -> width:100%; max-width:{num}px')
        return f'{indent}width: 100%;\n{indent}max-width: {num}px;'

    text = re.sub(r'(?P<indent>^[ \t]*)width\s*:\s*(?P<num>\d{3,5})px\s*;', repl_width, text, flags=re.MULTILINE)

    def repl_min_width(m):
        num = int(m.group('num'))
        indent = m.group('indent') or ''
        if num < 320:
            return m.group(0)
        changes.append(f'min-width:{num}px -> min-width:0; max-width:{num}px')
        return f'{indent}min-width: 0;\n{indent}max-width: {num}px;'

    text = re.sub(r'(?P<indent>^[ \t]*)min-width\s*:\s*(?P<num>\d{3,5})px\s*;', repl_min_width, text, flags=re.MULTILINE)

    def repl_100vw(m):
        indent = m.group('indent') or ''
        changes.append('width:100vw -> width:100%; max-width:100%')
        return f'{indent}width: 100%;\n{indent}max-width: 100%;'

    text = re.sub(r'(?P<indent>^[ \t]*)width\s*:\s*100vw\s*;', repl_100vw, text, flags=re.MULTILINE)

    if 'box-sizing: border-box' not in text:
        block = '/* Fusion AI v2.0 - base responsiva segura */\n*, *::before, *::after {\n  box-sizing: border-box;\n}\n\n'
        text = block + text
        changes.append('adicionado box-sizing global')

    if '@media (max-width: 768px)' not in text:
        block = '\n\n/* Fusion AI v2.0 - contenção mobile */\n@media (max-width: 768px) {\n  html, body {\n    max-width: 100%;\n    overflow-x: hidden;\n  }\n\n  img, video, canvas, svg, iframe {\n    max-width: 100%;\n    height: auto;\n  }\n\n  .container, .content, .main, .page, .panel, .card, .modal, .modal-content {\n    max-width: 100% !important;\n    min-width: 0 !important;\n  }\n}\n'
        text = text.rstrip() + block
        changes.append('adicionada media query mobile segura')

    return text, changes, original != text


def corrigir_css(relpath: str, aplicar=False):
    path = _resolve(relpath)
    if not path.exists():
        return f'Arquivo não encontrado: {_rel(path)}'
    if path.suffix.lower() != '.css':
        return 'Comando /corrigir-css aceita apenas arquivos .css.'
    old = _read(path)
    new, changes, changed = _patch_css_text(old)
    lines = ['Corrigir CSS v2.0', '', f'Arquivo: {_rel(path)}', f'Modo: {"aplicar" if aplicar else "dry-run"}', '']
    if not changes:
        lines.append('Nenhuma correção automática segura detectada.')
        return '\n'.join(lines)
    lines.append('Alterações planejadas:')
    for item in changes:
        lines.append(f'- {item}')
    if not aplicar:
        lines.append('')
        lines.append(f'Para aplicar: /corrigir-css {_rel(path)} --aplicar')
        return '\n'.join(lines)

    backup_dir, backed = _backup([path])
    _write(path, new)
    _save_state('corrigir-css', backup_dir, [{'type': 'write', 'rel': _rel(path), 'reason': '; '.join(changes)}], backed)
    lines.append('')
    lines.append('Correção aplicada com backup.')
    lines.append(f'Backup: {backup_dir}')
    lines.append('Próximos comandos: /testar-arquivo ' + _rel(path) + ' | /diff | /rollback')
    return '\n'.join(lines)


def editar_linha(relpath: str, line_no, new_text: str, aplicar=True):
    path = _resolve(relpath)
    if not path.exists():
        return f'Arquivo não encontrado: {_rel(path)}'
    line_no = int(line_no)
    lines = _read(path).splitlines()
    if line_no < 1 or line_no > len(lines):
        return f'Linha inválida. Arquivo possui {len(lines)} linhas.'
    old_line = lines[line_no - 1]
    lines[line_no - 1] = new_text
    backup_dir, backed = _backup([path])
    _write(path, '\n'.join(lines) + ('\n' if _read(path).endswith('\n') else ''))
    _save_state('editar-linha', backup_dir, [{'type': 'write', 'rel': _rel(path), 'reason': f'linha {line_no}: {old_line} -> {new_text}'}], backed)
    return f'Linha editada com backup.\n\nArquivo: {_rel(path)}\nLinha: {line_no}\nAntes: {old_line}\nDepois: {new_text}\nBackup: {backup_dir}\n\nPróximos comandos: /diff | /rollback'


def testar_arquivo(relpath: str):
    path = _resolve(relpath)
    if not path.exists():
        return f'Arquivo não encontrado: {_rel(path)}'
    text = _read(path)
    ext = path.suffix.lower()
    lines = ['Teste de arquivo v2.0', '', f'Arquivo: {_rel(path)}']
    ok = True
    if ext == '.css':
        if 'box-sizing: border-box' in text:
            lines.append('OK box-sizing')
        else:
            ok = False; lines.append('PENDENTE box-sizing')
        if '@media' in text:
            lines.append('OK media query')
        else:
            ok = False; lines.append('PENDENTE media query')
        risky = _css_findings(text)
        remaining = [x for x in risky if 'width fixo' in x[2] or '100vw' in x[2]]
        lines.append(f'Achados restantes: {len(remaining)}')
    elif ext == '.html':
        if 'name="viewport"' in text or "name='viewport'" in text:
            lines.append('OK viewport')
        else:
            ok = False; lines.append('PENDENTE viewport')
        if 'fusion-mobile' in text or 'fusion-refactor' in text:
            lines.append('OK CSS mobile/refactor detectado')
        else:
            lines.append('Aviso: CSS mobile/refactor não detectado')
    elif ext in ('.js', '.mjs'):
        findings = _js_findings(text)
        lines.append(f'Achados JS simples: {len(findings)}')
    else:
        lines.append('Teste simples: arquivo textual legível.')
    lines.append('')
    lines.append('Resultado: ' + ('OK' if ok else 'há pendências'))
    return '\n'.join(lines)


def diff_global():
    if not LAST_STATE.exists():
        return 'Nenhum estado IDE encontrado. Execute uma correção v2.0 primeiro.'
    state = json.loads(LAST_STATE.read_text(encoding='utf-8'))
    backup_dir = Path(state['backup_dir'])
    lines = ['Diff IDE Engine v2.0', '', f'Ação: {state.get("action")}', f'Backup: {backup_dir}', '']
    for ch in state.get('changes', []):
        rel = ch['rel']
        oldp = backup_dir / rel
        newp = FUSION_ERP / rel
        old_lines = _read(oldp).splitlines() if oldp.exists() else []
        new_lines = _read(newp).splitlines() if newp.exists() else []
        lines.append(f'--- {rel}')
        diff = list(difflib.unified_diff(old_lines, new_lines, fromfile='backup/' + rel, tofile='atual/' + rel, lineterm=''))
        if diff:
            lines.extend(diff[:240])
            if len(diff) > 240:
                lines.append('... diff truncado ...')
        else:
            lines.append('Sem diferença textual.')
        lines.append('')
    return '\n'.join(lines)


def rollback_global():
    if not LAST_STATE.exists():
        return 'Nenhum backup IDE conhecido para restaurar.'
    state = json.loads(LAST_STATE.read_text(encoding='utf-8'))
    backup_dir = Path(state['backup_dir'])
    restored = []
    for item in state.get('backed', []):
        rel = item['rel']
        src = backup_dir / rel
        dst = FUSION_ERP / rel
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored.append(rel)
    return 'Rollback IDE concluído.\n\nArquivos restaurados:\n- ' + '\n- '.join(restored) if restored else 'Rollback IDE executado, mas nenhum arquivo foi restaurado.'


def aprender_preferencia(texto: str):
    MEMORY.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(MEMORY.read_text(encoding='utf-8')) if MEMORY.exists() else {}
    except Exception:
        data = {}
    prefs = data.setdefault('engineering_preferences', [])
    prefs.append({'timestamp': _now(), 'text': texto.strip()})
    MEMORY.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return 'Preferência de engenharia salva em memory/memory.json.'
