
## v1.3.0 — Engenharia Assistida

- Adicionado motor seguro de correção PWA.
- Novos comandos: `/corrigir-pwa --dry-run`, `/corrigir-pwa --aplicar`, `/testar-pwa`, `/diff`, `/rollback`.
- Reduzido o contexto enviado à Groq para evitar erro HTTP 413 por excesso de tokens.
- Correções passam a operar sobre `projects/FusionERP` com backup automático em `backups/`.
- Interface atualizada para identificar v1.3.0.

# Changelog

## v1.2.0
- Adicionado mapa de arquitetura.
- Adicionado relatório por módulo.
- Adicionada análise de impacto.
- Adicionado mapa de rotas.
- Ampliado scanner para mais extensões e arquivos maiores.

## v1.0.1
- Scanner V2.
- Auditoria mobile.
- Auditoria PWA.
- Busca de contexto local.
