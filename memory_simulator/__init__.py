"""Núcleo de alocação contígua de memória.

O pacote expõe o núcleo, a sessão sem histórico e o reprodutor de roteiros.
"""

from .core.model import Block, BlockMovement, DefragOption, FitAlg, MemoryState, OperationResult, Statistics
from .application.player import Player, StepRecord
from .application.session import Session, SessionResult
from .core.simulator import MemorySimulator

__all__ = ["Block", "BlockMovement", "DefragOption", "FitAlg", "MemoryState", "OperationResult", "Statistics", "MemorySimulator", "Session", "SessionResult", "Player", "StepRecord"]
