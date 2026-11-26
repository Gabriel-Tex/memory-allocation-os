"""Núcleo de alocação contígua de memória.

O pacote expõe o núcleo, a sessão sem histórico e o reprodutor de roteiros.
"""

from .model import Block, BlockMovement, DefragOption, FitAlg, MemoryState, OperationResult, Statistics
from .player import Player, StepRecord
from .session import Session, SessionResult
from .simulator import MemorySimulator

__all__ = ["Block", "BlockMovement", "DefragOption", "FitAlg", "MemoryState", "OperationResult", "Statistics", "MemorySimulator", "Session", "SessionResult", "Player", "StepRecord"]
