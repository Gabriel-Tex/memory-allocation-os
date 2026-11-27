"""Janela Qt para explorar um roteiro e seus snapshots passo a passo."""

import math
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget, QFileDialog, QHeaderView,
)

from ..application.commands import CommandSyntaxError
from ..application.player import Player
from .memory_canvas import MemoryCanvas, color_for_id
from .step_view import describe_step


STYLE = """
QWidget { background: #0b1421; color: #e5edf6; font-size: 13px; }
QFrame[role="card"] { background: #152234; border: 1px solid #2d4158; border-radius: 12px; }
QLabel { background: transparent; }
QLabel[role="title"] { font-size: 22px; font-weight: 700; color: #f3f7fc; }
QLabel[role="heading"] { font-size: 15px; font-weight: 700; color: #f3f7fc; }
QLabel[role="muted"] { color: #a9b8cb; }
QLabel[role="metric"] { font-size: 17px; font-weight: 700; color: #f3f7fc; }
QLabel[role="error"] { color: #fda4af; }
QPushButton { background: #25384f; border: 1px solid #415a75;
              border-radius: 8px; padding: 8px 12px; font-weight: 600; }
QPushButton:hover:!disabled { background: #304a66; }
QPushButton:pressed { background: #1b2c40; }
QPushButton:disabled { color: #7b8da4; background: #1b2a3c; border-color: #2e4055; }
QPushButton[role="primary"] { background: #3b82f6; color: #081526; border-color: #60a5fa; }
QPushButton[role="primary"]:hover:!disabled { background: #60a5fa; }
QPushButton[role="primary"]:disabled { background: #1b2a3c; color: #7b8da4; border-color: #2e4055; }
QLineEdit, QPlainTextEdit { background: #101b2b; border: 1px solid #3b526c;
                           border-radius: 7px; padding: 5px; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: #60a5fa; }
QTableWidget { background: #101b2b; alternate-background-color: #17263a;
               border: 1px solid #30465f; border-radius: 7px; gridline-color: #30465f;
               selection-background-color: #275180; }
QHeaderView::section { background: #22344b; color: #d8e4f2; border: 0;
                       border-bottom: 1px solid #415a75; padding: 6px; }
QProgressBar { background: #203047; border: 0; border-radius: 3px; max-height: 6px; }
QProgressBar::chunk { background: #34d399; border-radius: 3px; }
QScrollArea { border: 0; }
QScrollBar:vertical { background: #142235; width: 11px; }
QScrollBar::handle:vertical { background: #526981; border-radius: 5px; min-height: 25px; }
QSplitter::handle { background: #0b1421; width: 12px; }
"""


def interval_milliseconds(text: str) -> int:
    """Converte segundos decimais em atraso positivo aceito por QTimer."""

    try:
        seconds = float(text.replace(",", "."))
    except ValueError:
        raise ValueError("informe um intervalo positivo em segundos") from None
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("informe um intervalo finito maior que zero")
    max_delay = 2_147_483_647
    if seconds >= max_delay / 1000:
        return max_delay
    return max(1, int(seconds * 1000))


def _label(text: str = "", role: Optional[str] = None, wrap: bool = False) -> QLabel:
    """Cria rótulos de texto simples; comandos do roteiro nunca viram HTML."""

    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)
    if role is not None:
        label.setProperty("role", role)
    return label


def _card() -> QFrame:
    card = QFrame()
    card.setProperty("role", "card")
    return card


