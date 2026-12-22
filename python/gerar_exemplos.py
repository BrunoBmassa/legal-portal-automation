"""
Monta uma pasta base de exemplo, com dados fictícios, para rodar os
utilitários sem o fluxo e sem dado real.

    python gerar_exemplos.py
    set ABERTURA_PASTA_BASE=exemplo          (PowerShell: $env:ABERTURA_PASTA_BASE="exemplo")
    python gerar_csv.py --sem-janela
    python classificar.py --sem-janela

Gera:
    exemplo/Arquivo enviado pelo banco/planilha_exemplo.xlsx
    exemplo/Automação/capturas_portal.txt      (UTF-16, como o fluxo grava)
    exemplo/Automação/conciliacao_portal.txt   (UTF-8 sem BOM, como o fluxo grava)

Cada linha cobre uma regra de classificação diferente (ver a coluna
"caso" na planilha).
"""

import os
import sys

import openpyxl


def _dv(base, pesos):
    soma = sum(int(d) * p for d, p in zip(base, pesos))
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


def cpf_valido(n):
    base = f"{n:09d}"[-9:]
    d1 = _dv(base, range(10, 1, -1))
    d2 = _dv(base + d1, range(11, 1, -1))
    return f"{base[:3]}.{base[3:6]}.{base[6:]}-{d1}{d2}"


