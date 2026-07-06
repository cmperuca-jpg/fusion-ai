import os
import json
import requests
from pathlib import Path
from paths import CONFIG, ROOT, MEMORY, INDEX
from storage import read_json

ENV_PATH = ROOT / '.env'


def load_env(force=False):
    if not ENV_PATH.exists():
        return {}
    loaded = {}
    for line in ENV_PATH.read_text(encoding='utf-8', errors='ignore').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            loaded[key] = value
            if force or key not in os.environ:
                os.environ[key] = value
    return loaded


def mask(value):
    if not value:
        return 'vazio'
    if len(value) <= 10:
        return value[:3] + '***'
    return value[:7] + '...' + value[-4:]


def provider_status():
    env = load_env(force=True)
    cfg = read_json(CONFIG, {})
    provider_env = env.get('PROVIDER') or os.getenv('PROVIDER') or ''
    provider_cfg = cfg.get('llm_provider', 'auto')
    provider = provider_env or provider_cfg
    return (
        f"Provedor ativo: {provider}\n"
        f"Configuração do sistema: {provider_cfg}\n"
        f"GROQ_API_KEY: {mask(env.get('GROQ_API_KEY') or os.getenv('GROQ_API_KEY'))}\n"
        f"GEMINI_API_KEY: {mask(env.get('GEMINI_API_KEY') or os.getenv('GEMINI_API_KEY'))}\n"
        f"OPENROUTER_API_KEY: {mask(env.get('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_API_KEY'))}\n"
        f"Modelo Groq: {cfg.get('groq_model', 'llama-3.1-8b-instant')}\n"
        f"Arquivo .env: {ENV_PATH}"
    )


def project_context():
    memory = read_json(MEMORY, {})
    index = read_json(INDEX, {})
    rules = memory.get('rules', [])
    notes = memory.get('project_notes', [])[-8:]
    files = index.get('files', [])[:80]
    return (
        'Você é a Fusion AI Professional, assistente técnico em português para o Fusion ERP.\n'
        'Regras fixas: alterações pequenas e seguras; informar caminhos completos; solicitar arquivos raiz quando não houver acesso; não criar imagens; não remover código sem auditoria; respostas curtas.\n'
        f'Regras salvas: {json.dumps(rules, ensure_ascii=False)}\n'
        f'Memórias recentes: {json.dumps(notes, ensure_ascii=False)}\n'
        f'Índice parcial do projeto: {json.dumps(files, ensure_ascii=False)[:9000]}\n'
    )


def active_providers(cfg):
    env_provider = os.getenv('PROVIDER', '').strip().lower()
    cfg_provider = str(cfg.get('llm_provider', 'auto')).strip().lower()
    provider = env_provider or cfg_provider or 'auto'
    if provider != 'auto':
        return [provider]
    return cfg.get('provider_priority', ['groq', 'gemini', 'openrouter'])


def ask_llm(prompt: str):
    load_env(force=True)
    cfg = read_json(CONFIG, {})
    providers = active_providers(cfg)
    full_prompt = project_context() + '\nPedido do usuário:\n' + prompt

    errors = []
    for item in providers:
        item = str(item).strip().lower()
        try:
            if item == 'gemini':
                if os.getenv('GEMINI_API_KEY'):
                    return ask_gemini(full_prompt, cfg)
                errors.append('gemini: chave não configurada')
            elif item == 'groq':
                if os.getenv('GROQ_API_KEY'):
                    return ask_groq(full_prompt, cfg)
                errors.append('groq: chave não configurada')
            elif item == 'openrouter':
                if os.getenv('OPENROUTER_API_KEY'):
                    return ask_openrouter(full_prompt, cfg)
                errors.append('openrouter: chave não configurada')
            elif item == 'ollama':
                # Evita travar tentando Ollama local quando o modo online está sendo usado.
                if os.getenv('ENABLE_OLLAMA', '').lower() in ('1', 'true', 'sim', 'yes'):
                    return ask_ollama(full_prompt, cfg)
                errors.append('ollama: ignorado. Para usar, defina ENABLE_OLLAMA=1 no .env')
        except Exception as exc:
            errors.append(f'{item}: {exc}')

    return (
        'Não consegui obter resposta da IA online.\n\n'
        + provider_status()
        + '\n\nFalhas encontradas:\n- '
        + '\n- '.join(errors)
    )


def _post_json(url, headers=None, payload=None, timeout=45):
    r = requests.post(url, headers=headers or {}, json=payload or {}, timeout=timeout)
    if not r.ok:
        detail = r.text[:1200]
        raise RuntimeError(f'HTTP {r.status_code}: {detail}')
    return r.json()


def ask_gemini(prompt: str, cfg: dict):
    key = os.environ['GEMINI_API_KEY']
    model = cfg.get('gemini_model', 'gemini-1.5-flash')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}'
    data = _post_json(url, payload={'contents': [{'parts': [{'text': prompt}]}]})
    return data['candidates'][0]['content']['parts'][0]['text'].strip()


def ask_groq(prompt: str, cfg: dict):
    key = os.environ['GROQ_API_KEY']
    model = cfg.get('groq_model', 'llama-3.1-8b-instant')
    data = _post_json('https://api.groq.com/openai/v1/chat/completions', headers={
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json'
    }, payload={
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0.2
    })
    return data['choices'][0]['message']['content'].strip()


def ask_openrouter(prompt: str, cfg: dict):
    key = os.environ['OPENROUTER_API_KEY']
    model = cfg.get('openrouter_model', 'deepseek/deepseek-chat-v3-0324:free')
    app_name = os.getenv('OPENROUTER_APP_NAME', 'Fusion AI Professional')
    data = _post_json('https://openrouter.ai/api/v1/chat/completions', headers={
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'X-Title': app_name
    }, payload={
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0.2
    })
    return data['choices'][0]['message']['content'].strip()


def ask_ollama(prompt: str, cfg: dict):
    base = cfg.get('ollama_base_url', 'http://localhost:11434').rstrip('/')
    model = cfg.get('ollama_model', 'qwen2.5-coder:14b')
    data = _post_json(f'{base}/api/generate', payload={
        'model': model,
        'prompt': prompt,
        'stream': False
    }, timeout=90)
    return data.get('response', '').strip() or 'Sem resposta do modelo.'
