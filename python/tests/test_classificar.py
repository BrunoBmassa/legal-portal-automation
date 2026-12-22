import csv

import classificar as c
import gerar_csv
import gerar_exemplos
import regras as R

ESPERADO = {
    # caso: (unidade, carteira, esteira)
    "PF sem contrato na 1ª linha": (R.INGRESSO_NACIONAL, "1", "COMUM"),
    "Falência": (R.UNIDADE_FALENCIA, "", "RECUPERAÇÃO JUDICIAL"),
    "Protesto": ("", "", "PROTESTO"),
    "Sem UF no portal": ("", "", "COMUM"),
    "Atacado, grupo 1": (R.ATACADO_GRUPO_1, "", "ALTOS VALORES"),
    "Atacado, grupo 2": (R.ATACADO_GRUPO_2, "", "ALTOS VALORES"),
    "Atacado, UF fora dos grupos": ("", "", "ALTOS VALORES"),
    "Atacado corporate": (R.ATACADO_CORPORATE, "", "ALTOS VALORES"),
    "Acima do teto": ("", "", "ALTOS VALORES"),
    "Ingresso nacional": (R.INGRESSO_NACIONAL, "2", "COMUM"),
    "Ingresso médio, grupo 1": (R.INGRESSO_MEDIO_GRUPO_1, "6", "COMUM"),
    "Ingresso médio, grupo 2": (R.INGRESSO_MEDIO_GRUPO_2, "9", "COMUM"),
    "Ingresso alto, grupo 1": (R.INGRESSO_ALTO_GRUPO_1, "", "ALTOS VALORES"),
    "Ingresso alto, grupo 2": (R.INGRESSO_ALTO_GRUPO_2, "", "ALTOS VALORES"),
    "Perdas nacional": (R.PERDAS_NACIONAL, "14", "COMUM"),
    "Perdas alto, grupo 1": (R.PERDAS_ALTO_GRUPO_1, "15", "ALTOS VALORES"),
    "Perdas alto, grupo 2 (sem faixa de carteira)": (R.PERDAS_ALTO_GRUPO_2, "", "ALTOS VALORES"),
    "Sem valor capturado": ("", "", "COMUM"),
    "Ação fora dos grupos": (R.INGRESSO_NACIONAL, "1", ""),
    "Contrato corrompido e sem documento": (R.INGRESSO_NACIONAL, "2", "COMUM"),
    "Não consultado no portal": ("", "", ""),
}


def preparar(tmp_path):
    base = tmp_path / "base"
    xlsx = gerar_exemplos.gerar(str(base))
    saida = base / "saida.csv"
    gerar_csv.gerar_csv(xlsx, str(saida))
    automacao = base / "Automação"
    return saida, automacao / "capturas_portal.txt", automacao / "conciliacao_portal.txt", automacao / "detalhe.txt"


def test_cada_caso_do_exemplo(tmp_path):
    saida, capturas, concilia, detalhe = preparar(tmp_path)
    processadas, sem_unidade = c.classificar(str(saida), str(capturas), str(concilia), str(detalhe))
    assert processadas == len(gerar_exemplos.CASOS)

    with open(saida, encoding="windows-1252", newline="") as f:
        linhas = list(csv.reader(f, delimiter=";"))[1:]
    for caso, linha in zip(gerar_exemplos.CASOS, linhas):
        nome = caso[0]
        obtido = (linha[c.IDX_UNIDADE_1], linha[c.IDX_CART_1], linha[c.IDX_ESTEIRA])
        assert obtido == ESPERADO[nome], nome
        assert linha[c.IDX_UNIDADE_1] == linha[c.IDX_UNIDADE_2]
        assert linha[c.IDX_CART_1] == linha[c.IDX_CART_2]
        assert linha[c.IDX_PENHORA] == "NAO"
    assert sem_unidade == sum(1 for u, _, _ in ESPERADO.values() if not u)


def test_conciliacao_e_uf_vao_para_as_duas_colunas(tmp_path):
    saida, capturas, concilia, detalhe = preparar(tmp_path)
    c.classificar(str(saida), str(capturas), str(concilia), str(detalhe))
    with open(saida, encoding="windows-1252", newline="") as f:
        linhas = list(csv.reader(f, delimiter=";"))[1:]
    protesto = linhas[2]
    assert protesto[c.IDX_CONC_1] == protesto[c.IDX_CONC_2] == ""      # o PAD gravou ""
    assert protesto[c.IDX_UF_1] == protesto[c.IDX_UF_2] == "PR"
    sem_consulta = linhas[-1]
    assert sem_consulta[c.IDX_CONC_1] == "" and sem_consulta[c.IDX_UF_1] == ""


def test_detalhado_explica_cada_linha(tmp_path):
    saida, capturas, concilia, detalhe = preparar(tmp_path)
    c.classificar(str(saida), str(capturas), str(concilia), str(detalhe))
    texto = detalhe.read_text(encoding="utf-8")
    assert texto.count("FaturaTitulo:") == len(gerar_exemplos.CASOS)
    assert "regra Protesto" in texto
    assert "regra UF obrigatoria" in texto


def test_capturas_em_utf16_e_valores():
    assert c.parse_valor("R$ 1.234.567,89") == 1234567.89
    assert c.parse_valor("") is None
    assert c.parse_valor("sem valor") is None
    assert c.fmt_valor(1234567.89) == "R$ 1.234.567,89"


def test_ler_arquivo_auto(tmp_path):
    for enc in ("utf-16", "utf-8-sig", "utf-8", "windows-1252"):
        arq = tmp_path / f"{enc}.txt"
        arq.write_text("2026;Execução;SP", encoding=enc)
        assert c.ler_arquivo_auto(str(arq)) == "2026;Execução;SP"
    assert c.ler_arquivo_auto(str(tmp_path / "nao_existe.txt")) == ""


def test_grupos_de_uf():
    assert c.normaliza_uf("pr") == R.GRUPO_1
    assert c.normaliza_uf("SE") == R.GRUPO_2
    assert c.normaliza_uf("SP") == R.GRUPO_NACIONAL
    assert c.normaliza_uf("") == R.GRUPO_NACIONAL


def test_carteira_por_codigo_do_cliente():
    assert c.classifica_carteira_exp(R.INGRESSO_NACIONAL, "100000474")[0] == "3"
    assert c.classifica_carteira_exp(R.INGRESSO_MEDIO_GRUPO_2, "100000400")[0] == ""   # 00 fora das faixas
    assert c.classifica_carteira_exp(R.INGRESSO_NACIONAL, "7")[0] == ""
    assert c.classifica_carteira_exp(R.INGRESSO_NACIONAL, "")[0] == ""


def test_csv_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        c.classificar(str(tmp_path / "nao_existe.csv"))
