"""Núcleo de alocação contígua de memória.

As operações disponíveis nesta etapa incluem os três modos de compactação.
"""

from .model import Block, BlockMovement, DefragOption, FitAlg, MemoryState, OperationResult, Statistics
from .simulator import MemorySimulator

__all__ = ["Block", "BlockMovement", "DefragOption", "FitAlg", "MemoryState", "OperationResult", "Statistics", "MemorySimulator"]
