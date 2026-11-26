"""Núcleo de alocação contígua de memória.

O pacote expõe o núcleo e a sessão sem histórico para as futuras interfaces.
"""

from .model import Block, BlockMovement, DefragOption, FitAlg, MemoryState, OperationResult, Statistics
from .session import Session, SessionResult
from .simulator import MemorySimulator

__all__ = ["Block", "BlockMovement", "DefragOption", "FitAlg", "MemoryState", "OperationResult", "Statistics", "MemorySimulator", "Session", "SessionResult"]
