# Fusion AI Professional — v1.4.0 Mobile Engine

## Objetivo

Adicionar uma engine mobile com fluxo seguro:

- `/mobile --dry-run`
- `/mobile --aplicar`
- `/testar-mobile`
- `/diff`
- `/rollback`

## Comportamento

A engine cria um CSS global aditivo em:

`public/assets/css/fusion-mobile-engine.css`

E adiciona referência a esse CSS nas páginas principais do Fusion ERP.

## Segurança

Antes de aplicar, a engine cria backup em:

`backups/mobile_AAAAMMDD_HHMMSS`

O comando `/rollback` restaura o último backup da engine usada mais recentemente.

## Fluxo recomendado

1. `/scan`
2. `/mobile`
3. `/mobile --dry-run`
4. `/mobile --aplicar`
5. `/testar-mobile`
6. `/diff`
7. Testar visualmente no navegador
