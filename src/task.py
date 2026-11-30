from abc import ABC, abstractmethod

from utils import registrar_execucao


class Task(ABC):
    def __init__(self, nome: str):
        self.nome = nome

    @abstractmethod
    def executar(self):
        pass

    @registrar_execucao
    def run(self):
        return self.executar()

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(nome={self.nome!r})"
