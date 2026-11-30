import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from config import (
    ARQ_INPUT, ARQ_INPUT_TEA, ARQ_STAGE, ARQ_STAGE_TEA, ENCODING_SAIDA,
    MAPA_DEPENDENCIA, MAPA_LOCALIZACAO, SEP_SAIDA,
)
from exceptions import TransformacaoError
from task import Task
from utils import logger


def ler_csv(caminho: Path) -> pd.DataFrame:
    if not caminho.exists():
        raise TransformacaoError(f"{caminho} não encontrado. Rode a extração antes.")
    try:
        return pd.read_csv(caminho, sep=SEP_SAIDA, encoding=ENCODING_SAIDA, low_memory=False)
    except pd.errors.ParserError as erro:
        raise TransformacaoError(f"Erro ao ler {caminho}: {erro}") from erro


def padronizar_nome(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "_", sem_acento.upper()).strip("_")


class TransformarTask(Task):
    def __init__(self):
        super().__init__("Transformar")

    def executar(self) -> None:
        self._transformar_escolas(ARQ_INPUT, ARQ_STAGE)
        self._transformar_tea(ARQ_INPUT_TEA, ARQ_STAGE_TEA)

    def _transformar_escolas(self, origem: Path, destino: Path) -> None:
        df = ler_csv(origem)
        total_inicial = len(df)

        df = self._limpar_tipos(df)
        df = self._filtrar(df)
        self._checar_consistencia(df)
        df = self._enriquecer(df)

        if df.empty:
            raise TransformacaoError("Nenhuma escola restou após a limpeza.")
        df.to_csv(destino, sep=SEP_SAIDA, index=False, encoding=ENCODING_SAIDA)
        logger.info(f"Transformar > escolas: {total_inicial:,} lidas, {len(df):,} mantidas em {destino.name}")

    @staticmethod
    def _limpar_tipos(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        colunas_qt = [c for c in df.columns if c.startswith("QT_")]
        colunas_in = [c for c in df.columns if c.startswith("IN_")]

        for coluna in colunas_qt + colunas_in:
            df[coluna] = pd.to_numeric(df[coluna], errors="coerce")

        negativos = int((df[colunas_qt] < 0).sum().sum())
        if negativos:
            logger.warning(f"Transformar > escolas: {negativos} valores negativos zerados")
        df[colunas_qt] = df[colunas_qt].clip(lower=0)
        df[colunas_qt + colunas_in] = df[colunas_qt + colunas_in].fillna(0).astype(int)

        for coluna in ("NO_MUNICIPIO", "NO_ENTIDADE"):
            if coluna in df.columns:
                df[coluna] = df[coluna].astype(str).str.strip()
        return df

    @staticmethod
    def _filtrar(df: pd.DataFrame) -> pd.DataFrame:
        antes = len(df)
        if "TP_SITUACAO_FUNCIONAMENTO" in df.columns:
            df = df[df["TP_SITUACAO_FUNCIONAMENTO"] == 1]
        df = df.drop_duplicates(subset=["NU_ANO_CENSO", "CO_ENTIDADE"])
        df = df[df["QT_MAT_BAS"] > 0]
        logger.info(f"Transformar > escolas: {antes - len(df):,} removidas "
                    "(paralisadas/extintas, duplicadas ou sem matrícula)")
        return df

    @staticmethod
    def _checar_consistencia(df: pd.DataFrame) -> None:
        if {"QT_MAT_ESP_CC", "QT_MAT_ESP_CE"} <= set(df.columns):
            soma = df["QT_MAT_ESP_CC"] + df["QT_MAT_ESP_CE"]
            divergentes = int((soma != df["QT_MAT_ESP"]).sum())
            if divergentes:
                logger.warning(f"Transformar > escolas: {divergentes} com classe comum + "
                               "exclusiva diferente do total da educação especial")
        maior = int((df["QT_MAT_ESP"] > df["QT_MAT_BAS"]).sum())
        if maior:
            logger.warning(f"Transformar > escolas: {maior} com mais matrículas de educação "
                           "especial do que matrículas totais")

    @staticmethod
    def _enriquecer(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if "TP_DEPENDENCIA" in df.columns:
            df["DEPENDENCIA"] = df["TP_DEPENDENCIA"].map(MAPA_DEPENDENCIA)
        if "TP_LOCALIZACAO" in df.columns:
            df["LOCALIZACAO"] = df["TP_LOCALIZACAO"].map(MAPA_LOCALIZACAO)

        df["POSSUI_EDUCACAO_ESPECIAL"] = (df["QT_MAT_ESP"] > 0).astype(int)
        df["PCT_EDUCACAO_ESPECIAL"] = (df["QT_MAT_ESP"] / df["QT_MAT_BAS"] * 100).round(2)

        if "QT_MAT_ESP_CC" in df.columns:
            df["PCT_INCLUSAO_CLASSE_COMUM"] = (
                df["QT_MAT_ESP_CC"] / df["QT_MAT_ESP"].replace(0, np.nan) * 100
            ).round(2)
        if "IN_SALA_ATENDIMENTO_ESPECIAL" in df.columns:
            df["ESPECIAL_SEM_AEE"] = (
                (df["QT_MAT_ESP"] > 0) & (df["IN_SALA_ATENDIMENTO_ESPECIAL"] == 0)
            ).astype(int)
        if "IN_ACESSIBILIDADE_INEXISTENTE" in df.columns:
            df["POSSUI_ACESSIBILIDADE"] = 1 - df["IN_ACESSIBILIDADE_INEXISTENTE"]
        return df

    def _transformar_tea(self, origem: Path, destino: Path) -> None:
        df = ler_csv(origem)
        df.columns = [padronizar_nome(c) for c in df.columns]

        col_tea = next((c for c in df.columns if "AUTIS" in c), None)
        if col_tea is None:
            raise TransformacaoError(f"Coluna de TEA não encontrada em {origem.name}: {list(df.columns)}")

        df = df.rename(columns={
            col_tea: "TEA",
            "TOTAL": "ESPECIAL",
            "CODIGO_DO_MUNICIPIO": "CO_MUNICIPIO",
            "MUNICIPIO": "NO_MUNICIPIO",
        })

        colunas_numericas = [c for c in df.columns
                             if c not in ("ANO", "TIPO_DE_CLASSE", "REGIAO_GEOGRAFICA",
                                          "UNIDADE_DA_FEDERACAO", "NO_MUNICIPIO")]
        for coluna in colunas_numericas:
            df[coluna] = pd.to_numeric(df[coluna], errors="coerce")
        df["CO_MUNICIPIO"] = df["CO_MUNICIPIO"].astype("Int64")
        df["NO_MUNICIPIO"] = df["NO_MUNICIPIO"].astype(str).str.strip()

        nulos = int(df[["TEA", "ESPECIAL"]].isna().sum().sum())
        if nulos:
            logger.warning(f"Transformar > TEA: {nulos} valores vazios tratados como 0")
        df[["TEA", "ESPECIAL"]] = df[["TEA", "ESPECIAL"]].fillna(0).clip(lower=0).astype(int)

        duplicadas = int(df.duplicated(["ANO", "CO_MUNICIPIO", "TIPO_DE_CLASSE"]).sum())
        if duplicadas:
            logger.warning(f"Transformar > TEA: {duplicadas} linhas duplicadas removidas")
            df = df.drop_duplicates(["ANO", "CO_MUNICIPIO", "TIPO_DE_CLASSE"])

        largo = df.pivot_table(
            index=["ANO", "CO_MUNICIPIO", "NO_MUNICIPIO"],
            columns="TIPO_DE_CLASSE",
            values=["TEA", "ESPECIAL"],
            aggfunc="sum",
            fill_value=0,
        )
        largo.columns = [f"{valor}_{classe.upper()}" for valor, classe in largo.columns]
        largo = largo.reset_index()
        for coluna in ("TEA_CLASSE_COMUM", "TEA_CLASSE_EXCLUSIVA",
                       "ESPECIAL_CLASSE_COMUM", "ESPECIAL_CLASSE_EXCLUSIVA"):
            if coluna not in largo.columns:
                largo[coluna] = 0

        largo["TEA_TOTAL"] = largo["TEA_CLASSE_COMUM"] + largo["TEA_CLASSE_EXCLUSIVA"]
        largo["ESPECIAL_TOTAL"] = largo["ESPECIAL_CLASSE_COMUM"] + largo["ESPECIAL_CLASSE_EXCLUSIVA"]

        invalidas = int((largo["TEA_TOTAL"] > largo["ESPECIAL_TOTAL"]).sum())
        if invalidas:
            logger.warning(f"Transformar > TEA: {invalidas} municípios com mais TEA do que "
                           "educação especial (verificar)")

        largo["PCT_TEA_NA_EDUCACAO_ESPECIAL"] = (
            largo["TEA_TOTAL"] / largo["ESPECIAL_TOTAL"].replace(0, np.nan) * 100
        ).round(2)
        largo["PCT_TEA_EM_CLASSE_COMUM"] = (
            largo["TEA_CLASSE_COMUM"] / largo["TEA_TOTAL"].replace(0, np.nan) * 100
        ).round(2)

        for ano, qtd in largo.groupby("ANO")["CO_MUNICIPIO"].nunique().items():
            logger.info(f"Transformar > TEA {ano}: {qtd} municípios, "
                        f"{int(largo.loc[largo['ANO'] == ano, 'TEA_TOTAL'].sum()):,} matrículas de TEA")

        largo.to_csv(destino, sep=SEP_SAIDA, index=False, encoding=ENCODING_SAIDA)
        logger.info(f"Transformar > TEA: {len(largo):,} linhas (município x ano) em {destino.name}")
