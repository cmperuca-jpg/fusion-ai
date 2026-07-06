import tkinter as tk
from tkinter import scrolledtext, filedialog
import shutil
import threading
from pathlib import Path

from paths import FUSION_ERP
from fusion_scanner import scan_project
from auditor import audit_all, audit_pwa, audit_duplicates
from storage import add_memory, save_report
from llm import ask_llm, provider_status

try:
    from pwa_engineer import (
        corrigir_pwa_dry_run,
        corrigir_pwa_aplicar,
        testar_pwa,
        mostrar_diff,
        rollback_ultimo_backup,
    )
except Exception as exc:
    corrigir_pwa_dry_run = corrigir_pwa_aplicar = testar_pwa = mostrar_diff = rollback_ultimo_backup = None
    PWA_ENGINEER_IMPORT_ERROR = repr(exc)
else:
    PWA_ENGINEER_IMPORT_ERROR = None

try:
    from ide_engine import (
        abrir_arquivo, analisar_arquivo, corrigir_css, editar_linha,
        testar_arquivo, diff_global, rollback_global, aprender_preferencia,
    )
except Exception as exc:
    abrir_arquivo = analisar_arquivo = corrigir_css = editar_linha = testar_arquivo = None
    diff_global = rollback_global = aprender_preferencia = None
    IDE_ENGINE_IMPORT_ERROR = repr(exc)
else:
    IDE_ENGINE_IMPORT_ERROR = None

HELP = """
Comandos básicos:
/scan                         Lê e indexa projects/FusionERP
/auditar                      Gera auditoria geral
/pwa                          Audita manifestos e service worker
/mobile                       Audita problemas mobile
/duplicados                   Lista arquivos com nomes repetidos
/memoria texto                Salva uma memória local
/projeto                      Escolhe uma pasta Fusion ERP para copiar para projects/FusionERP
/provedor                     Mostra provedor, chave carregada e modelo
/testar                       Testa a conexão online com a IA

PWA Engine:
/corrigir-pwa --dry-run       Mostra correções PWA sem editar arquivos
/corrigir-pwa --aplicar       Aplica correções PWA com backup
/testar-pwa                   Valida manifestos após correção

IDE Engine v2.0:
/abrir caminho [linha]         Abre arquivo com numeração de linhas
/analisar-arquivo caminho     Analisa HTML/CSS/JS específico
/corrigir-css caminho --dry-run
/corrigir-css caminho --aplicar
/editar-linha caminho linha novo_conteudo
/testar-arquivo caminho
/aprender texto               Salva preferência de engenharia

Controle:
/diff                         Mostra o último diff disponível
/rollback                     Restaura o último backup disponível
/ajuda                        Mostra comandos

Perguntas comuns podem ser digitadas normalmente.
""".strip()


