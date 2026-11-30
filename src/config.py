from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

DIR_DATA = RAIZ / "data"
DIR_RAW = DIR_DATA / "raw"
DIR_LOGS = RAIZ / "logs"

ARQ_INPUT = DIR_DATA / "input.csv"
ARQ_INPUT_TEA = DIR_DATA / "input_tea.csv"
ARQ_STAGE = DIR_DATA / "stage.csv"
ARQ_STAGE_TEA = DIR_DATA / "stage_tea.csv"
ARQ_OUTPUT = DIR_DATA / "output.csv"
ARQ_BANCO = DIR_DATA / "censo_escolar.db"
ARQ_LOG = DIR_LOGS / "execucao.log"

UF = "CE"
ANOS = [2022, 2023, 2024]
MIN_REGISTROS = 10_000

URL_MICRODADOS = (
    "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_{ano}.zip"
)
SEP_INEP = ";"
ENCODING_INEP = "latin-1"
TAMANHO_CHUNK = 50_000

SEP_SAIDA = ";"
ENCODING_SAIDA = "utf-8-sig"

COLUNAS_OBRIGATORIAS = [
    "NU_ANO_CENSO",
    "SG_UF",
    "CO_MUNICIPIO",
    "CO_ENTIDADE",
    "QT_MAT_BAS",
    "QT_MAT_ESP",
]

COLUNAS_OPCIONAIS = [
    "NO_MUNICIPIO",
    "NO_ENTIDADE",
    "TP_DEPENDENCIA",
    "TP_LOCALIZACAO",
    "TP_SITUACAO_FUNCIONAMENTO",
    "IN_SALA_ATENDIMENTO_ESPECIAL",
    "IN_ACESSIBILIDADE_RAMPAS",
    "IN_BANHEIRO_PNE",
    "IN_ACESSIBILIDADE_INEXISTENTE",
    "QT_MAT_ESP_CC",
    "QT_MAT_ESP_CE",
    "QT_DOC_BAS",
    "QT_DOC_ESP",
]

COLUNAS_EXTRACAO = COLUNAS_OBRIGATORIAS + COLUNAS_OPCIONAIS

URL_SINOPSE = (
    "https://download.inep.gov.br/dados_abertos/sinopses_estatisticas/"
    "sinopse_estatistica_censo_escolar_{ano}.zip"
)
TABELAS_SINOPSE = {
    "classe_comum": ("1.44", "Matrículas da Educação Especial em Classes Comuns, por Tipo"),
    "classe_exclusiva": ("1.50", "Matrículas da Educação Especial em Classes Exclusivas, por Tipo"),
}

CODIGO_UF = {
    "RO": 11, "AC": 12, "AM": 13, "RR": 14, "PA": 15, "AP": 16, "TO": 17,
    "MA": 21, "PI": 22, "CE": 23, "RN": 24, "PB": 25, "PE": 26, "AL": 27, "SE": 28, "BA": 29,
    "MG": 31, "ES": 32, "RJ": 33, "SP": 35, "PR": 41, "SC": 42, "RS": 43,
    "MS": 50, "MT": 51, "GO": 52, "DF": 53,
}

MAPA_DEPENDENCIA = {1: "Federal", 2: "Estadual", 3: "Municipal", 4: "Privada"}
MAPA_LOCALIZACAO = {1: "Urbana", 2: "Rural"}
