# Fusion AI Professional v1.0

Projeto de engenharia para uma IA técnica focada no Fusion ERP.

## Instalação

1. Execute `install.bat`.
2. Abra `.env`.
3. Configure a chave Groq:

```env
PROVIDER=groq
GROQ_API_KEY=sua_chave_nova_aqui
```

4. Execute `start.bat`.

## Fluxo recomendado

1. `/projeto` para selecionar a pasta raiz do Fusion ERP.
2. `/scan` para indexar o projeto.
3. `/auditar` para auditoria geral.
4. `/mobile` para auditoria mobile.
5. `/pwa` para auditoria PWA.
6. Perguntas normais após o índice existir.

## Segurança

Não compartilhe sua chave de API. O arquivo `.env` não deve ser enviado para GitHub.
