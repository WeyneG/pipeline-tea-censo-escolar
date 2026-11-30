import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd

from config import ARQ_BANCO, ARQ_OUTPUT, ARQ_STAGE, ARQ_STAGE_TEA, ENCODING_SAIDA, SEP_SAIDA
from exceptions import CargaError
from task import Task
from utils import logger


class CarregarTask(Task):
    def __init__(self, destino_csv: Path = ARQ_OUTPUT, banco: Path = ARQ_BANCO):
        super().__init__("Carregar")
        self.destino_csv = destino_csv
        self.banco = banco

    def executar(self) -> None:
        escolas = self._ler(ARQ_STAGE)
        tea = self._ler(ARQ_STAGE_TEA)

        por_municipio = self._agregar_escolas(escolas)
        indicadores = self._montar_indicadores(tea, por_municipio)

        indicadores.to_csv(self.destino_csv, sep=SEP_SAIDA, index=False, encoding=ENCODING_SAIDA)
        self._salvar_banco({"escolas": escolas, "tea_municipio": tea, "indicadores_tea": indicadores})

        logger.info(
            f"Carregar > {indicadores['codigo_municipio'].nunique()} municípios x "
            f"{indicadores['ano'].nunique()} anos = {len(indicadores):,} linhas "
            f"em {self.destino_csv.name} e {self.banco.name}"
        )

    @staticmethod
    def _ler(caminho: Path) -> pd.DataFrame:
        if not caminho.exists():
            raise CargaError(f"{caminho} não encontrado. Rode a transformação antes.")
        return pd.read_csv(caminho, sep=SEP_SAIDA, encoding=ENCODING_SAIDA, low_memory=False)

    @staticmethod
    def _agregar_escolas(df: pd.DataFrame) -> pd.DataFrame:
        agregacoes = {
            "qtd_escolas": ("CO_ENTIDADE", "nunique"),
            "matriculas_total": ("QT_MAT_BAS", "sum"),
            "especial_microdados": ("QT_MAT_ESP", "sum"),
            "escolas_com_educacao_especial": ("POSSUI_EDUCACAO_ESPECIAL", "sum"),
        }
        opcionais = {
            "escolas_com_sala_aee": ("IN_SALA_ATENDIMENTO_ESPECIAL", "sum"),
            "escolas_especial_sem_aee": ("ESPECIAL_SEM_AEE", "sum"),
            "escolas_com_acessibilidade": ("POSSUI_ACESSIBILIDADE", "sum"),
        }
        agregacoes.update({k: v for k, v in opcionais.items() if v[0] in df.columns})
        return (df.groupby(["NU_ANO_CENSO", "CO_MUNICIPIO"], as_index=False)
                  .agg(**agregacoes)
                  .rename(columns={"NU_ANO_CENSO": "ANO"}))

    @staticmethod
    def _montar_indicadores(tea: pd.DataFrame, escolas: pd.DataFrame) -> pd.DataFrame:
        df = tea.merge(escolas, on=["ANO", "CO_MUNICIPIO"], how="left", validate="one_to_one")

        sem_escolas = int(df["qtd_escolas"].isna().sum())
        if sem_escolas:
            logger.warning(f"Carregar > {sem_escolas} municípios/ano da sinopse sem escolas nos microdados")

        diferenca = (df["ESPECIAL_TOTAL"] - df["especial_microdados"]).abs()
        divergentes = int((diferenca > df["ESPECIAL_TOTAL"] * 0.05).sum())
        if divergentes:
            logger.warning(f"Carregar > {divergentes} municípios/ano com diferença > 5% na educação "
                           "especial entre sinopse e microdados")

        nao_zero = lambda s: s.replace(0, np.nan)
        df["tea_por_100_alunos"] = (df["TEA_TOTAL"] / nao_zero(df["matriculas_total"]) * 100).round(2)

        if "escolas_com_sala_aee" in df.columns:
            df["alunos_tea_por_escola_com_aee"] = (
                df["TEA_TOTAL"] / nao_zero(df["escolas_com_sala_aee"])
            ).round(1)
        if "escolas_especial_sem_aee" in df.columns:
            df["pct_escolas_inclusivas_sem_aee"] = (
                df["escolas_especial_sem_aee"] / nao_zero(df["escolas_com_educacao_especial"]) * 100
            ).round(2)
        if "escolas_com_acessibilidade" in df.columns:
            df["pct_escolas_acessiveis"] = (
                df["escolas_com_acessibilidade"] / nao_zero(df["qtd_escolas"]) * 100
            ).round(2)

        df = df.sort_values(["CO_MUNICIPIO", "ANO"])
        df["variacao_pct_tea_ano_anterior"] = (
            df.groupby("CO_MUNICIPIO")["TEA_TOTAL"].pct_change() * 100
        ).replace([np.inf, -np.inf], np.nan).round(2)

        df = df.rename(columns={
            "ANO": "ano",
            "CO_MUNICIPIO": "codigo_municipio",
            "NO_MUNICIPIO": "municipio",
            "TEA_TOTAL": "matriculas_tea",
            "TEA_CLASSE_COMUM": "matriculas_tea_classe_comum",
            "TEA_CLASSE_EXCLUSIVA": "matriculas_tea_classe_exclusiva",
            "PCT_TEA_EM_CLASSE_COMUM": "pct_tea_em_classe_comum",
            "ESPECIAL_TOTAL": "matriculas_educacao_especial",
            "PCT_TEA_NA_EDUCACAO_ESPECIAL": "pct_tea_na_educacao_especial",
        })

        ordem = [
            "ano", "codigo_municipio", "municipio",
            "matriculas_tea", "matriculas_tea_classe_comum", "matriculas_tea_classe_exclusiva",
            "pct_tea_em_classe_comum", "variacao_pct_tea_ano_anterior",
            "matriculas_total", "tea_por_100_alunos",
            "matriculas_educacao_especial", "pct_tea_na_educacao_especial",
            "qtd_escolas", "escolas_com_educacao_especial", "escolas_com_sala_aee",
            "alunos_tea_por_escola_com_aee", "escolas_especial_sem_aee",
            "pct_escolas_inclusivas_sem_aee", "escolas_com_acessibilidade", "pct_escolas_acessiveis",
        ]
        return df[[c for c in ordem if c in df.columns]].sort_values(["ano", "municipio"]).reset_index(drop=True)

    def _salvar_banco(self, tabelas: dict[str, pd.DataFrame]) -> None:
        try:
            with closing(sqlite3.connect(self.banco)) as conexao:
                for nome, df in tabelas.items():
                    df.to_sql(nome, conexao, if_exists="replace", index=False)
                conexao.commit()
        except sqlite3.Error as erro:
            raise CargaError(f"Erro ao gravar no banco {self.banco}: {erro}") from erro
