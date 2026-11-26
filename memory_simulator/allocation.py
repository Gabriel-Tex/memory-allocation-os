"""Seleção de buracos, separada da transição que modifica os blocos."""

from typing import Optional, Tuple

from .model import Block


def select_first_fit(blocks: Tuple[Block, ...], size: int) -> Tuple[Optional[Block], Tuple[Block, ...]]:
    """Examina buracos por endereço e devolve o primeiro suficiente e o rastreio."""

    examined = []
    for block in blocks:
        if block.id is not None:
            continue
        examined.append(block)
        if block.size >= size:
            return block, tuple(examined)
    return None, tuple(examined)
