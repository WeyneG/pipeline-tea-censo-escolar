import shutil
import zipfile
from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd
from python_calamine import CalamineWorkbook

from config import (
    ARQ_INPUT, ARQ_INPUT_TEA, CODIGO_UF, COLUNAS_EXTRACAO, COLUNAS_OBRIGATORIAS, DIR_RAW, ENCODING_INEP,
    SEP_INEP, TABELAS_SINOPSE, TAMANHO_CHUNK, URL_MICRODADOS, URL_SINOPSE,
)
from exceptions import ExtracaoError
from utils import logger, obter_zip


class FonteDados(ABC):
    nome: str = "fonte"

    def __init__(self, uf: str, arquivo_saida: Path):
        if uf not in CODIGO_UF:
            raise ValueError(f"UF inválida: {uf}")
        self.uf = uf
        self.arquivo_saida = arquivo_saida

    @abstractmethod
    def extrair(self, ano: int) -> pd.DataFrame:
        pass


class MicrodadosCensoEscolar(FonteDados):
    nome = "microdados"

    def __init__(self, uf: str, arquivo_saida: Path = ARQ_INPUT):
        super().__init__(uf, arquivo_saida)

    def extrair(self, ano: int) -> pd.DataFrame:
        caminho_zip = obter_zip(
            URL_MICRODADOS.format(ano=ano),
            DIR_RAW / f"microdados_censo_escolar_{ano}.zip",
            f"microdados {ano}",
        )
        try:
            with zipfile.ZipFile(caminho_zip) as zf:
                nome_csv = self._localizar_csv(zf, ano)

                with zf.open(nome_csv) as arquivo:
                    cabecalho = pd.read_csv(
                        arquivo, sep=SEP_INEP, encoding=ENCODING_INEP, nrows=0
                    ).columns
                colunas = self._validar_colunas(list(cabecalho), ano)

                partes = []
                with zf.open(nome_csv) as arquivo:
                    leitor = pd.read_csv(
                        arquivo, sep=SEP_INEP, encoding=ENCODING_INEP,
                        usecols=colunas, chunksize=TAMANHO_CHUNK, low_memory=False,
                    )
                    for pedaco in leitor:
                        partes.append(pedaco[pedaco["SG_UF"] == self.uf])
        except zipfile.BadZipFile as erro:
            raise ExtracaoError(f"ZIP corrompido: {caminho_zip}. Apague e rode de novo.") from erro
        except (pd.errors.ParserError, UnicodeDecodeError) as erro:
            raise ExtracaoError(f"Não foi possível ler o CSV de {ano}: {erro}") from erro

        df = pd.concat(partes, ignore_index=True)
        if df.empty:
            raise ExtracaoError(f"Nenhuma escola com SG_UF='{self.uf}' em {ano}.")
        logger.info(f"Extrair > microdados {ano}: {len(df):,} escolas de {self.uf}")
        return df

    @staticmethod
    def _localizar_csv(zf: zipfile.ZipFile, ano: int) -> str:
        candidatos = [
            nome for nome in zf.namelist()
            if nome.lower().endswith(".csv") and "microdados_ed_basica" in nome.lower()
        ]
        if not candidatos:
            csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            raise ExtracaoError(f"CSV de microdados não encontrado no ZIP de {ano}. CSVs: {csvs}")
        return candidatos[0]

    @staticmethod
    def _validar_colunas(cabecalho: list[str], ano: int) -> list[str]:
        faltando = [c for c in COLUNAS_OBRIGATORIAS if c not in cabecalho]
        if faltando:
            raise ExtracaoError(f"Colunas obrigatórias ausentes nos microdados {ano}: {faltando}")

        ignoradas = [c for c in COLUNAS_EXTRACAO if c not in cabecalho]
        if ignoradas:
            logger.warning(f"Extrair > microdados {ano}: colunas opcionais não encontradas: {ignoradas}")
        return [c for c in COLUNAS_EXTRACAO if c in cabecalho]


