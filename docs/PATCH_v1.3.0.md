# Fusion AI Professional — Patch v1.3.0

## Objetivo

Adicionar Engenharia Assistida para PWA:

- `/corrigir-pwa --dry-run`
- `/corrigir-pwa --aplicar`
- `/testar-pwa`
- `/diff`
- `/rollback`

## Fluxo seguro

1. Rode `/scan`.
2. Rode `/pwa`.
3. Rode `/corrigir-pwa --dry-run`.
4. Revise o plano.
5. Rode `/corrigir-pwa --aplicar`.
6. Rode `/testar-pwa`.
7. Rode `/diff`.
8. Se algo der errado, rode `/rollback`.

## Segurança

A aplicação cria backup em `backups/pwa_AAAAMMDD_HHMMSS` antes de alterar qualquer arquivo.
Manifestos duplicados são arquivados no backup antes de sair da pasta original.
