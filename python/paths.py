from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'settings.json'
MEMORY = ROOT / 'memory' / 'memory.json'
INDEX = ROOT / 'memory' / 'fusion_erp_index.json'
PROJECTS = ROOT / 'projects'
FUSION_ERP = ROOT / 'projects' / 'FusionERP'
REPORTS = ROOT / 'reports'
BACKUPS = ROOT / 'backups'
LOGS = ROOT / 'logs'
