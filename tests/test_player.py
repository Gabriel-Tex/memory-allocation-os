"""Navegação reversível pelos comandos executáveis de um roteiro visual."""

import unittest
import tempfile
from pathlib import Path

from memory_simulator import Block, MemoryState, Player
from memory_simulator.application.commands import CommandKind, CommandSyntaxError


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


class PlayerBackTests(unittest.TestCase):
    def test_back_restores_every_field_across_coalescence_failure_defrag_and_init(self) -> None:
        player = Player.from_script(
            "init 24\nalloc 8 first\nalloc 8 first\nalloc 8 first\n"
            "freeid 1\nfreeid 2\nalloc 17 next\ndefrag end\ninit 12\nalloc 4 next\n"
        )
        states = [player.state]
        results = []
        for _ in range(player.total_steps):
            results.append(player.advance())
            states.append(player.state)
        self.assertEqual(states[4].next_id, 4)
        self.assertEqual(states[4].next_fit_cursor, 24)
        self.assertEqual(states[6].blocks, (Block(0, 16), Block(16, 8, 3)))
        self.assertFalse(results[6].success)
        self.assertIs(states[7], states[6])
        self.assertEqual(states[8], MemoryState(24, (Block(0, 8, 3), Block(8, 16)), 4, 0))
        self.assertEqual(states[9], MemoryState(12, (Block(0, 12),), 1, 0))
        self.assertEqual(states[10].next_id, 2)
        self.assertEqual(states[10].next_fit_cursor, 4)

        for expected_index in range(player.total_steps - 1, -1, -1):
            returned = player.back()
            self.assertEqual(player.step_index, expected_index)
            self.assertIs(player.state, states[expected_index])
            self.assertIs(player.current_result, results[expected_index - 1] if expected_index else None)
            self.assertIs(returned, player.current_result)
        self.assertIsNone(player.state)
        self.assertIsNone(player.current_command)
        self.assertIsNone(player.back())
        self.assertEqual(player.step_index, 0)

        # O avanço repetido recupera exatamente o resultado e o snapshot
        # registrados, inclusive o ID após o segundo init e movimentos.
        for index, original in enumerate(results, 1):
            self.assertIs(player.advance(), original)
            self.assertIs(player.state, states[index])
        self.assertEqual(results[7].operation.moved_bytes, 8)

    def test_back_from_first_step_and_failed_pre_init_step(self) -> None:
        player = Player.from_script("alloc 1 first\ninit 8\n")
        failed = player.advance()
        self.assertFalse(failed.success)
        self.assertIsNone(player.state)
        self.assertIsNone(player.back())
        self.assertIsNone(player.state)
        self.assertIs(player.advance(), failed)
        self.assertEqual(player.advance().command.kind, CommandKind.INIT)


class PlayerRestartTests(unittest.TestCase):
    def test_restart_clears_history_and_repeats_ids_cursor_and_results(self) -> None:
        player = Player.from_script(
            "init 16\nalloc 8 next\nalloc 8 next\nfreeid 1\n"
            "alloc 4 next\n"
        )
        first_results = []
        first_states = []
        while player.step_index < player.total_steps:
            first_results.append(player.advance())
            first_states.append(player.state)
        self.assertEqual(player.state.next_id, 4)
        self.assertEqual(player.state.next_fit_cursor, 4)

        player.restart()
        self.assertEqual(player.step_index, 0)
        self.assertIsNone(player.state)
        self.assertIsNone(player.statistics)
        self.assertIsNone(player.current_result)
        self.assertIsNone(player.current_command)
        self.assertEqual(player.status_text, "Passo 0 de 5")
        self.assertIsNone(player.back())

        for previous_result, previous_state in zip(first_results, first_states):
            new_result = player.advance()
            self.assertEqual(new_result, previous_result)
            self.assertIsNot(new_result, previous_result)
            self.assertEqual(player.state, previous_state)
        self.assertEqual(player.state.next_id, 4)
        self.assertEqual(player.state.next_fit_cursor, 4)

    def test_valid_replacement_discards_commands_results_and_state(self) -> None:
        player = Player.from_script("init 16\nalloc 8 first\n")
        player.advance()
        player.advance()
        old_command = player.current_command
        player.load_script("# novo\ninit 6\nshow\nalloc 2 next\n")
        self.assertEqual(player.total_steps, 2)
        self.assertEqual(player.step_index, 0)
        self.assertIsNone(player.state)
        self.assertIsNone(player.current_result)
        self.assertEqual(player.advance().command.line_number, 2)
        self.assertNotEqual(player.current_command, old_command)
        self.assertEqual(player.advance().operation.affected_block, Block(0, 2, 1))
        self.assertEqual(player.state.total_size, 6)

    def test_cancel_or_invalid_file_keeps_current_roteiro_and_history(self) -> None:
        player = Player.from_script("init 8\nalloc 4 next\n")
        player.advance()
        previous = player.advance()
        before = (player.commands, player.step_index, player.state, player.current_result)
        self.assertFalse(player.load_file(None))
        with self.assertRaises(CommandSyntaxError):
            player.load_script("init 8\nalloc 2 inválido\n")
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.cmd"
            with self.assertRaises(OSError):
                player.load_file(missing)
            invalid = Path(directory) / "invalid.cmd"
            invalid.write_bytes(b"\xff")
            with self.assertRaises(UnicodeError):
                player.load_file(invalid)
            invalid.write_text("init 10\nalloc 2 inválido\n", encoding="utf-8")
            with self.assertRaises(CommandSyntaxError):
                player.load_file(invalid)
            valid = Path(directory) / "valid.cmd"
            valid.write_text("# novo\ninit 10\nstats\n", encoding="utf-8")
            self.assertEqual((player.commands, player.step_index, player.state, player.current_result), before)
            self.assertTrue(player.load_file(valid))
        self.assertEqual(player.total_steps, 1)
        self.assertIsNone(player.state)
        self.assertIsNone(player.current_result)
        self.assertEqual(player.advance().command.source, "init 10")
        self.assertIsNot(player.current_result, previous)


if __name__ == "__main__":
    unittest.main()
