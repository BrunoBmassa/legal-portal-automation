"""
Regras de classificação usadas pelo classificar.py.

Todos os códigos de unidade, faixas de carteira e grupos de UF abaixo são
FICTÍCIOS: servem para mostrar a estrutura da regra. Os limites de valor
são os da regra original. Para usar com dados reais, basta trocar os
valores deste arquivo; o classificar.py não muda.
"""

# ─── Grupos de UF ────────────────────────────────────────────────────────────
# A UF do processo decide a unidade em algumas faixas. UFs fora do mapa caem
# no grupo Nacional.
GRUPO_1 = "REGIONAL 1"
GRUPO_2 = "REGIONAL 2"
GRUPO_NACIONAL = "Nacional"
GRUPOS_UF = {"PR": GRUPO_1, "BA": GRUPO_2, "SE": GRUPO_2}

# ─── Unidades de destino ─────────────────────────────────────────────────────
UNIDADE_FALENCIA = "9010"            # falência / recuperação judicial, qualquer valor

ATACADO_GRUPO_1 = "9021"             # 10 a 30 milhões
ATACADO_GRUPO_2 = "9022"
ATACADO_CORPORATE = "9030"           # 30 a 180 milhões

INGRESSO_NACIONAL = "9041"           # processos recentes, 50 mil a 200 mil
INGRESSO_MEDIO_GRUPO_1 = "9042"      # 200 mil a 1 milhão
INGRESSO_MEDIO_GRUPO_2 = "9043"
INGRESSO_ALTO_GRUPO_1 = "9044"       # 1 a 10 milhões
INGRESSO_ALTO_GRUPO_2 = "9045"

PERDAS_NACIONAL = "9051"             # processos antigos, 100 mil a 500 mil
PERDAS_ALTO_GRUPO_1 = "9052"         # 500 mil a 10 milhões
PERDAS_ALTO_GRUPO_2 = "9053"

# Ano (4 primeiros dígitos do número do processo) a partir do qual o
# processo é tratado como ingresso; antes disso, como perdas.
ANO_CORTE_INGRESSO = 2025

# ─── Carteira por unidade ────────────────────────────────────────────────────
# Dois últimos dígitos do código do cliente -> carteira, por unidade.
FAIXAS_CARTEIRA = {
    INGRESSO_NACIONAL:      [(0, 24, "1"), (25, 49, "2"), (50, 74, "3"), (75, 99, "4")],
    INGRESSO_MEDIO_GRUPO_1: [(0, 49, "5"), (50, 99, "6")],
    INGRESSO_MEDIO_GRUPO_2: [(1, 33, "7"), (34, 66, "8"), (67, 99, "9")],
    PERDAS_NACIONAL:        [(0, 19, "10"), (20, 39, "11"), (40, 59, "12"), (60, 79, "13"), (80, 99, "14")],
    PERDAS_ALTO_GRUPO_1:    [(0, 49, "15"), (50, 99, "16")],
}

# ─── Tipos de ação ───────────────────────────────────────────────────────────
# Comparados sem acento e sem diferença de maiúsculas.
ACOES_FALENCIA = ["autofalencia", "concordada", "concordata", "recuperacao judicial"]
ACOES_COMUNS = ["execucao titulo extrajudicial", "acao de cobranca", "monitoria", "busca e apreensao"]

# ─── Esteiras ────────────────────────────────────────────────────────────────
LIMITE_ALTOS_VALORES = 800_000
