"""Roteiros entregues para os exemplos do enunciado e comparação de encaixes."""

import io
import unittest
from pathlib import Path

from memory_simulator import Block, Player, Session
from memory_simulator.application.commands import CommandKind, parse_script
from memory_simulator.presentation.cli import run_script


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ExampleScriptsTests(unittest.TestCase):
    def test_official_next_fit_script_has_addresses_cursor_and_metrics(self) -> None:
        player = Player()
        self.assertTrue(player.load_file(EXAMPLES / "nextfit.cmd"))
        self.assertEqual(player.total_steps, 7)
        starts = (None, 0, 8, 16, None, 24, 0)
        cursors = (0, 8, 16, 24, 24, 28, 6)
        for expected_start, expected_cursor in zip(starts, cursors):
            result = player.advance()
            if expected_start is not None:
                self.assertEqual(result.operation.affected_block.start, expected_start)
            self.assertEqual(player.state.next_fit_cursor, expected_cursor)
        self.assertEqual(player.state.blocks, (
            Block(0, 6, 5), Block(6, 2), Block(8, 8, 2),
            Block(16, 8, 3), Block(24, 4, 4), Block(28, 4),
        ))
        self.assertEqual((player.statistics.occupied, player.statistics.free,
                          player.statistics.hole_count, player.statistics.largest_hole,
                          player.statistics.usage_percent), (26, 6, 2, 4, 81.25))

    def test_official_defrag_modes_start_from_same_layout(self) -> None:
        player = Player()
        player.load_file(EXAMPLES / "defrag.cmd")
        before = []
        results = []
        failed = None
        for _ in range(player.total_steps):
            command = player.commands[player.step_index]
            if command.kind is CommandKind.DEFRAG:
                before.append(player.state)
            previous_state = player.state
            result = player.advance()
            if command.kind is CommandKind.DEFRAG:
                results.append((result.operation, player.state))
            if not result.success:
                failed = result
                self.assertIs(player.state, previous_state)
        self.assertEqual(len(results), 3)
        self.assertEqual(before[0].blocks, before[1].blocks)
        self.assertEqual(before[1].blocks, before[2].blocks)
        self.assertEqual(before[0].next_id, before[2].next_id)
        expected = (
            (16, 2, 0, (Block(0, 48), Block(48, 10, 1), Block(58, 6, 3))),
            (6, 1, 2, (Block(0, 10, 1), Block(10, 6, 3), Block(16, 48))),
            (6, 1, 2, (Block(0, 10, 1), Block(10, 6, 3), Block(16, 48))),
        )
        for (operation, state), (moved_bytes, moved_blocks, cut, blocks) in zip(results, expected):
            self.assertEqual((operation.moved_bytes, operation.moved_blocks, operation.cut),
                             (moved_bytes, moved_blocks, cut))
            self.assertEqual(state.blocks, blocks)
            self.assertEqual(state.next_fit_cursor, 0)
        self.assertEqual(player.state.blocks, (Block(0, 24),))
        self.assertEqual(failed.message,
                         "Erro: sem espaço contíguo para 12 bytes (livre total: 16, maior buraco: 8)")

    def test_same_comparison_layout_yields_four_distinct_holes(self) -> None:
        source = (EXAMPLES / "compare.cmd").read_text(encoding="utf-8")
        self.assertEqual(source.count("alloc 4 first\nalloc 10"), 1)
        expected = {"first": 0, "best": 36, "worst": 22, "next": 12}
        for algorithm, address in expected.items():
            with self.subTest(algorithm=algorithm):
                text = source.replace("alloc 4 first\nalloc 10", "alloc 4 {}\nalloc 10".format(algorithm))
                player = Player.from_script(text)
                for _ in range(14):
                    player.advance()
                self.assertEqual(player.state.next_fit_cursor, 12)
                self.assertEqual(tuple((b.start, b.size) for b in player.state.blocks if b.id is None),
                                 ((0, 7), (12, 5), (22, 9), (36, 4)))
                chosen = player.advance().operation
                self.assertEqual(chosen.chosen_hole.start, address)
                self.assertEqual(chosen.affected_block.start, address)
                self.assertEqual(player.state.next_fit_cursor, address + 4)
                self.assertFalse(player.advance().success)
                self.assertEqual(player.state.next_fit_cursor, address + 4)
                self.assertTrue(player.advance().success)
                self.assertEqual(player.statistics.hole_count, 1)

    def test_cli_and_player_share_results_for_each_example_file(self) -> None:
        for name in ("primeiro-exemplo.cmd", "nextfit.cmd", "defrag.cmd", "compare.cmd"):
            with self.subTest(name=name):
                path = EXAMPLES / name
                commands = parse_script(path.read_text(encoding="utf-8"))
                session = Session()
                player = Player()
                player.load_file(path)
                for command in commands:
                    result = session.execute(command)
                    if command.kind not in (CommandKind.SHOW, CommandKind.STATS):
                        visual = player.advance()
                        self.assertEqual((visual.message, visual.operation, visual.state),
                                         (result.message, result.operation, result.state))
                self.assertEqual(player.state, session.simulator.state)
                destination = io.StringIO()
                cli = Session()
                self.assertEqual(run_script(path, cli, destination), 0)
                self.assertEqual(cli.simulator.state, player.state)
                self.assertIn("== Estatísticas ==", destination.getvalue())


if __name__ == "__main__":
    unittest.main()