class FusionAIApp:
    def __init__(self, root):
        self.root = root
        root.title('Fusion AI Professional - Fusion ERP')
        root.geometry('980x680')

        self.out = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=('Segoe UI', 10))
        self.out.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        bottom = tk.Frame(root)
        bottom.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.entry = tk.Entry(bottom, font=('Segoe UI', 11))
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entry.bind('<Return>', self.send)

        self.btn = tk.Button(bottom, text='Enviar', command=self.send)
        self.btn.pack(side=tk.LEFT, padx=(8, 0))

        self.write('Fusion AI Professional v2.0.0 iniciada. Digite /ajuda para comandos.')
        if PWA_ENGINEER_IMPORT_ERROR:
            self.write('Aviso: pwa_engineer não carregou: ' + PWA_ENGINEER_IMPORT_ERROR)
        if IDE_ENGINE_IMPORT_ERROR:
            self.write('Aviso: ide_engine não carregou: ' + IDE_ENGINE_IMPORT_ERROR)

    def write(self, text):
        self.out.insert(tk.END, str(text) + '\n\n')
        self.out.see(tk.END)
        self.out.update_idletasks()

    def write_async(self, text):
        self.root.after(0, lambda: self.write(text))

    def send(self, event=None):
        msg = self.entry.get().strip()
        self.entry.delete(0, tk.END)
        if not msg:
            return
        self.write('Você: ' + msg)
        threading.Thread(target=self.handle_safe, args=(msg,), daemon=True).start()

    def handle_safe(self, msg):
        try:
            self.handle(msg)
        except Exception as e:
            self.write_async('Erro: ' + repr(e))

    def pwa_engine_ready(self):
        if PWA_ENGINEER_IMPORT_ERROR:
            self.write_async('Motor PWA indisponível: ' + PWA_ENGINEER_IMPORT_ERROR)
            return False
        return True

    def ide_engine_ready(self):
        if IDE_ENGINE_IMPORT_ERROR:
            self.write_async('IDE Engine indisponível: ' + IDE_ENGINE_IMPORT_ERROR)
            return False
        return True

    def handle(self, msg):
        if msg == '/ajuda':
            self.write_async(HELP)

        elif msg == '/scan':
            data = scan_project()
            if not data.get('ok'):
                self.write_async(data['message'])
                return
            report = f"Projeto indexado: {data['total_files']} arquivos\nPor extensão: {data['totals_by_ext']}"
            path = save_report('scan_fusion_erp', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/auditar':
            report = audit_all()
            path = save_report('auditoria_geral_fusion_erp', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/pwa':
            report = audit_pwa()
            path = save_report('auditoria_pwa', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/mobile':
            try:
                from mobile_auditor import audit_mobile
                report = audit_mobile()
            except Exception as exc:
                report = 'Auditoria mobile indisponível nesta instalação: ' + repr(exc)
            path = save_report('auditoria_mobile', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/duplicados':
            report = audit_duplicates()
            path = save_report('arquivos_duplicados', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/provedor':
            self.write_async(provider_status())

        elif msg == '/testar':
            self.write_async('Testando conexão com a IA online... aguarde.')
            self.write_async('Fusion AI: ' + ask_llm('Responda apenas: Fusion AI online funcionando.'))

        elif msg == '/corrigir-pwa --dry-run':
            if not self.pwa_engine_ready():
                return
            report = corrigir_pwa_dry_run()
            path = save_report('corrigir_pwa_dry_run', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/corrigir-pwa --aplicar':
            if not self.pwa_engine_ready():
                return
            report = corrigir_pwa_aplicar()
            path = save_report('corrigir_pwa_aplicar', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/testar-pwa':
            if not self.pwa_engine_ready():
                return
            report = testar_pwa()
            path = save_report('teste_pwa', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/diff':
            if IDE_ENGINE_IMPORT_ERROR is None:
                report = diff_global()
            elif PWA_ENGINEER_IMPORT_ERROR is None:
                report = mostrar_diff()
            else:
                report = 'Nenhum motor de diff disponível.'
            path = save_report('diff_ultima_correcao', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg == '/rollback':
            if IDE_ENGINE_IMPORT_ERROR is None:
                report = rollback_global()
            elif PWA_ENGINEER_IMPORT_ERROR is None:
                report = rollback_ultimo_backup()
            else:
                report = 'Nenhum motor de rollback disponível.'
            path = save_report('rollback', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg.startswith('/abrir '):
            if not self.ide_engine_ready():
                return
            parts = msg.split()
            rel = parts[1]
            start = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 1
            report = abrir_arquivo(rel, start=start)
            self.write_async(report)

        elif msg.startswith('/analisar-arquivo '):
            if not self.ide_engine_ready():
                return
            rel = msg.replace('/analisar-arquivo ', '', 1).strip()
            report = analisar_arquivo(rel)
            path = save_report('analisar_arquivo', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg.startswith('/corrigir-css '):
            if not self.ide_engine_ready():
                return
            rest = msg.replace('/corrigir-css ', '', 1).strip()
            aplicar = rest.endswith(' --aplicar')
            dry = rest.endswith(' --dry-run')
            rel = rest.replace(' --aplicar', '').replace(' --dry-run', '').strip()
            report = corrigir_css(rel, aplicar=aplicar)
            path = save_report('corrigir_css', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg.startswith('/editar-linha '):
            if not self.ide_engine_ready():
                return
            rest = msg.replace('/editar-linha ', '', 1).strip()
            parts = rest.split(maxsplit=2)
            if len(parts) < 3:
                self.write_async('Uso: /editar-linha caminho linha novo_conteudo')
                return
            report = editar_linha(parts[0], parts[1], parts[2])
            path = save_report('editar_linha', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg.startswith('/testar-arquivo '):
            if not self.ide_engine_ready():
                return
            rel = msg.replace('/testar-arquivo ', '', 1).strip()
            report = testar_arquivo(rel)
            path = save_report('testar_arquivo', report)
            self.write_async(report + f'\n\nRelatório salvo em: {path}')

        elif msg.startswith('/aprender '):
            if not self.ide_engine_ready():
                return
            report = aprender_preferencia(msg.replace('/aprender ', '', 1).strip())
            self.write_async(report)

        elif msg.startswith('/memoria '):
            add_memory(msg.replace('/memoria ', '', 1).strip())
            self.write_async('Memória salva em memory/memory.json')

        elif msg == '/projeto':
            self.root.after(0, self.choose_project)

        else:
            self.write_async('Consultando IA online... aguarde.')
            self.write_async('Fusion AI: ' + ask_llm(msg))

    def choose_project(self):
        folder = filedialog.askdirectory(title='Selecione a pasta raiz do Fusion ERP')
        if not folder:
            self.write('Nenhuma pasta selecionada.')
            return
        src = Path(folder)
        if FUSION_ERP.exists():
            shutil.rmtree(FUSION_ERP)
        shutil.copytree(src, FUSION_ERP, ignore=shutil.ignore_patterns('node_modules', '.git', 'dist', 'build', '.venv'))
        self.write(f'Projeto copiado para: {FUSION_ERP}')


if __name__ == '__main__':
    root = tk.Tk()
    FusionAIApp(root)
    root.mainloop()
