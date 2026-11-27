# Arquitetura — simulador de alocação de memória

Estado: US-01 a US-25 concluídas; núcleo, CLI, janela visual PySide6, roteiros e documentação de entrega estão implementados.

## 1. Objetivo e limites

Este documento descreve a implementação em Python do trabalho de `context/description/descfinal.pdf`. O produto tem dois modos de uso: uma CLI interativa, que também executa roteiros, e uma aplicação visual passo a passo que carrega esses mesmos roteiros. Ambos usam **o mesmo simulador e o mesmo interpretador de comandos**. Os slides em `context/slides/` dão a base conceitual: áreas contíguas livres e ocupadas, estratégias de encaixe, coalescência e compactação.

O modelo é deliberadamente o de **alocação contígua de tamanho variável** pedido pelo enunciado. Endereços e tamanhos são inteiros em bytes; não há alinhamento, fragmentação interna, paginação, memória virtual, processos reais, concorrência ou persistência de estado. Recursos como buddy, slab e MMU, embora apareçam nos slides, não fazem parte deste simulador.

## 2. Organização e fluxo

```text
CLI interativa / roteiro                  Janela visual (PySide6)
          │                                         │
          │                                         ▼
          │                                Player (histórico)
          └──────────────┬──────────────────────────┘
                         ▼
                 Parser + Session (despacho)
                         │
                         ▼
               MemorySimulator (núcleo)
                    ┌──────────┼──────────┐
                    ▼          ▼          ▼
               seleção     compactação   métricas
               de buraco
                    └──────────┬──────────┘
                               ▼
                  estado de memória por blocos
```

O núcleo conhece apenas blocos, endereços, políticas de escolha e resultados. Não imprime, abre arquivos nem depende de PySide6. O parser converte texto em comandos tipados; `Session` os despacha sem guardar histórico. Apenas `Player`, usado pela interface visual, conserva estados e resultados para avançar e voltar. A CLI e a janela somente apresentam resultados e coletam ações do usuário. Essa separação impede divergências entre a simulação textual e a visual.

O pacote permanece em `memory_simulator/` na raiz. `core/` reúne estado e operações; `application/` contém parser, despacho e histórico; `presentation/` contém CLI, formatação textual e janela. As dependências seguem da apresentação para a aplicação e o núcleo, e da aplicação para o núcleo. O núcleo não importa os outros subpacotes. `__init__.py` preserva os símbolos públicos do pacote; `__main__.py` seleciona o modo de uso. Os módulos internos usam seus novos caminhos, sem módulos de compatibilidade na raiz.

### Escolhas de Python

O projeto usa Python 3.10+. O núcleo e a CLI permanecem na biblioteca padrão: `@dataclass(frozen=True)` para estados e resultados, `Enum` para algoritmos e opções, `argparse` para os modos e `pathlib.Path` para roteiros. O pacote na raiz permite `python -m memory_simulator` após o clone, sem instalar o projeto ou ajustar `PYTHONPATH`. A janela depende de `PySide6-Essentials==6.12.0` em `requirements-gui.txt`, carregado somente no modo `visual`. Os testes usam `unittest`; os da janela executam Qt com a plataforma `offscreen` quando a dependência está instalada.

### Representação da memória

- `Block`: registro imutável com `start`, `size` e `id` (`None` significa livre). O intervalo ocupado é `[start, start + size)`, com fim exclusivo; `end` é derivado.
- `MemoryState`: registro imutável com `total_size`, tupla de blocos ordenados por endereço, `next_id` e `next_fit_cursor`. Antes de `init`, `MemorySimulator.state` é `None`.
- A lista de blocos é o **vetor lógico da memória física**: os blocos cobrem todos os endereços de `0` a `total_size - 1`. Não se mantém um segundo vetor por byte como fonte de verdade; o mapa textual por byte é derivado desse estado. Isso evita duas representações mutáveis que poderiam divergir e mantém a operação sobre buracos proporcional ao número de blocos, não ao total de bytes.
- Em todo estado válido: tamanhos são positivos; blocos não se sobrepõem nem deixam lacunas fora dos blocos livres; dois blocos livres nunca são adjacentes; IDs ativos são únicos; `next_id` é maior que qualquer ID ativo; `0 <= next_fit_cursor <= total_size`. O valor `total_size` é possível quando a última alocação termina no fim da memória: a próxima busca dá a volta para zero.
- Uma operação bem-sucedida constrói um novo `MemoryState`. Falhas retornam um erro estruturado e preservam exatamente o estado anterior. As telas recebem estados somente para leitura.