class VisualWindow(QMainWindow):
    """Apresenta o Player sem reproduzir regras de alocação na interface."""

    def __init__(self) -> None:
        super().__init__()
        self.player = Player()
        self._playing = False
        self._path: Optional[Path] = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._tick)
        self.setWindowTitle("Simulador de alocação de memória")
        self.resize(1180, 780)
        self.setMinimumSize(720, 520)

        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(14, 12, 14, 12)
        outer_layout.setSpacing(10)
        self.setCentralWidget(outer)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)
        scroll.setWidget(content)
        outer_layout.addWidget(scroll, 1)

        self._build_header(content_layout)
        self._build_progress(content_layout)
        self._build_statistics(content_layout)
        self._build_workspace(content_layout)
        self._build_controls(outer_layout)
        self.refresh()

    def _build_header(self, layout: QVBoxLayout) -> None:
        header = _card()
        row = QHBoxLayout(header)
        row.setContentsMargins(16, 12, 16, 12)
        copy = QVBoxLayout()
        copy.addWidget(_label("Simulador de memória", "title"))
        self.guide_text = _label("", "muted", wrap=True)
        copy.addWidget(self.guide_text)
        self.path_text = _label("Nenhum roteiro carregado", "muted", wrap=True)
        copy.addWidget(self.path_text)
        row.addLayout(copy, 1)
        self.open_button = QPushButton("Abrir roteiro")
        self.open_button.setToolTip("Escolher um arquivo .cmd ou .txt")
        self.open_button.clicked.connect(self.choose_file)
        row.addWidget(self.open_button)
        layout.addWidget(header)

    def _build_progress(self, layout: QVBoxLayout) -> None:
        bar = _card()
        box = QVBoxLayout(bar)
        box.setContentsMargins(16, 9, 16, 9)
        row = QHBoxLayout()
        self.step_text = _label("", "heading")
        row.addWidget(self.step_text)
        row.addStretch(1)
        self.next_text = _label("", "muted", wrap=True)
        row.addWidget(self.next_text)
        box.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        layout.addWidget(bar)

    def _build_statistics(self, layout: QVBoxLayout) -> None:
        card = _card()
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 10, 16, 10)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(7)
        self.stats_values = {}
        metrics = (
            ("total", "Total"), ("occupied", "Ocupado"), ("free", "Livre"),
            ("holes", "Buracos"), ("largest", "Maior buraco"), ("usage", "Uso efetivo"),
        )
        for index, (key, title) in enumerate(metrics):
            cell = QVBoxLayout()
            cell.setSpacing(0)
            cell.addWidget(_label(title, "muted"))
            value = _label("—", "metric")
            cell.addWidget(value)
            grid.addLayout(cell, index // 3, index % 3)
            self.stats_values[key] = value
        layout.addWidget(card)

    def _build_workspace(self, layout: QVBoxLayout) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        # A lista e o rastreio possuem rolagem própria; limitar a área central
        # mantém a explicação do passo visível em monitores de altura comum.

        map_card = _card()
        map_card.setMaximumHeight(380)
        map_box = QVBoxLayout(map_card)
        map_box.setContentsMargins(14, 10, 14, 10)
        map_box.addWidget(_label("Mapa completo da memória", "heading"))
        self.cursor_text = _label("Ponteiro Next Fit: —", "muted")
        map_box.addWidget(self.cursor_text)
        self.canvas = MemoryCanvas()
        self.canvas.block_selected.connect(self._select_row)
        map_box.addWidget(self.canvas, 1)
        legend = _label(
            "Livre: textura cinza  ·  Ocupado: cor por ID  ·  "
            "Amarelo tracejado: buraco examinado/unido\n"
            "Verde: alocação  ·  Rosa: liberação  ·  Roxo: movimento  ·  "
            "Branco: seleção", "muted", wrap=True
        )
        map_box.addWidget(legend)
        splitter.addWidget(map_card)

        list_card = _card()
        list_card.setMinimumWidth(245)
        list_box = QVBoxLayout(list_card)
        list_box.setContentsMargins(12, 10, 12, 10)
        list_box.addWidget(_label("Blocos e buracos", "heading"))
        list_box.addWidget(_label("Clique em uma linha ou no mapa para inspecionar.", "muted", True))
        self.blocks = QTableWidget(0, 3)
        self.blocks.setMinimumHeight(80)
        self.blocks.setHorizontalHeaderLabels(("Bloco", "Início", "Tamanho"))
        self.blocks.verticalHeader().setVisible(False)
        self.blocks.setAlternatingRowColors(True)
        self.blocks.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.blocks.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.blocks.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.blocks.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.blocks.itemSelectionChanged.connect(self._select_from_list)
        list_box.addWidget(self.blocks, 1)
        self.selected_text = _label("Nenhum bloco selecionado.", "muted", wrap=True)
        list_box.addWidget(self.selected_text)
        right_side = QWidget()
        right_side.setMaximumHeight(380)
        right_box = QVBoxLayout(right_side)
        right_box.setContentsMargins(0, 0, 0, 0)
        right_box.setSpacing(10)
        right_box.addWidget(list_card, 5)
        self._build_trace(right_box)
        splitter.addWidget(right_side)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setMinimumHeight(320)
        splitter.setMaximumHeight(380)
        layout.addWidget(splitter, 1)

    def _build_trace(self, layout: QVBoxLayout) -> None:
        card = _card()
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 10, 16, 10)
        box.addWidget(_label("O que aconteceu neste passo", "heading"))
        self.command_text = _label("")
        box.addWidget(self.command_text)
        self.message_text = _label("", wrap=True)
        box.addWidget(self.message_text)
        self.details_text = QPlainTextEdit()
        self.details_text.setReadOnly(True)
        self.details_text.setMinimumHeight(68)
        self.details_text.setMaximumHeight(112)
        box.addWidget(self.details_text)
        layout.addWidget(card, 2)

    def _build_controls(self, layout: QVBoxLayout) -> None:
        card = _card()
        self.controls_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, card)
        self.controls_layout.setContentsMargins(12, 8, 12, 8)
        self.controls_layout.setSpacing(7)
        manual = QHBoxLayout()
        manual.setSpacing(7)
        self.back_button = QPushButton("Passo anterior")
        self.back_button.clicked.connect(self.back)
        manual.addWidget(self.back_button)
        self.advance_button = QPushButton("Próximo passo")
        self.advance_button.setProperty("role", "primary")
        self.advance_button.clicked.connect(self.advance)
        manual.addWidget(self.advance_button)
        self.restart_button = QPushButton("Reiniciar roteiro")
        self.restart_button.clicked.connect(self.restart)
        manual.addWidget(self.restart_button)
        playback = QHBoxLayout()
        playback.setSpacing(7)
        playback.addWidget(_label("Intervalo (s)", "muted"))
        self.interval_text = QLineEdit("0,5")
        self.interval_text.setFixedWidth(65)
        self.interval_text.setAccessibleName("Intervalo de reprodução em segundos")
        playback.addWidget(self.interval_text)
        self.play_button = QPushButton("Reproduzir")
        self.play_button.clicked.connect(self.play)
        playback.addWidget(self.play_button)
        self.pause_button = QPushButton("Pausar")
        self.pause_button.clicked.connect(self.pause)
        playback.addWidget(self.pause_button)
        self.controls_layout.addLayout(manual)
        self.controls_layout.addStretch(1)
        self.controls_layout.addLayout(playback)
        layout.addWidget(card)

    def resizeEvent(self, event) -> None:
        """Distribui navegação e reprodução em duas linhas quando necessário."""

        self.controls_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if self.width() < 900
            else QBoxLayout.Direction.LeftToRight
        )
        super().resizeEvent(event)

    def refresh(self) -> None:
        """Atualiza a tela inteira a partir do passo e do snapshot do Player."""

        index = self.player.step_index
        total = self.player.total_steps
        self.step_text.setText(self.player.status_text)
        self.progress.setMaximum(max(total, 1))
        self.progress.setValue(index)
        if self._path is None and total == 0:
            guide = "1. Abra um roteiro  ·  2. Avance ou reproduza  ·  3. Explore o mapa e as mudanças."
        elif index == 0:
            guide = "Roteiro pronto. Execute o primeiro comando para inicializar a memória."
        elif index == total:
            guide = "Roteiro concluído. Volte para rever um passo ou reinicie a execução."
        else:
            guide = "Avance um comando por vez e acompanhe as alterações destacadas no mapa."
        self.guide_text.setText(guide)
        if index < total:
            self.next_text.setText("Próximo: {}".format(self.player.commands[index].source.strip()))
        elif total:
            self.next_text.setText("Fim do roteiro")
        else:
            self.next_text.setText("Nenhum comando disponível")

        result = self.player.current_result
        command = self.player.current_command
        self.command_text.setText(
            "Comando executado: {}".format(command.source.strip()) if command else
            "Comando executado: —"
        )
        if result is not None:
            message = result.message
        elif total:
            message = "Ainda não há alterações. Clique em Próximo passo ou Reproduzir."
        else:
            message = "Escolha um roteiro para começar."
        self.message_text.setText(message)
        self.message_text.setProperty("role", "error" if result and not result.success else "")
        self.message_text.style().unpolish(self.message_text)
        self.message_text.style().polish(self.message_text)
        self.details_text.setPlainText(describe_step(result))

        state = self.player.state
        self.canvas.set_snapshot(state, result.operation if result is not None else None)
        self.blocks.blockSignals(True)
        self.blocks.setRowCount(0)
        self.selected_text.setText("Nenhum bloco selecionado.")
        if state is None:
            self.cursor_text.setText("Ponteiro Next Fit: —")
            for value in self.stats_values.values():
                value.setText("—")
        else:
            self.cursor_text.setText("Ponteiro Next Fit: @{}".format(state.next_fit_cursor))
            metrics = self.player.statistics
            values = {
                "total": "{} B".format(metrics.total_size),
                "occupied": "{} B".format(metrics.occupied),
                "free": "{} B".format(metrics.free),
                "holes": str(metrics.hole_count),
                "largest": "{} B".format(metrics.largest_hole),
                "usage": "{:.2f}%".format(metrics.usage_percent),
            }
            for key, value in values.items():
                self.stats_values[key].setText(value)
            self.blocks.setRowCount(len(state.blocks))
            for row, block in enumerate(state.blocks):
                name = "Livre" if block.id is None else "ID {}".format(block.id)
                cells = (name, "@{}".format(block.start), "{} B".format(block.size))
                for column, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if column == 0 and block.id is not None:
                        item.setForeground(QColor(color_for_id(block.id)))
                    self.blocks.setItem(row, column, item)
        self.blocks.blockSignals(False)
        self.back_button.setEnabled(index > 0)
        self.advance_button.setEnabled(index < total)
        self.restart_button.setEnabled(index > 0)
        self._refresh_playback_buttons()

    def _select_row(self, index: int) -> None:
        """Seleção no mapa conduz à mesma linha da lista de blocos."""

        self.blocks.selectRow(index)
        self.blocks.scrollToItem(self.blocks.item(index, 0))

    def _select_from_list(self) -> None:
        """Seleção na lista destaca o intervalo proporcional do mapa."""

        row = self.blocks.currentRow()
        state = self.player.state
        if state is None or not 0 <= row < len(state.blocks):
            self.canvas.select_block(None)
            self.selected_text.setText("Nenhum bloco selecionado.")
            return
        block = state.blocks[row]
        self.canvas.select_block(row)
        name = "Buraco livre" if block.id is None else "Bloco ID {}".format(block.id)
        self.selected_text.setText(
            "{} · @{} a @{} · {} bytes".format(name, block.start, block.end, block.size)
        )

    def _refresh_playback_buttons(self) -> None:
        can_advance = self.player.step_index < self.player.total_steps
        self.play_button.setEnabled(can_advance and not self._playing)
        self.pause_button.setEnabled(self._playing)

    def _show_error(self, title: str, message: str) -> None:
        """Mantém o erro visível no painel após fechar o diálogo."""

        self.message_text.setText(message)
        self.message_text.setProperty("role", "error")
        self.message_text.style().unpolish(self.message_text)
        self.message_text.style().polish(self.message_text)
        QMessageBox.critical(self, title, message)

    def _tick(self) -> None:
        """Avança uma vez e agenda novamente somente se restarem comandos."""

        if not self._playing:
            return
        self.player.advance()
        if self.player.step_index >= self.player.total_steps:
            self._playing = False
        else:
            self._timer.start(self._timer.interval())
        self.refresh()

    def play(self) -> None:
        """Inicia um temporizador único após validar o intervalo decimal."""

        if self._playing or self.player.step_index >= self.player.total_steps:
            return
        try:
            delay = interval_milliseconds(self.interval_text.text())
        except ValueError as error:
            message = "Erro no intervalo: {}".format(error)
            self._show_error("Intervalo inválido", message)
            return
        self._playing = True
        self._timer.start(delay)
        self._refresh_playback_buttons()

    def pause(self) -> None:
        """Interrompe a reprodução antes do próximo comando."""

        self._playing = False
        self._timer.stop()
        self._refresh_playback_buttons()

    def advance(self) -> None:
        """Executa exatamente um comando do roteiro."""

        self.pause()
        self.player.advance()
        self.refresh()

    def back(self) -> None:
        """Restaura o snapshot anterior, inclusive IDs e ponteiro."""

        self.pause()
        self.player.back()
        self.refresh()

    def restart(self) -> None:
        """Volta ao passo zero, anterior ao primeiro init."""

        self.pause()
        self.player.restart()
        self.refresh()

    def choose_file(self) -> None:
        """Abre o seletor; cancelar mantém o roteiro e o passo atuais."""

        self.pause()
        chosen, _filter = QFileDialog.getOpenFileName(
            self, "Abrir roteiro", "", "Roteiros (*.cmd *.txt);;Todos os arquivos (*)"
        )
        if chosen:
            self.load_path(Path(chosen))

    def load_path(self, path: Path) -> bool:
        """Valida antes de trocar o roteiro; falha preserva a execução atual."""

        self.pause()
        try:
            self.player.load_file(path)
        except (OSError, UnicodeError, CommandSyntaxError) as error:
            message = "Não foi possível carregar {}: {}".format(path, error)
            self._show_error("Erro no roteiro", message)
            return False
        self._path = path
        self.path_text.setText(str(path))
        self.path_text.setToolTip(str(path))
        self.refresh()
        return True

    def closeEvent(self, event) -> None:
        """Cancela o temporizador antes da destruição dos widgets."""

        self.pause()
        super().closeEvent(event)


def run_visual(initial_path: Optional[Path] = None) -> int:
    """Inicia a janela Qt; sem caminho, exibe o fluxo inicial de orientação."""

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = VisualWindow()
    if initial_path is not None:
        window.load_path(initial_path)
    window.show()
    return app.exec()
