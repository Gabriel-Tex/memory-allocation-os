"""Apresentação textual e sessão interativa do simulador."""

import sys
from pathlib import Path
from typing import Callable, Optional, TextIO

from ..application.commands import CommandKind, CommandSyntaxError, parse_command, parse_script
from ..application.session import Session, SessionResult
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


def run_script(path: Path, session: Optional[Session] = None,
               output: Optional[TextIO] = None) -> int:
    """Valida um roteiro inteiro e o executa em ordem, sem histórico.

    Retorna 1 se não for possível ler ou analisar o arquivo. Erros de domínio
    são exibidos com o número da linha e não interrompem os passos seguintes.
    """

    destination = output if output is not None else sys.stdout
    try:
        contents = path.read_text(encoding="utf-8")
        commands = parse_script(contents)
    except (OSError, UnicodeError) as error:
        print("Erro: não foi possível ler o roteiro {!s}: {}".format(path, error),
              file=destination)
        return 1
    except CommandSyntaxError as error:
        print("Erro: {}".format(error), file=destination)
        return 1

    current = session if session is not None else Session()
    for command in commands:
        result = current.execute(command)
        if not result.success:
            print("Linha {}: {}".format(command.line_number, result.message),
                  file=destination)
        else:
            display_result(result, destination)
    return 0
