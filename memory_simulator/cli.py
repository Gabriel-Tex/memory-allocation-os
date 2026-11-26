"""Apresentação textual e sessão interativa do simulador."""

import sys
from typing import Callable, Optional, TextIO

from .commands import CommandKind, CommandSyntaxError, parse_command
from .session import Session, SessionResult
from .text_view import format_map, format_stats


def display_result(result: SessionResult, output: Optional[TextIO] = None) -> None:
    """Imprime consulta ou mensagem de operação sem recalcular o estado."""

    if result.success and result.command.kind is CommandKind.SHOW:
        content = format_map(result.state, result.statistics)
    elif result.success and result.command.kind is CommandKind.STATS:
        content = format_stats(result.statistics)
    else:
        content = result.message
    print(content, file=output if output is not None else sys.stdout)


def show(session: Session, output: Optional[TextIO] = None) -> SessionResult:
    """Consulta o núcleo e exibe o mapa e as estatísticas na saída indicada."""

    result = session.execute(parse_command("show"))
    display_result(result, output)
    return result


def run_interactive(
    session: Optional[Session] = None,
    input_fn: Optional[Callable[[str], str]] = None,
    output: Optional[TextIO] = None,
) -> Session:
    """Lê comandos até EOF ou interrupção; uma sessão nova começa vazia."""

    current = session if session is not None else Session()
    read = input_fn if input_fn is not None else input
    destination = output if output is not None else sys.stdout
    while True:
        try:
            line = read("> ")
        except EOFError:
            break
        except KeyboardInterrupt:
            print(file=destination)
            break
        try:
            command = parse_command(line)
        except CommandSyntaxError as error:
            print("Erro: {}".format(error), file=destination)
            continue
        if command is None:
            continue
        if command.kind is CommandKind.SHOW:
            show(current, destination)
        else:
            display_result(current.execute(command), destination)
    return current
