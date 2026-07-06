import tkinter as tk
from tkinter import scrolledtext, filedialog
import shutil
import threading
import traceback
from pathlib import Path

from core.paths import FUSION_ERP, LOGS, ENV
from core.env import ensure_env_exists
from core.storage import add_memory, save_report, log_event, read_json
from scanners.project_scanner import scan_project
from auditors.general import audit_all, audit_duplicates
from auditors.pwa import audit_pwa
from auditors.mobile import audit_mobile
from providers.llm_client import ask_llm, provider_status
from providers.context_engine import search_project_context
from analyzers.architecture import architecture_map, module_report, route_report, impact_report
from engineers.pwa_engineer import (
    corrigir_pwa_dry_run,
    corrigir_pwa_aplicar,
    testar_pwa,
    mostrar_diff,
    rollback_ultimo_backup,
)

HELP = """
Comandos:
/projeto           Escolhe a pasta raiz do Fusion ERP
/scan              Lê e indexa projects/FusionERP com Scanner V2
/auditar           Auditoria geral
/mobile            Auditoria específica do ambiente mobile
/pwa               Audita manifestos e service worker
/duplicados        Lista arquivos com nomes repetidos e duplicados exatos
/contexto texto    Pesquisa no índice do projeto sem chamar IA
/mapa             Mapa técnico da arquitetura indexada
/rotas            Lista rotas Express detectadas
/modulo texto     Relatório de módulo/área do ERP
/impacto texto    Análise de impacto antes de alterar
/memoria texto     Salva uma memória local
/provedor          Mostra provedor, chave carregada e modelo
/testar            Testa conexão online com a IA
/corrigir-pwa --dry-run  Mostra correções PWA sem alterar arquivos
/corrigir-pwa --aplicar  Aplica correções PWA com backup
/testar-pwa        Valida os manifestos separados
/diff              Mostra diferenças da última correção
/rollback          Restaura o último backup PWA
/logs              Mostra o caminho do log principal
/ajuda             Mostra comandos

Perguntas comuns podem ser digitadas normalmente. A Fusion AI pesquisa o índice do projeto antes de chamar a IA.
""".strip()

