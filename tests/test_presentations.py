"""Saída textual dos mapas e das estatísticas do enunciado."""

import io
import unittest

from memory_simulator import FitAlg, Session
from memory_simulator.presentation.cli import show
from memory_simulator.presentation.text_view import format_map, format_stats


class TextPresentationTests(unittest.TestCase):
    def test_official_64_byte_example(self) -> None:
        session = Session()
        simulator = session.simulator
        simulator.init(64)
        simulator.alloc(10, FitAlg.FIRST)
        simulator.alloc(8, FitAlg.FIRST)
        simulator.free_id(2)
        simulator.alloc(6, FitAlg.BEST)
        before = simulator.state
        output = io.StringIO()
        result = show(session, output)
        text = output.getvalue()
        self.assertEqual(result.state, before)
        self.assertIs(simulator.state, before)
        self.assertIn("[################................................................]", text)
        self.assertIn("[1111111111333333................................................]", text)
        self.assertIn("Blocos ativos: [id=1] @0 +10B (usado=10B) | [id=3] @10 +6B (usado=6B)", text)
        self.assertIn("Ocupado: 16 bytes | Livre: 48 bytes", text)
        self.assertIn("Buracos (fragmentação externa): 1", text)
        self.assertIn("Maior buraco livre: 48 bytes", text)
        self.assertIn("Uso efetivo: 25.00%", text)

    def test_stats_can_be_formatted_separately(self) -> None:
        session = Session()
        session.simulator.init(8)
        before = session.simulator.state
        self.assertIn("Uso efetivo: 0.00%", format_stats(session.simulator.stats()))
        self.assertIs(session.simulator.state, before)

    def test_long_map_covers_each_address_in_chunks(self) -> None:
        session = Session()
        session.simulator.init(130)
        session.simulator.alloc(65, FitAlg.FIRST)
        before = session.simulator.state
        text = format_map(before, session.simulator.stats())
        self.assertEqual(text.count("Endereços "), 3)
        self.assertIn("Endereços 0-63:", text)
        self.assertIn("Endereços 64-127:", text)
        self.assertIn("Endereços 128-129:", text)
        self.assertIn("[" + "#" * 64 + "]", text)
        self.assertIn("[#" + "." * 63 + "]", text)
        self.assertIn("[..]", text)
        self.assertIs(session.simulator.state, before)

    def test_ids_over_nine_use_equal_width_in_both_lines(self) -> None:
        session = Session()
        session.simulator.init(12)
        for _ in range(10):
            session.simulator.alloc(1, FitAlg.FIRST)
        text = format_map(session.simulator.state, session.simulator.stats())
        rows = [line for line in text.splitlines() if line.startswith("[") and line.endswith("]")]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0]), len(rows[1]))
        self.assertIn("10", rows[1])
        self.assertIn("[id=10] @9 +1B", text)

    def test_show_before_init_prints_error_without_state_change(self) -> None:
        session = Session()
        output = io.StringIO()
        result = show(session, output)
        self.assertFalse(result.success)
        self.assertIn("Erro: inicialize a memória", output.getvalue())
        self.assertIsNone(session.simulator.state)


if __name__ == "__main__":
    unittest.main()
