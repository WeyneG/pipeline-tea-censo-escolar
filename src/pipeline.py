import time

from exceptions import PipelineError
from task import Task
from utils import logger


class Pipeline:
    def __init__(self, nome: str):
        self.nome = nome
        self.tarefas: list[Task] = []

    def adicionar(self, tarefa: Task) -> "Pipeline":
        if not isinstance(tarefa, Task):
            raise TypeError(f"{tarefa!r} não é uma Task")
        self.tarefas.append(tarefa)
        return self

    def executar(self) -> None:
        if not self.tarefas:
            raise PipelineError("A pipeline não tem tarefas.")

        logger.info(f"----- Início: {self.nome} -----")
        inicio = time.perf_counter()

        for tarefa in self.tarefas:
            try:
                tarefa.run()
            except Exception as erro:
                logger.info(f"----- Pipeline interrompida em '{tarefa.nome}' -----")
                raise PipelineError(f"falha na tarefa '{tarefa.nome}'") from erro

        logger.info(f"----- Fim: {self.nome} ({time.perf_counter() - inicio:.3f}s) -----")
