"""Entrada do pacote para os modos disponíveis sem instalação prévia."""

import argparse
from typing import Optional, Sequence

from .cli import run_interactive


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Seleciona o modo interativo e devolve um código de saída do processo."""

    parser = argparse.ArgumentParser(description="Simulador de alocação contígua de memória")
    modes = parser.add_subparsers(dest="mode", metavar="modo")
    modes.add_parser("cli", help="abrir uma sessão interativa")
    args = parser.parse_args(argv)
    if args.mode in (None, "cli"):
        run_interactive()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