`OperationResult` carrega sucesso, mensagem, bloco afetado, buraco escolhido, buracos examinados, vizinhos livres absorvidos na liberação, buraco final e, para `defrag`, movimentos, quantidade, bytes e corte. Best e Worst Fit registram todos os buracos examinados, pois a escolha requer comparar todos eles. Next Fit registra a ordem circular até encontrar espaço ou esgotar os buracos. Esses dados permitem destacar o passo atual sem tentar reconstruir a operação comparando desenhos.

## 3. Contratos do simulador

| Operação | Comportamento implementado |
| --- | --- |
| `init(tamanho)` | Aceita inteiro positivo, cria um único bloco livre, redefine o próximo ID para 1 e o ponteiro Next Fit para 0. É exigido antes dos outros comandos; nova chamada reinicia a memória. |
| `alloc(tamanho, algoritmo)` | Aceita inteiro positivo e `first`, `best`, `worst` ou `next`. Escolhe um buraco, aloca **no início dele**, deixa a sobra livre, emite ID sequencial e resultado com rastreio da busca. Toda alocação bem-sucedida atualiza o ponteiro Next Fit para o fim do novo bloco, mesmo quando usa outro algoritmo; falha não consome ID nem move ponteiro. |
| `free_id(id)` / `free_addr(endereço)` | Localizam apenas bloco alocado existente; `free_addr` exige seu endereço **inicial**. Liberam e unem buracos adjacentes. Não alteram o ponteiro Next Fit. Erro não altera o estado. |
| `show()` | `MemorySimulator.show()` fornece um snapshot somente para leitura e levanta `ValueError` antes de `init`. `memory_simulator/presentation/cli.py` expõe `show()` para formatar e exibir o mapa em duas linhas (`#`/`.` e IDs). |
| `stats()` | Implementado: devolve `Statistics` imutável com total, ocupado, livre, quantidade de buracos, maior buraco livre e uso efetivo percentual. Antes de `init`, levanta `ValueError` sem alterar o estado. |
| `defrag(opção)` | Os modos `END`, `INIT` e `OPT` estão implementados: preservam ordem, tamanhos e IDs, deixam no máximo um buraco e informam movimentos, custo e corte; redefinem o ponteiro para 0 mesmo sem movimento. |

### Escolha dos buracos

- **First Fit:** primeiro buraco suficiente em ordem crescente de endereço.
- **Best Fit:** menor buraco suficiente; empate pelo menor endereço.
- **Worst Fit:** maior buraco suficiente; empate pelo menor endereço.
- **Next Fit:** começa no primeiro buraco cujo fim exclusivo seja maior que o ponteiro. Se o ponteiro estiver dentro do buraco, examina o **buraco inteiro** e, se couber, aloca no **início** dele. Prossegue por endereço crescente, retorna ao início após o fim da memória e examina cada buraco no máximo uma vez. A ordem dos buracos examinados integra o resultado da operação.

Se nenhum buraco comportar o pedido, o resultado deve permitir à CLI exibir exatamente `Erro: sem espaço contíguo para <N> bytes (livre total: X, maior buraco: Y)`; a janela mostra a mesma mensagem. Outros erros de comando ou endereço recebem mensagens claras, sem mudança de memória.

### Compactação

- `init`: todos os blocos ocupados ficam colados ao fim; o único espaço livre fica no início.
- `end`: todos os blocos ocupados ficam colados ao início; o espaço livre fica no fim.
- `opt`: para `n` blocos ocupados, avalia cada corte `k` de `0` a `n`. Os `k` primeiros ficam colados ao início e os demais ao fim. O custo é a soma dos tamanhos **somente dos blocos cujo endereço inicial muda**. Escolhe o menor custo; no empate, o maior `k`. Isso reproduz o exemplo do enunciado em que `k=2` vence `k=1` com o mesmo custo.

`memory_simulator/core/compaction.py` calcula destinos e movimentos para qualquer corte entre zero e o número de blocos ocupados. `END` usa o último corte, `INIT` usa zero e `OPT` compara todos os cortes pelo custo de bytes movimentados, desempatando pelo maior corte. O simulador valida o novo estado antes de publicá-lo. Memória vazia ou cheia não cria bloco de tamanho zero.

