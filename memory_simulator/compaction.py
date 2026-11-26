"""Planejamento de destinos da compactação, sem modificar o simulador."""

from typing import Tuple

from .model import Block, BlockMovement, MemoryState


def layout_for_cut(state: MemoryState, cut: int) -> Tuple[Tuple[Block, ...], Tuple[BlockMovement, ...]]:
    """Agrupa os primeiros ``cut`` ocupados à esquerda e os demais à direita.

    A ordem original dos ocupados determina ambos os grupos. O único buraco,
    quando existe, ocupa o intervalo entre eles; não se cria bloco de tamanho zero.
    """

    occupied = tuple(block for block in state.blocks if block.id is not None)
    if type(cut) is not int or not 0 <= cut <= len(occupied):
        raise ValueError("corte de compactação inválido")

    free_size = state.total_size - sum(block.size for block in occupied)
    left_cursor = 0
    right_cursor = state.total_size - sum(block.size for block in occupied[cut:])
    blocks = []
    movements = []

    for original in occupied[:cut]:
        destination = Block(left_cursor, original.size, original.id)
        blocks.append(destination)
        if destination.start != original.start:
            movements.append(BlockMovement(original, destination))
        left_cursor = destination.end

    if free_size:
        blocks.append(Block(left_cursor, free_size))

    for original in occupied[cut:]:
        destination = Block(right_cursor, original.size, original.id)
        blocks.append(destination)
        if destination.start != original.start:
            movements.append(BlockMovement(original, destination))
        right_cursor = destination.end

    return tuple(blocks), tuple(movements)
