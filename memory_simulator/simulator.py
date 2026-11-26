"""Transições atômicas do núcleo de alocação contígua."""

from typing import Optional

from .model import Block, FitAlg, MemoryState, OperationResult


class MemorySimulator:
    """Mantém um único estado imutável e publica apenas operações completas."""

    def __init__(self) -> None:
        self._state: Optional[MemoryState] = None

    @property
    def state(self) -> Optional[MemoryState]:
        """Expõe o snapshot atual para leitura; None indica ausência de init."""

        return self._state

    def init(self, size: int) -> OperationResult:
        """Cria ou reinicia a memória, o contador de IDs e o ponteiro Next Fit."""

        if type(size) is not int or size <= 0:
            return OperationResult(False, "Erro: o tamanho da memória deve ser um inteiro positivo")
        # Construir primeiro e atribuir depois preserva o estado anterior se houver erro.
        new_state = MemoryState(size, (Block(0, size),), 1, 0)
        self._state = new_state
        return OperationResult(True, "Memória inicializada com {} bytes".format(size))