### Estatísticas e apresentação textual

`ocupado = soma dos tamanhos ocupados`, `livre = total - ocupado`, `buracos = número de blocos livres`, `maior buraco = máximo dos tamanhos livres` (zero se não houver) e `uso efetivo = 100 × ocupado / total`, sem arredondamento no núcleo; `memory_simulator/presentation/text_view.py` apresenta duas casas decimais. Fragmentação externa é reportada como **quantidade de buracos**, exatamente como definida no trabalho; não se inventa uma taxa adicional.

`text_view.format_map()` gera as duas linhas por endereço do exemplo e lista os blocos ativos com `id`, endereço e tamanho. Para até 64 bytes e IDs de um dígito, o formato do exemplo é preservado. Para memórias maiores, o mapa é quebrado em trechos de até 64 bytes, com o intervalo de endereços indicado em cada trecho; isso evita linhas de milhares de colunas. Para IDs de dois ou mais dígitos, o formatador amplia igualmente a largura de cada célula nas duas linhas, preservando alinhamento e ID completo. **O enunciado não define a representação de IDs ≥ 10**: essa largura variável é uma decisão local e pode produzir saída diferente de um comparador automático que presuma outro formato. A lista textual de blocos mantém o ID exato em todos os casos. `cli.show()` consulta e imprime esse texto; o laço da CLI também está implementado.

## 4. Comandos, roteiro e histórico

`memory_simulator/application/commands.py` reconhece `init`, `alloc`, `freeid`, `freeaddr`, `show`, `stats` e `defrag`, valida quantidade e tipo de argumentos e preserva a linha original e seu número. `parse_script()` devolve a tupla apenas depois de validar todas as linhas; não executa comandos nem impõe regras de estado. `Session.execute()` despacha os comandos ao mesmo `MemorySimulator`, devolvendo `SessionResult` com mensagem, resultado da operação, snapshot e, nas consultas, estatísticas. Erros de execução não interrompem a sessão. O roteiro usa uma linha por comando; linhas vazias e linhas cujo primeiro caractere após espaços seja `#` são ignoradas. `__main__.py` inicia `cli`, `run <arquivo>` ou `visual [arquivo]`. `run_script()` lê UTF-8, valida tudo antes do despacho e mostra erros de execução com sua linha, prosseguindo. Na visualização, `show` e `stats` são ignorados e não contam como passos; na CLI são executados normalmente. O roteiro não escolhe um algoritmo global: cada `alloc` traz o seu.

Ao carregar um roteiro visual, o parser verifica **todas as linhas** antes de iniciar a reprodução e informa linha e motivo de erro sintático. Erros de execução, como falta de espaço ou ID inexistente, são resultados do respectivo passo: aparecem na tela, deixam o estado intacto e podem ser desfeitos. Um roteiro válido começa com `init` antes de operações de memória, podendo conter outro `init` para reiniciar a simulação.

`Player` filtra `show`/`stats`, mantém a lista de comandos executáveis, o índice do passo atual e registros `StepRecord` com resultado e snapshots imutáveis de antes/depois. `advance()` executa exatamente um comando por meio de `Session`, inclusive quando ele falha; no fim devolve `None`. `back()` restaura o snapshot anterior inteiro via `MemorySimulator.restore()`, recuperando blocos, total, próximo ID e ponteiro. Ao avançar de novo, o `Player` reutiliza resultado e snapshot registrados, sem recalcular o comando. `restart()` restaura o estado sem memória, zera índice e descarta resultados; `load_script()` e `load_file()` só substituem os comandos após leitura e validação completas. Seleção cancelada (`None`) e erros preservam o roteiro atual. A reprodução automática é controlada pela janela com `QTimer`, sem threads: converte o texto com `float(texto.replace(',', '.'))`, rejeita valores não finitos ou menores/iguais a zero, e agenda no mínimo 1 ms. Mantém apenas um temporizador ativo, para no fim do roteiro e pausa antes de avanço/volta manuais, reinício, troca de arquivo ou fechamento.

## 5. Interface visual

