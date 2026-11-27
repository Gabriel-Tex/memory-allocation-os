"""Janela Tkinter para inspecionar um roteiro e seus snapshots passo a passo."""

import math
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from ..application.commands import CommandSyntaxError
from .memory_canvas import draw_memory
from .step_view import describe_step
from ..application.player import Player


def interval_milliseconds(text: str) -> int:
    """Converte segundos decimais em atraso positivo aceito por ``Tk.after``."""

    try:
        seconds = float(text.replace(',', '.'))
    except ValueError:
        raise ValueError("informe um intervalo positivo em segundos") from None
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("informe um intervalo finito maior que zero")
    # Tcl usa um inteiro para o atraso. Limitar valores muito grandes evita
    # estouro no agendador sem rejeitar um número finito e positivo.
    max_delay = 2_147_483_647
    if seconds >= max_delay / 1000:
        return max_delay
    return max(1, int(seconds * 1000))


class VisualWindow:
    """Apresenta o estado do Player sem recalcular decisões do simulador."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.player = Player()
        self._playing = False
        self._after_id: Optional[str] = None
        self._interval_ms = 0
        root.title("Simulador de alocação de memória")
        root.geometry("1040x640")
        root.minsize(720, 520)
        root.protocol("WM_DELETE_WINDOW", self.close)

        self.path_text = tk.StringVar(value="Nenhum roteiro carregado")
        self.step_text = tk.StringVar(value=self.player.status_text)
        self.command_text = tk.StringVar(value="Comando: —")
        self.message_text = tk.StringVar(value="Escolha um roteiro para começar.")
        self.details_text = tk.StringVar(value="Nenhuma alteração neste passo.")
        self.cursor_text = tk.StringVar(value="Ponteiro Next Fit: —")
        self.stats_text = tk.StringVar(value="Memória não inicializada")
        self.interval_text = tk.StringVar(value="0,5")

        container = ttk.Frame(root, padding=12)
        container.pack(fill="both", expand=True)
        header = ttk.Frame(container)
        header.pack(fill="x")
        ttk.Button(header, text="Abrir roteiro…", command=self.choose_file).pack(side="left")
        ttk.Label(header, textvariable=self.path_text, anchor="w").pack(
            side="left", fill="x", expand=True, padx=(12, 0)
        )

        controls = ttk.Frame(container)
        controls.pack(fill="x", pady=(12, 8))
        self.back_button = ttk.Button(controls, text="Voltar", command=self.back)
        self.back_button.pack(side="left")
        self.advance_button = ttk.Button(controls, text="Avançar", command=self.advance)
        self.advance_button.pack(side="left", padx=6)
        self.restart_button = ttk.Button(controls, text="Reiniciar", command=self.restart)
        self.restart_button.pack(side="left")
        ttk.Label(controls, textvariable=self.step_text).pack(side="right")

        playback = ttk.Frame(container)
        playback.pack(fill="x", pady=(0, 8))
        ttk.Label(playback, text="Intervalo (s):").pack(side="left")
        ttk.Entry(playback, textvariable=self.interval_text, width=8).pack(side="left", padx=(6, 10))
        self.play_button = ttk.Button(playback, text="Reproduzir", command=self.play)
        self.play_button.pack(side="left")
        self.pause_button = ttk.Button(playback, text="Pausar", command=self.pause)
        self.pause_button.pack(side="left", padx=6)

        middle = ttk.Panedwindow(container, orient="horizontal")
        middle.pack(fill="both", expand=True)
        map_frame = ttk.LabelFrame(middle, text="Mapa completo da memória", padding=4)
        list_frame = ttk.LabelFrame(middle, text="Blocos e buracos", padding=4)
        middle.add(map_frame, weight=3)
        middle.add(list_frame, weight=2)

        self.canvas = tk.Canvas(map_frame, background="white", highlightthickness=0,
                                height=190)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self.redraw_map())

        self.blocks = ttk.Treeview(list_frame, columns=("tipo", "inicio", "tamanho"),
                                   show="headings", selectmode="none", height=8)
        for column, title, width in (
            ("tipo", "Bloco", 110), ("inicio", "Início", 70), ("tamanho", "Tamanho", 80)
        ):
            self.blocks.heading(column, text=title)
            self.blocks.column(column, width=width, minwidth=55, anchor="center")
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.blocks.yview)
        self.blocks.configure(yscrollcommand=scroll.set)
        self.blocks.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        ttk.Label(container, textvariable=self.command_text, anchor="w").pack(
            fill="x", pady=(10, 2)
        )
        ttk.Label(container, textvariable=self.message_text, anchor="w",
                  wraplength=900).pack(fill="x", pady=(0, 4))
        ttk.Label(container, textvariable=self.details_text, anchor="w",
                  justify="left", wraplength=900).pack(fill="x", pady=(0, 4))
        ttk.Label(container, textvariable=self.cursor_text, anchor="w").pack(fill="x", pady=(0, 8))
        ttk.Label(container, textvariable=self.stats_text, justify="left",
                  anchor="w").pack(fill="x")
        self.refresh()

    def redraw_map(self) -> None:
        """Refaz o desenho proporcional após mudança de estado ou tamanho."""

        result = self.player.current_result
        draw_memory(self.canvas, self.player.state,
                    result.operation if result is not None else None)

    def refresh(self) -> None:
        """Atualiza todos os painéis a partir do snapshot e do passo atuais."""

        self.step_text.set(self.player.status_text)
        command = self.player.current_command
        self.command_text.set("Comando: {}".format(command.source.strip() if command else "—"))
        result = self.player.current_result
        self.message_text.set(result.message if result else "Escolha um roteiro ou avance um passo.")
        self.details_text.set(describe_step(result))

        children = self.blocks.get_children()
        if children:
            self.blocks.delete(*children)
        state = self.player.state
        if state is None:
            self.stats_text.set("Memória não inicializada")
            self.cursor_text.set("Ponteiro Next Fit: —")
        else:
            self.cursor_text.set("Ponteiro Next Fit: @{}".format(state.next_fit_cursor))
            for block in state.blocks:
                label = "Livre" if block.id is None else "ID {}".format(block.id)
                self.blocks.insert("", "end", values=(label, "@{}".format(block.start),
                                                       "{} B".format(block.size)))
            metrics = self.player.statistics
            self.stats_text.set(
                "Total: {} bytes    Ocupado: {} bytes    Livre: {} bytes\n"
                "Buracos: {}    Maior buraco: {} bytes    Uso efetivo: {:.2f}%".format(
                    metrics.total_size, metrics.occupied, metrics.free,
                    metrics.hole_count, metrics.largest_hole, metrics.usage_percent,
                )
            )
        self.back_button.configure(state="normal" if self.player.step_index else "disabled")
        self.advance_button.configure(
            state="normal" if self.player.step_index < self.player.total_steps else "disabled"
        )
        self.restart_button.configure(state="normal" if self.player.step_index else "disabled")
        self._refresh_playback_buttons()
        self.redraw_map()

    def _refresh_playback_buttons(self) -> None:
        """Reflete execução e fim do roteiro sem alterar o estado do Player."""

        can_advance = self.player.step_index < self.player.total_steps
        self.play_button.configure(state="normal" if can_advance and not self._playing else "disabled")
        self.pause_button.configure(state="normal" if self._playing else "disabled")

    def _schedule_next(self) -> None:
        """Mantém exatamente um callback pendente para a reprodução."""

        self._after_id = self.root.after(self._interval_ms, self._tick)

    def _tick(self) -> None:
        """Executa um passo no laço Tk e agenda o próximo somente se houver."""

        self._after_id = None
        if not self._playing:
            return
        self.player.advance()
        if self.player.step_index >= self.player.total_steps:
            self._playing = False
        else:
            self._schedule_next()
        self.refresh()

    def play(self) -> None:
        """Inicia a reprodução com o intervalo informado, sem duplicar callbacks."""

        if self._playing or self.player.step_index >= self.player.total_steps:
            return
        try:
            self._interval_ms = interval_milliseconds(self.interval_text.get())
        except ValueError as error:
            message = "Erro no intervalo: {}".format(error)
            self.message_text.set(message)
            messagebox.showerror("Intervalo inválido", message, parent=self.root)
            return
        self._playing = True
        self._schedule_next()
        self._refresh_playback_buttons()

    def pause(self) -> None:
        """Cancela o próximo avanço, preservando o passo atual."""

        self._playing = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self._refresh_playback_buttons()

    def advance(self) -> None:
        """Avança o Player e redesenha o estado observável."""

        self.pause()
        self.player.advance()
        self.refresh()

    def back(self) -> None:
        """Volta um passo e redesenha o snapshot restaurado."""

        self.pause()
        self.player.back()
        self.refresh()

    def restart(self) -> None:
        """Retorna ao passo zero, antes de qualquer ``init``."""

        self.pause()
        self.player.restart()
        self.refresh()

    def choose_file(self) -> None:
        """Pede um arquivo; cancelar deixa o roteiro atual intacto."""

        self.pause()
        chosen = filedialog.askopenfilename(
            parent=self.root, title="Escolher roteiro",
            filetypes=(("Roteiros", "*.cmd *.txt"), ("Todos os arquivos", "*")),
        )
        if chosen:
            self.load_path(Path(chosen))

    def load_path(self, path: Path) -> bool:
        """Carrega arquivo e informa erros sem substituir o roteiro anterior."""

        self.pause()
        try:
            self.player.load_file(path)
        except (OSError, UnicodeError, CommandSyntaxError) as error:
            message = "Não foi possível carregar {}: {}".format(path, error)
            self.message_text.set(message)
            messagebox.showerror("Erro no roteiro", message, parent=self.root)
            return False
        self.path_text.set(str(path))
        self.refresh()
        return True

    def close(self) -> None:
        """Encerra a janela sem deixar callback agendado para widgets destruídos."""

        self.pause()
        self.root.destroy()


def run_visual(initial_path: Optional[Path] = None) -> int:
    """Abre a janela e solicita um roteiro quando nenhum caminho foi dado."""

    root = tk.Tk()
    window = VisualWindow(root)
    if initial_path is None:
        root.after_idle(window.choose_file)
    else:
        window.load_path(initial_path)
    root.mainloop()
    return 0
