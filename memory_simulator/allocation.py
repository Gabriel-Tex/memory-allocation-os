"""Seleção de buracos, separada da transição que modifica os blocos."""

from typing import Optional, Tuple

from .model import Block, FitAlg


def select_first_fit(blocks: Tuple[Block, ...], size: int) -> Tuple[Optional[Block], Tuple[Block, ...]]:
    """Examina buracos por endereço e devolve o primeiro suficiente e o rastreio."""

    return select_hole(blocks, size, FitAlg.FIRST)


def select_hole(
    blocks: Tuple[Block, ...], size: int, algorithm: FitAlg, cursor: int = 0
) -> Tuple[Optional[Block], Tuple[Block, ...]]:
    """Seleciona o buraco conforme a estratégia e informa a ordem de exame."""

    if not isinstance(algorithm, FitAlg):
        raise ValueError("algoritmo de escolha inválido")

    holes = tuple(block for block in blocks if block.id is None)
    if algorithm is FitAlg.FIRST:
        examined = []
        for hole in holes:
            examined.append(hole)
            if hole.size >= size:
                return hole, tuple(examined)
        return None, tuple(examined)

    if algorithm is FitAlg.NEXT:
        # O ponteiro escolhe o primeiro buraco cujo fim o ultrapassa. Mesmo que
        # esteja dentro dele, o buraco inteiro será considerado e a alocação
        # começará no início. A rotação visita cada buraco uma única vez.
        start_index = next((i for i, hole in enumerate(holes) if hole.end > cursor), 0)
        ordered = holes[start_index:] + holes[:start_index]
        examined = []
        for hole in ordered:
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