`memory_simulator/presentation/visual.py` abre uma janela Qt por `python -m memory_simulator visual [arquivo]`. Sem arquivo, a tela inicial explica como abrir um roteiro, executar os passos e examinar o mapa. Com arquivo, exibe o caminho e o próximo comando sem executar o primeiro `init`. O `Player` valida o roteiro antes de substituí-lo; falhas de leitura e sintaxe aparecem em diálogo e mantêm o roteiro e o passo anteriores. O topo reúne arquivo e progresso, as estatísticas ficam em um painel próprio, mapa e lista ocupam a região central, e a explicação do passo fica ao lado do mapa. Navegação e reprodução permanecem acessíveis no rodapé; em janelas estreitas, os controles passam a duas linhas e o conteúdo pode ser rolado.

`MemoryCanvas` projeta todos os blocos do `MemoryState` na largura disponível, sem segunda memória por byte. A régua inclui zero e o fim exclusivo, com marcas intermediárias conforme o espaço. Cada ID recebe cor estável; buracos usam textura cinza. Blocos largos mostram ID, endereço e tamanho no mapa. Para blocos estreitos, a tabela sempre oferece esses dados; seleção de qualquer lado destaca o mesmo intervalo, mostra seus limites e permite inspecionar por dica ao passar o cursor. O ponteiro Next Fit é marcado na régua, inclusive quando coincide com `total_size`.

`step_view.describe_step()` apresenta a ordem de busca, o buraco escolhido, a liberação, a coalescência e os movimentos e custos de `defrag` com dados do `OperationResult`. O mapa contorna os intervalos antigos e novos registrados pelo núcleo: amarelo tracejado para buraco examinado ou unido, verde para alocação, rosa para liberação e roxo para movimento. Uma borda branca identifica seleção. Texto, textura e traçado complementam as cores. Falhas mostram a mensagem do núcleo e não recebem contorno de mudança. Avançar, voltar e reiniciar atualizam todos os painéis a partir do mesmo snapshot; a UI não implementa regras de alocação.

`VisualWindow.play()` valida o intervalo decimal e inicia um `QTimer` de disparo único. Cada disparo executa um passo e reprograma o temporizador somente se restarem comandos. `pause()` o interrompe; ações manuais, troca de arquivo e fechamento chamam essa rotina antes de modificar a tela. Os controles desabilitam ações impossíveis no início e no fim. Intervalos positivos menores que 1 ms usam 1 ms; valores finitos enormes são limitados ao maior atraso seguro do temporizador.

## 6. Arquivos do projeto

Os caminhos abaixo descrevem a organização entregue. O núcleo e a interface textual cobrem US-01 a US-15; `memory_simulator/application/player.py` cobre US-16 a US-18; `memory_simulator/presentation/memory_canvas.py`, `memory_simulator/presentation/step_view.py`, `memory_simulator/presentation/visual.py` e `tests/test_visual.py` cobrem US-19 a US-22 e a modernização da US-25. `examples/` e `tests/test_examples.py` cobrem US-23. A verificação de execução e a documentação de entrega completam US-24.

