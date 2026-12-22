"""
Etapa 1 do fluxo: gera o CSV de importação a partir da planilha do banco.

Pega o .xlsx mais recente da pasta de entrada, normaliza contrato, CPF/CNPJ
e número do processo e grava o CSV (separador ';', windows-1252) no layout
de 20 colunas que o sistema de cobrança importa. As colunas de unidade,
carteira, conciliação, UF e esteira saem vazias aqui e são preenchidas
pelo classificar.py no fim do fluxo.

Uso:
    python gerar_csv.py                    abre a janela (é o que o fluxo chama)
    python gerar_csv.py --sem-janela       roda no console
    python gerar_csv.py --sem-janela --entrada planilha.xlsx --saida saida.csv
"""

import argparse
import csv
import glob
import os
import re
import threading

import openpyxl

import config

# ─── CORES ──────────────────────────────────────────────────────────────────
AZUL = "#1F4E79"
DESTAQUE = "#9CC3E6"
BRANCO = "#FFFFFF"
CINZA = "#333333"

NOME_ROBO = "Preparação para Abertura de Pastas"

# Marcador gravado no CSV quando a planilha não traz CPF/CNPJ. Em vez de
# deixar a célula vazia (difícil de detectar de forma confiável no fluxo do
# Power Automate Desktop), grava esse texto fixo. Não tem dígitos, então
# nunca se confunde com CPF (11) nem CNPJ (14), e no fluxo basta comparar
# "CpfCnpj <> SEMCPFCNPJ" para pular a linha antes de preencher a página.
SENTINELA_SEM_CPF_CNPJ = "SEMCPFCNPJ"

# ─── CABEÇALHO (layout de importação, 20 colunas) ───────────────────────────
CABECALHO = [
    "Número do contrato", "Nome completo do cliente", "CPF/CNPJ do cliente",
    "SITUACAO_CONTRATO", "IDNEG", "FaturaTítulo", "COD_CLIENTE", "UNIDADE", "CARTEIRA",
    "CONCILIACAO", "UF", "ESTEIRA", "COD_CLIENTE", "UNIDADE", "CARTEIRA",
    "CONCILIACAO", "UF", "PENHORA", "GARANTIAS", "MOTIVO DA BAIXA",
]

# Colunas da planilha do banco (zero-based)
COL_CONTRATO = 0
COL_NOME = 1
COL_CPF_CNPJ = 2
COL_FATURA = 4
COL_COD_CLIENTE = 10


def localizar_arquivo_entrada(pasta=None):
    """Caminho do .xlsx mais recente da pasta, ou None.

    Ignora os temporários do Excel (~$...) que aparecem com a planilha aberta.
    """
    pasta = pasta or config.PASTA_ENTRADA
    candidatos = [
        f for f in glob.glob(os.path.join(pasta, "*.xlsx"))
        if not os.path.basename(f).startswith("~$")
    ]
    if not candidatos:
        return None
    return max(candidatos, key=os.path.getmtime)


def valor(celula):
    v = celula.value
    return "" if v is None else str(v).strip()


def linha_tem_dados(row):
    """A linha vale se tiver contrato, nome OU CPF/CNPJ.

    Usar só a coluna do contrato como sinal de fim de tabela quebra: na
    planilha do banco, cliente pessoa física vem com o contrato vazio. Se a
    primeira linha fosse de pessoa física, o CSV sairia só com o cabeçalho.
    """
    return bool(valor(row[COL_CONTRATO])) or bool(valor(row[COL_NOME])) or bool(valor(row[COL_CPF_CNPJ]))


def eh_notacao_cientifica(s):
    return bool(re.search(r"[eE][+\-]?\d", s))


def normalizar_cpf_cnpj(valor_bruto):
    s = str(valor_bruto).strip()
    if not s:
        return SENTINELA_SEM_CPF_CNPJ
    # Notação científica ('4,82E+12') é dado já corrompido na origem. Tirar
    # "só os dígitos" produziria um documento falso e plausível, pior que o
    # erro visível; então mantém como veio, para sinalizar.
    if eh_notacao_cientifica(s):
        return s
    digitos = re.sub(r"[^0-9]", "", s)
    if not digitos:
        return SENTINELA_SEM_CPF_CNPJ
    if len(digitos) <= 11:
        return digitos.zfill(11)
    return digitos.zfill(14)


