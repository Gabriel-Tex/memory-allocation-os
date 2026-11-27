# Arquitetura — simulador de alocação de memória

Estado: US-01 a US-23 implementam núcleo, CLI, `Player` reversível, janela visual e roteiros para os exemplos e comparação das estratégias.

## 1. Objetivo e limites

Este documento descreve a implementação em Python do trabalho de `context/description/descfinal.pdf` e os recursos visuais ainda planejados. O produto tem dois modos de uso: uma CLI interativa, que também executa roteiros, e uma aplicação visual passo a passo que carrega esses mesmos roteiros. Ambos usam **o mesmo simulador e o mesmo interpretador de comandos**. Os slides em `context/slides/` dão a base conceitual: áreas contíguas livres e ocupadas, estratégias de encaixe, coalescência e compactação.

O modelo é deliberadamente o de **alocação contígua de tamanho variável** pedido pelo enunciado. Endereços e tamanhos são inteiros em bytes; não há alinhamento, fragmentação interna, paginação, memória virtual, processos reais, concorrência ou persistência de estado. Recursos como buddy, slab e MMU, embora apareçam nos slides, não fazem parte deste simulador.

## 2. Organização e fluxo

```text
CLI interativa / roteiro                  Janela visual (Tkinter)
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

O núcleo conhece apenas blocos, endereços, políticas de escolha e resultados. Não imprime, abre arquivos nem depende de Tkinter. O parser converte texto em comandos tipados; `Session` os despacha sem guardar histórico. Apenas `Player`, usado pela interface visual, conserva estados e resultados para avançar e voltar. A CLI e a janela somente apresentam resultados e coletam ações do usuário. Essa separação impede divergências entre a simulação textual e a visual.

O pacote permanece em `memory_simulator/` na raiz. `core/` reúne estado e operações; `application/` contém parser, despacho e histórico; `presentation/` contém CLI, formatação textual e janela. As dependências seguem da apresentação para a aplicação e o núcleo, e da aplicação para o núcleo. O núcleo não importa os outros subpacotes. `__init__.py` preserva os símbolos públicos do pacote; `__main__.py` seleciona o modo de uso. Os módulos internos usam seus novos caminhos, sem módulos de compatibilidade na raiz.

### Escolhas de Python

O código usa Python 3.9+ e biblioteca padrão: `@dataclass(frozen=True)` para estados, blocos e resultados; `Enum` comum para algoritmos/opções; `typing.Optional` nas anotações opcionais; tuplas para expor estados somente para leitura; `argparse` para os modos de execução; `pathlib.Path` para roteiros; e `tkinter`/`ttk` para a janela. O intervalo decimal da reprodução automática usa `float` e aceita vírgula ou ponto. O pacote na raiz permite `python -m memory_simulator` após o clone, sem instalação ou ajuste de `PYTHONPATH`. A interface gráfica depende de Python com Tk disponível, conforme o README. Os testes usam `unittest`, sem dependência obrigatória de terceiros.

### Representação da memória

- `Block`: registro imutável com `start`, `size` e `id` (`None` significa livre). O intervalo ocupado é `[start, start + size)`, com fim exclusivo; `end` é derivado.
- `MemoryState`: registro imutável com `total_size`, tupla de blocos ordenados por endereço, `next_id` e `next_fit_cursor`. Antes de `init`, `MemorySimulator.state` é `None`.
- A lista de blocos é o **vetor lógico da memória física**: os blocos cobrem todos os endereços de `0` a `total_size - 1`. Não se mantém um segundo vetor por byte como fonte de verdade; o mapa textual por byte é derivado desse estado. Isso evita duas representações mutáveis que poderiam divergir e mantém a operação sobre buracos proporcional ao número de blocos, não ao total de bytes.
- Em todo estado válido: tamanhos são positivos; blocos não se sobrepõem nem deixam lacunas fora dos blocos livres; dois blocos livres nunca são adjacentes; IDs ativos são únicos; `next_id` é maior que qualquer ID ativo; `0 <= next_fit_cursor <= total_size`. O valor `total_size` é possível quando a última alocação termina no fim da memória: a próxima busca dá a volta para zero.
- Uma operação bem-sucedida constrói um novo `MemoryState`. Falhas retornam um erro estruturado e preservam exatamente o estado anterior. As telas recebem estados somente para leitura.

`OperationResult` carrega sucesso, mensagem, bloco afetado, buraco escolhido, buracos examinados, vizinhos livres absorvidos na liberação, buraco final e, para `defrag`, movimentos, quantidade, bytes e corte. Best e Worst Fit registram todos os buracos examinados, pois a escolha requer comparar todos eles. Next Fit registra a ordem circular até encontrar espaço ou esgotar os buracos. Esses dados permitem destacar o passo atual sem tentar reconstruir a operação comparando desenhos.

## 3. Contratos do simulador

| Operação | Comportamento implementado ou planejado |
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

`Player` filtra `show`/`stats`, mantém a lista de comandos executáveis, o índice do passo atual e registros `StepRecord` com resultado e snapshots imutáveis de antes/depois. `advance()` executa exatamente um comando por meio de `Session`, inclusive quando ele falha; no fim devolve `None`. `back()` restaura o snapshot anterior inteiro via `MemorySimulator.restore()`, recuperando blocos, total, próximo ID e ponteiro. Ao avançar de novo, o `Player` reutiliza resultado e snapshot registrados, sem recalcular o comando. `restart()` restaura o estado sem memória, zera índice e descarta resultados; `load_script()` e `load_file()` só substituem os comandos após leitura e validação completas. Seleção cancelada (`None`) e erros preservam o roteiro atual. A reprodução automática é controlada pela janela com `Tk.after`, sem threads: converte o texto com `float(texto.replace(',', '.'))`, rejeita valores não finitos ou menores/iguais a zero, e agenda no mínimo 1 ms. Mantém apenas um callback pendente, para no fim do roteiro e pausa antes de avanço/volta manuais, reinício, troca de arquivo ou fechamento.

## 5. Interface visual

`memory_simulator/presentation/visual.py` abre uma janela Tkinter por `python -m memory_simulator visual [arquivo]`; sem caminho, abre o seletor. O `Player` preserva o roteiro anterior em falha de leitura ou sintaxe, que a janela mostra em diálogo. A janela já exibe comando, contador `passo/total`, botões `Avançar`, `Voltar` e `Reiniciar`, e estatísticas. `memory_simulator/presentation/memory_canvas.py` desenha o mapa proporcional de toda a memória com régua de endereços, preenchimento distinto para livre/ocupado e cor estável por ID. Rótulos cabem nos blocos largos; a lista lateral com rolagem mantém todos os IDs, endereços e tamanhos legíveis para blocos estreitos. Redimensionar redesenha o mapa sem alterar o estado. Zoom continua fora do MVP. Os controles `Reproduzir`, `Pausar` e o intervalo em segundos ficam em uma linha acima do mapa. O Canvas e a lista têm altura inicial menor para manter estatísticas e rastreio visíveis em `720×520`.

`step_view.describe_step()` apresenta a ordem dos buracos examinados, o buraco escolhido, o bloco anterior liberado, os vizinhos unidos, destinos do `defrag` e custos. `memory_canvas.draw_memory()` usa os intervalos do `OperationResult` para contornar o buraco escolhido e o novo bloco, o buraco final e os intervalos anteriores da liberação, e origens e destinos dos movimentos. O ponteiro Next Fit aparece na régua e numericamente, inclusive em `total_size`. Falhas exibem a mensagem do núcleo e indicam ausência de alteração, sem contorno de transição. Voltar, reiniciar e trocar roteiro derivam novamente os destaques do resultado do passo atual. A UI não implementa regras de alocação.

Os botões `Avançar`, `Voltar` e `Reiniciar` chamam apenas os métodos do `Player` e em seguida atualizam todos os painéis por `refresh()`. O índice determina quais botões ficam disponíveis. Uma tentativa de avanço no fim ou de volta no início não muda o snapshot. A troca de arquivo validado e o reinício recolocam contador, mapa, métricas e rastreio no passo zero; falha no carregamento preserva o estado anterior.

`VisualWindow.play()` valida o intervalo, marca a reprodução como ativa e agenda um único callback para o próximo passo. O callback avança o `Player`, atualiza os painéis e agenda o passo seguinte somente se ainda houver comandos. `pause()` cancela o identificador retornado por `Tk.after`; os comandos manuais a chamam antes de alterar o passo. O fechamento também a chama antes de destruir os widgets. Um intervalo finito muito grande é limitado ao maior atraso representável com segurança pelo agendador; valores pequenos positivos são convertidos para pelo menos 1 ms.

## 6. Arquivos implementados e planejados

Os caminhos abaixo descrevem a organização atual. O núcleo e a interface textual estão implementados até US-15; `memory_simulator/application/player.py` cobre US-16 a US-18; `memory_simulator/presentation/memory_canvas.py`, `memory_simulator/presentation/step_view.py`, `memory_simulator/presentation/visual.py` e `tests/test_visual.py` cobrem US-19 a US-22. `examples/` e `tests/test_examples.py` cobrem US-23.

| Arquivo | Função |
| --- | --- |
| `README.md` | Instruções de execução sem instalação obrigatória: CLI interativa e por roteiro, abertura da janela e exemplos de uso. |
| `AGENTS.md` | Instruções para futuros agentes de desenvolvimento: fontes, requisitos obrigatórios, padrões de código, comentários, testes e atualização da documentação. |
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
| `memory_simulator/presentation/memory_canvas.py` | Desenho proporcional do mapa, régua, blocos, ponteiro e contornos de alteração no Canvas do Tkinter. |
| `memory_simulator/presentation/step_view.py` | Texto do rastreio e das mudanças do passo a partir de `SessionResult`. |
| `memory_simulator/presentation/visual.py` | Janela Tkinter, seleção de arquivo, controles manuais, reprodução via `Tk.after` e atualização dos painéis a partir do `Player`. |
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
| `tests/test_visual.py` | Desenho proporcional, régua e cores sem display; atualização dos painéis, seleção de arquivo e erros com widgets simulados. |
| `tests/test_examples.py` | Resultados oficiais dos roteiros, escolhas distintas e equivalência entre `Session`, CLI e `Player`. |

As pastas `context/description/` e `context/slides/` permanecem como material de referência; não participam da execução.

## 7. Verificação e sequência de implementação

O detalhamento desta sequência está em `docs/user-stories.md`: cada história tem dependências e critérios de aceite próprios. Os épicos de comandos e compactação compartilham apenas os contratos necessários; CLI e histórico visual podem ser desenvolvidos separadamente sobre o despacho comum.

1. Implementar modelo, invariantes e operações básicas, cobrindo os exemplos do enunciado.
2. Implementar escolha dos quatro algoritmos e compactação, com testes para casos de borda e desempates.
3. Implementar parser, CLI e execução de roteiro; conferir a saída e os valores dos exemplos oficiais.
4. Verificar a janela visual com roteiro contendo falha, coalescência e compactação; conferir escala, rastreio, navegação e temporização.
5. Completar README e documentação das decisões tomadas; executar a suíte e os roteiros de exemplo.

Os testes principais devem confirmar também memória totalmente livre/ocupada, coalescência dos dois lados, endereço interno inválido em `freeaddr`, Next Fit com ponteiro dentro de buraco ou em `total_size`, operações antes de `init`, reinit e `defrag` sem movimentos. A UI será conferida com roteiro contendo falha de alocação, liberação com fusão e `defrag opt`, pois esses casos exigem mais do que comparar apenas o mapa final.
