# Automação de abertura de pastas no portal jurídico (Power Automate Desktop)

> **EN:** Power Automate Desktop flow plus Python helpers that prepare the opening of case folders in a bank's legal portal from the daily spreadsheet the client sends.

![Os dois executáveis Python chamados pelo fluxo: preparação do CSV (antes do portal) e classificação final (depois das consultas).](docs/executaveis.png)
<sub>Os dois executáveis Python chamados pelo fluxo: preparação do CSV (antes do portal) e classificação final (depois das consultas).</sub>


Fluxo do **Power Automate Desktop** que prepara a abertura de pastas de processos a partir da planilha diária que o banco cliente envia ao escritório.

Para cada processo da planilha, o robô:
- consulta o portal jurídico do banco e captura valor da causa, ação e UF;
- verifica se a pessoa tem dívida passível de conciliação;
- cruza tudo numa classificação final e avisa a equipe por e-mail.

> Versão anonimizada para portfólio. URLs, caminhos de rede, logins, senha, e-mails e nomes de pessoas e empresas foram trocados por exemplos. Os repositórios de seletores (`[ControlRepository]`) foram removidos, porque guardam textos capturados das telas, inclusive nomes e documentos de clientes.

## Pipeline

```mermaid
flowchart LR
    A[Planilha do banco<br/>.xlsx do dia] --> B[Gerar_CSV<br/>gerar_csv.exe]
    B --> C[IMPORTACAO_PASTAS_SAIDA.csv]
    C --> D[Navegador<br/>login no portal]
    D --> E[Consulta_Dados_Portal]
    E --> F[capturas_portal.txt]
    D --> G[Conciliacao]
    G --> H[conciliacao_portal.txt]
    F --> I[Classificar<br/>classificar.exe]
    H --> I
    I --> J[classificar_detalhado.txt]
    J --> K[Outlook<br/>aviso à equipe]
```

| Subfluxo | O que faz | Saída |
|---|---|---|
| `Gerar_CSV` | Procura na pasta de entrada um `.xlsx` modificado hoje. Se achar, roda o `gerar_csv.exe` ([python/gerar_csv.py](python/gerar_csv.py)), que converte a planilha no CSV usado pelos próximos passos. Se não achar, manda e-mail para a equipe e encerra. | `IMPORTACAO_PASTAS_SAIDA.csv` |
| `Navegador` | Fecha Zoom e Chrome que estejam abertos, abre o Chrome no portal e faz login (usuário, depois senha). A mesma sessão serve para os dois passos seguintes. | — |
| `Consulta_Dados_Portal` | Para cada processo do CSV, busca pelo número, abre o detalhe e lê os atributos de valor da causa, ação e UF. Campo ausente vira vazio. | `capturas_portal.txt` |
| `Conciliacao` | Para cada linha, abre a tela de conciliação, troca a pesquisa para CPF/CNPJ por JavaScript dentro do iframe, escolhe CPF ou CNPJ pelo tamanho (14 dígitos = CNPJ), pesquisa e entra na pessoa. Se a página diz que não há dívida negociável, grava `NAO`; senão, `SIM`. Pula documentos em notação científica (`E+`) e `SEMCPFCNPJ`. | `conciliacao_portal.txt` |
| `Classificar` | Roda o `classificar.exe` ([python/classificar.py](python/classificar.py)), que cruza os dois `.txt` e aplica as regras de unidade, carteira e esteira. Fecha o navegador. | `classificar_detalhado.txt` |
| `Outlook` | Envia e-mail avisando que o resultado foi gerado e onde está. | — |

## Arquivos intermediários