def formatar_fatura(fatura_str):
    """Número do processo só com dígitos, sem o sufixo '000'."""
    if not fatura_str:
        return ""
    digitos = re.sub(r"[^0-9]", "", fatura_str)
    if digitos.endswith("000") and len(digitos) > 3:
        digitos = digitos[:-3]
    return digitos


def normalizar_contrato(contrato_str):
    """Contrato só com dígitos: '060.388.769-44' -> '06038876944'.

    Mantém o zero à esquerda. Notação científica passa intacta, pelo mesmo
    motivo do CPF/CNPJ.
    """
    s = str(contrato_str).strip()
    if not s:
        return ""
    if eh_notacao_cientifica(s):
        return s
    return re.sub(r"[^0-9]", "", s)


def montar_linha(row):
    """Linha do CSV de saída a partir de uma linha da planilha."""
    cod_cliente = valor(row[COL_COD_CLIENTE])
    return [
        normalizar_contrato(valor(row[COL_CONTRATO])),
        valor(row[COL_NOME]),
        normalizar_cpf_cnpj(valor(row[COL_CPF_CNPJ])),
        "Jurídico", "OUTROS",
        formatar_fatura(valor(row[COL_FATURA])),
        cod_cliente,
        "", "", "", "", "",
        cod_cliente,
        "", "", "", "", "", "", "",
    ]


