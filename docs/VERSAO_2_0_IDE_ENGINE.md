# Fusion AI Professional v2.0.0 — IDE Engine

Esta versão adiciona edição direcionada por arquivo, análise com linhas, correção CSS segura, edição de linha, teste de arquivo, diff e rollback.

## Comandos principais

- `/abrir caminho [linha]`
- `/analisar-arquivo caminho`
- `/corrigir-css caminho --dry-run`
- `/corrigir-css caminho --aplicar`
- `/editar-linha caminho linha novo_conteudo`
- `/testar-arquivo caminho`
- `/aprender texto`
- `/diff`
- `/rollback`

## Fluxo recomendado

1. `/scan`
2. `/abrir public/pages/portal-aluno/style.css`
3. `/analisar-arquivo public/pages/portal-aluno/style.css`
4. `/corrigir-css public/pages/portal-aluno/style.css --dry-run`
5. `/corrigir-css public/pages/portal-aluno/style.css --aplicar`
6. `/testar-arquivo public/pages/portal-aluno/style.css`
7. `/diff`

## Segurança

A v2.0 opera dentro de `projects/FusionERP` e bloqueia caminhos fora do projeto. Antes de aplicar alterações, cria backup em `backups/ide_YYYYMMDD_HHMMSS`.
