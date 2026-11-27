"""Texto do passo visual construído apenas dos resultados do simulador."""

from typing import Optional

from ..application.commands import CommandKind
from ..application.session import SessionResult
from ..core.model import Block


def _interval(block: Block) -> str:
    """Identifica um intervalo com fim exclusivo em linguagem de tela."""

    return "@{} +{}B".format(block.start, block.size)


def describe_step(result: Optional[SessionResult]) -> str:
    """Explica busca e mudanças registradas no último passo do Player."""

    if result is None:
        return "Nenhuma alteração neste passo."
    operation = result.operation
    if operation is None:
        return "Nenhuma alteração neste passo."
    if not operation.success:
        if result.command.kind is CommandKind.ALLOC and operation.examined_holes:
            searched = " → ".join(_interval(hole) for hole in operation.examined_holes)
            return "Sem alteração. Buracos examinados, em ordem: {}.".format(searched)
        return "Sem alteração; o comando falhou."

    if result.command.kind is CommandKind.ALLOC:
        searched = " → ".join(_interval(hole) for hole in operation.examined_holes)
        block = operation.affected_block
        return (
            "Buracos examinados, em ordem: {}. Buraco escolhido: {}. "
            "Bloco criado: ID {} {}."
        ).format(searched, _interval(operation.chosen_hole), block.id, _interval(block))
    if result.command.kind in (CommandKind.FREE_ID, CommandKind.FREE_ADDR):
        block = operation.affected_block
        neighbors = ", ".join(_interval(hole) for hole in operation.merged_holes)
        if not neighbors:
            neighbors = "nenhum"
        return (
            "Bloco anterior liberado: ID {} {}. Buracos unidos: {}. "
            "Buraco resultante: {}."
        ).format(block.id, _interval(block), neighbors, _interval(operation.final_hole))
    if result.command.kind is CommandKind.DEFRAG:
        movements = "; ".join(
            "ID {} @{} → @{} (+{}B)".format(
                movement.origin.id, movement.origin.start,
                movement.destination.start, movement.origin.size,
            ) for movement in operation.movements
        )
        if not movements:
            movements = "nenhum; nenhum bloco mudou de endereço"
        block_label = "bloco" if operation.moved_blocks == 1 else "blocos"
        return "Movimentos: {}. Custo: {} {}, {} bytes deslocados; corte k={}.".format(
            movements, operation.moved_blocks, block_label, operation.moved_bytes, operation.cut,
        )
    if result.command.kind is CommandKind.INIT:
        return "Memória inicializada; IDs e ponteiro Next Fit reiniciados."
    return "Nenhuma alteração neste passo."
