"""Apresentação textual do simulador; laço interativo nas próximas histórias."""

import sys
from typing import Optional, TextIO

from .commands import parse_command
from .session import Session, SessionResult
from .text_view import format_map


def show(session: Session, output: Optional[TextIO] = None) -> SessionResult:
    """Consulta o núcleo e exibe o mapa e as estatísticas na saída indicada."""

    result = session.execute(parse_command("show"))
    content = format_map(result.state, result.statistics) if result.success else result.message
    print(content, file=output if output is not None else sys.stdout)
    return result
