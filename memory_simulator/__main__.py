"""Entrada do pacote para os modos disponíveis sem instalação prévia."""

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from .presentation.cli import run_interactive, run_script


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Seleciona CLI interativa ou roteiro e devolve o código de saída."""

    parser = argparse.ArgumentParser(description="Simulador de alocação contígua de memória")
    modes = parser.add_subparsers(dest="mode", metavar="modo")
    modes.add_parser("cli", help="abrir uma sessão interativa")
    run = modes.add_parser("run", help="executar um arquivo de roteiro")
    run.add_argument("file", type=Path, help="caminho do roteiro .cmd")
    visual = modes.add_parser("visual", help="abrir a simulação visual")
    visual.add_argument("file", type=Path, nargs="?", help="roteiro inicial opcional")
    args = parser.parse_args(argv)
    if args.mode in (None, "cli"):
        run_interactive()
    elif args.mode == "run":
        return run_script(args.file)
    elif args.mode == "visual":
        # A dependência gráfica é carregada apenas para este modo.
        try:
            from PySide6 import QtWidgets  # noqa: F401
        except ImportError:
            print("Erro: o modo visual requer PySide6. Instale com "
                  "'python -m pip install -r requirements-gui.txt'.", file=sys.stderr)
            return 1
        from .presentation.visual import run_visual
        return run_visual(args.file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
