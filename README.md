# memory-allocation-so

Simulador de alocação contígua de memória para a atividade prática de Sistemas Operacionais do professor Fernando Trinta. O enunciado e os slides de referência estão em `context/`.

## Estado do projeto

US-01 a US-24 estão concluídas: o repositório entrega núcleo, CLI, janela visual, roteiros de demonstração e documentação de implementação. O projeto usa Python 3.9+ e o pacote `memory_simulator/` na raiz. Nele, `core/` contém as regras de memória, `application/` interpreta e executa comandos, e `presentation/` contém a CLI e a janela Tkinter. `__main__.py` mantém a execução sem instalação. Consulte a [arquitetura](docs/architecture.md), as [decisões de implementação](docs/implementation-decisions.md) e as [instruções para desenvolvimento](AGENTS.md).

## Preparar o ambiente

É necessário Python **3.9 ou mais recente**. O simulador usa apenas a biblioteca padrão: não há instalação com `pip`, `requirements.txt` ou `pyproject.toml`. Execute os comandos abaixo **na raiz do repositório**, onde estão `memory_simulator/` e `examples/`. Confira o interpretador com:

```sh
python3 --version
```

### Tkinter para a janela gráfica

A CLI funciona sem Tkinter. Para a janela, o **mesmo Python usado para executar o projeto** precisa conseguir importar Tkinter, e o computador precisa de uma sessão gráfica. No Linux Mint, Ubuntu ou Debian com o Python fornecido pela distribuição:

```sh
sudo apt update
sudo apt install python3-tk
python3 -m tkinter
```

