"""Verificação observável do ponto de entrada textual."""

import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from memory_simulator import Session
from memory_simulator.presentation.cli import run_interactive, run_script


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


class ScriptCliTests(unittest.TestCase):
    def test_run_mode_executes_show_stats_and_next_fit_example(self) -> None:
        source = (
            "# exemplo oficial\ninit 32\nalloc 8 next\nalloc 8 next\n"
            "alloc 8 next\nfreeid 1\nalloc 4 next\nalloc 6 next\nshow\nstats\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nextfit.cmd"
            path.write_text(source, encoding="utf-8")
            process = subprocess.run(
                [sys.executable, "-m", "memory_simulator", "run", str(path)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(process.returncode, 0)
        self.assertIn("Bloco id=5 alocado em @0 +6B", process.stdout)
        self.assertIn("Ocupado: 26 bytes | Livre: 6 bytes", process.stdout)
        self.assertIn("Buracos (fragmentação externa): 2", process.stdout)
        self.assertEqual(process.stdout.count("Uso efetivo: 81.25%"), 2)
        self.assertNotIn("Traceback", process.stderr)

    def test_syntax_failure_is_atomic_and_missing_or_bad_encoding_is_clear(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.cmd"
            path.write_text("init 8\nalloc 4 first\nalloc 1 bogus\n", encoding="utf-8")
            session = Session()
            output = io.StringIO()
            self.assertEqual(run_script(path, session, output), 1)
            self.assertIsNone(session.simulator.state)
            self.assertIn("Linha 3", output.getvalue())

            missing = Path(directory) / "missing.cmd"
            output = io.StringIO()
            self.assertEqual(run_script(missing, output=output), 1)
            self.assertIn("não foi possível ler", output.getvalue())

            path.write_bytes(b"\xff")
            output = io.StringIO()
            self.assertEqual(run_script(path, output=output), 1)
            self.assertIn("não foi possível ler", output.getvalue())

    def test_runtime_error_has_line_number_and_execution_continues(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "errors.cmd"
            path.write_text(
                "alloc 1 first\ninit 8\nalloc 5 first\nalloc 5 best\nfreeid 99\n"
                "alloc 3 next\nshow\n", encoding="utf-8",
            )
            session = Session()
            output = io.StringIO()
            self.assertEqual(run_script(path, session, output), 0)
        self.assertIn("Linha 1: Erro: inicialize", output.getvalue())
        self.assertIn("Linha 4: Erro: sem espaço contíguo para 5 bytes (livre total: 3, maior buraco: 3)",
                      output.getvalue())
        self.assertIn("Linha 5: Erro: ID 99", output.getvalue())
        self.assertIn("[########]", output.getvalue())
        self.assertEqual(session.simulator.state.next_id, 3)
        self.assertEqual(session.simulator.state.next_fit_cursor, 8)

    def test_interactive_and_file_use_same_state_transitions(self) -> None:
        script = "init 20\nalloc 6 first\nalloc 4 next\nfreeid 1\ndefrag opt\nalloc 2 next\nshow\n"

        class RecordingSession(Session):
            def __init__(self) -> None:
                super().__init__()
                self.snapshots = []

            def execute(self, command):
                result = super().execute(command)
                self.snapshots.append(self.simulator.state)
                return result

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "compare.cmd"
            path.write_text(script, encoding="utf-8")
            file_session = RecordingSession()
            self.assertEqual(run_script(path, file_session, io.StringIO()), 0)
        interactive_session = RecordingSession()
        lines = iter(script.splitlines())

        def read(_prompt):
            try:
                return next(lines)
            except StopIteration:
                raise EOFError from None

        run_interactive(interactive_session, read, io.StringIO())
        self.assertEqual(file_session.snapshots, interactive_session.snapshots)
        self.assertEqual(file_session.simulator.state.next_id, interactive_session.simulator.state.next_id)
        self.assertEqual(file_session.simulator.state.next_fit_cursor,
                         interactive_session.simulator.state.next_fit_cursor)


if __name__ == "__main__":
    unittest.main()
