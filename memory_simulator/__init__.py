"""Núcleo de alocação contígua de memória.

As operações disponíveis nesta etapa correspondem às histórias US-01 a US-03.
"""

from .model import Block, FitAlg, MemoryState, OperationResult
from .simulator import MemorySimulator

__all__ = ["Block", "FitAlg", "MemoryState", "OperationResult", "MemorySimulator"]
