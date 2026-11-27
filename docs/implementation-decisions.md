# Decisões de implementação

## Estado do documento

Este registro descreve as decisões da entrega concluída, de US-01 a US-24: núcleo, CLI, `Player` reversível, janela visual e roteiros dos exemplos oficiais e de comparação. O contrato funcional vem de `context/description/descfinal.pdf`; a distribuição dos módulos está em `docs/architecture.md`.

As entregas estão divididas em 24 histórias e sete épicos em `docs/user-stories.md`. Use os critérios de aceite de cada história para confirmar as decisões descritas aqui e a matriz final para conferir a cobertura do enunciado. Essa divisão organiza a implementação sem adicionar camadas ao simulador.

## Modelo de memória

O simulador representa uma memória física contígua de tamanho fixo após `init`. Endereços são deslocamentos inteiros em bytes, começando em zero. A unidade de alocação é um byte; não há alinhamento, páginas, segmentos ou reserva de espaço adicional dentro dos blocos.

### Estrutura de cada bloco

`Block`, definido em `memory_simulator/core/model.py`, é uma `dataclass` imutável com:

| Campo | Tipo | Significado |
| --- | --- | --- |
| `start` | `int` | Primeiro endereço do bloco. |
| `size` | `int` | Número de bytes do bloco; sempre positivo. |
| `id` | `Optional[int]` | Identificador de alocação. `None` indica um bloco livre; um inteiro positivo indica um bloco ocupado. |

O fim do bloco é calculado como `start + size` e é **exclusivo**. Não se armazena `end`, `is_free` ou `used_size` separadamente: esses valores são derivados dos campos acima. Isso evita estados contraditórios. No modelo pedido, `used_size == size` para todo bloco alocado, pois não existe fragmentação interna.

Os blocos são mantidos em uma tupla, na ordem dos endereços. Eles cobrem toda a memória sem sobreposição ou lacunas. Dois blocos livres adjacentes são sempre unidos após uma liberação. O ID identifica uma alocação, não uma posição; por isso, é preservado quando o bloco se move na compactação. IDs são emitidos em sequência a partir de 1, não são reutilizados e falhas não consomem ID.

### Estado completo

`MemoryState`, também imutável, reúne `total_size`, `blocks`, `next_id` e `next_fit_cursor`. `MemorySimulator.state` é `None` antes do primeiro `init`. `init` cria um único bloco livre e redefine contador e ponteiro; uma chamada posterior reinicia a simulação. O construtor do snapshot verifica cobertura, ordem, IDs ativos, ponteiro e coalescência. A transição só publica o novo estado depois de construí-lo. O ponteiro guarda o endereço imediatamente após a **última alocação bem-sucedida, qualquer que seja o algoritmo**. Pode valer `total_size`; nesse caso, a próxima busca Next Fit dá a volta ao início. Liberação, falha de alocação e erro não o movem; `defrag` o redefine para zero.

A tupla de blocos representa um vetor **lógico** da memória física. Não há uma segunda lista mutável com uma posição por byte. O `show` expande os blocos por byte apenas ao formatar a saída. Essa decisão mantém uma única fonte de verdade, evita sincronização entre estruturas redundantes e não faz o custo da escolha de buracos crescer com o tamanho total da memória. A lista por byte é um produto de apresentação, não o estado do alocador.

## Classes, tipos e responsabilidades

| Tipo ou componente | Responsabilidade |
| --- | --- |
| `Block` | Descrever um intervalo livre ou ocupado e seus dados de controle. |
| `MemoryState` | Congelar um estado completo, inclusive ID seguinte e ponteiro Next Fit; servir como snapshot para voltar. |
| `FitAlg` e `DefragOption` | Limitar algoritmos e opções a valores válidos com `Enum` comum. |
| `Statistics` | Transportar total, ocupado, livre, quantidade de buracos, maior buraco e uso percentual sem texto de apresentação; implementado em US-07. |
| `OperationResult` | Transportar sucesso/erro e informações do passo: bloco afetado, buraco escolhido, ordem de inspeção, coalescência, movimentos e custos. |
| `MemorySimulator` | Expor `init`, `alloc`, `free_id`, `free_addr`, `show`, `stats` e `defrag`; transições atômicas e consultas sem mutação. |
| `Session` e `SessionResult` | Despachar comando tipado sem histórico e devolver operação ou consulta estruturada; usados pela CLI e pelo reprodutor visual. |
| `Player` | Guardar estados, resultados e índice do roteiro visual para avançar, voltar e reiniciar. |
| Parser de comandos | Converter texto em comandos tipados; validar sintaxe e reportar linha do roteiro. |
| CLI e janela Tkinter | Coletar ações e apresentar estado/resultados; não escolher buracos nem alterar blocos diretamente. |

