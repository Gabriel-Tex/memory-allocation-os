"""Transições atômicas do núcleo de alocação contígua."""

from typing import Optional

from .allocation import select_first_fit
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

    def alloc(self, size: int, algorithm: FitAlg) -> OperationResult:
        """Aloca no início do primeiro buraco suficiente, com ID sequencial."""

        state = self._state
        if state is None:
            return OperationResult(False, "Erro: inicialize a memória com init antes de alocar")
        if type(size) is not int or size <= 0:
            return OperationResult(False, "Erro: o tamanho da alocação deve ser um inteiro positivo")
        if algorithm is not FitAlg.FIRST:
            return OperationResult(False, "Erro: algoritmo ainda não implementado ou inválido")

        chosen, examined = select_first_fit(state.blocks, size)
        if chosen is None:
            holes = tuple(block for block in state.blocks if block.id is None)
            free_total = sum(block.size for block in holes)
            largest = max((block.size for block in holes), default=0)
            message = "Erro: sem espaço contíguo para {} bytes (livre total: {}, maior buraco: {})".format(
                size, free_total, largest
            )
            return OperationResult(False, message, examined_holes=examined)

        allocated = Block(chosen.start, size, state.next_id)
        # A sobra só existe quando positiva; MemoryState rejeita blocos de tamanho zero.
        replacement = (allocated,)
        if chosen.size > size:
            replacement += (Block(chosen.start + size, chosen.size - size),)
        index = state.blocks.index(chosen)
        blocks = state.blocks[:index] + replacement + state.blocks[index + 1:]
        new_state = MemoryState(state.total_size, blocks, state.next_id + 1, allocated.end)
        self._state = new_state
        return OperationResult(
            True,
            "Bloco id={} alocado em @{} +{}B".format(allocated.id, allocated.start, allocated.size),
            affected_block=allocated,
            chosen_hole=chosen,
            examined_holes=examined,
        )
