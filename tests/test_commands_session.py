"""Contratos do parser e do despacho compartilhados pelas interfaces."""

import unittest

from memory_simulator import DefragOption, FitAlg
from memory_simulator.commands import (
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


if __name__ == "__main__":
    unittest.main()