Todos ficam em `%PastaBase%\Automação\` e usam `;` como separador. Exemplos fictícios:

`capturas_portal.txt`: número do processo, valor da causa, ação e UF.
```
2026/0001234-5;R$ 15.320,00;Monitória;PR
2026/0001235-3;;Execução;PR
```

`conciliacao_portal.txt`: número do processo e conciliação.
```
2026/0001234-5;SIM
2026/0001235-3;NAO
```

No CSV de saída, a coluna 3 (`ItemAtual[2]`) é o CPF/CNPJ e a coluna 6 (`ItemAtual[5]`) é o número do processo.

## Como usar

1. Abra o Power Automate Desktop e crie um fluxo novo.
2. Copie o conteúdo de [`fluxo/fluxo_power_automate.txt`](fluxo/fluxo_power_automate.txt) e cole no designer. Cada bloco que começa com `Nome:` é um subfluxo.
3. Preencha as variáveis do bloco **Configuração** no início do `Main`:

   | Variável | Para que serve |
   |---|---|
   | `PastaBase` | Pasta raiz: planilha do banco, CSV, executáveis e `.txt` intermediários |
   | `UrlLogin` / `UrlConciliacao` | Endereços do portal |
   | `UsuarioPortal` / `SenhaPortal` | Login do portal. Marque `SenhaPortal` como **sensível** no PAD; nunca deixe a senha em texto puro |
   | `EmailRemetente` / `EmailDestinatarios` | Conta do Outlook e destinatários dos avisos |

4. **Recapture os seletores.** As ações referenciam elementos `appmask[...]` cujo repositório foi removido. No PAD, abra cada ação web e capture de novo o elemento correspondente na tela do portal.
5. Gere `gerar_csv.exe` e `classificar.exe` com o `python/build.bat` e coloque os dois em `%PastaBase%\Automação\` (veja abaixo).

## Utilitários Python (`python/`)

O fluxo chama dois executáveis sem argumentos. Eles acham a pasta base sozinhos: é a pasta-mãe de onde o `.exe` está, ou o caminho da variável de ambiente `ABERTURA_PASTA_BASE`.

| Arquivo | O que faz |
|---|---|
| `gerar_csv.py` | Pega o `.xlsx` mais recente de `Arquivo enviado pelo banco\`, normaliza contrato, CPF/CNPJ e número do processo e grava o CSV de importação (20 colunas, `;`, windows-1252). Linha sem documento recebe o marcador `SEMCPFCNPJ`, que o fluxo usa para pular a consulta. Valores em notação científica (`4,8E+12`) passam intactos, para o erro da planilha ficar visível. |
| `classificar.py` | Cruza o CSV com `capturas_portal.txt` e `conciliacao_portal.txt`, preenche unidade, carteira, esteira, conciliação e UF no próprio CSV e grava em `classificar_detalhado.txt` a regra que decidiu cada linha. |
| `regras.py` | Códigos de unidade, faixas de carteira, grupos de UF e tipos de ação. **Os códigos e grupos são fictícios**; os limites de valor são os da regra original. |
| `config.py` | Caminhos, todos relativos à pasta base. |
| `gerar_exemplos.py` | Monta uma pasta base fictícia com planilha, capturas e conciliação, uma linha para cada regra. |

Regras de classificação, na ordem em que são aplicadas:

1. Ação de **protesto**: esteira `PROTESTO`, sem unidade nem carteira.
2. **Sem UF** capturada (e não é falência): sem unidade nem carteira; a esteira segue normal.
3. **Falência / recuperação judicial**: unidade própria em qualquer valor.
4. **Acima de R$ 10 milhões**: atacado por grupo de UF até R$ 30 milhões, corporate até R$ 180 milhões; acima disso, em branco.
5. **Processos recentes** (a partir do ano de corte) e **antigos**: faixas de valor que escolhem a unidade, algumas por grupo de UF.
6. **Carteira**: pelos dois últimos dígitos do código do cliente, dentro das faixas de cada unidade.
7. **Esteira**: ações comuns viram `ALTOS VALORES` a partir de R$ 800 mil ou `COMUM` abaixo disso.

Para rodar sem o fluxo (no PowerShell):

```powershell
cd python
pip install -r requirements.txt
python gerar_exemplos.py
$env:ABERTURA_PASTA_BASE = "exemplo"
python gerar_csv.py --sem-janela
python classificar.py --sem-janela
python -m pytest
```

Sem `--sem-janela`, cada script abre uma janela com barra de progresso e log, que fecha sozinha ao terminar. É assim que o fluxo os chama.

## Técnicas usadas

- Login com espera explícita de elementos (`WaitForWebPageContent`) em vez de pausas fixas.
- JavaScript injetado para manipular um `<select>` com Chosen/Angular dentro de iframe, disparando `change` e `chosen:updated` para o framework perceber.
- `LABEL` / `GOTO` para tentar de novo a pesquisa quando o campo de CNPJ não aparece.
- `ON ERROR` por ação, para seguir para o próximo processo quando um campo não existe na página.
- Integração com executáveis Python e com o Outlook.

## Estrutura

```
fluxo/fluxo_power_automate.txt   fluxo exportado como texto (anonimizado)
python/                          utilitários chamados pelo fluxo, com testes
README.md
.gitignore
```
