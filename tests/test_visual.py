"""Verificações sem display do desenho e da ligação da janela ao Player."""

import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from memory_simulator import Block, MemoryState, Player
from memory_simulator.presentation.memory_canvas import color_for_id, draw_memory


class RecordingCanvas:
    """Registra os comandos de desenho sem depender de Tk ou servidor gráfico."""

    def __init__(self, width=1000, height=280):
        self.width = width
        self.height = height
        self.rectangles = []
        self.texts = []
        self.lines = []
        self.cleared = False

    def winfo_width(self):
        return self.width

    def winfo_height(self):
        return self.height

    def delete(self, _tag):
        self.cleared = True
        self.rectangles.clear()
        self.texts.clear()
        self.lines.clear()

    def create_rectangle(self, x0, y0, x1, y1, **options):
        self.rectangles.append((x0, y0, x1, y1, options))

    def create_text(self, x, y, **options):
        self.texts.append((x, y, options))

    def create_line(self, *coordinates, **options):
        self.lines.append((coordinates, options))


class CanvasTests(unittest.TestCase):
    def test_full_proportional_map_ruler_colors_and_placeholder(self):
        canvas = RecordingCanvas()
        draw_memory(canvas, None)
        self.assertTrue(canvas.cleared)
        self.assertIn("Memória não inicializada", [item[2]["text"] for item in canvas.texts])

        state = MemoryState(128, (Block(0, 32, 1), Block(32, 32), Block(64, 64, 2)), 3, 0)
        draw_memory(canvas, state)
        self.assertEqual(len(canvas.rectangles), 3)
        self.assertEqual(canvas.rectangles[0][0], 38)
        self.assertEqual(canvas.rectangles[0][2], canvas.rectangles[1][0])
        self.assertEqual(canvas.rectangles[1][2], canvas.rectangles[2][0])
        self.assertEqual(canvas.rectangles[-1][2], 976)
        self.assertEqual(canvas.rectangles[0][2] - canvas.rectangles[0][0],
                         canvas.rectangles[1][2] - canvas.rectangles[1][0])
        self.assertEqual(canvas.rectangles[2][2] - canvas.rectangles[2][0],
                         2 * (canvas.rectangles[0][2] - canvas.rectangles[0][0]))
        labels = [item[2]["text"] for item in canvas.texts]
        self.assertIn("0", labels)
        self.assertIn("128", labels)
        self.assertTrue(any("ID 1" in label for label in labels))
        self.assertTrue(any("ID 2" in label for label in labels))
        self.assertTrue(any("Livre" in label for label in labels))
        self.assertEqual(canvas.rectangles[0][4]["fill"], color_for_id(1))
        self.assertEqual(canvas.rectangles[2][4]["fill"], color_for_id(2))
        self.assertNotEqual(color_for_id(1), color_for_id(2))
        self.assertEqual(color_for_id(1), color_for_id(1))

    def test_narrow_blocks_do_not_expand_beyond_canvas(self):
        canvas = RecordingCanvas(width=360)
        blocks = tuple(Block(index * 10, 10, index + 1) for index in range(100))
        state = MemoryState(1000, blocks, 101, 0)
        draw_memory(canvas, state)
        self.assertEqual(len(canvas.rectangles), 100)
        self.assertEqual(canvas.rectangles[-1][2], 336)
        self.assertIn("1000", [item[2]["text"] for item in canvas.texts])


class FakeVariable:
    def __init__(self, value=None):
        self.value = value

    def set(self, value):
        self.value = value

    def get(self):
        return self.value


class FakeButton:
    def __init__(self):
        self.state = None

    def configure(self, **options):
        self.state = options["state"]


class FakeTree:
    def __init__(self):
        self.rows = []

    def get_children(self):
        return tuple(range(len(self.rows)))

    def delete(self, *children):
        self.rows.clear()

    def insert(self, _parent, _index, values):
        self.rows.append(values)


class FakeRoot:
    """Agenda callbacks para disparo explícito, sem relógio nem laço Tk."""

    def __init__(self):
        self.pending = {}
        self.delays = []
        self.cancelled = []
        self.destroyed = False
        self.next_id = 1

    def after(self, delay, callback):
        identifier = "after#{}".format(self.next_id)
        self.next_id += 1
        self.pending[identifier] = callback
        self.delays.append(delay)
        return identifier

    def after_cancel(self, identifier):
        self.cancelled.append(identifier)
        self.pending.pop(identifier)

    def fire(self):
        identifier, callback = next(iter(self.pending.items()))
        del self.pending[identifier]
        callback()

    def destroy(self):
        self.destroyed = True


class WindowLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A máquina de testes não tem Tkinter; a lógica da janela usa apenas
        # atributos de widgets substituídos por objetos que registram valores.
        fake_tk = types.ModuleType("tkinter")
        fake_tk.Tk = object
        fake_tk.filedialog = types.SimpleNamespace(askopenfilename=lambda **_options: "")
        cls.errors = []
        fake_tk.messagebox = types.SimpleNamespace(
            showerror=lambda *args, **_options: cls.errors.append(args)
        )
        fake_tk.ttk = types.SimpleNamespace()
        cls.module_patch = patch.dict(sys.modules, {"tkinter": fake_tk})
        cls.module_patch.start()
        cls.visual = importlib.import_module("memory_simulator.presentation.visual")

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("memory_simulator.presentation.visual", None)
        cls.module_patch.stop()

    def make_window(self):
        window = self.visual.VisualWindow.__new__(self.visual.VisualWindow)
        window.root = FakeRoot()
        window.player = Player()
        window._playing = False
        window._after_id = None
        window._interval_ms = 0
        window.path_text = FakeVariable()
        window.step_text = FakeVariable()
        window.command_text = FakeVariable()
        window.message_text = FakeVariable()
        window.details_text = FakeVariable()
        window.cursor_text = FakeVariable()
        window.stats_text = FakeVariable()
        window.interval_text = FakeVariable("0,5")
        window.canvas = RecordingCanvas()
        window.blocks = FakeTree()
        window.back_button = FakeButton()
        window.advance_button = FakeButton()
        window.restart_button = FakeButton()
        window.play_button = FakeButton()
        window.pause_button = FakeButton()
        return window

    def test_decimal_interval_validation_and_minimum_delay(self):
        convert = self.visual.interval_milliseconds
        self.assertEqual(convert("0,5"), 500)
        self.assertEqual(convert("0.5"), 500)
        self.assertEqual(convert("0,000001"), 1)
        self.assertEqual(convert("1e308"), 2_147_483_647)
        for invalid in ("", "abc", "0", "-0,5", "inf", "-inf", "nan"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                convert(invalid)

    def test_play_pause_and_end_use_one_callback_per_step(self):
        window = self.make_window()
        window.player.load_script("init 16\nalloc 4 next\nalloc 4 next\n")
        window.refresh()
        self.assertEqual(window.play_button.state, "normal")
        self.assertEqual(window.pause_button.state, "disabled")
        window.play()
        self.assertEqual(window.root.delays, [500])
        self.assertEqual(len(window.root.pending), 1)
        self.assertEqual(window.play_button.state, "disabled")
        self.assertEqual(window.pause_button.state, "normal")
        window.play()
        self.assertEqual(len(window.root.pending), 1)

        window.root.fire()
        self.assertEqual(window.step_text.value, "Passo 1 de 3")
        self.assertEqual(window.root.delays, [500, 500])
        window.pause()
        self.assertEqual(window.step_text.value, "Passo 1 de 3")
        self.assertFalse(window.root.pending)
        self.assertEqual(window.pause_button.state, "disabled")
        window.interval_text.set("0.5")
        window.play()
        window.root.fire()
        self.assertEqual(window.player.state.next_fit_cursor, 4)
        window.root.fire()
        self.assertEqual(window.step_text.value, "Passo 3 de 3")
        self.assertEqual(window.player.state.next_fit_cursor, 8)
        self.assertFalse(window.root.pending)
        self.assertFalse(window._playing)
        self.assertEqual(window.play_button.state, "disabled")
        self.assertEqual(window.pause_button.state, "disabled")

    def test_invalid_interval_does_not_start_or_advance(self):
        window = self.make_window()
        window.player.load_script("init 8\n")
        window.refresh()
        self.errors.clear()
        for invalid in ("texto", "0", "-1", "inf", "nan"):
            window.interval_text.set(invalid)
            window.play()
            self.assertEqual(window.player.step_index, 0)
            self.assertFalse(window.root.pending)
            self.assertFalse(window._playing)
            self.assertIn("Erro no intervalo", window.message_text.value)
        self.assertEqual(len(self.errors), 5)

    def test_manual_actions_file_change_and_close_cancel_pending_tick(self):
        window = self.make_window()
        window.player.load_script("init 16\nalloc 8 next\nalloc 4 next\n")
        window.refresh()
        window.play()
        window.advance()
        self.assertFalse(window.root.pending)
        self.assertEqual(window.player.step_index, 1)
        window.play()
        window.root.fire()
        self.assertEqual(window.player.state.next_fit_cursor, 8)
        window.back()
        self.assertFalse(window.root.pending)
        self.assertEqual(window.player.step_index, 1)
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: @0")
        window.play()
        window.restart()
        self.assertFalse(window.root.pending)
        self.assertEqual(window.step_text.value, "Passo 0 de 3")

        with tempfile.TemporaryDirectory() as directory:
            valid = Path(directory) / "valid.cmd"
            valid.write_text("init 6\nalloc 2 first\n", encoding="utf-8")
            window.play()
            self.assertTrue(window.load_path(valid))
            invalid = Path(directory) / "invalid.cmd"
            invalid.write_text("init 6\nalloc 1 inválido\n", encoding="utf-8")
            window.play()
            self.assertFalse(window.load_path(invalid))
        self.assertFalse(window.root.pending)
        self.assertEqual(window.step_text.value, "Passo 0 de 2")
        self.assertIsNone(window.player.state)
        self.assertEqual(window.details_text.value, "Nenhuma alteração neste passo.")

        window.play()
        with patch.object(self.visual.filedialog, "askopenfilename", return_value=""):
            window.choose_file()
        self.assertFalse(window.root.pending)
        self.assertEqual(window.step_text.value, "Passo 0 de 2")
        window.play()
        window.close()
        self.assertFalse(window.root.pending)
        self.assertTrue(window.root.destroyed)

    def test_empty_roteiro_cannot_schedule_playback(self):
        window = self.make_window()
        window.refresh()
        self.assertEqual(window.play_button.state, "disabled")
        window.play()
        self.assertFalse(window.root.pending)

    def test_load_advance_and_resize_update_all_panels(self):
        window = self.make_window()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.cmd"
            path.write_text("init 16\nalloc 4 first\nshow\n", encoding="utf-8")
            self.assertTrue(window.load_path(path))
        self.assertEqual(window.step_text.value, "Passo 0 de 2")
        self.assertEqual(window.stats_text.value, "Memória não inicializada")
        self.assertEqual(window.advance_button.state, "normal")
        window.advance()
        window.advance()
        self.assertEqual(window.step_text.value, "Passo 2 de 2")
        self.assertEqual(window.command_text.value, "Comando: alloc 4 first")
        self.assertIn("Ocupado: 4 bytes", window.stats_text.value)
        self.assertEqual(window.blocks.rows, [("ID 1", "@0", "4 B"), ("Livre", "@4", "12 B")])
        self.assertEqual(window.advance_button.state, "disabled")
        window.canvas.width = 500
        window.redraw_map()
        self.assertEqual(window.canvas.rectangles[1][2], 476)

    def test_trace_coalescence_defrag_failure_and_history_are_visible(self):
        window = self.make_window()
        window.player.load_script(
            "init 32\nalloc 8 next\nalloc 8 next\nalloc 8 next\n"
            "freeid 1\nalloc 4 next\nalloc 6 next\nalloc 20 first\n"
            "freeid 2\nfreeid 5\ndefrag end\n"
        )
        window.refresh()
        self.assertEqual(window.details_text.value, "Nenhuma alteração neste passo.")
        for _ in range(6):
            window.advance()
        self.assertIn("Buracos examinados, em ordem: @24 +8B", window.details_text.value)
        self.assertIn("Buraco escolhido: @24 +8B", window.details_text.value)
        self.assertIn("Bloco criado: ID 4 @24 +4B", window.details_text.value)
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: @28")
        self.assertTrue(any(r[4].get("outline") == "#b45309" for r in window.canvas.rectangles))
        self.assertTrue(any(r[4].get("outline") == "#047857" for r in window.canvas.rectangles))
        window.advance()
        self.assertIn("@28 +4B → @0 +8B", window.details_text.value)
        window.advance()
        before = window.player.state
        self.assertEqual(window.player.state, before)
        self.assertIn("Erro: sem espaço contíguo para 20 bytes", window.message_text.value)
        self.assertIn("Sem alteração", window.details_text.value)
        self.assertEqual(len(window.canvas.rectangles), len(before.blocks))
        window.advance()
        window.advance()
        self.assertIn("Bloco anterior liberado: ID 5 @0 +6B", window.details_text.value)
        self.assertIn("Buracos unidos: @6 +10B", window.details_text.value)
        self.assertIn("Buraco resultante: @0 +16B", window.details_text.value)
        self.assertTrue(any(r[4].get("outline") == "#be123c" for r in window.canvas.rectangles))
        window.advance()
        self.assertIn("Movimentos: ID 3 @16 → @0 (+8B)", window.details_text.value)
        self.assertIn("Custo: 2 blocos, 12 bytes deslocados", window.details_text.value)
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: @0")
        window.back()
        self.assertIn("Bloco anterior liberado: ID 5", window.details_text.value)
        window.restart()
        self.assertEqual(window.details_text.value, "Nenhuma alteração neste passo.")
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: —")

    def test_cursor_at_exclusive_end_and_replacement_clears_trace(self):
        window = self.make_window()
        window.player.load_script("init 8\nalloc 8 first\n")
        window.advance()
        window.advance()
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: @8")
        self.assertTrue(any(item[2].get("text") == "Next Fit @8" for item in window.canvas.texts))
        self.assertTrue(any(line[0][0] == 976 for line in window.canvas.lines))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.cmd"
            path.write_text("init 16\n", encoding="utf-8")
            window.load_path(path)
        self.assertEqual(window.details_text.value, "Nenhuma alteração neste passo.")
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: —")
        self.assertEqual(window.blocks.rows, [])
        self.assertEqual(window.stats_text.value, "Memória não inicializada")
        self.assertEqual(window.step_text.value, "Passo 0 de 1")
        self.assertEqual(window.advance_button.state, "normal")
        self.assertEqual(window.back_button.state, "disabled")

    def test_manual_controls_restore_id_cursor_panels_and_stop_at_limits(self):
        window = self.make_window()
        window.player.load_script(
            "init 16\nalloc 8 next\nalloc 8 next\nfreeid 1\nalloc 4 next\n"
        )
        window.refresh()
        self.assertEqual(window.back_button.state, "disabled")
        self.assertEqual(window.restart_button.state, "disabled")
        self.assertEqual(window.advance_button.state, "normal")
        window.back()
        self.assertEqual(window.step_text.value, "Passo 0 de 5")

        for _ in range(3):
            window.advance()
        self.assertEqual(window.player.state.next_fit_cursor, 16)
        self.assertEqual(window.player.state.next_id, 3)
        window.back()
        self.assertEqual(window.step_text.value, "Passo 2 de 5")
        self.assertEqual(window.command_text.value, "Comando: alloc 8 next")
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: @8")
        self.assertEqual(window.player.state.next_id, 2)
        self.assertIn("Ocupado: 8 bytes", window.stats_text.value)
        window.advance()
        self.assertEqual(window.player.state.next_fit_cursor, 16)
        for _ in range(2):
            window.advance()
        self.assertEqual(window.step_text.value, "Passo 5 de 5")
        self.assertEqual(window.advance_button.state, "disabled")
        final_state = window.player.state
        window.advance()
        self.assertIs(window.player.state, final_state)
        self.assertEqual(window.cursor_text.value, "Ponteiro Next Fit: @4")
        self.assertIn("Bloco criado: ID 3 @0 +4B", window.details_text.value)

        window.restart()
        self.assertEqual(window.step_text.value, "Passo 0 de 5")
        self.assertIsNone(window.player.state)
        self.assertEqual(window.blocks.rows, [])
        self.assertEqual(window.stats_text.value, "Memória não inicializada")
        self.assertEqual(window.details_text.value, "Nenhuma alteração neste passo.")
        self.assertEqual(window.back_button.state, "disabled")
        window.advance()
        window.advance()
        self.assertEqual(window.player.state.next_id, 2)
        self.assertEqual(window.player.state.next_fit_cursor, 8)

    def test_bad_file_preserves_current_player_and_reports_error(self):
        window = self.make_window()
        with tempfile.TemporaryDirectory() as directory:
            valid = Path(directory) / "valid.cmd"
            valid.write_text("init 8\n", encoding="utf-8")
            self.assertTrue(window.load_path(valid))
            window.advance()
            state = window.player.state
            invalid = Path(directory) / "invalid.cmd"
            invalid.write_text("init 8\nalloc 1 bogus\n", encoding="utf-8")
            self.assertFalse(window.load_path(invalid))
        self.assertIs(window.player.state, state)
        self.assertEqual(window.step_text.value, "Passo 1 de 1")
        self.assertIn("Linha 2", window.message_text.value)
        self.assertTrue(self.errors)

    def test_entry_selects_file_or_loads_explicit_path(self):
        events = []

        class Root:
            def after_idle(self, callback):
                events.append("selector scheduled")
                callback()

            def mainloop(self):
                events.append("mainloop")

        class Window:
            def __init__(self, _root):
                events.append("window")

            def choose_file(self):
                events.append("selector")

            def load_path(self, path):
                events.append(path)

        with patch.object(self.visual.tk, "Tk", Root), patch.object(
            self.visual, "VisualWindow", Window
        ):
            self.assertEqual(self.visual.run_visual(), 0)
            self.assertEqual(events, ["window", "selector scheduled", "selector", "mainloop"])
            events.clear()
            path = Path("examples/primeiro-exemplo.cmd")
            self.assertEqual(self.visual.run_visual(path), 0)
            self.assertEqual(events, ["window", path, "mainloop"])


if __name__ == "__main__":
    unittest.main()
