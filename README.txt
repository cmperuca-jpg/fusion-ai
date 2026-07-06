Fusion AI Professional - Fusion ERP
Versao: 1.1.0 Online Free

O que esta pronto:
- Aplicativo Windows com interface em portugues.
- Modo online com Gemini, Groq e OpenRouter.
- Fallback automatico entre provedores configurados.
- Memoria local em memory/memory.json.
- Pasta exclusiva para o Fusion ERP em projects/FusionERP.
- Leitura e indexacao do projeto.
- Auditoria inicial de PWA, manifestos e service workers.
- Relatorios salvos automaticamente em reports/.
- Ollama local opcional.

Como instalar:
1. Extraia o ZIP.
2. Abra a pasta FusionAI_Professional.
3. Clique em install.bat.
4. Configure o arquivo .env com sua chave gratuita.
5. Clique em start.bat.

Como configurar IA online gratuita:
1. Abra .env no Bloco de Notas.
2. Preencha pelo menos uma chave:
   GEMINI_API_KEY=
   GROQ_API_KEY=
   OPENROUTER_API_KEY=
3. Salve.
4. Abra start.bat.

Como colocar o Fusion ERP:
Opcao 1:
- Abra o programa e digite /projeto.
- Escolha a pasta raiz do Fusion ERP.

Opcao 2:
- Copie seu projeto manualmente para:
  projects/FusionERP/

Comandos:
/ajuda       Mostra comandos.
/provedor    Mostra configuracao online.
/projeto     Copia a pasta raiz do Fusion ERP.
/scan        Indexa o projeto.
/auditar     Gera auditoria geral.
/pwa         Audita manifestos e service worker.
/duplicados  Lista arquivos repetidos por nome.
/memoria     Salva uma observacao permanente.

Observacao:
Sem chave online, ela ainda funciona com comandos internos de auditoria e memoria.
Com chave online, ela responde perguntas tecnicas sobre o Fusion ERP usando o provedor configurado.
