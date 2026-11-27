"""Despacho dos comandos tipados para o único núcleo de simulação."""

from dataclasses import dataclass
from typing import Optional

from .commands import Command, CommandKind
from ..core.model import MemoryState, OperationResult, Statistics
from ..core.simulator import MemorySimulator


@dataclass(frozen=True)
class SessionResult:
    """Resultado de um comando, com dados de consulta ou transição para a UI."""

    command: Command
    success: bool
    message: str
    state: Optional[MemoryState] = None
    operation: Optional[OperationResult] = None
    statistics: Optional[Statistics] = None


class Session:
    """Encaminha comandos sem manter lista de passos ou estados anteriores."""

    def __init__(self, simulator: Optional[MemorySimulator] = None) -> None:
        self.simulator = simulator if simulator is not None else MemorySimulator()

    def execute(self, command: Command) -> SessionResult:
        """Executa um comando já analisado e devolve dados para apresentação.

        Erros esperados do núcleo passam como resultados. As consultas antes
        de ``init`` também viram resultados de erro, sem encerrar a sessão.
        """

        if not isinstance(command, Command):
            raise TypeError("execute espera um Command validado pelo parser")

        kind = command.kind
        if kind is CommandKind.SHOW:
            try:
                state = self.simulator.show()
                statistics = self.simulator.stats()
            except ValueError as error:
                return SessionResult(command, False, str(error), state=self.simulator.state)
            return SessionResult(command, True, "Mapa da memória", state, statistics=statistics)
        if kind is CommandKind.STATS:
            try:
                statistics = self.simulator.stats()
            except ValueError as error:
                return SessionResult(command, False, str(error), state=self.simulator.state)
            return SessionResult(command, True, "Estatísticas da memória", self.simulator.state,
                                 statistics=statistics)

        if kind is CommandKind.INIT:
            operation = self.simulator.init(command.value)
        elif kind is CommandKind.ALLOC:
            operation = self.simulator.alloc(command.value, command.algorithm)
        elif kind is CommandKind.FREE_ID:
            operation = self.simulator.free_id(command.value)
        elif kind is CommandKind.FREE_ADDR:
            operation = self.simulator.free_addr(command.value)
        elif kind is CommandKind.DEFRAG:
            operation = self.simulator.defrag(command.option)
        else:
            raise ValueError("espécie de comando inválida")
        return SessionResult(command, operation.success, operation.message,
                             self.simulator.state, operation=operation)
