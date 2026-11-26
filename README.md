# memory-allocation-so

Simulador de alocação contígua de memória para a atividade prática de Sistemas Operacionais do professor Fernando Trinta. O enunciado e os slides de referência estão em `context/`.

## Estado do projeto

O núcleo e o parser estão sendo implementados por histórias. US-01 a US-10 fornecem `MemorySimulator.init()`, `alloc()` com First, Best, Worst e Next Fit, `free_id()` e `free_addr()` com coalescência, `stats()` e os três modos de `defrag()`. US-11 fornece `parse_command()` e `parse_script()` para a sintaxe comum da CLI e dos roteiros, sem executar comandos. O despacho, a CLI e a simulação visual ainda estão planejados. O projeto usa Python 3.9+ e o pacote `memory_simulator/` na raiz. Consulte a [arquitetura](docs/architecture.md), as [decisões de implementação](docs/implementation-decisions.md) e as [instruções para desenvolvimento](AGENTS.md).

Exemplo da API disponível nesta etapa, executado na raiz do repositório:

```python
from memory_simulator import DefragOption, FitAlg, MemorySimulator

simulator = MemorySimulator()
result = simulator.init(64)
print(result.message)
print(simulator.alloc(8, FitAlg.NEXT).message)
print(simulator.free_addr(0).message)
print(simulator.defrag(DefragOption.END).message)
print(simulator.defrag(DefragOption.OPT).message)
print(simulator.stats())
print(simulator.state)
```

O parser recebe o conteúdo de um roteiro como texto e valida todas as linhas antes de devolver comandos:

```python
from memory_simulator.commands import parse_script

commands = parse_script("# exemplo\ninit 16\nalloc 4 first\nshow\n")
print(commands)
```

Verificação: `python -m unittest discover -s tests -v`.

O desenvolvimento está organizado em [24 histórias de usuário e sete épicos](docs/user-stories.md), com ordem de implementação, dependências e critérios de aceite. O backlog registra o progresso e as evidências.