class SinopseEstatistica(FonteDados):
    nome = "sinopse"

    def __init__(self, uf: str, arquivo_saida: Path = ARQ_INPUT_TEA):
        super().__init__(uf, arquivo_saida)

    def extrair(self, ano: int) -> pd.DataFrame:
        caminho_zip = obter_zip(
            URL_SINOPSE.format(ano=ano),
            DIR_RAW / f"sinopse_estatistica_censo_escolar_{ano}.zip",
            f"sinopse {ano}",
        )
        caminho_xlsx = self._extrair_planilha(caminho_zip, ano)

        try:
            livro = CalamineWorkbook.from_path(str(caminho_xlsx))
        except Exception as erro:
            raise ExtracaoError(f"Não foi possível abrir {caminho_xlsx.name}: {erro}") from erro

        frames = []
        for tipo_classe, (aba_padrao, titulo) in TABELAS_SINOPSE.items():
            aba = self._localizar_aba(livro, aba_padrao, titulo, ano)
            tabela = self._ler_tabela(caminho_xlsx, aba, ano)
            tabela.insert(0, "Tipo de Classe", tipo_classe)
            tabela.insert(0, "Ano", ano)
            frames.append(tabela)
            logger.info(f"Extrair > sinopse {ano}: aba '{aba}' ({tipo_classe}) "
                        f"com {len(tabela)} municípios de {self.uf}")

        return pd.concat(frames, ignore_index=True)

    @staticmethod
    def _extrair_planilha(caminho_zip: Path, ano: int) -> Path:
        destino = DIR_RAW / f"sinopse_{ano}.xlsx"
        if destino.exists():
            return destino
        try:
            with zipfile.ZipFile(caminho_zip) as zf:
                planilhas = [n for n in zf.namelist() if n.lower().endswith(".xlsx")]
                if not planilhas:
                    raise ExtracaoError(f"Nenhum .xlsx dentro de {caminho_zip.name}")
                with zf.open(planilhas[0]) as origem, open(destino, "wb") as saida:
                    shutil.copyfileobj(origem, saida)
        except zipfile.BadZipFile as erro:
            raise ExtracaoError(f"ZIP corrompido: {caminho_zip}. Apague e rode de novo.") from erro
        return destino

    @staticmethod
    def _localizar_aba(livro: CalamineWorkbook, aba_padrao: str, titulo: str, ano: int) -> str:
        def titulo_da_aba(nome: str) -> str:
            linhas = livro.get_sheet_by_name(nome).to_python(nrows=6)
            return " ".join(str(celula) for linha in linhas for celula in linha)

        if aba_padrao in livro.sheet_names and titulo in titulo_da_aba(aba_padrao):
            return aba_padrao

        logger.warning(f"Extrair > sinopse {ano}: aba '{aba_padrao}' não confere, procurando pelo título")
        for nome in livro.sheet_names:
            if titulo in titulo_da_aba(nome):
                return nome
        raise ExtracaoError(f"Tabela '{titulo}...' não encontrada na sinopse de {ano}.")

    def _ler_tabela(self, caminho_xlsx: Path, aba: str, ano: int) -> pd.DataFrame:
        bruto = pd.read_excel(caminho_xlsx, sheet_name=aba, header=None, engine="calamine")
        texto = bruto.astype(str).apply(lambda col: col.str.strip())

        linhas_codigo = texto.index[(texto == "Código do Município").any(axis=1)]
        linhas_tipos = texto.index[texto.apply(
            lambda linha: linha.str.contains("Autis", case=False).any(), axis=1)]
        if linhas_codigo.empty or linhas_tipos.empty:
            raise ExtracaoError(f"Cabeçalho inesperado na aba '{aba}' da sinopse {ano}.")

        cab = texto.loc[linhas_codigo[0]]
        tipos = texto.loc[linhas_tipos[0]]
        col_codigo = int((cab == "Código do Município").to_numpy().argmax())

        nomes = []
        for i in range(bruto.shape[1]):
            if i <= col_codigo:
                nomes.append(cab.iloc[i])
            elif i == col_codigo + 1:
                nomes.append("Total")
            else:
                nomes.append(tipos.iloc[i])

        dados = bruto.iloc[linhas_tipos[0] + 1:].copy()
        dados.columns = nomes
        codigo = pd.to_numeric(dados["Código do Município"], errors="coerce")
        dados = dados[codigo.notna()]
        dados = dados[codigo[codigo.notna()].astype(int) // 100_000 == CODIGO_UF[self.uf]]

        if dados.empty:
            raise ExtracaoError(f"Nenhum município de {self.uf} na aba '{aba}' da sinopse {ano}.")
        return dados.reset_index(drop=True)
