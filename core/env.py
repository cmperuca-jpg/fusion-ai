import os
from .paths import ENV, ENV_EXAMPLE


def ensure_env_exists():
    if not ENV.exists() and ENV_EXAMPLE.exists():
        ENV.write_text(ENV_EXAMPLE.read_text(encoding='utf-8'), encoding='utf-8')


def load_env(force=False):
    ensure_env_exists()
    loaded = {}
    if not ENV.exists():
        return loaded
    for line in ENV.read_text(encoding='utf-8', errors='ignore').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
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
