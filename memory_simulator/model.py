"""Tipos imutáveis compartilhados pelas operações do simulador."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple


class FitAlg(Enum):
    """Estratégias de escolha de buraco previstas no enunciado."""

    FIRST = "first"
    BEST = "best"
    WORST = "worst"
    NEXT = "next"


class DefragOption(Enum):
    """Posições disponíveis para o espaço livre após a compactação."""

    END = "end"
    INIT = "init"
    OPT = "opt"


@dataclass(frozen=True)
class Block:
    """Intervalo [start, end) livre (id=None) ou ocupado por uma alocação."""

    start: int
    size: int
    id: Optional[int] = None

    @property
    def end(self) -> int:
        """Devolve o primeiro endereço que não pertence ao bloco."""

        return self.start + self.size


@dataclass(frozen=True)
class MemoryState:
    """Snapshot completo da memória, inclusive próximo ID e ponteiro Next Fit."""

    total_size: int
    blocks: Tuple[Block, ...]
    next_id: int
    next_fit_cursor: int

    def __post_init__(self) -> None:
        """Impede a publicação de estados com lacunas, sobreposições ou livres adjacentes."""

        if type(self.total_size) is not int or self.total_size <= 0:
            raise ValueError("o tamanho total deve ser positivo")
        if type(self.next_id) is not int or self.next_id < 1:
            raise ValueError("o próximo ID deve ser positivo")
        if type(self.next_fit_cursor) is not int or not 0 <= self.next_fit_cursor <= self.total_size:
            raise ValueError("o ponteiro Next Fit está fora da memória")
        if not isinstance(self.blocks, tuple) or not self.blocks:
            raise ValueError("a memória deve conter blocos em uma tupla")

        end = 0
        previous_free = False
        active_ids = set()
        for block in self.blocks:
            if type(block.start) is not int or type(block.size) is not int:
                raise ValueError("endereços e tamanhos devem ser inteiros")
            if block.start != end or block.size <= 0:
                raise ValueError("blocos devem cobrir a memória sem lacunas ou sobreposições")
            if block.id is None:
                if previous_free:
                    raise ValueError("buracos adjacentes devem ser unidos")
                previous_free = True
            else:
                if type(block.id) is not int or block.id < 1 or block.id >= self.next_id:
                    raise ValueError("ID de bloco inválido")
                if block.id in active_ids:
                    raise ValueError("IDs ativos devem ser únicos")
                active_ids.add(block.id)
                previous_free = False
            end = block.end
        if end != self.total_size:
            raise ValueError("os blocos devem terminar no tamanho total")


@dataclass(frozen=True)
class Statistics:
    """Métricas calculadas dos blocos, sem arredondamento de bytes ou percentual."""

    total_size: int
    occupied: int
    free: int
    hole_count: int
    largest_hole: int
    usage_percent: float


@dataclass(frozen=True)
class BlockMovement:
    """Bloco ocupado antes e depois da compactação, com o mesmo ID e tamanho."""

    origin: Block
    destination: Block


@dataclass(frozen=True)
class OperationResult:
    """Resultado de uma transição, com dados para apresentar o passo sem recalculá-lo."""

    success: bool
    message: str
    affected_block: Optional[Block] = None
    chosen_hole: Optional[Block] = None
    examined_holes: Tuple[Block, ...] = ()
    merged_holes: Tuple[Block, ...] = ()
    final_hole: Optional[Block] = None
    movements: Tuple[BlockMovement, ...] = ()
    moved_blocks: int = 0
    moved_bytes: int = 0
    cut: Optional[int] = None
