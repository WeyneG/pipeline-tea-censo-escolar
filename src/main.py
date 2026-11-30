import truststore

truststore.inject_into_ssl()

import argparse
import logging
import sys

from config import ANOS, ARQ_LOG, CODIGO_UF, UF
from exceptions import PipelineError
from pipeline import Pipeline
from tasks import (
    CarregarTask, ExtrairTask, MicrodadosCensoEscolar, SinopseEstatistica, TransformarTask,
)


def configurar_log() -> None:
    ARQ_LOG.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=ARQ_LOG,
        encoding="utf-8",
        level=logging.INFO,
        format="[%(asctime)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )


def ler_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline: alunos com TEA nas escolas (Censo Escolar / INEP)"
    )
    parser.add_argument("--anos", nargs="+", type=int, default=ANOS,
                        help=f"anos do Censo Escolar (padrão: {ANOS})")
    parser.add_argument("--uf", default=UF, type=str.upper, choices=sorted(CODIGO_UF),
                        help=f"sigla do estado (padrão: {UF})")
    return parser.parse_args()


def main() -> int:
    args = ler_argumentos()
    configurar_log()

    fontes = [MicrodadosCensoEscolar(args.uf), SinopseEstatistica(args.uf)]

    pipeline = (
        Pipeline(f"Censo Escolar {args.uf} {args.anos}")
        .adicionar(ExtrairTask(fontes, anos=args.anos))
        .adicionar(TransformarTask())
        .adicionar(CarregarTask())
    )

    try:
        pipeline.executar()
    except PipelineError as erro:
        print(f"Pipeline interrompida: {erro}. Detalhes em {ARQ_LOG}")
        return 1
    except KeyboardInterrupt:
        print("\nExecução cancelada pelo usuário.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
