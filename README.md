# memory-allocation-so

Simulador de alocação contígua de memória para a atividade prática de Sistemas Operacionais do professor Fernando Trinta. O enunciado e os slides de referência estão em `context/`.

## Estado do projeto

US-01 a US-25 estão concluídas: o repositório entrega núcleo, CLI, janela visual, roteiros de demonstração e documentação de implementação. O projeto usa Python 3.10+ e o pacote `memory_simulator/` na raiz. Nele, `core/` contém as regras de memória, `application/` interpreta e executa comandos, e `presentation/` contém a CLI e a janela PySide6. `__main__.py` mantém a execução da CLI sem instalação. Consulte a [arquitetura](docs/architecture.md), as [decisões de implementação](docs/implementation-decisions.md) e as [instruções para desenvolvimento](AGENTS.md).

## Preparar o ambiente

É necessário Python **3.10 ou mais recente** para a CLI; a versão fixada do PySide6 atende Python **3.10 a 3.15** para a GUI. Execute os comandos abaixo **na raiz do repositório**, onde estão `memory_simulator/`, `requirements-gui.txt` e `examples/`. Confira o interpretador com:

```sh
python3 --version
```

### CLI sem dependências externas

A CLI e o núcleo usam somente a biblioteca padrão. Para executá-los, não é preciso criar uma venv, instalar o pacote, configurar `PYTHONPATH` nem instalar dependências com `pip`. Basta usar `python3 -m memory_simulator cli` ou `python3 -m memory_simulator run ARQUIVO` na raiz do repositório.

### Interface gráfica com PySide6

A interface usa **PySide6-Essentials 6.12.0**, fixado em `requirements-gui.txt`. Essa distribuição contém os módulos Qt Core, Gui e Widgets usados pela janela, sem os módulos WebEngine e PDF. Use uma venv para isolar a dependência do Python do sistema. Em Linux e macOS:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-gui.txt
python -c "from PySide6.QtWidgets import QApplication; print('PySide6 pronto')"
```

No Windows PowerShell:

```powershell
py -3.10 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-gui.txt
python -c "from PySide6.QtWidgets import QApplication; print('PySide6 pronto')"
```

Se seu Python no Windows tiver outra versão 3.10+, ajuste o seletor `py -3.10`. A venv fica em `.venv/`, que está no `.gitignore`; ative-a em cada novo terminal antes de usar a GUI. A instalação pelo `pip` inclui os binários Qt necessários, mas a janela ainda precisa de uma sessão gráfica. **Tkinter não é usado.**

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

Com a venv ativa, abra a janela vazia ou já carregue um arquivo:

```sh
python -m memory_simulator visual
python -m memory_simulator visual examples/nextfit.cmd
```

O fluxo da janela tem três partes:

1. **Abrir roteiro:** clique em **Abrir roteiro** e escolha um arquivo `.cmd` ou `.txt`. O caminho aparece no topo, junto com o próximo comando. Um roteiro inválido mostra o erro e preserva o arquivo e o passo atuais.
2. **Executar:** clique em **Próximo passo** para executar um comando; **Passo anterior** restaura o snapshot completo, inclusive IDs e ponteiro Next Fit. **Reiniciar roteiro** volta ao passo zero, antes do primeiro `init`. O contador e a barra mostram o progresso.
3. **Inspecionar:** o mapa mostra a memória inteira, a escala de endereços e o ponteiro. A lista à direita mostra cada ID ou buraco, início e tamanho. Clique em um bloco no mapa ou na lista para destacar o mesmo intervalo e ler seus limites; passe o cursor sobre o mapa para ver uma dica. A área **O que aconteceu neste passo** mostra o comando, a mensagem do simulador e o rastreio da busca, coalescência ou compactação.

Cada `init`, `alloc`, `freeid`, `freeaddr` ou `defrag` conta como um passo visual; `show` e `stats` não contam porque mapa e estatísticas já aparecem na tela. Cores por ID e textura distinguem blocos ocupados e livres. Contornos e a legenda identificam o buraco escolhido, a alocação, a liberação e os movimentos.

Para reprodução automática, informe o intervalo em segundos (`0,5` ou `0.5`, por exemplo) e clique em **Reproduzir**. **Pausar** interrompe antes do próximo passo; avançar, voltar, reiniciar, trocar roteiro e fechar a janela também cancelam o agendamento. A reprodução para ao fim do arquivo. Em janelas estreitas, os controles passam para duas linhas e os painéis podem ser rolados sem esconder os botões.

## Verificar a instalação

Da raiz do repositório, com a venv gráfica ativa, execute todos os testes, inclusive os da janela Qt sem display:

```sh
python -m unittest discover -s tests -v
```

Sem PySide6, os testes gráficos são ignorados e a CLI continua funcionando. Para conferir os dois modos com o mesmo roteiro, execute `python -m memory_simulator run examples/nextfit.cmd` e `python -m memory_simulator visual examples/nextfit.cmd`. O modo visual informa o comando de instalação quando a dependência falta.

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

As [25 histórias de usuário](docs/user-stories.md) estão concluídas. O backlog registra os critérios, testes e inspeções realizados em cada etapa.
