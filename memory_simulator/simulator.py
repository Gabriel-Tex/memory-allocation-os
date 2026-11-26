"""Transições atômicas do núcleo de alocação contígua."""

from typing import Optional

from .allocation import select_hole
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
        """Aloca por First, Best ou Worst Fit sem duplicar a transição de blocos."""

        state = self._state
        if state is None:
            return OperationResult(False, "Erro: inicialize a memória com init antes de alocar")
        if type(size) is not int or size <= 0:
            return OperationResult(False, "Erro: o tamanho da alocação deve ser um inteiro positivo")
        if algorithm not in (FitAlg.FIRST, FitAlg.BEST, FitAlg.WORST):
            return OperationResult(False, "Erro: algoritmo ainda não implementado ou inválido")

        chosen, examined = select_hole(state.blocks, size, algorithm)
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

    def free_id(self, block_id: int) -> OperationResult:
        """Libera um ID ativo e une o espaço livre contíguo dos dois lados."""

        state = self._state
        if state is None:
            return OperationResult(False, "Erro: inicialize a memória com init antes de liberar")
        if type(block_id) is not int or block_id <= 0:
            return OperationResult(False, "Erro: o ID deve ser um inteiro positivo")

        index = next((i for i, block in enumerate(state.blocks) if block.id == block_id), None)
        if index is None:
            return OperationResult(False, "Erro: ID {} não está alocado".format(block_id))

        released = state.blocks[index]
        first = index
        last = index
        # A invariante proíbe buracos adjacentes; cada lado contribui com no máximo
        # um buraco anterior. Registramos esses intervalos antes de substituí-los.
        if first > 0 and state.blocks[first - 1].id is None:
            first -= 1
        if last + 1 < len(state.blocks) and state.blocks[last + 1].id is None:
            last += 1
        neighbors = tuple(block for block in state.blocks[first:last + 1] if block.id is None)
        merged = Block(state.blocks[first].start, state.blocks[last].end - state.blocks[first].start)
        blocks = state.blocks[:first] + (merged,) + state.blocks[last + 1:]
        new_state = MemoryState(state.total_size, blocks, state.next_id, state.next_fit_cursor)
        self._state = new_state
        return OperationResult(
            True,
            "Bloco id={} liberado em @{} +{}B".format(released.id, released.start, released.size),
            affected_block=released,
            merged_holes=neighbors,
            final_hole=merged,
        )

    def free_addr(self, address: int) -> OperationResult:
        """Libera apenas o bloco ocupado que começa exatamente em ``address``."""

        state = self._state
        if state is None:
            return OperationResult(False, "Erro: inicialize a memória com init antes de liberar")
        if type(address) is not int or address < 0:
            return OperationResult(False, "Erro: o endereço deve ser um inteiro não negativo")

        block = next(
            (block for block in state.blocks if block.start == address and block.id is not None),
            None,
        )
        if block is None:
            return OperationResult(False, "Erro: endereço @{} não inicia um bloco alocado".format(address))
        # A identificação por endereço termina aqui. A transição e o relatório de
        # coalescência são os mesmos da liberação por ID.
        return self.free_id(block.id)
