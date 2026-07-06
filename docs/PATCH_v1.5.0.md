# Fusion AI Professional — v1.5.0 Refactor Engine

## Objetivo

Adicionar refatoração direcionada por módulo, sem alterar o projeto inteiro de uma vez.

## Novos comandos

- `/modulos`
- `/refatorar-modulo portal-aluno --dry-run`
- `/refatorar-modulo portal-aluno --aplicar`
- `/testar-modulo portal-aluno`
- `/diff`
- `/rollback`

## Fluxo seguro

1. Execute `/scan`.
2. Execute `/modulos`.
3. Execute `/refatorar-modulo portal-aluno --dry-run`.
4. Revise o plano.
5. Execute `/refatorar-modulo portal-aluno --aplicar`.
6. Execute `/testar-modulo portal-aluno`.
7. Execute `/diff`.
8. Se necessário, execute `/rollback`.

## Regra de segurança

A v1.5.0 cria CSS direcionado e carrega esse CSS apenas nas páginas do módulo detectado. Ela não remove código existente e cria backup antes de aplicar qualquer alteração.
