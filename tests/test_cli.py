"""Verificação observável do ponto de entrada textual."""

import io
import subprocess
import sys
import unittest

from memory_simulator.cli import run_interactive


class InteractiveCliTests(unittest.TestCase):
    def test_module_help_and_official_session(self) -> None:
        help_result = subprocess.run(
            [sys.executable, "-m", "memory_simulator", "--help"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("cli", help_result.stdout)

        script = "init 64\nalloc 10 first\nalloc 8 first\nfreeid 2\nalloc 6 best\nshow\nstats\n"
        result = subprocess.run(
            [sys.executable, "-m", "memory_simulator", "cli"],
            input=script, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("[1111111111333333................................................]", result.stdout)
        self.assertIn("Uso efetivo: 25.00%", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_errors_do_not_abort_and_defrag_reports_cost(self) -> None:
        script = "alloc 1 first\ninit 8\nalloc 8 first\nalloc 1 next\ndefrag end\nshow\n"
        result = subprocess.run(
            [sys.executable, "-m", "memory_simulator", "cli"],
            input=script, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Erro: inicialize a memória", result.stdout)
        self.assertIn("Erro: sem espaço contíguo para 1 bytes (livre total: 0, maior buraco: 0)", result.stdout)
        self.assertIn("Compactação end: 0 blocos movidos, 0 bytes deslocados", result.stdout)
        self.assertIn("[########]", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_syntax_error_and_interrupt_then_fresh_session(self) -> None:
        events = iter(("init 8", "alloc nope first", KeyboardInterrupt()))

        def read(_prompt: str) -> str:
            event = next(events)
            if isinstance(event, BaseException):
                raise event
            return event

        output = io.StringIO()
        session = run_interactive(input_fn=read, output=output)
        self.assertEqual(session.simulator.state.total_size, 8)
        self.assertIn("inteiro decimal", output.getvalue())

        fresh = run_interactive(input_fn=lambda _prompt: (_ for _ in ()).throw(EOFError()),
                                output=io.StringIO())
        self.assertIsNone(fresh.simulator.state)


if __name__ == "__main__":
    unittest.main()