Os módulos ficam em três subpacotes de `memory_simulator/`: `core/` reúne modelo e transições, `application/` contém parser, `Session` e `Player`, e `presentation/` contém CLI, mapa textual e janela. Essa divisão acompanha dependências já existentes, sem mudar os algoritmos ou criar camadas de execução adicionais. `core/` não importa os outros subpacotes; `application/` usa `core/`; `presentation/` usa os dois para apresentar resultados. Os símbolos públicos continuam disponíveis em `memory_simulator/__init__.py`, enquanto os imports diretos de módulos internos usam seus novos caminhos. `__main__.py` permanece no pacote da raiz para a execução sem instalação.

Não há padrão de projeto formal aplicado aos algoritmos: `FitAlg` seleciona uma função sobre a mesma sequência de blocos. `MemorySimulator` concentra a API do núcleo, `Session` despacha comandos sem histórico e `Player` guarda snapshots imutáveis para reversão. Essa divisão resolve as responsabilidades do trabalho sem uma hierarquia de estratégias ou uma segunda representação da memória.

A versão mínima é Python 3.9. O código usa `dataclass(frozen=True)`, `Enum`, `typing.Optional`, tuplas e anotações compatíveis com essa versão. Evita `StrEnum`, `slots=True` em `dataclass` e uniões escritas com `|`. O pacote na raiz permite `python -m memory_simulator` sem instalação, `pyproject.toml` ou ajuste de `PYTHONPATH`.

First Fit é selecionado em `memory_simulator/core/allocation.py`; `memory_simulator/core/simulator.py` divide o buraco e publica o novo snapshot. A liberação por ID localiza apenas um ID ativo; `free_addr` procura somente o início exato de bloco ocupado e delega à mesma transição. Ela absorve os buracos imediatamente vizinhos e constrói um único novo intervalo antes de publicar o estado. `OperationResult.affected_block` guarda o bloco ocupado anterior, `merged_holes` guarda os buracos anteriores absorvidos e `final_hole` guarda o intervalo livre resultante. `FitAlg.FIRST`, `BEST` e `WORST` usam a mesma transição em `memory_simulator/core/simulator.py`; apenas a seleção em `memory_simulator/core/allocation.py` muda. Best e Worst examinam todos os buracos e usam o menor endereço em empates. `FitAlg.NEXT` recebe o ponteiro do estado e percorre os buracos em ordem circular, iniciando pelo primeiro cujo fim excede o ponteiro. Mesmo quando o ponteiro está no interior de um buraco, o bloco ocupa o início desse buraco. A busca examina cada buraco uma vez; toda alocação bem-sucedida atualiza o ponteiro para o fim do novo bloco. A classe `MemorySimulator` é uma fachada pequena para as operações exigidas pelo professor; os cálculos específicos ficam em funções de `memory_simulator/core/allocation.py` e `memory_simulator/core/compaction.py`. Não foi criada uma classe para cada estratégia de encaixe: quatro funções/ramificações sobre a mesma sequência de buracos são suficientes neste escopo. Também não há necessidade de repositório, banco de dados, barramento de eventos ou framework de interface.

## Regras de transição

1. O parser valida a forma do comando; o simulador valida as precondições de estado e domínio. Tamanho de memória e pedido de alocação devem ser inteiros positivos. `free_addr` aceita somente o início exato de um bloco ocupado.
2. Uma operação calcula o novo conjunto de blocos antes de publicá-lo. Se falhar, retorna um resultado de erro e mantém o mesmo `MemoryState`, incluindo contador e ponteiro. Erros esperados são dados do resultado; falhas de programação continuam sendo exceções.
3. Toda alocação ocupa o início do buraco escolhido. Se houver sobra, ela permanece livre como bloco seguinte. O ID é atribuído apenas depois de encontrada uma posição válida.
4. Toda liberação converte o bloco ocupado em livre e une buracos contíguos nos dois lados. O resultado registra os blocos unidos para a interface visual.
5. `MemorySimulator.show()` devolve o snapshot imutável atual; `memory_simulator/presentation/cli.py` também expõe `show()` para formatar e exibir o mapa. Assim a exibição pedida pelo professor fica explícita sem acoplar impressão ao núcleo. `stats()` soma os tamanhos ocupados, deriva livre de total menos ocupado, conta blocos livres e calcula o maior buraco. Devolve `Statistics` imutável com `usage_percent = 100 × occupied / total_size`, sem arredondamento; a CLI apresenta duas casas decimais. Ambas as consultas levantam `ValueError` antes de `init`, sem mutação; `Session` transforma esses erros esperados em `SessionResult` de falha.

