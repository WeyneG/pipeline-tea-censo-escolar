import pandas as pd

from config import ANOS, ENCODING_SAIDA, MIN_REGISTROS, SEP_SAIDA
from exceptions import ExtracaoError
from task import Task
from utils import logger

from .fontes import FonteDados


class ExtrairTask(Task):
    def __init__(self, fontes: list[FonteDados], anos: list[int] = ANOS):
        super().__init__("Extrair")
        if not fontes:
            raise ValueError("Informe pelo menos uma fonte de dados.")
        self.fontes = fontes
        self.anos = anos

    def executar(self) -> None:
        total = 0
        for fonte in self.fontes:
            df = pd.concat([fonte.extrair(ano) for ano in self.anos], ignore_index=True)

            fonte.arquivo_saida.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(fonte.arquivo_saida, sep=SEP_SAIDA, index=False, encoding=ENCODING_SAIDA)
            logger.info(f"Extrair > {fonte.nome}: {len(df):,} registros salvos em "
                        f"{fonte.arquivo_saida.name}")
            total += len(df)

        if total < MIN_REGISTROS:
            raise ExtracaoError(
                f"Só {total:,} registros extraídos (mínimo exigido: {MIN_REGISTROS:,}). "
                "Inclua mais anos com --anos."
            )
        logger.info(f"Extrair > total geral: {total:,} registros")
