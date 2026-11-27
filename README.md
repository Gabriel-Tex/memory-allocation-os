# memory-allocation-so

Simulador de alocação contígua de memória para a atividade prática de Sistemas Operacionais do professor Fernando Trinta. O enunciado e os slides de referência estão em `context/`.

## Estado do projeto

US-01 a US-23 entregam o núcleo, a CLI, o `Player` reversível, a janela visual e roteiros para reproduzir os exemplos do enunciado e comparar algoritmos. O projeto usa Python 3.9+ e o pacote `memory_simulator/` na raiz. Nele, `core/` contém as regras de memória, `application/` interpreta e executa comandos, e `presentation/` contém a CLI e a janela Tkinter. `__main__.py` mantém a execução sem instalação. Consulte a [arquitetura](docs/architecture.md), as [decisões de implementação](docs/implementation-decisions.md) e as [instruções para desenvolvimento](AGENTS.md).

Da raiz do repositório, sem instalação:

```sh
python -m memory_simulator cli
```

Para executar um roteiro de texto com um comando por linha:

```sh
python -m memory_simulator run examples/primeiro-exemplo.cmd
```

Para abrir a janela visual com um roteiro inicial:

```sh
python -m memory_simulator visual examples/primeiro-exemplo.cmd
```

`python -m memory_simulator visual` abre o seletor de arquivo. Na janela, `Avançar`, `Voltar` e `Reiniciar` navegam pelos snapshots; `Voltar` recupera também o próximo ID e o ponteiro, e `Reiniciar` retorna ao passo zero, antes do primeiro `init`. Nos limites, os botões correspondentes ficam desabilitados. Abrir outro roteiro também volta ao passo zero. Para reproduzir automaticamente, digite o intervalo em segundos (por exemplo, `0,5` ou `0.5`) e clique em `Reproduzir`; `Pausar` interrompe antes do próximo passo. Avançar, Voltar, Reiniciar, abrir roteiro e fechar a janela cancelam o agendamento. A reprodução para ao fim do arquivo. `show` e `stats` do arquivo não contam como passos. O mapa mostra todos os endereços proporcionalmente, e a lista lateral mantém ID, início e tamanho legíveis mesmo para blocos estreitos. O rastreio informa a ordem dos buracos examinados, a escolha, blocos liberados e unidos, movimentos da compactação e custos. Contornos marcam os intervalos envolvidos; a régua e um texto mostram o ponteiro Next Fit, inclusive no fim exclusivo da memória. A janela exige um Python com Tkinter e uma sessão gráfica. Verifique o módulo com `python -c "import tkinter"`; em sistemas Debian/Ubuntu, ele costuma vir no pacote `python3-tk` correspondente ao Python usado. A CLI continua funcionando sem Tkinter.

Linhas vazias e comentários iniciados por `#` são ignorados. `show` e `stats` são executados no roteiro como na sessão interativa. O arquivo inteiro é validado antes da execução; erros de sintaxe mostram a linha e cancelam o roteiro. Erros de execução mostram a linha e permitem continuar. O arquivo deve estar em UTF-8.

Digite `init 64`, `alloc 10 first`, `alloc 8 first`, `freeid 2`, `alloc 6 best`, `show` e `stats` para reproduzir o primeiro exemplo do enunciado. Também estão disponíveis `freeaddr ENDERECO` e `defrag init|end|opt`. Cada `alloc` recebe um dos algoritmos `first`, `best`, `worst` ou `next`. `Ctrl+D` ou `Ctrl+C` encerra a sessão; `python -m memory_simulator --help` mostra `cli`, `run` e `visual`.

## Roteiros de demonstração

Execute qualquer arquivo com `python -m memory_simulator run examples/NOME.cmd` ou abra-o com `python -m memory_simulator visual examples/NOME.cmd`:

| Arquivo | O que observar |
| --- | --- |
| `primeiro-exemplo.cmd` | Exemplo de 64 bytes do enunciado: IDs 1 e 3 em `@0` e `@10`, 16 bytes ocupados. |
| `nextfit.cmd` | Sete passos do exemplo oficial: depois de liberar ID 1, Next Fit escolhe `@24` e depois volta para `@0`; uso final de 81,25%. |
| `defrag.cmd` | Recria o mesmo estado antes de `init`, `end` e `opt`: custos de 16, 6 e 6 bytes. Ao final, mostra falha por fragmentação e coalescência dos dois lados. |
| `compare.cmd` | Prepara quatro buracos e mostra a escolha de First Fit; em seguida, uma alocação de 10 bytes falha e `defrag opt` compacta a memória. |

Para comparar os quatro algoritmos, copie `examples/compare.cmd` e altere somente o argumento de `alloc 4 first` imediatamente antes de `alloc 10 first` para `best`, `worst` ou `next`. Antes desse pedido, os buracos são `@0 +7B`, `@12 +5B`, `@22 +9B` e `@36 +4B`, e o ponteiro vale `@12`. First, Best, Worst e Next Fit escolhem, respectivamente, `@0`, `@36`, `@22` e `@12`. Na janela, o rastreio mostra a ordem de busca e o buraco escolhido; o ponteiro após a alocação muda conforme a estratégia. `show` e `stats` aparecem na CLI e são ignorados na contagem dos passos visuais.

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
from memory_simulator import Session
from memory_simulator.application.commands import parse_script

commands = parse_script("# exemplo\ninit 16\nalloc 4 first\nshow\n")
session = Session()
for command in commands:
    result = session.execute(command)
    print(result.message, result.state, result.statistics)
```

Para exibir o mapa pela API nesta etapa:

```python
from memory_simulator import Session
from memory_simulator.presentation.cli import show

session = Session()
session.simulator.init(64)
show(session)
```

Verificação: `python -m unittest discover -s tests -v`.

Avanço do roteiro pela API:

```python
from memory_simulator import Player

player = Player.from_script("init 16\nalloc 4 first\nshow\n")
while player.advance() is not None:
    print(player.status_text, player.current_result.message)
player.back()
print(player.status_text, player.state)
player.restart()  # passo zero, sem memória inicializada
```

Para substituir o roteiro no `Player`, use `player.load_file(Path("examples/primeiro-exemplo.cmd"))` depois de importar `Path` de `pathlib`. Passar `None` representa seleção cancelada; erro de leitura ou sintaxe deixa o roteiro e o passo atuais intactos.

O desenvolvimento está organizado em [24 histórias de usuário e sete épicos](docs/user-stories.md), com ordem de implementação, dependências e critérios de aceite. O backlog registra o progresso e as evidências.
