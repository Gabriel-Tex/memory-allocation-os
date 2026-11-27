"""Transições atômicas do núcleo de alocação contígua."""

from typing import Optional

from .allocation import select_hole
from .compaction import layout_for_cut
from .model import Block, DefragOption, FitAlg, MemoryState, OperationResult, Statistics


class MemorySimulator:
    """Mantém um único estado imutável e publica apenas operações completas."""

    def __init__(self) -> None:
        self._state: Optional[MemoryState] = None

    @property
    def state(self) -> Optional[MemoryState]:
        """Expõe o snapshot atual para leitura; None indica ausência de init."""

        return self._state

    def restore(self, snapshot: Optional[MemoryState]) -> None:
        """Restaura um snapshot validado para a navegação do ``Player``.

        O estado imutável já contém blocos, tamanho, próximo ID e ponteiro;
        restaurá-lo inteiro impede que esses campos divirjam ao voltar.
        """

        if snapshot is not None and not isinstance(snapshot, MemoryState):
            raise TypeError("snapshot deve ser MemoryState ou None")
        self._state = snapshot

    def init(self, size: int) -> OperationResult:
        """Cria ou reinicia a memória, o contador de IDs e o ponteiro Next Fit."""

        if type(size) is not int or size <= 0:
            return OperationResult(False, "Erro: o tamanho da memória deve ser um inteiro positivo")
        # Construir primeiro e atribuir depois preserva o estado anterior se houver erro.
        new_state = MemoryState(size, (Block(0, size),), 1, 0)
        self._state = new_state
        return OperationResult(True, "Memória inicializada com {} bytes".format(size))

    def alloc(self, size: int, algorithm: FitAlg) -> OperationResult:
        """Aloca por First, Best, Worst ou Next Fit com a mesma transição."""

        state = self._state
        if state is None:
            return OperationResult(False, "Erro: inicialize a memória com init antes de alocar")
        if type(size) is not int or size <= 0:
            return OperationResult(False, "Erro: o tamanho da alocação deve ser um inteiro positivo")
        if not isinstance(algorithm, FitAlg):
            return OperationResult(False, "Erro: algoritmo de alocação inválido")

        chosen, examined = select_hole(state.blocks, size, algorithm, state.next_fit_cursor)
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

    def show(self) -> MemoryState:
        """Devolve o snapshot imutável atual para a apresentação do mapa.

        Antes de ``init`` não há memória a apresentar; a consulta levanta
        ``ValueError`` sem criar ou modificar estado.
        """

        if self._state is None:
            raise ValueError("Erro: inicialize a memória com init antes de mostrar o mapa")
        return self._state

    def stats(self) -> Statistics:
        """Calcula uso e fragmentação do snapshot atual, sem modificá-lo.

        Levanta ValueError antes de init. A apresentação decide como formatar
        ``usage_percent``; o núcleo mantém o valor sem arredondamento.
        """

        state = self._state
        if state is None:
            raise ValueError("Erro: inicialize a memória com init antes de consultar estatísticas")

        holes = tuple(block for block in state.blocks if block.id is None)
        occupied = sum(block.size for block in state.blocks if block.id is not None)
        # A cobertura integral dos blocos é invariante de MemoryState. Derivar
        # livre do total evita uma segunda contagem de bytes em separado.
        free = state.total_size - occupied
        return Statistics(
            total_size=state.total_size,
            occupied=occupied,
            free=free,
            hole_count=len(holes),
            largest_hole=max((hole.size for hole in holes), default=0),
            usage_percent=100 * occupied / state.total_size,
        )

    def defrag(self, option: DefragOption) -> OperationResult:
        """Compacta os ocupados conforme a opção e informa os blocos deslocados."""

        state = self._state
        if state is None:
            return OperationResult(False, "Erro: inicialize a memória com init antes de compactar")
        if not isinstance(option, DefragOption):
            return OperationResult(False, "Erro: opção de compactação inválida")

        occupied_count = sum(block.id is not None for block in state.blocks)
        if option is DefragOption.OPT:
            best = None
            for candidate_cut in range(occupied_count + 1):
                candidate_blocks, candidate_movements = layout_for_cut(state, candidate_cut)
                candidate_cost = sum(movement.origin.size for movement in candidate_movements)
                # O enunciado desempata pelo maior k; só a mudança de início
                # conta como movimento, independentemente da distância.
                if best is None or (candidate_cost, -candidate_cut) < (best[0], -best[1]):
                    best = (candidate_cost, candidate_cut, candidate_blocks, candidate_movements)
            moved_bytes, cut, blocks, movements = best
        else:
            cut = 0 if option is DefragOption.INIT else occupied_count
            blocks, movements = layout_for_cut(state, cut)
            moved_bytes = sum(movement.origin.size for movement in movements)
        # A construção valida a cobertura e a coalescência antes de publicar.
        self._state = MemoryState(state.total_size, blocks, state.next_id, 0)
        suffix = " (k={})".format(cut) if option is DefragOption.OPT else ""
        movement_label = "bloco movido" if len(movements) == 1 else "blocos movidos"
        return OperationResult(
            True,
            "Compactação {}: {} {}, {} bytes deslocados{}".format(
                option.value, len(movements), movement_label, moved_bytes, suffix
            ),
            movements=movements,
            moved_blocks=len(movements),
            moved_bytes=moved_bytes,
            cut=cut,
        )