def cnpj_valido(n):
    base = f"{n:08d}"[-8:] + "0001"
    d1 = _dv(base, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _dv(base + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return f"{base[:2]}.{base[2:5]}.{base[5:8]}/{base[8:]}-{d1}{d2}"


# (caso, contrato, nome, documento, processo, cod_cliente, valor, ação, UF, conciliação)
# processo: ano + sequencial, com o sufixo 000 que a planilha costuma trazer.
CASOS = [
    ("PF sem contrato na 1ª linha", "", "CLIENTE EXEMPLO 00001", cpf_valido(123456781),
     "2026.0000101-000", "100000412", "R$ 120.000,00", "Execução Título Extrajudicial", "SP", "SIM"),
    ("Falência", "001.234.567-01", "EMPRESA EXEMPLO 00002 LTDA", cnpj_valido(11222333),
     "2023.0000102-000", "100000425", "R$ 2.500.000,00", "Recuperação Judicial", "", "NAO"),
    ("Protesto", "001.234.567-02", "EMPRESA EXEMPLO 00003 LTDA", cnpj_valido(22333444),
     "2026.0000103-000", "100000433", "R$ 80.000,00", "Protesto por Preferência", "PR", '""'),
    ("Sem UF no portal", "001.234.567-03", "CLIENTE EXEMPLO 00004", cpf_valido(234567892),
     "2025.0000104-000", "100000447", "R$ 300.000,00", "Ação de Cobrança", "", "SIM"),
    ("Atacado, grupo 1", "001.234.567-04", "EMPRESA EXEMPLO 00005 SA", cnpj_valido(33444555),
     "2024.0000105-000", "100000451", "R$ 15.000.000,00", "Execução Título Extrajudicial", "PR", "NAO"),
    ("Atacado, grupo 2", "001.234.567-05", "EMPRESA EXEMPLO 00006 SA", cnpj_valido(44555666),
     "2024.0000106-000", "100000468", "R$ 20.000.000,00", "Monitória", "BA", "SIM"),
    ("Atacado, UF fora dos grupos", "001.234.567-06", "EMPRESA EXEMPLO 00007 SA", cnpj_valido(55666777),
     "2024.0000107-000", "100000474", "R$ 12.000.000,00", "Monitória", "SP", "NAO"),
    ("Atacado corporate", "001.234.567-07", "EMPRESA EXEMPLO 00008 SA", cnpj_valido(66777888),
     "2022.0000108-000", "100000489", "R$ 50.000.000,00", "Ação de Cobrança", "RS", "SIM"),
    ("Acima do teto", "001.234.567-08", "EMPRESA EXEMPLO 00009 SA", cnpj_valido(77888999),
     "2022.0000109-000", "100000495", "R$ 200.000.000,00", "Ação de Cobrança", "RS", "NAO"),
    ("Ingresso nacional", "001.234.567-09", "CLIENTE EXEMPLO 00010", cpf_valido(345678903),
     "2025.0000110-000", "100000437", "R$ 120.000,00", "Busca e Apreensão", "MG", "SIM"),
    ("Ingresso médio, grupo 1", "001.234.567-10", "CLIENTE EXEMPLO 00011", cpf_valido(456789014),
     "2026.0000111-000", "100000462", "R$ 350.000,00", "Execução Título Extrajudicial", "PR", "SIM"),
    ("Ingresso médio, grupo 2", "001.234.567-11", "CLIENTE EXEMPLO 00012", cpf_valido(567890125),
     "2026.0000112-000", "100000470", "R$ 600.000,00", "Monitória", "SE", "NAO"),
    ("Ingresso alto, grupo 1", "001.234.567-12", "EMPRESA EXEMPLO 00013 LTDA", cnpj_valido(88999000),
     "2026.0000113-000", "100000423", "R$ 3.000.000,00", "Execução Título Extrajudicial", "PR", "SIM"),
    ("Ingresso alto, grupo 2", "001.234.567-13", "EMPRESA EXEMPLO 00014 LTDA", cnpj_valido(99000111),
     "2026.0000114-000", "100000458", "R$ 5.000.000,00", "Ação de Cobrança", "BA", "NAO"),
    ("Perdas nacional", "001.234.567-14", "CLIENTE EXEMPLO 00015", cpf_valido(678901236),
     "2022.0000115-000", "100000486", "R$ 250.000,00", "Monitória", "MG", "SIM"),
    ("Perdas alto, grupo 1", "001.234.567-15", "EMPRESA EXEMPLO 00016 LTDA", cnpj_valido(10111222),
     "2021.0000116-000", "100000419", "R$ 2.000.000,00", "Execução Título Extrajudicial", "PR", "NAO"),
    ("Perdas alto, grupo 2 (sem faixa de carteira)", "001.234.567-16", "EMPRESA EXEMPLO 00017 LTDA",
     cnpj_valido(21222333), "2020.0000117-000", "100000444", "R$ 900.000,00", "Monitória", "BA", "SIM"),
    ("Sem valor capturado", "001.234.567-17", "CLIENTE EXEMPLO 00018", cpf_valido(789012347),
     "2026.0000118-000", "100000401", "", "Ação de Cobrança", "PR", "NAO"),
    ("Ação fora dos grupos", "001.234.567-18", "CLIENTE EXEMPLO 00019", cpf_valido(890123458),
     "2025.0000119-000", "100000415", "R$ 150.000,00", "Embargos à Execução", "SP", "SIM"),
    ("Contrato corrompido e sem documento", "4,81673E+12", "CLIENTE EXEMPLO 00020", "",
     "2026.0000120-000", "100000429", "R$ 70.000,00", "Monitória", "SP", None),
    ("Não consultado no portal", "001.234.567-20", "CLIENTE EXEMPLO 00021", cpf_valido(901234569),
     "2026.0000121-000", "100000432", None, None, None, None),
]

CABECALHO_PLANILHA = [
    "NMCONT", "NOME", "CPF_CNPJ", "AGENCIA", "FATURA_TITULO", "VALOR_ORIGINAL",
    "DATA_ENVIO", "SITUACAO", "SEGMENTO", "CARTEIRA_ORIGEM", "COD_CLIENTE", "caso",
]


def numero_processo(fatura):
    digitos = "".join(c for c in fatura if c.isdigit())
    return digitos[:-3] if digitos.endswith("000") else digitos


def gerar(pasta="exemplo"):
    entrada = os.path.join(pasta, "Arquivo enviado pelo banco")
    automacao = os.path.join(pasta, "Automação")
    os.makedirs(entrada, exist_ok=True)
    os.makedirs(automacao, exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Planilha1"
    ws.append(CABECALHO_PLANILHA)
    for i, (caso, contrato, nome, doc, fatura, cod, *_rest) in enumerate(CASOS):
        ws.append([contrato or None, nome, doc or None, f"{1000 + i:04d}", fatura,
                   10_000 + i * 1_000, "18/12/2026", "ATIVO", "VAREJO", "EXEMPLO", cod, caso])
        if i == 9:
            ws.append([None] * len(CABECALHO_PLANILHA))   # linha em branco no meio
    caminho_xlsx = os.path.join(entrada, "planilha_exemplo.xlsx")
    wb.save(caminho_xlsx)

    capturas, conciliacao = [], []
    for caso, _c, _n, _d, fatura, _cod, valor, acao, uf, conc in CASOS:
        processo = numero_processo(fatura)
        if acao is not None:
            capturas.append(f"{processo};{valor};{acao};{uf}")
        if conc is not None:
            conciliacao.append(f"{processo};{conc}")

    # O fluxo grava capturas em Unicode (UTF-16 com BOM) e conciliação em UTF-8 sem BOM.
    with open(os.path.join(automacao, "capturas_portal.txt"), "w", encoding="utf-16", newline="\r\n") as f:
        f.write("\n".join(capturas) + "\n")
    with open(os.path.join(automacao, "conciliacao_portal.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(conciliacao) + "\n")

    print(f"Pasta de exemplo pronta em {os.path.abspath(pasta)}")
    print(f"  {len(CASOS)} processos na planilha, {len(capturas)} capturas, {len(conciliacao)} conciliações")
    return caminho_xlsx


if __name__ == "__main__":
    gerar(sys.argv[1] if len(sys.argv) > 1 else "exemplo")
