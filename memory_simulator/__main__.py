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
        # Importação tardia mantém CLI e testes do núcleo independentes de Tk.
        try:
            import tkinter as tk
            from .presentation.visual import run_visual
        except ImportError:
            print("Erro: o modo visual requer Python com Tkinter instalado.", file=sys.stderr)
            return 1
        try:
            return run_visual(args.file)
        except tk.TclError as error:
            # Tk pode estar instalado mesmo sem servidor gráfico disponível.
            print("Erro: não foi possível abrir a janela visual: {}".format(error),
                  file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
