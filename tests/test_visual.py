"""Verificação da janela Qt e do mapa com a plataforma gráfica sem display."""

import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

if find_spec("PySide6") is not None:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from memory_simulator.presentation.memory_canvas import color_for_id
    from memory_simulator.presentation.visual import STYLE, VisualWindow, interval_milliseconds
else:
    QApplication = None

from memory_simulator import Block, MemoryState


@unittest.skipUnless(QApplication is not None, "instale requirements-gui.txt para os testes Qt")
class VisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        self.window = VisualWindow()
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_empty_state_guides_file_step_and_inspection(self):
        window = self.window
        self.assertIn("Abra um roteiro", window.guide_text.text())
        self.assertIn("Escolha um roteiro", window.message_text.text())
        self.assertFalse(window.advance_button.isEnabled())
        self.assertFalse(window.play_button.isEnabled())
        self.assertEqual(window.blocks.rowCount(), 0)
        self.assertIsNone(window.canvas.state)
        self.assertEqual(window.stats_values["occupied"].text(), "—")

    def test_map_uses_whole_memory_scale_and_stable_colors(self):
        canvas = self.window.canvas
        state = MemoryState(
            128, (Block(0, 32, 1), Block(32, 32), Block(64, 64, 2)), 3, 128
        )
        canvas.set_snapshot(state)
        self.app.processEvents()
        rects = [canvas.block_rect(block) for block in state.blocks]
        self.assertAlmostEqual(rects[0].width(), rects[1].width())
        self.assertAlmostEqual(rects[2].width(), 2 * rects[0].width())
        self.assertAlmostEqual(rects[0].left(), canvas._map_bounds()[0])
        self.assertAlmostEqual(rects[-1].right(), canvas._map_bounds()[1])
        self.assertEqual(canvas.block_at_x(rects[1].center().x(),
                                           rects[1].center().y()), 1)
        self.assertEqual(color_for_id(1), color_for_id(1))
        self.assertNotEqual(color_for_id(1), color_for_id(2))
        # O ponteiro no fim exclusivo deve poder ser desenhado sem erro.
        self.assertFalse(canvas.grab().isNull())

    def test_map_and_list_selection_stay_synchronized_for_narrow_blocks(self):
        window = self.window
        commands = "init 10000\n" + "".join("alloc 125 first\n" for _ in range(80))
        window.player.load_script(commands)
        for _ in range(81):
            window.player.advance()
        window.refresh()
        self.app.processEvents()
        self.assertEqual(window.blocks.rowCount(), 80)
        window.blocks.selectRow(60)
        self.assertEqual(window.canvas.selected_index, 60)
        self.assertIn("ID 61", window.selected_text.text())
        target = window.canvas.block_rect(window.player.state.blocks[15]).center()
        QTest.mouseClick(window.canvas, Qt.MouseButton.LeftButton,
                         pos=QPoint(round(target.x()), round(target.y())))
        self.assertEqual(window.blocks.currentRow(), 15)
        self.assertEqual(window.canvas.selected_index, 15)

    def test_load_and_history_update_command_metrics_cursor_and_trace(self):
        window = self.window
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.cmd"
            path.write_text("init 16\nalloc 8 next\nalloc 8 next\nshow\n", encoding="utf-8")
            self.assertTrue(window.load_path(path))
        self.assertEqual(window.step_text.text(), "Passo 0 de 3")
        self.assertIn("Próximo: init 16", window.next_text.text())
        for _ in range(3):
            window.advance_button.click()
        self.assertEqual(window.step_text.text(), "Passo 3 de 3")
        self.assertEqual(window.stats_values["occupied"].text(), "16 B")
        self.assertEqual(window.cursor_text.text(), "Ponteiro Next Fit: @16")
        self.assertIn("Buraco escolhido", window.details_text.toPlainText())
        self.assertFalse(window.advance_button.isEnabled())
        window.back_button.click()
        self.assertEqual(window.step_text.text(), "Passo 2 de 3")
        self.assertEqual(window.cursor_text.text(), "Ponteiro Next Fit: @8")
        self.assertEqual(window.player.state.next_id, 2)
        window.restart_button.click()
        self.assertEqual(window.step_text.text(), "Passo 0 de 3")
        self.assertIsNone(window.player.state)
        self.assertEqual(window.blocks.rowCount(), 0)
        self.assertEqual(window.stats_values["occupied"].text(), "—")

    def test_failed_load_keeps_current_snapshot_and_cancelled_picker_keeps_roteiro(self):
        window = self.window
        with tempfile.TemporaryDirectory() as directory:
            good = Path(directory) / "good.cmd"
            bad = Path(directory) / "bad.cmd"
            good.write_text("init 8\nalloc 2 first\n", encoding="utf-8")
            bad.write_text("init 8\nalloc 2 bogus\n", encoding="utf-8")
            window.load_path(good)
            window.advance()
            state = window.player.state
            with patch("memory_simulator.presentation.visual.QMessageBox.critical"):
                self.assertFalse(window.load_path(bad))
            self.assertIs(window.player.state, state)
            self.assertEqual(window.step_text.text(), "Passo 1 de 2")
            self.assertIn("Linha 2", window.message_text.text())
            with patch("memory_simulator.presentation.visual.QFileDialog.getOpenFileName",
                       return_value=("", "")):
                window.choose_file()
            self.assertEqual(window.step_text.text(), "Passo 1 de 2")
            self.assertEqual(window.path_text.text(), str(good))

    def test_trace_shows_failure_coalescence_and_defrag_without_recalculating(self):
        window = self.window
        window.player.load_script(
            "init 32\nalloc 8 next\nalloc 8 next\nalloc 8 next\n"
            "freeid 1\nalloc 4 next\nalloc 6 next\nalloc 20 first\n"
            "freeid 2\nfreeid 5\ndefrag end\n"
        )
        for _ in range(7):
            window.advance()
        self.assertIn("Buracos examinados", window.details_text.toPlainText())
        self.assertIn("Buraco escolhido", window.details_text.toPlainText())
        before = window.player.state
        window.advance()
        self.assertIs(window.player.state, before)
        self.assertIn("sem espaço contíguo", window.message_text.text())
        self.assertIn("Sem alteração", window.details_text.toPlainText())
        window.advance()
        window.advance()
        self.assertIn("Buracos unidos", window.details_text.toPlainText())
        window.advance()
        self.assertIn("Movimentos", window.details_text.toPlainText())
        self.assertIn("Custo:", window.details_text.toPlainText())
        self.assertEqual(window.cursor_text.text(), "Ponteiro Next Fit: @0")

    def test_decimal_interval_play_pause_manual_action_and_end(self):
        self.assertEqual(interval_milliseconds("0,5"), 500)
        self.assertEqual(interval_milliseconds("0.5"), 500)
        self.assertEqual(interval_milliseconds("0,000001"), 1)
        self.assertEqual(interval_milliseconds("1e308"), 2_147_483_647)
        for invalid in ("", "texto", "0", "-1", "inf", "nan"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                interval_milliseconds(invalid)

        window = self.window
        window.player.load_script("init 16\nalloc 4 next\nalloc 4 next\n")
        window.refresh()
        window.interval_text.setText("0,001")
        window.play()
        self.assertTrue(window._timer.isActive())
        self.assertFalse(window.play_button.isEnabled())
        window.play()
        self.assertTrue(window._timer.isActive())
        window.pause()
        self.assertFalse(window._timer.isActive())
        self.assertEqual(window.player.step_index, 0)
        window.play()
        QTest.qWait(80)
        self.assertEqual(window.player.step_index, 3)
        self.assertFalse(window._timer.isActive())
        self.assertFalse(window.play_button.isEnabled())
        self.assertFalse(window.pause_button.isEnabled())

        window.restart()
        window.interval_text.setText("0,2")
        window.play()
        window.advance()
        self.assertFalse(window._timer.isActive())
        QTest.qWait(30)
        self.assertEqual(window.player.step_index, 1)
        window.play()
        window.back()
        self.assertFalse(window._timer.isActive())
        self.assertEqual(window.player.step_index, 0)

    def test_invalid_interval_and_file_change_stop_playback(self):
        window = self.window
        window.player.load_script("init 8\nalloc 2 first\n")
        window.refresh()
        window.interval_text.setText("nan")
        with patch("memory_simulator.presentation.visual.QMessageBox.critical"):
            window.play()
        self.assertIn("Erro no intervalo", window.message_text.text())
        self.assertFalse(window._timer.isActive())
        window.interval_text.setText("10")
        window.play()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "other.cmd"
            path.write_text("init 4\n", encoding="utf-8")
            self.assertTrue(window.load_path(path))
        self.assertFalse(window._timer.isActive())
        self.assertEqual(window.step_text.text(), "Passo 0 de 1")
        window.play()
        window.close()
        self.assertFalse(window._timer.isActive())


if __name__ == "__main__":
    unittest.main()