def gerar_csv(arquivo_entrada, arquivo_saida, ao_contar=None, ao_avancar=None):
    """Lê a planilha e grava o CSV. Devolve (processadas, linhas_em_branco).

    ao_contar(total) é chamado depois da contagem; ao_avancar(n, total), a
    cada 10 linhas e na última.
    """
    wb = openpyxl.load_workbook(arquivo_entrada, data_only=True)
    ws = wb.active

    total = 0
    em_branco = 0
    for row in ws.iter_rows(min_row=2):
        if linha_tem_dados(row):
            total += 1
        else:
            em_branco += 1
    if ao_contar:
        ao_contar(total)

    processadas = 0
    with open(arquivo_saida, "w", newline="", encoding="windows-1252", errors="replace") as f:
        writer = csv.writer(f, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(CABECALHO)
        for row in ws.iter_rows(min_row=2):
            if not linha_tem_dados(row):
                continue
            writer.writerow(montar_linha(row))
            processadas += 1
            if ao_avancar and (processadas % 10 == 0 or processadas == total):
                ao_avancar(processadas, total)
    return processadas, em_branco


# ─── JANELA ─────────────────────────────────────────────────────────────────
class App:
    def __init__(self, root, arquivo_entrada=None, arquivo_saida=None):
        import tkinter as tk
        from tkinter import ttk

        self.root = root
        self.arquivo_entrada = arquivo_entrada
        self.arquivo_saida = arquivo_saida or config.ARQUIVO_CSV
        root.title(NOME_ROBO)
        root.configure(bg=BRANCO)
        root.geometry("560x440")
        root.resizable(False, False)

        cabecalho = tk.Frame(root, bg=AZUL, height=110)
        cabecalho.pack(fill="x")
        cabecalho.pack_propagate(False)
        bloco_titulo = tk.Frame(cabecalho, bg=AZUL)
        bloco_titulo.pack(side="left", padx=20, fill="y")
        tk.Label(bloco_titulo, text="Abertura de Pastas", bg=AZUL, fg=DESTAQUE,
                 font=("Segoe UI", 20, "bold"), anchor="w", justify="left").pack(anchor="w", pady=(18, 0))
        tk.Label(bloco_titulo, text=NOME_ROBO, bg=AZUL, fg=BRANCO,
                 font=("Segoe UI", 12), anchor="w", justify="left").pack(anchor="w")
        tk.Frame(root, bg=DESTAQUE, height=6).pack(fill="x")

        corpo = tk.Frame(root, bg=BRANCO)
        corpo.pack(fill="both", expand=True, padx=20, pady=15)
        self.lbl_status = tk.Label(corpo, text="Iniciando...", bg=BRANCO, fg=CINZA,
                                   font=("Segoe UI", 10, "bold"), anchor="w")
        self.lbl_status.pack(fill="x", pady=(0, 8))
        self.barra = ttk.Progressbar(corpo, mode="determinate", length=500)
        self.barra.pack(fill="x", pady=(0, 12))

        log_frame = tk.Frame(corpo, bg=BRANCO)
        log_frame.pack(fill="both", expand=True)
        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side="right", fill="y")
        self.txt_log = tk.Text(log_frame, height=10, bg="#F4F6FA", fg=CINZA,
                               font=("Consolas", 9), relief="flat",
                               yscrollcommand=scrollbar.set, state="disabled")
        self.txt_log.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.txt_log.yview)

        # Processa numa thread para não travar a janela
        threading.Thread(target=self.processar, daemon=True).start()

    # Tudo que mexe na janela passa pelo root.after: o Tk não é thread-safe.
    def log(self, msg):
        def _append():
            self.txt_log.config(state="normal")
            self.txt_log.insert("end", msg + "\n")
            self.txt_log.see("end")
            self.txt_log.config(state="disabled")
        self.root.after(0, _append)

    def status(self, msg):
        self.root.after(0, lambda: self.lbl_status.config(text=msg))

    def set_barra(self, valor_atual):
        self.root.after(0, lambda: self.barra.config(value=valor_atual))

    def set_maximo(self, maximo):
        self.root.after(0, lambda: self.barra.config(maximum=max(maximo, 1)))

    def processar(self):
        try:
            self.status("Localizando arquivo de entrada...")
            arquivo = self.arquivo_entrada
            if not arquivo:
                self.log(f"Pasta de entrada:\n  {config.PASTA_ENTRADA}")
                arquivo = localizar_arquivo_entrada()
            if not arquivo:
                self.status("ERRO: nenhum arquivo .xlsx encontrado na pasta.")
                self.log("\nERRO: nenhum arquivo .xlsx encontrado na pasta de entrada."
                         "\nVerifique se o arquivo do banco foi salvo no local correto.")
                return
            self.log(f"Arquivo selecionado (mais recente):\n  {os.path.basename(arquivo)}")
            self.status("Processando registros...")

            def ao_contar(total):
                self.log(f"Total de registros a processar: {total}")
                self.set_maximo(total)

            def ao_avancar(n, total):
                self.set_barra(n)
                self.status(f"Processando... {n}/{total}")

            processadas, em_branco = gerar_csv(arquivo, self.arquivo_saida, ao_contar, ao_avancar)
            if em_branco:
                self.log(f"Linhas em branco ignoradas: {em_branco}")
            self.status(f"Concluído! {processadas} registro(s) processado(s).")
            self.log("\nConcluído com sucesso!")
            self.log(f"Arquivo gerado:\n  {self.arquivo_saida}")
            self.log("\nEsta janela será fechada automaticamente...")
            self.root.after(4000, self.root.destroy)
        except Exception as e:
            self.status("ERRO durante o processamento.")
            self.log(f"\nERRO: {e}")


def main():
    parser = argparse.ArgumentParser(description=NOME_ROBO)
    parser.add_argument("--sem-janela", action="store_true", help="roda no console, sem a janela")
    parser.add_argument("--entrada", help="planilha .xlsx (padrão: a mais recente da pasta de entrada)")
    parser.add_argument("--saida", help=f"CSV de saída (padrão: {config.ARQUIVO_CSV})")
    args = parser.parse_args()

    if not args.sem_janela:
        import tkinter as tk
        root = tk.Tk()
        App(root, args.entrada, args.saida)
        root.mainloop()
        return 0

    entrada = args.entrada or localizar_arquivo_entrada()
    if not entrada:
        print(f"ERRO: nenhum arquivo .xlsx em {config.PASTA_ENTRADA}")
        return 1
    saida = args.saida or config.ARQUIVO_CSV
    processadas, em_branco = gerar_csv(entrada, saida)
    print(f"{processadas} registro(s) gravado(s) em {saida} ({em_branco} linha(s) em branco ignorada(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
