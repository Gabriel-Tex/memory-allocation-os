"""Mapa proporcional e interativo da memória, desenhado a partir de snapshots."""

import colorsys
from typing import Optional

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from ..core.model import Block, MemoryState, OperationResult


def color_for_id(block_id: int) -> str:
    """Devolve uma cor clara e estável para um ID, independente do endereço."""

    hue = (block_id * 0.61803398875) % 1.0
    red, green, blue = colorsys.hsv_to_rgb(hue, 0.42, 0.91)
    return "#{:02x}{:02x}{:02x}".format(
        round(red * 255), round(green * 255), round(blue * 255)
    )


class MemoryCanvas(QWidget):
    """Mostra a memória inteira e emite o índice do bloco escolhido pelo usuário.

    A largura de cada bloco é estritamente proporcional ao tamanho em bytes.
    Blocos estreitos são detalhados na lista da janela, que usa o mesmo índice.
    """

    block_selected = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.state: Optional[MemoryState] = None
        self.operation: Optional[OperationResult] = None
        self.selected_index: Optional[int] = None
        self._hovered_index: Optional[int] = None
        self.setMinimumHeight(205)
        self.setMouseTracking(True)

    def set_snapshot(self, state: Optional[MemoryState],
                     operation: Optional[OperationResult] = None) -> None:
        """Substitui o desenho por um snapshot, sem guardar memória mutável por byte."""

        self.state = state
        self.operation = operation
        self.selected_index = None
        self._hovered_index = None
        self.update()

    def select_block(self, index: Optional[int]) -> None:
        """Destaca o bloco selecionado na lista, se ainda existir no snapshot."""

        if self.state is None or index is None or not 0 <= index < len(self.state.blocks):
            self.selected_index = None
        else:
            self.selected_index = index
        self.update()

    def _map_bounds(self) -> tuple[float, float, float, float]:
        """Reserva margens fixas para a régua e a marca do ponteiro."""

        left = 54.0
        right = max(left + 1.0, float(self.width()) - 26.0)
        top = 94.0
        bottom = min(float(self.height()) - 39.0, 179.0)
        return left, right, top, max(top + 36.0, bottom)

    def block_rect(self, block: Block) -> QRectF:
        """Projeta um intervalo lógico na escala de toda a memória."""

        if self.state is None:
            return QRectF()
        left, right, top, bottom = self._map_bounds()
        scale = (right - left) / self.state.total_size
        return QRectF(left + block.start * scale, top, block.size * scale, bottom - top)

    def block_at_x(self, x: float, y: float) -> Optional[int]:
        """Localiza o bloco sob o ponteiro, sem alterar as regras do simulador."""

        if self.state is None:
            return None
        left, right, top, bottom = self._map_bounds()
        if x < left or x > right or y < top or y > bottom:
            return None
        address = min(self.state.total_size - 1,
                      int((x - left) * self.state.total_size / (right - left)))
        for index, block in enumerate(self.state.blocks):
            if block.start <= address < block.end:
                return index
        return None

    def mouseMoveEvent(self, event) -> None:
        """Expõe ID, endereço e tamanho mesmo quando o rótulo não cabe no mapa."""

        index = self.block_at_x(event.position().x(), event.position().y())
        if index == self._hovered_index:
            return
        self._hovered_index = index
        if index is None:
            QToolTip.hideText()
        else:
            block = self.state.blocks[index]
            name = "Buraco livre" if block.id is None else "Bloco ID {}".format(block.id)
            QToolTip.showText(event.globalPosition().toPoint(),
                              "{} · início @{} · {} bytes".format(name, block.start, block.size),
                              self)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered_index = None
        QToolTip.hideText()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            index = self.block_at_x(event.position().x(), event.position().y())
            if index is not None:
                self.block_selected.emit(index)
        super().mousePressEvent(event)

    def _outline(self, painter: QPainter, block: Block, color: str,
                 dashed: bool = False, inset: float = 0.0) -> None:
        """Marca intervalos do resultado, inclusive posições anteriores ao passo."""

        rect = self.block_rect(block)
        pen = QPen(QColor(color))
        pen.setWidthF(2.5)
        pen.setStyle(Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Um intervalo de menos de um pixel continua perceptível pela marca.
        if rect.width() < 3:
            painter.drawLine(int(rect.center().x()), int(rect.top() + inset),
                             int(rect.center().x()), int(rect.bottom() - inset))
        else:
            painter.drawRect(rect.adjusted(0, inset, 0, -inset))

    def paintEvent(self, _event) -> None:
        """Desenha régua, blocos e rastreio sem inferir decisões de alocação."""

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#111c2b"))
        state = self.state
        if state is None:
            painter.setPen(QColor("#a9b8cb"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             "Abra um roteiro e avance até o comando init para ver a memória.")
            return

        left, right, top, bottom = self._map_bounds()
        span = right - left

        def address_x(address: int) -> float:
            return left + span * address / state.total_size

        painter.setPen(QPen(QColor("#7f91aa"), 1))
        painter.drawLine(int(left), int(top - 22), int(right), int(top - 22))
        fractions = (0, 1)
        if span >= 320:
            fractions = (0, 0.5, 1)
        if span >= 600:
            fractions = (0, 0.25, 0.5, 0.75, 1)
        for address in sorted({round(state.total_size * part) for part in fractions}):
            x = address_x(address)
            painter.drawLine(int(x), int(top - 27), int(x), int(top - 17))
            label_rect = QRectF(x - 32, top - 51, 64, 20)
            if address == 0:
                label_rect.moveLeft(x)
            elif address == state.total_size:
                label_rect.moveRight(x)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, str(address))

        for block in state.blocks:
            rect = self.block_rect(block)
            free = block.id is None
            fill = QColor("#34445a") if free else QColor(color_for_id(block.id))
            painter.setPen(QPen(QColor("#71839b") if free else QColor("#18283b"), 1))
            painter.setBrush(QBrush(fill, Qt.BrushStyle.Dense4Pattern) if free else QBrush(fill))
            painter.drawRect(rect)
            width = rect.width()
            if width >= 92:
                label = "Livre\n@{} · {} B".format(block.start, block.size) if free else \
                    "ID {}\n@{} · {} B".format(block.id, block.start, block.size)
            elif width >= 43:
                label = "Livre" if free else "ID {}".format(block.id)
            else:
                label = ""
            if label:
                painter.setPen(QColor("#e5edf6") if free else QColor("#102033"))
                font = QFont(self.font())
                font.setPointSize(9)
                font.setBold(True)
                painter.setFont(font)
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

        operation = self.operation
        if operation is not None and operation.success:
            if operation.chosen_hole is not None:
                self._outline(painter, operation.chosen_hole, "#fbbf24", dashed=True)
                if operation.affected_block is not None:
                    self._outline(painter, operation.affected_block, "#34d399", inset=5)
            elif operation.final_hole is not None:
                self._outline(painter, operation.final_hole, "#fb7185")
                for hole in operation.merged_holes:
                    self._outline(painter, hole, "#fbbf24", dashed=True, inset=5)
                if operation.affected_block is not None:
                    self._outline(painter, operation.affected_block, "#fb7185",
                                  dashed=True, inset=10)
            for movement in operation.movements:
                self._outline(painter, movement.origin, "#c4b5fd", dashed=True, inset=8)
                self._outline(painter, movement.destination, "#c4b5fd")

        if self.selected_index is not None:
            self._outline(painter, state.blocks[self.selected_index], "#ffffff")

        # O fim exclusivo é uma posição válida do ponteiro e não é deslocado
        # para dentro do último bloco.
        cursor_x = address_x(state.next_fit_cursor)
        cursor_pen = QPen(QColor("#2dd4bf"))
        cursor_pen.setWidthF(2)
        cursor_pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(cursor_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(int(cursor_x), int(top - 12), int(cursor_x), int(bottom + 11))
        painter.setPen(QColor("#5eead4"))
        cursor_rect = QRectF(cursor_x, top - 78, 155, 22)
        if state.next_fit_cursor == state.total_size:
            cursor_rect.moveRight(cursor_x)
        painter.drawText(cursor_rect, Qt.AlignmentFlag.AlignVCenter,
                         "Next Fit @{}".format(state.next_fit_cursor))
        painter.setPen(QColor("#91a4bc"))
        painter.drawText(QRectF(left, bottom + 14, span, 20),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         "Endereços em bytes · total: {}".format(state.total_size))
