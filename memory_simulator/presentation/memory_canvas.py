"""Desenho proporcional do snapshot de memória em um Canvas Tkinter."""

import colorsys
from typing import Optional

from ..core.model import Block, MemoryState, OperationResult


def color_for_id(block_id: int) -> str:
    """Devolve uma cor clara e estável para um ID, independente do endereço."""

    hue = (block_id * 0.61803398875) % 1.0
    red, green, blue = colorsys.hsv_to_rgb(hue, 0.42, 0.91)
    return "#{:02x}{:02x}{:02x}".format(
        round(red * 255), round(green * 255), round(blue * 255)
    )


def draw_memory(canvas, state: Optional[MemoryState],
                operation: Optional[OperationResult] = None) -> None:
    """Redesenha toda a memória e uma régua com os limites inclusivo/exclusivo.

    A escala usa a largura disponível para todos os endereços. Blocos estreitos
    continuam identificáveis pela lista lateral da janela, sem forçar uma
    largura mínima que esconderia o restante da memória.
    """

    canvas.delete("all")
    width = max(canvas.winfo_width(), 1)
    height = max(canvas.winfo_height(), 1)
    if state is None:
        canvas.create_text(width / 2, height / 2, text="Memória não inicializada",
                           fill="#475569", font=("TkDefaultFont", 12))
        return

    left = 38
    right = max(left + 1, width - 24)
    top = max(70, min(110, height * 0.28))
    bottom = top + max(36, min(90, height * 0.28))
    span = right - left

    def address_x(address: int) -> float:
        return left + span * address / state.total_size

    # A régua marca sempre os dois limites; marcas intermediárias são
    # reduzidas em janelas estreitas para não sobrepor os números.
    fractions = (0, 1)
    if span >= 320:
        fractions = (0, 0.5, 1)
    if span >= 600:
        fractions = (0, 0.25, 0.5, 0.75, 1)
    addresses = sorted({round(state.total_size * fraction) for fraction in fractions})
    canvas.create_line(left, top - 24, right, top - 24, fill="#334155")
    for address in addresses:
        x = address_x(address)
        canvas.create_line(x, top - 29, x, top - 19, fill="#334155")
        anchor = "w" if address == 0 else "e" if address == state.total_size else "center"
        canvas.create_text(x, top - 42, text=str(address), anchor=anchor,
                           fill="#334155", font=("TkDefaultFont", 9))

    # O ponteiro pode coincidir com o fim exclusivo da memória; a marca usa
    # a mesma escala dos blocos e não é ajustada para dentro do último byte.
    cursor_x = address_x(state.next_fit_cursor)
    cursor_anchor = "e" if state.next_fit_cursor == state.total_size else "w"
    canvas.create_line(cursor_x, top - 14, cursor_x, bottom + 8,
                       fill="#0f766e", width=2, dash=(3, 2))
    canvas.create_text(cursor_x, top - 62, text="Next Fit @{}".format(state.next_fit_cursor),
                       anchor=cursor_anchor, fill="#0f766e", font=("TkDefaultFont", 9, "bold"))

    for block in state.blocks:
        x0 = address_x(block.start)
        x1 = address_x(block.end)
        free = block.id is None
        fill = "#e2e8f0" if free else color_for_id(block.id)
        canvas.create_rectangle(x0, top, x1, bottom, fill=fill,
                                outline="#64748b" if free else "#1e293b", width=1)
        available = x1 - x0
        if available >= 82:
            label = "Livre\n@{} +{}B".format(block.start, block.size) if free else \
                "ID {}\n@{} +{}B".format(block.id, block.start, block.size)
        elif available >= 40:
            label = "Livre" if free else "ID {}".format(block.id)
        else:
            label = ""
        if label:
            canvas.create_text((x0 + x1) / 2, (top + bottom) / 2,
                               text=label, justify="center", fill="#0f172a",
                               font=("TkDefaultFont", 9))

    if operation is not None and operation.success:
        def outline(block: Block, color: str, dashed: bool = False,
                    inset: int = 0) -> None:
            """Marca o intervalo registrado pelo núcleo, inclusive um intervalo anterior."""

            options = {"outline": color, "width": 3}
            if dashed:
                options["dash"] = (5, 3)
            canvas.create_rectangle(address_x(block.start), top + inset,
                                    address_x(block.end), bottom - inset,
                                    **options)

        if operation.chosen_hole is not None:
            outline(operation.chosen_hole, "#b45309", dashed=True)
            if operation.affected_block is not None:
                outline(operation.affected_block, "#047857", inset=4)
        elif operation.final_hole is not None:
            # O bloco liberado e os vizinhos já desapareceram do snapshot;
            # seus intervalos anteriores ainda constam do OperationResult.
            outline(operation.final_hole, "#be123c")
            for hole in operation.merged_holes:
                outline(hole, "#b45309", dashed=True, inset=5)
            if operation.affected_block is not None:
                outline(operation.affected_block, "#be123c", dashed=True, inset=10)
        for movement in operation.movements:
            outline(movement.origin, "#7c3aed", dashed=True, inset=8)
            outline(movement.destination, "#7c3aed")

    canvas.create_text(left, bottom + 22, text="Endereços em bytes · total: {}".format(state.total_size),
                       anchor="w", fill="#475569", font=("TkDefaultFont", 9))
