"""Janela Tkinter para inspecionar um roteiro e seus snapshots passo a passo."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from ..application.commands import CommandSyntaxError
from .memory_canvas import draw_memory
from .step_view import describe_step
from ..application.player import Player


class VisualWindow:
    """Apresenta o estado do Player sem recalcular decisões do simulador."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.player = Player()
        root.title("Simulador de alocação de memória")
        root.geometry("1040x640")
        root.minsize(720, 520)

        self.path_text = tk.StringVar(value="Nenhum roteiro carregado")
        self.step_text = tk.StringVar(value=self.player.status_text)
        self.command_text = tk.StringVar(value="Comando: —")
        self.message_text = tk.StringVar(value="Escolha um roteiro para começar.")
        self.details_text = tk.StringVar(value="Nenhuma alteração neste passo.")
        self.cursor_text = tk.StringVar(value="Ponteiro Next Fit: —")
        self.stats_text = tk.StringVar(value="Memória não inicializada")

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

        middle = ttk.Panedwindow(container, orient="horizontal")
        middle.pack(fill="both", expand=True)
        map_frame = ttk.LabelFrame(middle, text="Mapa completo da memória", padding=4)
        list_frame = ttk.LabelFrame(middle, text="Blocos e buracos", padding=4)
        middle.add(map_frame, weight=3)
        middle.add(list_frame, weight=2)

        self.canvas = tk.Canvas(map_frame, background="white", highlightthickness=0,
                                height=260)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self.redraw_map())

        self.blocks = ttk.Treeview(list_frame, columns=("tipo", "inicio", "tamanho"),
                                   show="headings", selectmode="none")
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
        self.redraw_map()

    def advance(self) -> None:
        """Avança o Player e redesenha o estado observável."""

        self.player.advance()
        self.refresh()

    def back(self) -> None:
        """Volta um passo e redesenha o snapshot restaurado."""

        self.player.back()
        self.refresh()

    def restart(self) -> None:
        """Retorna ao passo zero, antes de qualquer ``init``."""

        self.player.restart()
        self.refresh()

    def choose_file(self) -> None:
        """Pede um arquivo; cancelar deixa o roteiro atual intacto."""

        chosen = filedialog.askopenfilename(
            parent=self.root, title="Escolher roteiro",
            filetypes=(("Roteiros", "*.cmd *.txt"), ("Todos os arquivos", "*")),
        )
        if chosen:
            self.load_path(Path(chosen))

    def load_path(self, path: Path) -> bool:
        """Carrega arquivo e informa erros sem substituir o roteiro anterior."""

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
