from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'settings.json'
ENV = ROOT / '.env'
ENV_EXAMPLE = ROOT / '.env.example'
MEMORY = ROOT / 'memory' / 'memory.json'
INDEX = ROOT / 'memory' / 'fusion_erp_index.json'
SEARCH_INDEX = ROOT / 'memory' / 'fusion_erp_search_index.json'
PROJECTS = ROOT / 'projects'
FUSION_ERP = PROJECTS / 'FusionERP'
REPORTS = ROOT / 'reports'
BACKUPS = ROOT / 'backups'
LOGS = ROOT / 'logs'
DOCS = ROOT / 'docs'