O último comando deve abrir uma pequena janela de teste. Se aparecer `No module named tkinter`, confira qual Python está em uso com `which python3` e instale o pacote Tk correspondente a ele. Se o módulo importar, mas a janela não abrir por falta de display, execute em uma sessão gráfica. Em Windows e macOS, verifique o Python escolhido com `python -m tkinter` antes de iniciar o simulador; a [documentação do Python](https://docs.python.org/3/library/tkinter.html) descreve esse teste.

### Ambiente virtual opcional

Uma venv pode isolar ferramentas de desenvolvimento, mas **não é necessária** para executar o simulador e não instala Tkinter por si só. Instale e teste Tkinter no Python base antes de criar a venv. Se quiser usá-la no Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m tkinter
```

Se a criação falhar por ausência do módulo `venv`, instale `python3-venv` pelo gerenciador de pacotes. Depois da ativação, `python` e `python3` apontam para a venv. Para sair, execute `deactivate`. A pasta `.venv/` já é ignorada pelo Git.

## Executar a CLI

Abra uma sessão interativa com `python3` (ou `python` se a venv estiver ativa):

```sh
python3 -m memory_simulator cli
```

Digite um comando por vez no prompt `>`. Esta sequência reproduz o primeiro exemplo do enunciado:

```text
init 64
alloc 10 first
alloc 8 first
freeid 2
alloc 6 best
show
stats
```

Comandos disponíveis:

| Comando | Efeito |
| --- | --- |
| `init TAMANHO` | Inicializa ou reinicia a memória. Deve preceder as demais operações. |
| `alloc TAMANHO ALGORITMO` | Aloca com `first`, `best`, `worst` ou `next`, indicado no próprio comando. |
| `freeid ID` / `freeaddr ENDERECO` | Libera pelo ID ou pelo endereço **inicial** do bloco. |
| `show` / `stats` | Exibe o mapa textual e as estatísticas. |
| `defrag OPCAO` | Usa `init`, `end` ou `opt` para deixar o livre no início, no fim ou na posição de menor custo de movimento. |

`Ctrl+D` ou `Ctrl+C` encerra a sessão. `python3 -m memory_simulator --help` lista os modos. Para executar um arquivo inteiro na CLI:

```sh
python3 -m memory_simulator run examples/primeiro-exemplo.cmd
```

Os roteiros são arquivos UTF-8 com um comando por linha. Linhas vazias e comentários iniciados por `#` são ignorados. A sintaxe do arquivo inteiro é validada antes da execução; erro de sintaxe cancela o roteiro, enquanto erro de operação mostra a linha e permite continuar. Na CLI, `show` e `stats` do arquivo são executados normalmente.

## Executar a interface gráfica

Depois de confirmar que `python3 -m tkinter` abre a janela de teste, inicie com o seletor de roteiro ou informe um arquivo inicial:

```sh
python3 -m memory_simulator visual
python3 -m memory_simulator visual examples/nextfit.cmd
```

O botão **Abrir roteiro…** permite trocar o arquivo sem reiniciar o programa. Cada `init`, `alloc`, `freeid`, `freeaddr` ou `defrag` conta como um passo visual; `show` e `stats` são ignorados porque mapa e estatísticas já estão na tela. **Avançar** executa um passo, **Voltar** restaura o estado completo (inclusive IDs e ponteiro Next Fit) e **Reiniciar** volta ao passo zero, anterior ao primeiro `init`.

Para reprodução automática, informe o intervalo em segundos (`0,5` ou `0.5`, por exemplo) e clique em **Reproduzir**. **Pausar** interrompe antes do próximo passo; avançar, voltar, reiniciar, trocar roteiro e fechar a janela também cancelam o agendamento. A reprodução para ao fim do arquivo. A janela mostra o mapa completo, a escala, os blocos e buracos, o ponteiro, as métricas e o rastreio da alteração atual, inclusive falhas.

## Verificar a instalação

Da raiz do repositório, a suíte automatizada usa somente `unittest`:

```sh
python3 -m unittest discover -s tests -v
```

Para conferir os dois modos com o mesmo roteiro, execute `python3 -m memory_simulator run examples/nextfit.cmd` e `python3 -m memory_simulator visual examples/nextfit.cmd`. A janela requer Tkinter; os testes e a CLI não requerem.

## Roteiros de demonstração

Execute qualquer arquivo com `python3 -m memory_simulator run examples/NOME.cmd` ou abra-o com `python3 -m memory_simulator visual examples/NOME.cmd`:

| Arquivo | O que observar |
| --- | --- |
| `primeiro-exemplo.cmd` | Exemplo de 64 bytes do enunciado: IDs 1 e 3 em `@0` e `@10`, 16 bytes ocupados. |
| `nextfit.cmd` | Sete passos do exemplo oficial: depois de liberar ID 1, Next Fit escolhe `@24` e depois volta para `@0`; uso final de 81,25%. |
| `defrag.cmd` | Recria o mesmo estado antes de `init`, `end` e `opt`: custos de 16, 6 e 6 bytes. Ao final, mostra falha por fragmentação e coalescência dos dois lados. |
| `compare.cmd` | Prepara quatro buracos e mostra a escolha de First Fit; em seguida, uma alocação de 10 bytes falha e `defrag opt` compacta a memória. |

Para comparar os quatro algoritmos, copie `examples/compare.cmd` e altere somente o argumento de `alloc 4 first` imediatamente antes de `alloc 10 first` para `best`, `worst` ou `next`. Antes desse pedido, os buracos são `@0 +7B`, `@12 +5B`, `@22 +9B` e `@36 +4B`, e o ponteiro vale `@12`. First, Best, Worst e Next Fit escolhem, respectivamente, `@0`, `@36`, `@22` e `@12`. Na janela, o rastreio mostra a ordem de busca e o buraco escolhido; o ponteiro após a alocação muda conforme a estratégia. `show` e `stats` aparecem na CLI e são ignorados na contagem dos passos visuais.

Exemplo da API, executado na raiz do repositório:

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

Para exibir o mapa pela API:

```python
from memory_simulator import Session
from memory_simulator.presentation.cli import show

session = Session()
session.simulator.init(64)
show(session)
```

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

As [24 histórias de usuário](docs/user-stories.md) estão concluídas. O backlog registra os critérios, testes e inspeções realizados em cada etapa.
