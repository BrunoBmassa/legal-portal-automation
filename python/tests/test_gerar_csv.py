import csv

import gerar_csv as g
import gerar_exemplos


class Celula:
    def __init__(self, value):
        self.value = value


def linha(*valores):
    return [Celula(v) for v in valores]


def test_cpf_cnpj_normalizado_com_zeros_a_esquerda():
    assert g.normalizar_cpf_cnpj("012.345.678-90") == "01234567890"
    assert g.normalizar_cpf_cnpj("1234567890") == "01234567890"
    assert g.normalizar_cpf_cnpj("11.222.333/0001-81") == "11222333000181"


def test_documento_vazio_vira_sentinela():
    assert g.normalizar_cpf_cnpj("") == g.SENTINELA_SEM_CPF_CNPJ
    assert g.normalizar_cpf_cnpj("---") == g.SENTINELA_SEM_CPF_CNPJ


def test_notacao_cientifica_passa_intacta():
    assert g.normalizar_cpf_cnpj("4,82E+12") == "4,82E+12"
    assert g.normalizar_contrato("4,81673E+12") == "4,81673E+12"


def test_contrato_so_digitos_mantendo_zero():
    assert g.normalizar_contrato("060.388.769-44") == "06038876944"


def test_fatura_sem_sufixo_000():
    assert g.formatar_fatura("2026.0000101-000") == "20260000101"
    assert g.formatar_fatura("000") == "000"
    assert g.formatar_fatura("") == ""


def test_pessoa_fisica_sem_contrato_conta_como_dado():
    assert g.linha_tem_dados(linha(None, "CLIENTE", None))
    assert g.linha_tem_dados(linha(None, None, "123.456.789-09"))
    assert not g.linha_tem_dados(linha(None, " ", None))


def test_gera_csv_do_exemplo(tmp_path):
    xlsx = gerar_exemplos.gerar(str(tmp_path / "base"))
    saida = tmp_path / "saida.csv"
    processadas, em_branco = g.gerar_csv(xlsx, str(saida))
    assert processadas == len(gerar_exemplos.CASOS)
    assert em_branco == 1

    with open(saida, encoding="windows-1252", newline="") as f:
        linhas = list(csv.reader(f, delimiter=";"))
    assert linhas[0] == g.CABECALHO
    assert all(len(l) == 20 for l in linhas)

    primeira = linhas[1]                       # pessoa física na 1ª linha, sem contrato
    assert primeira[0] == ""
    assert len(primeira[2]) == 11
    assert primeira[5] == "20260000101"
    assert primeira[6] == primeira[12] == "100000412"
    assert primeira[3:5] == ["Jurídico", "OUTROS"]

    corrompida = linhas[20]
    assert corrompida[0] == "4,81673E+12"
    assert corrompida[2] == g.SENTINELA_SEM_CPF_CNPJ


def test_pega_o_xlsx_mais_recente_e_ignora_temporario(tmp_path):
    import os
    import time
    antigo = tmp_path / "a.xlsx"; antigo.write_bytes(b"x")
    time.sleep(0.01)
    novo = tmp_path / "b.xlsx"; novo.write_bytes(b"x")
    temporario = tmp_path / "~$c.xlsx"; temporario.write_bytes(b"x")
    os.utime(temporario, None)
    assert g.localizar_arquivo_entrada(str(tmp_path)) == str(novo)
    assert g.localizar_arquivo_entrada(str(tmp_path / "vazia")) is None
