import os
import json
import requests
from core.paths import CONFIG, MEMORY, INDEX, ENV
from core.storage import read_json, log_event
from core.env import load_env, mask
from providers.context_engine import search_project_context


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
        f"Arquivo .env: {ENV}"
    )


def _compact_json(value, max_chars=1200):
    text = json.dumps(value, ensure_ascii=False)
    return text[:max_chars] + ('... [truncado]' if len(text) > max_chars else '')


def project_context(user_prompt=''):
    memory = read_json(MEMORY, {})
    index = read_json(INDEX, {})
    rules = memory.get('rules', [])[:12]
    notes = memory.get('project_notes', [])[-5:]
    findings = index.get('findings', [])[:25]
    deep_context = search_project_context(user_prompt, limit=5, max_chars=5200) if user_prompt else ''
    return (
        'Você é a Fusion AI Professional, assistente técnico em português para o Fusion ERP.\n'
        'Regras obrigatórias: respostas curtas; não criar imagens; não inventar caminhos; usar apenas caminhos presentes no contexto; alterações pequenas e seguras; pedir arquivos raiz quando faltar contexto; não remover código sem auditoria.\n'
        f'Regras salvas: {_compact_json(rules, 900)}\n'
        f'Memórias recentes: {_compact_json(notes, 900)}\n'
        f'Resumo do índice: total={index.get("total_files")}, conteúdo_indexado={index.get("indexed_content_files")}, módulos={index.get("totals_by_module", {})}\n'
        f'Achados técnicos resumidos: {_compact_json(findings, 1500)}\n'
        f'Contexto local selecionado do código real:\n{deep_context}\n'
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
    full_prompt = project_context(prompt) + '\nPedido do usuário:\n' + prompt
    errors = []
    for item in providers:
        item = str(item).strip().lower()
        try:
            log_event(f'llm request provider={item}')
            if item == 'groq':
                if os.getenv('GROQ_API_KEY'):
                    return ask_groq(full_prompt, cfg)
                errors.append('groq: chave não configurada')
            elif item == 'gemini':
                if os.getenv('GEMINI_API_KEY'):
                    return ask_gemini(full_prompt, cfg)
                errors.append('gemini: chave não configurada')
            elif item == 'openrouter':
                if os.getenv('OPENROUTER_API_KEY'):
                    return ask_openrouter(full_prompt, cfg)
                errors.append('openrouter: chave não configurada')
            elif item == 'ollama':
                if os.getenv('ENABLE_OLLAMA', '').lower() in ('1', 'true', 'sim', 'yes'):
                    return ask_ollama(full_prompt, cfg)
                errors.append('ollama: ignorado. Para usar, defina ENABLE_OLLAMA=1')
        except Exception as exc:
            errors.append(f'{item}: {exc}')
            log_event(f'llm error provider={item}: {exc}')
    return 'Não consegui obter resposta da IA online.\n\n' + provider_status() + '\n\nFalhas:\n- ' + '\n- '.join(errors)


def _post_json(url, headers=None, payload=None, timeout=45):
    response = requests.post(url, headers=headers or {}, json=payload or {}, timeout=timeout)
    if not response.ok:
        raise RuntimeError(f'HTTP {response.status_code}: {response.text[:1200]}')
    return response.json()


def ask_groq(prompt, cfg):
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


def ask_gemini(prompt, cfg):
    key = os.environ['GEMINI_API_KEY']
    model = cfg.get('gemini_model', 'gemini-1.5-flash')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}'
    data = _post_json(url, payload={'contents': [{'parts': [{'text': prompt}]}]})
    return data['candidates'][0]['content']['parts'][0]['text'].strip()


def ask_openrouter(prompt, cfg):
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


def ask_ollama(prompt, cfg):
    base = cfg.get('ollama_base_url', 'http://localhost:11434').rstrip('/')
    model = cfg.get('ollama_model', 'qwen2.5-coder:14b')
    data = _post_json(f'{base}/api/generate', payload={'model': model, 'prompt': prompt, 'stream': False}, timeout=90)
    return data.get('response', '').strip() or 'Sem resposta do modelo.'
