import functools
import logging
import time

logger = logging.getLogger("pipeline")


def registrar_execucao(func):
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        print(f"Executando tarefa: {self.nome}")
        inicio = time.perf_counter()
        try:
            resultado = func(self, *args, **kwargs)
        except Exception as erro:
            duracao = time.perf_counter() - inicio
            logger.error(f"{self.nome}: ERRO - {duracao:.3f}s - {erro}")
            print(f"Tarefa {self.nome} falhou: {erro}\n")
            raise
        duracao = time.perf_counter() - inicio
        logger.info(f"{self.nome}: OK - {duracao:.3f}s")
        print(f"Tarefa {self.nome} finalizada com sucesso.\n")
        return resultado

    return wrapper


def retry(tentativas: int = 3, espera: float = 5, excecoes=(Exception,), nao_repetir=()):
    def decorador(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for tentativa in range(1, tentativas + 1):
                try:
                    return func(*args, **kwargs)
                except nao_repetir:
                    raise
                except excecoes as erro:
                    if tentativa == tentativas:
                        raise
                    logger.warning(
                        f"{func.__name__}: tentativa {tentativa}/{tentativas} falhou "
                        f"({erro}). Tentando de novo em {espera}s."
                    )
                    time.sleep(espera)

        return wrapper

    return decorador
