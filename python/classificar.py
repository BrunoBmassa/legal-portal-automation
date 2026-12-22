"""
Etapa 5 do fluxo: classifica cada processo do CSV de importação.

Cruza três arquivos:
  - o CSV gerado pelo gerar_csv.py;
  - capturas_portal.txt (número do processo;valor da causa;ação;UF), gravado
    pelo fluxo ao consultar o portal;
  - conciliacao_portal.txt (número do processo;SIM|NAO), gravado pelo fluxo
    na tela de conciliação.

Preenche unidade, carteira, esteira, conciliação, UF e penhora no próprio
CSV e grava em classificar_detalhado.txt a explicação de cada linha, para
conferir caso a caso antes de importar. As regras ficam em regras.py.

Uso:
    python classificar.py                  abre a janela (é o que o fluxo chama)
    python classificar.py --sem-janela     roda no console
"""

import argparse
import csv
import datetime
import os
import re
import threading
import unicodedata

import config
import regras as R

# ─── CORES ──────────────────────────────────────────────────────────────────
AZUL = "#1F4E79"
DESTAQUE = "#9CC3E6"
BRANCO = "#FFFFFF"
CINZA = "#333333"

NOME_ROBO = "Classificação de Pastas"

# ─── ÍNDICES DAS COLUNAS NO CSV (zero-based) ────────────────────────────────
IDX_NOME = 1
IDX_FATURA = 5
IDX_COD_CLIENTE = 6
IDX_UNIDADE_1 = 7
IDX_CART_1 = 8
IDX_CONC_1 = 9
IDX_UF_1 = 10
IDX_ESTEIRA = 11
IDX_UNIDADE_2 = 13
IDX_CART_2 = 14
IDX_CONC_2 = 15
IDX_UF_2 = 16
IDX_PENHORA = 17
TOTAL_COLUNAS = 20


