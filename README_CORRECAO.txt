Correção 1.1.1

O que foi corrigido:
- A interface não trava mais enquanto aguarda a IA.
- /provedor agora lê o arquivo .env e mostra se a chave foi carregada, mascarada.
- /testar foi adicionado para testar a conexão online.
- Ollama local foi removido da prioridade automática para não travar em modo online.
- Erros HTTP da Groq/Gemini/OpenRouter agora aparecem na tela.

Como usar:
1. Execute install.bat.
2. Abra .env.
3. Cole sua nova chave Groq em GROQ_API_KEY=.
4. Execute start.bat.
5. Digite /provedor.
6. Digite /testar.

Nunca compartilhe sua chave API.
