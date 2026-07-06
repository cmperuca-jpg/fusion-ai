Fusion AI Professional - Modo Online Gratuito

Esta versão usa provedores com camada gratuita:
1. Gemini API como padrão.
2. Groq como backup.
3. OpenRouter como segundo backup.
4. Ollama local opcional.

Como ativar:
1. Abra a pasta FusionAI_Professional.
2. Abra o arquivo .env no Bloco de Notas.
3. Cole sua chave em uma destas linhas:

GEMINI_API_KEY=sua_chave_aqui
GROQ_API_KEY=sua_chave_aqui
OPENROUTER_API_KEY=sua_chave_aqui

4. Salve.
5. Execute start.bat.

Recomendado para custo zero:
- Use primeiro GEMINI_API_KEY.
- Se quiser backup, adicione GROQ_API_KEY.
- Se quiser mais opções, adicione OPENROUTER_API_KEY.

Comandos úteis dentro da Fusion AI:
/provedor   Mostra o modo online configurado.
/scan       Indexa o Fusion ERP.
/auditar    Gera relatório geral.
/pwa        Audita manifestos e service worker.

Observação:
As camadas gratuitas têm limite de uso. Se um provedor falhar ou atingir limite, a Fusion AI tenta o próximo configurado.
