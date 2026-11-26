"""Seleção de buracos, separada da transição que modifica os blocos."""

from typing import Optional, Tuple

from .model import Block, FitAlg


def select_first_fit(blocks: Tuple[Block, ...], size: int) -> Tuple[Optional[Block], Tuple[Block, ...]]:
    """Examina buracos por endereço e devolve o primeiro suficiente e o rastreio."""

    return select_hole(blocks, size, FitAlg.FIRST)


def select_hole(
    blocks: Tuple[Block, ...], size: int, algorithm: FitAlg
) -> Tuple[Optional[Block], Tuple[Block, ...]]:
    """Seleciona por First, Best ou Worst Fit e informa os buracos examinados."""

    if algorithm not in (FitAlg.FIRST, FitAlg.BEST, FitAlg.WORST):
        raise ValueError("algoritmo de escolha ainda não implementado")

    holes = tuple(block for block in blocks if block.id is None)
    if algorithm is FitAlg.FIRST:
        examined = []
        for hole in holes:
            examined.append(hole)
            if hole.size >= size:
                return hole, tuple(examined)
        return None, tuple(examined)

    # Best/Worst precisam visitar todos os buracos antes de conhecer o ótimo.
    # O endereço participa da chave para resolver empates sem depender da ordem.
    eligible = tuple(hole for hole in holes if hole.size >= size)
    if not eligible:
        return None, holes
    if algorithm is FitAlg.BEST:
        chosen = min(eligible, key=lambda hole: (hole.size, hole.start))
    else:
        chosen = min(eligible, key=lambda hole: (-hole.size, hole.start))
    return chosen, holes
