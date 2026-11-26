"""Entrada do pacote para os modos disponíveis sem instalação prévia."""

import argparse
from pathlib import Path
from typing import Optional, Sequence

from .cli import run_interactive, run_script


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Seleciona CLI interativa ou roteiro e devolve o código de saída."""

    parser = argparse.ArgumentParser(description="Simulador de alocação contígua de memória")
    modes = parser.add_subparsers(dest="mode", metavar="modo")
    modes.add_parser("cli", help="abrir uma sessão interativa")
    run = modes.add_parser("run", help="executar um arquivo de roteiro")
    run.add_argument("file", type=Path, help="caminho do roteiro .cmd")
    args = parser.parse_args(argv)
    if args.mode in (None, "cli"):
        run_interactive()
    elif args.mode == "run":
        return run_script(args.file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