class FusionAIApp:
    def __init__(self, root):
        ensure_env_exists()
        self.root = root
        root.title('Fusion AI Professional v1.3.0 - Fusion ERP')
        root.geometry('1080x740')
        self.out = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=('Segoe UI', 10))
        self.out.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        bar = tk.Frame(root)
        bar.pack(fill=tk.X, padx=10, pady=(0,10))
        self.entry = tk.Entry(bar, font=('Segoe UI', 11))
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entry.bind('<Return>', self.send)
        self.button = tk.Button(bar, text='Enviar', command=self.send, width=12)
        self.button.pack(side=tk.LEFT, padx=(8,0))
        self.write('Fusion AI Professional v1.3.0 iniciada. Digite /ajuda para comandos.')
        self.write(f'Arquivo .env: {ENV}')
        log_event('app started v1.3.0')

    def write(self, text):
        self.out.insert(tk.END, str(text) + '\n\n')
        self.out.see(tk.END)
        self.out.update_idletasks()

    def write_async(self, text):
        self.root.after(0, lambda: self.write(text))

    def set_busy(self, busy):
        state = tk.DISABLED if busy else tk.NORMAL
        self.root.after(0, lambda: self.button.config(state=state))

    def send(self, event=None):
        msg = self.entry.get().strip()
        self.entry.delete(0, tk.END)
        if not msg:
            return
        self.write('Você: ' + msg)
        self.set_busy(True)
        threading.Thread(target=self.handle_safe, args=(msg,), daemon=True).start()

    def handle_safe(self, msg):
        try:
            log_event(f'command received: {msg[:160]}')
            self.handle(msg)
        except Exception:
            LOGS.mkdir(parents=True, exist_ok=True)
            err = traceback.format_exc()
            (LOGS / 'last_error.log').write_text(err, encoding='utf-8')
            log_event('internal error saved to last_error.log')
            self.write_async('Erro interno. Veja logs/last_error.log\n\n' + err)
        finally:
            self.set_busy(False)

    def handle(self, msg):
        if msg == '/ajuda':
            self.write_async(HELP)
        elif msg == '/scan':
            data = scan_project()
            if not data.get('ok'):
                self.write_async(data['message'])
                return
            report = (
                f"Projeto indexado com Scanner V2\n"
                f"Arquivos: {data['total_files']}\n"
                f"Conteúdo indexado: {data.get('indexed_content_files', 0)}\n"
                f"Por extensão: {data['totals_by_ext']}\n"
                f"Por módulo: {data.get('totals_by_module', {})}\n"
                f"Duplicados por nome: {len(data.get('duplicates', {}))}\n"
                f"Duplicados exatos: {len(data.get('exact_duplicates', {}))}\n"
                f"Achados técnicos: {len(data.get('findings', []))}"
            )
            save_report('scan_fusion_erp_v2', report)
            self.write_async(report)
        elif msg == '/auditar':
            report = audit_all()
            path = save_report('auditoria_geral_fusion_erp', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/mobile':
            report = audit_mobile()
            path = save_report('auditoria_mobile', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/pwa':
            report = audit_pwa()
            path = save_report('auditoria_pwa', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/duplicados':
            report = audit_duplicates()
            path = save_report('arquivos_duplicados', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg.startswith('/contexto '):
            query = msg.replace('/contexto ', '', 1).strip()
            self.write_async(search_project_context(query))
        elif msg == '/mapa':
            report = architecture_map()
            path = save_report('mapa_arquitetura_fusion_erp', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/rotas':
            report = route_report()
            path = save_report('mapa_rotas_fusion_erp', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg.startswith('/modulo '):
            q = msg.replace('/modulo ', '', 1).strip()
            report = module_report(q)
            path = save_report('relatorio_modulo_' + q.replace(' ', '_')[:40], report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg.startswith('/impacto '):
            q = msg.replace('/impacto ', '', 1).strip()
            report = impact_report(q)
            path = save_report('analise_impacto_' + q.replace(' ', '_')[:40], report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/logs':
            self.write_async(f'Log principal: {LOGS / "fusion_ai.log"}\nÚltimo erro: {LOGS / "last_error.log"}')
        elif msg == '/provedor':
            self.write_async(provider_status())
        elif msg == '/testar':
            self.write_async('Testando conexão com a IA online... aguarde.')
            self.write_async('Fusion AI: ' + ask_llm('Responda apenas: Fusion AI online funcionando.'))
        elif msg == '/corrigir-pwa --dry-run':
            report = corrigir_pwa_dry_run()
            path = save_report('corrigir_pwa_dry_run', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/corrigir-pwa --aplicar':
            report = corrigir_pwa_aplicar()
            path = save_report('corrigir_pwa_aplicar', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/testar-pwa':
            report = testar_pwa()
            path = save_report('teste_pwa', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/diff':
            report = mostrar_diff()
            path = save_report('diff_ultima_correcao', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg == '/rollback':
            report = rollback_ultimo_backup()
            path = save_report('rollback_pwa', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')
        elif msg.startswith('/memoria '):
            add_memory(msg.replace('/memoria ', '', 1).strip())
            self.write_async('Memória salva em memory/memory.json')
        elif msg == '/projeto':
            self.root.after(0, self.choose_project)
        else:
            self.write_async('Consultando índice local e IA online... aguarde.')
            self.write_async('Fusion AI: ' + ask_llm(msg))

    def choose_project(self):
        folder = filedialog.askdirectory(title='Selecione a pasta raiz do Fusion ERP')
        if not folder:
            self.write('Nenhuma pasta selecionada.')
            return
        src = Path(folder)
        if FUSION_ERP.exists():
            shutil.rmtree(FUSION_ERP)
        FUSION_ERP.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, FUSION_ERP, ignore=shutil.ignore_patterns('node_modules', '.git', 'dist', 'build', '.venv', '.next', 'coverage'))
        log_event(f'project copied: {src} -> {FUSION_ERP}')
        self.write(f'Projeto copiado para: {FUSION_ERP}')

if __name__ == '__main__':
    root = tk.Tk()
    FusionAIApp(root)
    root.mainloop()