def registrar_log(msg, arquivo_log=None):
    try:
        with open(arquivo_log or config.ARQUIVO_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except Exception:
        pass


def sem_acento(s):
    txt = unicodedata.normalize("NFD", str(s))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    return txt.lower().strip()


def ler_arquivo_auto(caminho):
    """Lê um texto gravado pelo PAD, seja qual for a codificação.

    O fluxo grava capturas em Unicode (UTF-16 com BOM) e a conciliação em
    UTF-8 sem BOM; versões antigas gravavam em windows-1252.
    """
    if not os.path.exists(caminho):
        return ""
    with open(caminho, "rb") as f:
        raw = f.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw.decode("utf-8-sig")
    for enc in ("utf-8", "windows-1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_valor(v):
    """'R$ 1.234,56' -> 1234.56; vazio ou ilegível -> None."""
    if not v:
        return None
    s = re.sub(r"[^0-9,.]", "", str(v))
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def carregar_capturas(caminho=None):
    dados = {}
    for linha in ler_arquivo_auto(caminho or config.ARQUIVO_CAPTURAS).splitlines():
        linha = linha.strip()
        if not linha:
            continue
        partes = linha.split(";")
        fatura = partes[0].strip() if len(partes) > 0 else ""
        valor = partes[1].strip() if len(partes) > 1 else ""
        acao = partes[2].strip() if len(partes) > 2 else ""
        uf = partes[3].strip() if len(partes) > 3 else ""
        if fatura:
            dados[fatura] = (parse_valor(valor), acao, uf)
    return dados


def carregar_conciliacao(caminho=None):
    dados = {}
    for linha in ler_arquivo_auto(caminho or config.ARQUIVO_CONCILIA).splitlines():
        linha = linha.strip()
        if not linha:
            continue
        partes = linha.split(";")
        fatura = partes[0].strip() if len(partes) > 0 else ""
        valor = partes[1].strip() if len(partes) > 1 else ""
        # O PAD às vezes grava aspas literais ("") em vez de campo vazio.
        valor = valor.strip().strip('"').strip("'").strip()
        if fatura:
            dados[fatura] = valor
    return dados


def fmt_valor(v):
    if v is None:
        return "(sem valor)"
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def normaliza_uf(uf):
    return R.GRUPOS_UF.get((uf or "").strip().upper(), R.GRUPO_NACIONAL)


def eh_falencia(acao):
    a = sem_acento(acao)
    return any(f in a for f in R.ACOES_FALENCIA)


def eh_acao_comum(acao):
    a = sem_acento(acao)
    return any(c in a for c in R.ACOES_COMUNS)


def eh_protesto(acao):
    # Qualquer ação que comece por "protesto" (ex.: "Protesto por preferência").
    return sem_acento(acao).startswith("protesto")


def sem_uf(uf):
    return not (uf or "").strip()


def ano_da_fatura(fatura):
    digitos = re.sub(r"[^0-9]", "", str(fatura))
    if len(digitos) >= 4:
        try:
            return int(digitos[:4])
        except ValueError:
            return 0
    return 0


# ─── CLASSIFICAÇÃO COM EXPLICAÇÃO ───────────────────────────────────────────
def classifica_unidade_exp(acao, valor, uf, ano):
    g = normaliza_uf(uf)
    v = fmt_valor(valor)
    if eh_falencia(acao):
        return R.UNIDADE_FALENCIA, f"Acao '{acao}' e Falencia/Rec.Judicial -> {R.UNIDADE_FALENCIA} (qualquer valor)"
    if valor is None:
        return "", "Sem Valor da Causa capturado do portal -> UNIDADE em branco"
    if valor > 10_000_000:
        if valor <= 30_000_000:
            if g == R.GRUPO_1:
                return R.ATACADO_GRUPO_1, f"Valor {v} (10-30M) + UF {R.GRUPO_1} -> ATACADO {R.ATACADO_GRUPO_1}"
            if g == R.GRUPO_2:
                return R.ATACADO_GRUPO_2, f"Valor {v} (10-30M) + UF {R.GRUPO_2} -> ATACADO {R.ATACADO_GRUPO_2}"
            return "", f"Valor {v} (10-30M) mas UF '{g}' nao mapeada em ATACADO -> branco"
        if valor <= 180_000_000:
            return R.ATACADO_CORPORATE, f"Valor {v} (30-180M) -> ATACADO Corporate {R.ATACADO_CORPORATE}"
        return "", f"Valor {v} acima de 180M -> sem faixa -> branco"
    if ano >= R.ANO_CORTE_INGRESSO:
        if 50_000 <= valor < 200_000:
            # A faixa 50-200k só existe como Nacional, que serve qualquer UF.
            return R.INGRESSO_NACIONAL, (f"INGRESSO (ano {ano}) + {v} (50-200k) -> {R.INGRESSO_NACIONAL} "
                                         f"(faixa Nacional serve qualquer UF; UF portal: {g})")
        if 200_000 <= valor < 1_000_000:
            if g == R.GRUPO_1:
                return R.INGRESSO_MEDIO_GRUPO_1, f"INGRESSO (ano {ano}) + {v} (200k-1M) + {R.GRUPO_1} -> {R.INGRESSO_MEDIO_GRUPO_1}"
            if g == R.GRUPO_2:
                return R.INGRESSO_MEDIO_GRUPO_2, f"INGRESSO (ano {ano}) + {v} (200k-1M) + {R.GRUPO_2} -> {R.INGRESSO_MEDIO_GRUPO_2}"
        if 1_000_000 <= valor <= 10_000_000:
            if g == R.GRUPO_1:
                return R.INGRESSO_ALTO_GRUPO_1, f"INGRESSO (ano {ano}) + {v} (1-10M) + {R.GRUPO_1} -> {R.INGRESSO_ALTO_GRUPO_1}"
            if g == R.GRUPO_2:
                return R.INGRESSO_ALTO_GRUPO_2, f"INGRESSO (ano {ano}) + {v} (1-10M) + {R.GRUPO_2} -> {R.INGRESSO_ALTO_GRUPO_2}"
        return "", f"INGRESSO (ano {ano}) + {v} + UF '{g}': combinacao sem faixa -> branco"
    if 100_000 <= valor < 500_000:
        # A faixa 100-500k só existe como Nacional, que serve qualquer UF.
        return R.PERDAS_NACIONAL, (f"PERDAS (ano {ano}) + {v} (100-500k) -> {R.PERDAS_NACIONAL} "
                                   f"(faixa Nacional serve qualquer UF; UF portal: {g})")
    if 500_000 <= valor <= 10_000_000:
        if g == R.GRUPO_1:
            return R.PERDAS_ALTO_GRUPO_1, f"PERDAS (ano {ano}) + {v} (500k-10M) + {R.GRUPO_1} -> {R.PERDAS_ALTO_GRUPO_1}"
        if g == R.GRUPO_2:
            return R.PERDAS_ALTO_GRUPO_2, f"PERDAS (ano {ano}) + {v} (500k-10M) + {R.GRUPO_2} -> {R.PERDAS_ALTO_GRUPO_2}"
    return "", f"PERDAS (ano {ano}) + {v} + UF '{g}': combinacao sem faixa -> branco"


def classifica_carteira_exp(unidade, cod_cliente):
    if unidade not in R.FAIXAS_CARTEIRA:
        return "", f"UNIDADE '{unidade or '(vazio)'}' nao tem faixa de carteira mapeada -> carteira em branco"
    if not cod_cliente:
        return "", "COD_CLIENTE vazio -> carteira em branco"
    digitos = "".join(ch for ch in str(cod_cliente) if ch.isdigit())
    if len(digitos) < 2:
        return "", f"COD_CLIENTE '{cod_cliente}' com menos de 2 digitos -> carteira em branco"
    dd = int(digitos[-2:])
    for mn, mx, cart in R.FAIXAS_CARTEIRA[unidade]:
        if mn <= dd <= mx:
            return cart, (f"COD_CLIENTE '{cod_cliente}' -> 2 ultimos digitos = {dd:02d} -> "
                          f"faixa {mn:02d}-{mx:02d} da UNIDADE {unidade} -> carteira {cart}")
    return "", f"COD_CLIENTE '{cod_cliente}' -> {dd:02d} nao casa nenhuma faixa da UNIDADE {unidade} -> branco"


def classifica_esteira_exp(acao, valor):
    limite = f"{R.LIMITE_ALTOS_VALORES // 1000}k"
    if eh_falencia(acao):
        return "RECUPERAÇÃO JUDICIAL", f"Acao '{acao}' e Falencia/Rec.Judicial -> RECUPERACAO JUDICIAL"
    if eh_acao_comum(acao):
        if valor is not None and valor >= R.LIMITE_ALTOS_VALORES:
            return "ALTOS VALORES", f"Acao comum + {fmt_valor(valor)} >= {limite} -> ALTOS VALORES"
        return "COMUM", f"Acao comum + {fmt_valor(valor)} < {limite} -> COMUM"
    return "", f"Acao '{acao}' fora dos grupos conhecidos -> ESTEIRA em branco"


def classificar_linha(linha, capturas, conciliacao):
    """Preenche a linha do CSV no lugar. Devolve (unidade, linhas_do_detalhe)."""
    fatura = linha[IDX_FATURA].strip()
    cod_cliente = linha[IDX_COD_CLIENTE].strip()
    nome = linha[IDX_NOME].strip()

    valor, acao, uf = capturas.get(fatura, (None, "", ""))
    uf_grupo = normaliza_uf(uf)                # uso interno: escolha da unidade
    uf_saida = (uf or "").strip().upper()      # UF crua do portal: vai para a coluna UF
    ano = ano_da_fatura(fatura)
    conc = conciliacao.get(fatura, "")

    if eh_protesto(acao):
        # Protesto resolve a linha inteira: esteira PROTESTO, unidade e carteira em branco.
        unidade, exp_unidade = "", f"Acao '{acao}' e Protesto -> UNIDADE em branco (regra Protesto)"
        carteira, exp_carteira = "", f"Acao '{acao}' e Protesto -> CARTEIRA em branco (regra Protesto)"
        esteira, exp_esteira = "PROTESTO", f"Acao '{acao}' e Protesto -> ESTEIRA PROTESTO"
    elif sem_uf(uf) and not eh_falencia(acao):
        # Sem UF do portal não arrisca classificar unidade e carteira. A esteira
        # segue normal (depende só de ação e valor). Falência independe de UF.
        unidade, exp_unidade = "", "UF nao capturada do portal -> UNIDADE em branco (regra UF obrigatoria)"
        carteira, exp_carteira = "", "UF nao capturada do portal -> CARTEIRA em branco (regra UF obrigatoria)"
        esteira, exp_esteira = classifica_esteira_exp(acao, valor)
    else:
        unidade, exp_unidade = classifica_unidade_exp(acao, valor, uf, ano)
        carteira, exp_carteira = classifica_carteira_exp(unidade, cod_cliente)
        esteira, exp_esteira = classifica_esteira_exp(acao, valor)

    linha[IDX_UNIDADE_1] = linha[IDX_UNIDADE_2] = unidade
    linha[IDX_CART_1] = linha[IDX_CART_2] = carteira
    linha[IDX_CONC_1] = linha[IDX_CONC_2] = conc
    linha[IDX_UF_1] = linha[IDX_UF_2] = uf_saida
    linha[IDX_ESTEIRA] = esteira
    linha[IDX_PENHORA] = "NAO"

    detalhe = [
        f"FaturaTitulo: {fatura}  |  Cliente: {nome}",
        f"  Dados portal: Valor={fmt_valor(valor)} | Acao='{acao}' | UF portal='{uf or '(vazia)'}' -> "
        f"saida='{uf_saida or '(branco)'}' (agrupamento p/ UNIDADE: {uf_grupo}) | Ano fatura={ano} | "
        f"COD_CLIENTE={cod_cliente}",
        f"  UNIDADE  = {unidade or '(branco)':<8} -> {exp_unidade}",
        f"  CARTEIRA = {carteira or '(branco)':<8} -> {exp_carteira}",
        f"  ESTEIRA  = {esteira or '(branco)':<22} -> {exp_esteira}",
        f"  CONCILIACAO = {conc or '(branco)'}  |  PENHORA = NAO (fixo)",
        "",
    ]
    return unidade, detalhe


def classificar(arquivo_csv=None, arquivo_capturas=None, arquivo_concilia=None,
                arquivo_detalhe=None, ao_contar=None, ao_avancar=None):
    """Classifica o CSV no lugar e grava o detalhado. Devolve (processadas, sem_unidade)."""
    arquivo_csv = arquivo_csv or config.ARQUIVO_CSV
    arquivo_detalhe = arquivo_detalhe or config.ARQUIVO_DETALHE
    if not os.path.exists(arquivo_csv):
        raise FileNotFoundError(f"CSV de saída não encontrado: {arquivo_csv}")

    capturas = carregar_capturas(arquivo_capturas)
    conciliacao = carregar_conciliacao(arquivo_concilia)

    with open(arquivo_csv, "r", newline="", encoding="windows-1252", errors="replace") as f:
        linhas = list(csv.reader(f, delimiter=";"))
    if not linhas:
        raise ValueError("CSV vazio.")

    total = len(linhas) - 1
    if ao_contar:
        ao_contar(total, len(capturas), len(conciliacao))

    processadas = 0
    sem_unidade = 0
    detalhe = [f"=== Classificacao detalhada — {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ===\n"]
    for linha in linhas[1:]:
        if len(linha) < TOTAL_COLUNAS:
            continue
        unidade, linhas_detalhe = classificar_linha(linha, capturas, conciliacao)
        if not unidade:
            sem_unidade += 1
        detalhe.extend(linhas_detalhe)
        processadas += 1
        if ao_avancar and (processadas % 10 == 0 or processadas == total):
            ao_avancar(processadas, total)

    with open(arquivo_csv, "w", newline="", encoding="windows-1252", errors="replace") as f:
        csv.writer(f, delimiter=";", quoting=csv.QUOTE_MINIMAL).writerows(linhas)
    with open(arquivo_detalhe, "w", encoding="utf-8") as f:
        f.write("\n".join(detalhe))
    return processadas, sem_unidade


# ─── JANELA ─────────────────────────────────────────────────────────────────
class App:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk

        self.root = root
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

    def set_barra(self, v):
        self.root.after(0, lambda: self.barra.config(value=v))

    def set_maximo(self, maximo):
        self.root.after(0, lambda: self.barra.config(maximum=max(maximo, 1)))

    def processar(self):
        try:
            self.status("Verificando arquivos...")
            self.log("Lendo arquivos de portal e conciliacao...")

            def ao_contar(total, n_capturas, n_conciliacao):
                self.log(f"Capturas (portal):   {n_capturas} registro(s)")
                self.log(f"Conciliacao:         {n_conciliacao} registro(s)")
                self.set_maximo(total)
                self.status("Classificando registros...")

            def ao_avancar(n, total):
                self.set_barra(n)
                self.status(f"Classificando... {n}/{total}")

            processadas, sem_unidade = classificar(ao_contar=ao_contar, ao_avancar=ao_avancar)
            self.status(f"Concluído! {processadas} registro(s) classificado(s).")
            self.log("\nConcluído com sucesso!")
            self.log(f"  {processadas} registro(s) classificado(s)")
            if sem_unidade:
                self.log(f"  {sem_unidade} sem UNIDADE (verificar no detalhado)")
            self.log(f"\nDetalhamento gravado em:\n  {config.ARQUIVO_DETALHE}")
            self.log("\nEsta janela será fechada automaticamente...")
            registrar_log(f"OK: {processadas} linha(s) classificada(s), {sem_unidade} sem UNIDADE.")
            self.root.after(4000, self.root.destroy)
        except Exception as e:
            self.status("ERRO durante a classificacao.")
            self.log(f"\nERRO: {e}")
            registrar_log(f"ERRO: {e}")


def main():
    parser = argparse.ArgumentParser(description=NOME_ROBO)
    parser.add_argument("--sem-janela", action="store_true", help="roda no console, sem a janela")
    args = parser.parse_args()

    if not args.sem_janela:
        import tkinter as tk
        root = tk.Tk()
        App(root)
        root.mainloop()
        return 0

    try:
        processadas, sem_unidade = classificar()
    except (FileNotFoundError, ValueError) as e:
        print(f"ERRO: {e}")
        registrar_log(f"ERRO: {e}")
        return 1
    print(f"{processadas} registro(s) classificado(s), {sem_unidade} sem UNIDADE")
    print(f"Detalhado: {config.ARQUIVO_DETALHE}")
    registrar_log(f"OK: {processadas} linha(s) classificada(s), {sem_unidade} sem UNIDADE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
