"""Navegação reversível pelos comandos executáveis de um roteiro visual."""

import unittest

from memory_simulator import Block, MemoryState, Player
from memory_simulator.commands import CommandKind, CommandSyntaxError


class PlayerAdvanceTests(unittest.TestCase):
    def test_official_next_fit_has_seven_steps_and_starts_without_memory(self) -> None:
        script = (
            "# exemplo Next Fit\n\ninit 32\nshow\nalloc 8 next\n"
            "alloc 8 next\nstats\nalloc 8 next\nfreeid 1\n"
            "alloc 4 next\nalloc 6 next\n"
        )
        player = Player.from_script(script)
        self.assertEqual(player.total_steps, 7)
        self.assertEqual(player.step_index, 0)
        self.assertIsNone(player.state)
        self.assertIsNone(player.statistics)
        self.assertIsNone(player.current_command)
        self.assertIsNone(player.current_result)
        self.assertEqual(player.status_text, "Passo 0 de 7")

        first = player.advance()
        self.assertTrue(first.success)
        self.assertEqual(first.command.line_number, 3)
        self.assertEqual(player.state, MemoryState(32, (Block(0, 32),), 1, 0))
        self.assertEqual(player.step_index, 1)
        self.assertEqual(player.current_command.kind, CommandKind.INIT)
        self.assertEqual(player.statistics.free, 32)

        for _ in range(6):
            player.advance()
        self.assertEqual(player.state.next_fit_cursor, 6)
        self.assertEqual(player.statistics.occupied, 26)
        self.assertEqual(player.status_text, "Passo 7 de 7")
        before = player.state
        self.assertIsNone(player.advance())
        self.assertIs(player.state, before)
        self.assertEqual(player.step_index, 7)

    def test_runtime_failure_counts_and_next_step_continues(self) -> None:
        player = Player.from_script("init 8\nalloc 9 first\nalloc 3 next\n")
        player.advance()
        before = player.state
        failed = player.advance()
        self.assertFalse(failed.success)
        self.assertEqual(player.step_index, 2)
        self.assertIs(player.state, before)
        self.assertEqual(player.current_result, failed)
        self.assertEqual(player.advance().operation.affected_block, Block(0, 3, 1))

    def test_empty_and_invalid_roteiro_do_not_execute(self) -> None:
        empty = Player.from_script(" # comentário\n\nshow\nstats\n")
        self.assertEqual(empty.total_steps, 0)
        self.assertEqual(empty.status_text, "Nenhum passo no roteiro")
        self.assertIsNone(empty.advance())
        self.assertIsNone(empty.state)
        self.assertIsNone(empty.current_result)
        with self.assertRaises(CommandSyntaxError):
            Player.from_script("init 8\nalloc 2 first\nalloc 1 inválido\n")


if __name__ == "__main__":
    unittest.main()
