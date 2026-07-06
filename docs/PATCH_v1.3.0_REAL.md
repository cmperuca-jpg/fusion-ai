# Fusion AI Professional v1.3.0 — Engenharia Assistida

## Novos comandos

`/corrigir-pwa --dry-run` mostra o plano de correção sem alterar arquivos.

`/corrigir-pwa --aplicar` cria backup e aplica correções nos manifestos PWA dentro de `projects/FusionERP`.

`/testar-pwa` valida id, scope, start_url, name, icons e duplicidades.

`/diff` mostra as diferenças da última correção.

`/rollback` restaura o último backup PWA.

## Segurança

Nenhuma correção é feita no projeto original externo. A correção atua sobre a cópia em `projects/FusionERP`. Antes de aplicar, a Fusion AI cria backup em `backups/pwa_AAAAMMDD_HHMMSS`.

## Correção de contexto

A v1.3.0 reduz o contexto enviado à Groq, evitando o erro HTTP 413 por excesso de tokens.
