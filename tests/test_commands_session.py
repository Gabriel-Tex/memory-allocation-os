"""Contratos do parser e do despacho compartilhados pelas interfaces."""

import unittest

from memory_simulator import Block, DefragOption, FitAlg, MemorySimulator, Session
from memory_simulator.application.commands import (
    CommandKind, CommandSyntaxError, parse_command, parse_script,
)


class CommandParserTests(unittest.TestCase):
    def test_all_commands_are_typed_and_keep_source(self) -> None:
        cases = (
            ("  init 64  ", CommandKind.INIT, 64, None, None),
            ("alloc 8 first", CommandKind.ALLOC, 8, FitAlg.FIRST, None),
            ("alloc 8 best", CommandKind.ALLOC, 8, FitAlg.BEST, None),
            ("alloc 8 worst", CommandKind.ALLOC, 8, FitAlg.WORST, None),
            ("alloc 8 next", CommandKind.ALLOC, 8, FitAlg.NEXT, None),
            ("freeid 2", CommandKind.FREE_ID, 2, None, None),
            ("freeaddr 0", CommandKind.FREE_ADDR, 0, None, None),
            ("show", CommandKind.SHOW, None, None, None),
            ("stats", CommandKind.STATS, None, None, None),
            ("defrag init", CommandKind.DEFRAG, None, None, DefragOption.INIT),
            ("defrag end", CommandKind.DEFRAG, None, None, DefragOption.END),
            ("defrag opt", CommandKind.DEFRAG, None, None, DefragOption.OPT),
        )
        for source, kind, value, algorithm, option in cases:
            with self.subTest(source=source):
                command = parse_command(source)
                self.assertEqual(command.kind, kind)
                self.assertEqual(command.source, source)
                self.assertEqual((command.value, command.algorithm, command.option), (value, algorithm, option))

    def test_blank_comments_and_line_numbers(self) -> None:
        script = "\n  # cabeçalho\n init 16\n  show\n\tstats\n  # fim\n"
        commands = parse_script(script)
        self.assertEqual([command.line_number for command in commands], [3, 4, 5])
        self.assertEqual([command.kind for command in commands], [
            CommandKind.INIT, CommandKind.SHOW, CommandKind.STATS,
        ])
        self.assertIsNone(parse_command("  # comentário"))
        self.assertIsNone(parse_command(" \t "))

    def test_syntax_errors_have_reason_and_original_line(self) -> None:
        cases = (
            ("desconhecido", "comando desconhecido"),
            ("alloc 2", "espera 2 argumento(s)"),
            ("show extra", "espera 0 argumento(s)"),
            ("init 1.5", "inteiro decimal"),
            ("freeid 1_0", "inteiro decimal"),
            ("alloc 2 notfit", "algoritmo desconhecido"),
            ("defrag middle", "opção de defrag desconhecida"),
        )
        for source, reason in cases:
            with self.subTest(source=source):
                with self.assertRaises(CommandSyntaxError) as caught:
                    parse_command(source, 7)
                self.assertEqual(caught.exception.line_number, 7)
                self.assertIn("Linha 7: ", str(caught.exception))
                self.assertIn(reason, str(caught.exception))

    def test_script_validation_returns_nothing_if_later_line_is_invalid(self) -> None:
        with self.assertRaises(CommandSyntaxError) as caught:
            parse_script("init 8\nalloc 4 first\n# comentário\nalloc 2 nope\n")
        self.assertEqual(caught.exception.line_number, 4)

    def test_domain_errors_are_not_syntax_errors(self) -> None:
        commands = parse_script("init 0\nalloc -2 first\nfreeid 99\n")
        self.assertEqual([command.value for command in commands], [0, -2, 99])


class SessionTests(unittest.TestCase):
    def test_dispatches_all_commands_and_preserves_core_results(self) -> None:
        session = Session()
        sources = (
            "init 32", "alloc 8 first", "alloc 8 best", "alloc 8 worst",
            "freeid 2", "alloc 4 next", "freeaddr 0", "defrag init",
            "defrag end", "defrag opt", "show", "stats",
        )
        results = [session.execute(parse_command(source)) for source in sources]
        self.assertTrue(all(result.success for result in results))
        self.assertEqual(results[5].operation.affected_block, Block(24, 4, 4))
        self.assertEqual(results[6].operation.affected_block, Block(0, 8, 1))
        self.assertEqual(results[7].operation.moved_bytes, 12)
        self.assertEqual(results[8].operation.cut, 2)
        self.assertEqual(results[9].operation.cut, 2)
        self.assertEqual(results[10].state, session.simulator.show())
        self.assertEqual(results[10].statistics, session.simulator.stats())
        self.assertEqual(results[11].statistics, session.simulator.stats())
        self.assertIsNone(results[10].operation)
        self.assertIsNone(results[11].operation)

    def test_script_follows_same_core_transitions_as_direct_calls(self) -> None:
        script = "# exemplo oficial\ninit 64\nalloc 10 first\nalloc 8 first\nfreeid 2\nalloc 6 best\nshow\nstats\n"
        session = Session()
        commands = parse_script(script)
        results = [session.execute(command) for command in commands]
        direct = MemorySimulator()
        direct_results = (
            direct.init(64), direct.alloc(10, FitAlg.FIRST),
            direct.alloc(8, FitAlg.FIRST), direct.free_id(2),
            direct.alloc(6, FitAlg.BEST),
        )
        self.assertEqual([result.operation for result in results[:5]], list(direct_results))
        self.assertEqual(session.simulator.state, direct.state)
        self.assertEqual(results[-1].statistics, direct.stats())
        self.assertEqual(results[-2].state, direct.show())
        self.assertEqual(results[-1].statistics.usage_percent, 25.0)

    def test_runtime_errors_do_not_mutate_or_stop_session(self) -> None:
        session = Session()
        for source in ("show", "stats", "alloc 1 first", "freeid 1", "defrag end"):
            with self.subTest(source=source):
                result = session.execute(parse_command(source))
                self.assertFalse(result.success)
                self.assertIsNone(session.simulator.state)
        session.execute(parse_command("init 8"))
        session.execute(parse_command("alloc 4 first"))
        before = session.simulator.state
        for source in ("alloc 5 best", "freeid 99", "freeaddr 1", "init 0"):
            with self.subTest(source=source):
                result = session.execute(parse_command(source))
                self.assertFalse(result.success)
                self.assertIs(session.simulator.state, before)
                self.assertIs(result.state, before)
        self.assertEqual(session.execute(parse_command("alloc 4 next")).operation.affected_block,
                         Block(4, 4, 2))

    def test_session_keeps_only_simulator_and_queries_are_read_only(self) -> None:
        session = Session()
        session.execute(parse_command("init 12"))
        before = session.simulator.state
        session.execute(parse_command("show"))
        session.execute(parse_command("stats"))
        self.assertIs(session.simulator.state, before)
        self.assertEqual(set(vars(session)), {"simulator"})


if __name__ == "__main__":
    unittest.main()
