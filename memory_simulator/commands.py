"""Sintaxe única para comandos interativos e linhas de roteiro."""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from .model import DefragOption, FitAlg


class CommandKind(Enum):
    """Comandos aceitos pelo trabalho, sem regras de execução."""

    INIT = "init"
    ALLOC = "alloc"
    FREE_ID = "freeid"
    FREE_ADDR = "freeaddr"
    SHOW = "show"
    STATS = "stats"
    DEFRAG = "defrag"


@dataclass(frozen=True)
class Command:
    """Comando validado sintaticamente e sua linha original para apresentação."""

    kind: CommandKind
    source: str
    line_number: Optional[int] = None
    value: Optional[int] = None
    algorithm: Optional[FitAlg] = None
    option: Optional[DefragOption] = None


class CommandSyntaxError(ValueError):
    """Erro de forma de comando; inclui a linha original quando disponível."""

    def __init__(self, reason: str, line_number: Optional[int] = None) -> None:
        self.line_number = line_number
        self.reason = reason
        prefix = "Linha {}: ".format(line_number) if line_number is not None else ""
        super().__init__(prefix + reason)


def _integer(token: str, label: str, line_number: Optional[int]) -> int:
    """Aceita apenas a escrita decimal inteira; o domínio fica com o simulador."""

    if re.fullmatch(r"[+-]?[0-9]+", token) is None:
        raise CommandSyntaxError("{} deve ser um inteiro decimal: {!r}".format(label, token), line_number)
    return int(token, 10)


def parse_command(text: str, line_number: Optional[int] = None) -> Optional[Command]:
    """Analisa uma linha; branco ou comentário inteiro devolve ``None``.

    Preserva os espaços da linha original para a apresentação. Valores inteiros
    fora do domínio são repassados ao núcleo, que os rejeita sem mutar o estado.
    """

    source = text.rstrip("\r\n")
    stripped = source.strip()
    if not stripped or stripped.startswith("#"):
        return None
    parts = stripped.split()
    try:
        kind = CommandKind(parts[0])
    except ValueError:
        raise CommandSyntaxError("comando desconhecido: {!r}".format(parts[0]), line_number) from None

    expected = {
        CommandKind.INIT: 2,
        CommandKind.ALLOC: 3,
        CommandKind.FREE_ID: 2,
        CommandKind.FREE_ADDR: 2,
        CommandKind.SHOW: 1,
        CommandKind.STATS: 1,
        CommandKind.DEFRAG: 2,
    }[kind]
    if len(parts) != expected:
        raise CommandSyntaxError(
            "{} espera {} argumento(s), recebeu {}".format(kind.value, expected - 1, len(parts) - 1),
            line_number,
        )

    if kind is CommandKind.INIT:
        return Command(kind, source, line_number, value=_integer(parts[1], "tamanho", line_number))
    if kind is CommandKind.ALLOC:
        value = _integer(parts[1], "tamanho", line_number)
        try:
            algorithm = FitAlg(parts[2])
        except ValueError:
            raise CommandSyntaxError("algoritmo desconhecido: {!r}".format(parts[2]), line_number) from None
        return Command(kind, source, line_number, value=value, algorithm=algorithm)
    if kind is CommandKind.FREE_ID:
        return Command(kind, source, line_number, value=_integer(parts[1], "ID", line_number))
    if kind is CommandKind.FREE_ADDR:
        return Command(kind, source, line_number, value=_integer(parts[1], "endereço", line_number))
    if kind is CommandKind.DEFRAG:
        try:
            option = DefragOption(parts[1])
        except ValueError:
            raise CommandSyntaxError("opção de defrag desconhecida: {!r}".format(parts[1]), line_number) from None
        return Command(kind, source, line_number, option=option)
    return Command(kind, source, line_number)


def parse_script(text: str) -> Tuple[Command, ...]:
    """Valida todo o roteiro antes de entregar comandos para execução.

    As linhas são numeradas como no arquivo. A filtragem de ``show``/``stats``
    cabe ao futuro Player; a CLI executará essas consultas normalmente.
    """

    commands = []
    for number, line in enumerate(text.splitlines(), 1):
        command = parse_command(line, number)
        if command is not None:
            commands.append(command)
    return tuple(commands)