| Arquivo | Função |
| --- | --- |
| `README.md` | Instruções da CLI sem instalação e da GUI com venv e dependência opcional, além do fluxo da janela e dos exemplos. |
| `AGENTS.md` | Instruções para futuros agentes de desenvolvimento: fontes, requisitos obrigatórios, padrões de código, comentários, testes e atualização da documentação. |
| `requirements-gui.txt` | Dependência Qt opcional e fixada para o modo visual; a CLI não a carrega. |
| `.gitignore` | Exclui arquivos locais e gerados do versionamento, preservando fontes, roteiros e PDFs de referência. |
| `docs/architecture.md` | Contratos, decisões e mapa dos componentes do projeto (este documento). |
| `docs/implementation-decisions.md` | Registro das estruturas de dados, classes, escolhas de Python, regras de transição e critérios de validação. |
| `docs/user-stories.md` | Backlog ordenado por épicos, com dependências, passos, critérios de aceite e matriz de cobertura do trabalho. |
| `memory_simulator/__init__.py` | Identifica o pacote e expõe apenas a API pública necessária. |
| `memory_simulator/__main__.py` | Ponto de entrada de `python -m memory_simulator` logo após o clone; seleciona `cli`, `run <arquivo>` ou `visual [arquivo]`. |
| `memory_simulator/core/`, `application/` e `presentation/` | Subpacotes com `__init__.py` próprios; separam núcleo, execução de comandos e interfaces sem alterar a API pública. |
| `memory_simulator/core/model.py` | Tipos do domínio: bloco, estado, algoritmos/opções, estatísticas, rastreio e resultado de operação. |
| `memory_simulator/core/allocation.py` | Seleção do buraco para os quatro algoritmos e registro da ordem de inspeção; não modifica memória. |
| `memory_simulator/core/compaction.py` | Planejamento dos destinos de `init`, `end` e `opt` e cálculo dos movimentos. |
| `memory_simulator/core/simulator.py` | API `MemorySimulator`: inicializar, alocar, liberar, coalescer, compactar, expor estado para `show` e calcular `stats`; aplica transições atômicas e preserva invariantes. |
| `memory_simulator/application/commands.py` | Tipos e parser dos comandos de linha e dos roteiros; valida sintaxe e mantém referência à linha original. |
| `memory_simulator/application/session.py` | Despacho dos comandos para o simulador, sem armazenamento de histórico; usado pela CLI e pelo `Player`. |
| `memory_simulator/application/player.py` | Histórico e índice do roteiro visual; avança, volta e reinicia restaurando estados e resultados completos. |
| `memory_simulator/presentation/text_view.py` | Formatação do mapa e das estatísticas em trechos de até 64 bytes, sem alterar estado. |
| `memory_simulator/presentation/cli.py` | Laço interativo e execução textual de roteiros; expõe `show()` para formatar e exibir o estado; trata erros de uso. |
| `memory_simulator/presentation/memory_canvas.py` | Widget Qt para mapa proporcional, régua, ponteiro, contornos e seleção ligada à lista. |
| `memory_simulator/presentation/step_view.py` | Texto do rastreio e das mudanças do passo a partir de `SessionResult`. |
| `memory_simulator/presentation/visual.py` | Janela PySide6, seleção de arquivo, painéis, controles manuais e reprodução via `QTimer`. |
| `examples/primeiro-exemplo.cmd` | Roteiro executável da sessão de 64 bytes do enunciado, com `show` e `stats`. |
| `examples/nextfit.cmd` | Sete passos do exemplo oficial de Next Fit, incluindo a volta circular. |
| `examples/defrag.cmd` | Recria o estado do enunciado antes de cada opção; acrescenta falha por fragmentação e coalescência. |
| `examples/compare.cmd` | Quatro buracos e ponteiro fixos para comparar os encaixes alterando um argumento de `alloc`. |
| `tests/test_allocation.py` | Casos de escolha, empate, divisão de buraco, falha sem mutação e sem consumo de ID, Next Fit e sua volta circular. |
| `tests/test_simulator.py` | Operações do simulador: inicialização, liberação por ID/endereço, coalescência dos dois lados, estatísticas, erros e invariantes. |
| `tests/test_compaction.py` | Layouts `init`/`end`/`opt`, desempate de `k`, custos, preservação de ordem/IDs e reinício do ponteiro. |
| `tests/test_commands_session.py` | Parser, execução do mesmo roteiro pela CLI e pelo despacho compartilhado, validação de linhas e ausência de histórico na `Session`. |
| `tests/test_player.py` | Ignorar `show`/`stats` no visual, avanço, volta, reinício e restauração exata de IDs e ponteiro. |
| `tests/test_presentations.py` | Texto das duas linhas, quebra em 64 colunas, IDs com vários dígitos, estatísticas e conteúdo dos resultados usados pelo desenho visual. |
| `tests/test_visual.py` | Testes Qt sem display do mapa, seleção sincronizada, painéis, arquivos, histórico e reprodução. |
| `tests/test_examples.py` | Resultados oficiais dos roteiros, escolhas distintas e equivalência entre `Session`, CLI e `Player`. |

As pastas `context/description/` e `context/slides/` permanecem como material de referência; não participam da execução.

## 7. Verificação da entrega

A suíte é executada da raiz com `python -m unittest discover -s tests -v`. Os mesmos roteiros em `examples/` são aceitos por `run` e `visual`; `tests/test_examples.py` confere os exemplos do enunciado, os quatro encaixes e a equivalência entre `Session`, CLI e `Player`. A CLI segue executável sem instalação. Os testes visuais usam PySide6 em modo sem display e a janela foi inspecionada em tamanhos padrão e reduzido.