As invariantes são: `total_size > 0` após `init`; todos os blocos têm tamanho positivo; o primeiro começa em zero; cada bloco começa no fim do anterior; o último termina em `total_size`; não existem livres adjacentes; IDs ativos são únicos; e `0 <= next_fit_cursor <= total_size`. Os testes devem verificar essas condições após cada transição importante, inclusive quando uma operação falha.

### Estratégias de alocação

`memory_simulator/core/allocation.py` recebe os buracos ordenados e devolve o escolhido junto com a sequência examinada. First Fit escolhe o primeiro suficiente. Best Fit escolhe o suficiente de menor tamanho. Worst Fit escolhe o suficiente de maior tamanho. Empates em Best/Worst Fit são resolvidos pelo menor endereço. Next Fit começa no primeiro buraco cujo fim seja maior que o ponteiro, examina esse buraco inteiro, percorre os demais e volta a zero uma única vez. Cada buraco é examinado no máximo uma vez. O ponteiro passa ao fim do bloco alocado, inclusive se a estratégia usada foi First, Best ou Worst Fit.

Quando nenhum buraco comporta o pedido, o simulador calcula livre total e maior buraco a partir dos blocos e devolve a mensagem prescrita: `Erro: sem espaço contíguo para <N> bytes (livre total: X, maior buraco: Y)`. A falha é um passo visível no roteiro, mas não altera memória.

### Compactação

`memory_simulator/core/compaction.py` implementa o cálculo de destinos para um corte `k`: os primeiros `k` ocupados ficam colados ao início, os restantes ao fim, com um único buraco entre eles quando há bytes livres. US-08 usa `k=n` para `defrag end`; US-09 usa `k=0` para `defrag init`; US-10 avalia todos os cortes para `defrag opt`. `BlockMovement` registra bloco de origem e destino somente quando o endereço inicial mudou. O custo soma os tamanhos desses blocos, não as distâncias. `OPT` escolhe o menor custo e, em empate, o maior `k`. O resultado lista os movimentos, a quantidade, os bytes e o corte. A transição preserva ordem, IDs e próximo ID, e zera o ponteiro, inclusive sem movimentos.

## Comandos, visualização e reversão

`memory_simulator/application/commands.py` interpreta uma linha ou um roteiro inteiro e devolve `Command` imutáveis com espécie, argumentos tipados, texto original e linha. O parser aceita apenas inteiros decimais escritos sem separadores; sinal é aceito, e limites como tamanho positivo pertencem ao simulador. `CommandSyntaxError` distingue erro de forma de erro de execução e inclui a linha original do arquivo. Linhas vazias e comentários iniciados por `#` após espaços iniciais são ignorados. `parse_script()` valida tudo antes de devolver uma tupla, sem executar parcialmente o roteiro. `Session` mantém apenas a referência ao simulador e encaminha todas as operações sem recalcular alocação ou compactação. `SessionResult` retém a operação, o snapshot e as estatísticas quando consultadas; falhas de domínio preservam estado, ID e ponteiro. `run_script()` lê UTF-8 e devolve código 1 em erro de leitura ou sintaxe, antes de despachar qualquer comando. Erros de execução recebem o número de linha, sem cancelar os próximos comandos. A CLI executa `show` e `stats`; o `Player` visual os ignora na contagem de passos. Cada `alloc` fornece seu algoritmo.

`Player.from_script()` valida o roteiro inteiro, filtra `show` e `stats` e começa sem memória no passo zero. Cada `advance()` executa um comando via `Session` e guarda um `StepRecord` com snapshots completos de antes/depois e `SessionResult`. Falhas de execução contam como passo; avanço no fim não altera estado. `MemorySimulator.restore()` aceita somente `MemoryState` ou `None`: `back()` usa o snapshot anterior completo, inclusive ID e ponteiro; a anotação do passo anterior é derivada do índice. Um novo avanço em trecho já visitado restaura o snapshot posterior e devolve o mesmo `SessionResult`, sem despachar novamente. `restart()` restaura `None` e descarta os registros, de modo que a repetição recalcula os passos desde o início. `load_script()` analisa todo o texto antes de substituir comandos e reiniciar; `load_file()` lê UTF-8 e trata `None` como seleção cancelada. Erros de leitura, decodificação e sintaxe são propagados para a janela exibir o motivo, preservando a execução atual. A reprodução automática usa `Tk.after` no próprio laço, sem threads. O intervalo é lido com `float(texto.replace(',', '.'))`, aceitando `0,5` e `0.5`; valores não finitos ou menores/iguais a zero são rejeitados com mensagem. Atrasos positivos menores que 1 ms usam 1 ms, e valores finitos muito grandes são limitados ao maior atraso seguro do agendador. A janela mantém um único callback pendente; Pausar, ações manuais, abertura de arquivo e fechamento cancelam seu identificador. O callback para no último passo.

