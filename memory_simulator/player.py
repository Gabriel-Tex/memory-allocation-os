"""Execução passo a passo de roteiros sem dependência da interface gráfica."""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence, Tuple

from .commands import Command, CommandKind, parse_script
from .model import MemoryState, Statistics
from .session import Session, SessionResult


@dataclass(frozen=True)
class StepRecord:
    """Resultado de um passo e snapshots completos antes e depois dele."""

    before: Optional[MemoryState]
    after: Optional[MemoryState]
    result: SessionResult


class Player:
    """Executa apenas comandos visuais e conserva seu histórico de passos."""

    def __init__(self, commands: Sequence[Command] = ()) -> None:
        self.commands: Tuple[Command, ...] = tuple(
            command for command in commands
            if command.kind not in (CommandKind.SHOW, CommandKind.STATS)
        )
        self._session = Session()
        self._records = []
        self.step_index = 0

    @classmethod
    def from_script(cls, text: str) -> "Player":
        """Valida o roteiro inteiro e prepara o passo zero sem executar ``init``."""

        return cls(parse_script(text))

    @property
    def total_steps(self) -> int:
        """Quantidade de comandos que contam como passos visuais."""

        return len(self.commands)

    @property
    def state(self) -> Optional[MemoryState]:
        """Snapshot do passo atual; ``None`` antes do primeiro ``init``."""

        return self._session.simulator.state

    @property
    def statistics(self) -> Optional[Statistics]:
        """Métricas do passo atual, quando há memória inicializada."""

        return self._session.simulator.stats() if self.state is not None else None

    @property
    def current_result(self) -> Optional[SessionResult]:
        """Anotação do último passo concluído, ou ``None`` no passo zero."""

        return self._records[self.step_index - 1].result if self.step_index else None

    @property
    def current_command(self) -> Optional[Command]:
        """Comando do último passo concluído, ou ``None`` no passo zero."""

        return self.current_result.command if self.current_result is not None else None

    @property
    def status_text(self) -> str:
        """Texto breve para o contador da futura interface visual."""

        if not self.commands:
            return "Nenhum passo no roteiro"
        return "Passo {} de {}".format(self.step_index, self.total_steps)

    def advance(self) -> Optional[SessionResult]:
        """Executa o próximo comando ou reutiliza o resultado após uma volta."""

        if self.step_index >= self.total_steps:
            return None
        if self.step_index < len(self._records):
            # O registro guarda o estado inteiro, inclusive próximo ID e
            # ponteiro. Reexecutar aqui poderia produzir outro rastreio.
            record = self._records[self.step_index]
            self._session.simulator.restore(record.after)
            self.step_index += 1
            return record.result
        before = self.state
        result = self._session.execute(self.commands[self.step_index])
        self._records.append(StepRecord(before, self.state, result))
        self.step_index += 1
        return result

    def back(self) -> Optional[SessionResult]:
        """Desfaz um passo e devolve a anotação do novo passo atual."""

        if self.step_index == 0:
            return None
        self.step_index -= 1
        self._session.simulator.restore(self._records[self.step_index].before)
        return self.current_result

    def restart(self) -> None:
        """Volta ao passo zero e descarta os resultados da execução anterior."""

        # Reiniciar não executa o primeiro init: a ausência de memória também
        # faz parte do estado observável do passo zero.
        self._session.simulator.restore(None)
        self._records.clear()
        self.step_index = 0

    def load_script(self, text: str) -> None:
        """Substitui o roteiro apenas depois de validá-lo por inteiro."""

        parsed = parse_script(text)
        commands = tuple(
            command for command in parsed
            if command.kind not in (CommandKind.SHOW, CommandKind.STATS)
        )
        self.commands = commands
        self.restart()

    def load_file(self, path: Optional[Path]) -> bool:
        """Carrega UTF-8; ``None`` indica seleção cancelada sem mudança.

        Erros de leitura, decodificação e sintaxe são propagados para a futura
        interface exibir o motivo. Nenhum deles substitui o roteiro atual.
        """

        if path is None:
            return False
        self.load_script(path.read_text(encoding="utf-8"))
        return True
