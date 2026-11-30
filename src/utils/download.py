import zipfile
from pathlib import Path

import requests

from exceptions import ExtracaoError
from .logger import logger, retry


@retry(
    tentativas=3,
    espera=5,
    excecoes=(requests.ConnectionError, requests.Timeout),
    nao_repetir=(requests.exceptions.SSLError,),
)
def baixar_arquivo(url: str, destino: Path) -> None:
    temporario = destino.with_suffix(".part")
    with requests.get(url, stream=True, timeout=60) as resposta:
        resposta.raise_for_status()
        with open(temporario, "wb") as arquivo:
            for bloco in resposta.iter_content(chunk_size=1024 * 1024):
                arquivo.write(bloco)
    temporario.replace(destino)


def obter_zip(url: str, destino: Path, descricao: str) -> Path:
    if destino.exists() and zipfile.is_zipfile(destino):
        logger.info(f"Extrair > {descricao}: usando arquivo local {destino.name}")
        return destino

    destino.parent.mkdir(parents=True, exist_ok=True)
    manual = f"Baixe manualmente pelo navegador e salve como {destino}"
    print(f"  Baixando {descricao} (pode levar alguns minutos)...")
    try:
        baixar_arquivo(url, destino)
    except requests.exceptions.SSLError as erro:
        raise ExtracaoError(f"Erro de certificado SSL em {url}. {manual}") from erro
    except requests.HTTPError as erro:
        raise ExtracaoError(
            f"O servidor respondeu {erro.response.status_code} para {url} "
            f"(arquivo ainda não publicado ou endereço mudou). {manual}"
        ) from erro
    except requests.RequestException as erro:
        raise ExtracaoError(f"Falha ao baixar {url}: {erro}. {manual}") from erro

    if not zipfile.is_zipfile(destino):
        destino.unlink(missing_ok=True)
        raise ExtracaoError(f"O arquivo baixado de {url} não é um ZIP válido. {manual}")

    logger.info(f"Extrair > {descricao}: download concluído ({destino.stat().st_size / 1e6:.0f} MB)")
    return destino