`memory_canvas.draw_memory()` usa exclusivamente o `MemoryState` para projetar cada intervalo sobre toda a largura disponível do Canvas. A régua marca sempre zero e o fim exclusivo, reduzindo marcas intermediárias em janela estreita. ID recebe cor clara derivada de seu número por distribuição de matizes; o mesmo ID mantém a cor quando muda de endereço. Buracos usam cinza. Blocos largos recebem rótulo no mapa; `memory_simulator/presentation/visual.py` mantém todos os blocos e buracos em lista lateral com rolagem, pois alguns intervalos podem ter menos de um pixel em memórias grandes. A janela exibe comando, passo, estatísticas e mensagem a partir do `Player`. `memory_simulator/presentation/step_view.py` transforma o `OperationResult` em texto de busca, escolha, liberação, coalescência, movimentos e custo, preservando a ordem registrada pelo núcleo. O Canvas contorna intervalos antigos e novos conforme o tipo de alteração, sem inferir decisões do mapa final. Falhas exibem a mensagem do núcleo sem contorno de mudança. Uma marca na régua e um texto numérico indicam o ponteiro Next Fit, inclusive em `total_size`. Voltar ou reiniciar troca o rastreio junto com o snapshot. A reprodução automática usa o agendamento descrito acima. Zoom continua fora do MVP. Os botões `Avançar`, `Voltar` e `Reiniciar` apenas chamam o `Player` e atualizam todos os painéis pelo mesmo `refresh()`; os limites do índice desabilitam avanço ou volta. Carregar roteiro válido e reiniciar voltam ao passo zero, antes de `init`, removendo mapa, métricas e rastreio da execução anterior. A janela não replica transições do núcleo.

`memory_simulator/presentation/text_view.py` formata o mapa em duas linhas por trecho de até 64 bytes; `cli.show()` consulta o núcleo e o imprime. Até 64 bytes e com IDs de um dígito, mantém o formato do exemplo. Trechos adicionais mostram seus intervalos de endereços. Se houver IDs com mais de um dígito, aumenta a largura de **cada célula de byte** nas duas linhas, preservando o alinhamento e exibindo o ID completo. O enunciado não especifica como imprimir IDs ≥ 10; esta escolha fica registrada porque pode diferir de uma comparação automática que espere outro formato. Quebrar em 64 colunas limita a largura de uma saída como `init 100000`, sem omitir bytes. Os blocos ativos são listados na ordem física; quando não há nenhum, a lista mostra `nenhum`. `__main__.py` usa `argparse` e inicia a CLI sem importar Tkinter. `run_interactive()` cria uma `Session` por execução, trata erro de sintaxe sem encerrar o laço e encerra por EOF ou `Ctrl+C` sem traceback. `display_result()` formata consultas e usa as mensagens do núcleo para operações, inclusive a falha de alocação literal do enunciado.

`examples/nextfit.cmd` mantém os sete passos do enunciado; `examples/defrag.cmd` recria o mesmo estado de 64 bytes antes de cada opção, para que os custos sejam comparáveis. Um cenário adicional no mesmo arquivo provoca falha por fragmentação e coalescência. Em `examples/compare.cmd`, quatro buracos de tamanhos diferentes e o ponteiro `@12` fazem um pedido de 4 bytes escolher `@0`, `@36`, `@22` ou `@12`, conforme First, Best, Worst ou Next Fit. Mudar apenas o argumento desse pedido preserva as condições iniciais; os arquivos são aceitos sem adaptação pela CLI e pelo `Player` visual. `tests/test_examples.py` confronta os roteiros com os resultados oficiais e com o despacho compartilhado.

## Comentários, documentação e validação

O código contém docstrings para APIs públicas e comentários para as regras de Next Fit, desempate do `opt`, coalescência e restauração do histórico. Os testes verificam os efeitos dessas decisões no estado e na apresentação.

Os testes cobrem os exemplos do enunciado e as bordas: empate dos encaixes, ponteiro dentro de buraco e no fim da memória, falha sem mutação, ID não reutilizado, endereço interno inválido, coalescência dos dois lados, estatísticas, custo e desempate de `opt`, e volta/reinício exatos. `tests/test_simulator.py` concentra os contratos do simulador; `tests/test_player.py` cobre o histórico separado. A janela foi inspecionada com Tkinter em display virtual para conferir destaques, rótulos, escala, controles e temporização. O README explica a execução dos três modos e o carregamento de roteiros.
