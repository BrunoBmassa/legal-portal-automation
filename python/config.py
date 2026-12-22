"""
Caminhos usados pelos utilitários Python do fluxo.

O fluxo do Power Automate Desktop chama os executáveis em
`%PastaBase%\\Automação\\`. Por isso, sem configuração nenhuma, a pasta base
é a pasta-mãe de onde o script (ou o .exe) está. A variável de ambiente
ABERTURA_PASTA_BASE, se existir, manda.

Estrutura esperada dentro da pasta base:

    Arquivo enviado pelo banco\\*.xlsx     planilha do dia (entrada)
    IMPORTACAO_PASTAS_SAIDA.csv           base gerada e depois classificada
    Automação\\capturas_portal.txt          gravado pelo fluxo (portal)
    Automação\\conciliacao_portal.txt       gravado pelo fluxo (conciliação)
    Automação\\classificar_detalhado.txt    explicação de cada linha
    Automação\\classificar_log.txt          log das execuções
"""

import os
import sys


def pasta_do_programa():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def pasta_base():
    configurada = os.environ.get("ABERTURA_PASTA_BASE", "").strip()
    if configurada:
        return os.path.normpath(os.path.expandvars(configurada))
    return os.path.dirname(pasta_do_programa())


PASTA_BASE = pasta_base()
PASTA_AUTOMACAO = os.path.join(PASTA_BASE, "Automação")

PASTA_ENTRADA = os.path.join(PASTA_BASE, "Arquivo enviado pelo banco")
ARQUIVO_CSV = os.path.join(PASTA_BASE, "IMPORTACAO_PASTAS_SAIDA.csv")
ARQUIVO_CAPTURAS = os.path.join(PASTA_AUTOMACAO, "capturas_portal.txt")
ARQUIVO_CONCILIA = os.path.join(PASTA_AUTOMACAO, "conciliacao_portal.txt")
ARQUIVO_DETALHE = os.path.join(PASTA_AUTOMACAO, "classificar_detalhado.txt")
ARQUIVO_LOG = os.path.join(PASTA_AUTOMACAO, "classificar_log.txt")
