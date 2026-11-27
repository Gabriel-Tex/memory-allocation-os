# Histórias de usuário

## Escopo e uso do backlog

Este backlog cobre a implementação completa do trabalho do professor Fernando Trinta, conforme `context/description/descfinal.pdf`, e as decisões de `architecture.md` e `implementation-decisions.md`. O andamento e as evidências são registrados em cada história. Os critérios podem ser verificados primeiro pela API do simulador e, depois, pelas interfaces que a utilizam. Uma história de núcleo não exige uma tela própria para ser aceita.

Os IDs são estáveis. A ordem abaixo é a recomendada para implementação; as dependências indicam os pré-requisitos reais, sem obrigar a conclusão de todo épico anterior. Os épicos agrupam capacidades distintas. O compartilhamento do núcleo é intencional: duplicar regras para obter independência entre interfaces comprometeria a correção do simulador.

| Ordem | Épico | Resultado | Dependências externas mínimas |
| --- | --- | --- | --- |
| 1 | E1 — Operações e métricas de memória | Inicializar, alocar, liberar e medir memória pela API | Nenhuma |
| 2 | E2 — Compactação | Reorganizar memória com os três modos e informar custo | US-01 a US-03 |
| 3 | E3 — Comandos compartilhados | Interpretar e despachar comandos sem histórico | Parser independente; despacho usa E1/E2 conforme a operação |
| 4 | E4 — Interface textual | Executar CLI interativa e roteiros, com mapa e estatísticas | E1 e E3; E2 para disponibilizar todos os comandos |
| 5 | E5 — Histórico visual | Executar roteiro de forma reversível, sem depender da biblioteca gráfica | E3; operações de E1/E2 conforme o roteiro |
| 6 | E6 — Interface visual | Escolher roteiro, inspecionar passos e controlar reprodução | E5; resultados e métricas de E1/E2 |
| 7 | E7 — Comparação e entrega | Demonstrar algoritmos, verificar integração e preparar entrega | E1 a E6 |

E2 e o parser de E3 podem avançar independentemente depois de definidos os contratos do modelo. E4 e E5 usam o mesmo despacho, mas nenhum depende do histórico ou da apresentação do outro. E6 não depende do formatador textual. A validação de cada feature ocorre junto de sua implementação; E7 confirma a integração final.

## Critérios comuns de conclusão

Estes critérios se aplicam a todas as histórias, além dos critérios específicos:

- Respeitar Python 3.10+ e o pacote `memory_simulator/` na raiz. CLI e GUI usam o mesmo núcleo e parser; o PySide6-Essentials é dependência apenas do modo visual.
- Preservar as invariantes de blocos e estado definidas na arquitetura. Erros esperados não alteram memória, próximo ID ou ponteiro. Leituras não alteram estado.
- Manter comentários e docstrings suficientes para explicar contratos, decisões e algoritmos. Usar português técnico claro, com exemplos concretos e sem texto genérico.
- Verificar os critérios com testes de comportamento nos arquivos previstos pela arquitetura; registrar verificações manuais quando houver interface gráfica. Um critério que ainda falha mantém a história pendente.
- Atualizar README, arquitetura, decisões de implementação, AGENTS e este backlog para refletir o que foi entregue. Marcar histórias concluídas apenas com evidência de verificação. Não alterar `context/`.
- Distinguir exigências do enunciado de decisões locais: quebra do mapa em 64 bytes, células ampliadas para IDs ≥ 10, atualização do ponteiro em alocações com qualquer algoritmo e detalhes de mensagens não prescritas seguem a documentação atual. O enunciado prevalece em caso de conflito.

## E1 — Operações e métricas de memória

Objetivo: fornecer uma API de alocação contígua correta e independente das interfaces. Arquivos principais: `memory_simulator/core/model.py`, `memory_simulator/core/simulator.py`, `memory_simulator/core/allocation.py`, `tests/test_simulator.py` e `tests/test_allocation.py`.

### US-01 — Inicializar e reinicializar a memória

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` verifica estado inicial, reinicialização, argumentos inválidos, imutabilidade e invariantes em `tests/test_simulator.py`. A guarda de `alloc` antes de `init` é coberta em `tests/test_allocation.py`; a de `free_id` é coberta em `tests/test_simulator.py`.

**História e descrição:** como estudante, quero criar uma memória de tamanho escolhido e poder reiniciá-la para começar experimentos com condições conhecidas.

**Dependências:** nenhuma.

**Passo a passo:** definir `Block` e `MemoryState`; representar a ausência de memória antes de `init`; implementar criação e reinicialização; verificar invariantes e erros.

**Critérios de aceite:**

- `init 64` cria um único bloco livre em `@0`, de 64 bytes, próximo ID 1 e ponteiro 0.
- `Block` registra início, tamanho e ID opcional; os intervalos têm fim exclusivo e o estado é imutável para os consumidores.
- Novo `init` substitui a memória anterior e reinicia IDs e ponteiro, mesmo após alocações e liberações.
- Zero, tamanho negativo ou argumento que não represente inteiro positivo são rejeitados; uma reinicialização inválida preserva o estado existente.
- Operações de memória antes de `init` retornam erro compreensível e mantêm o estado não inicializado.

### US-02 — Alocar com First Fit e controlar IDs

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` verifica divisão, encaixe exato, ID e ponteiro, ordem de exame, falha com mensagem prescrita e preservação do snapshot em `tests/test_allocation.py`; `tests/test_simulator.py` verifica reinicialização após alocação.

**História e descrição:** como estudante, quero alocar no primeiro buraco suficiente para observar a divisão de blocos e identificar cada alocação.

**Dependências:** US-01.

**Passo a passo:** percorrer buracos por endereço; selecionar o primeiro suficiente; criar bloco e sobra; publicar estado e resultado com rastreio; testar sucesso e falha.

**Critérios de aceite:**

- Após `init 32`, `alloc 8 first` cria ID 1 em `@0`, sobra livre em `@8` de 24 bytes, próximo ID 2 e ponteiro 8.
- Uma alocação que ocupa exatamente o buraco não cria bloco livre de tamanho zero.
- Toda alocação bem-sucedida começa no início do buraco, usa exatamente o tamanho pedido e recebe o próximo ID. IDs ativos não são renumerados.
- Pedido zero, negativo ou inválido é rejeitado sem alteração do estado. Pedido maior que o maior buraco falha mesmo que a soma dos buracos seja suficiente.
- A falha fornece os dados para `Erro: sem espaço contíguo para <N> bytes (livre total: X, maior buraco: Y)` e não consome ID nem move ponteiro.
- O resultado registra o buraco escolhido e a ordem dos buracos examinados, sem depender de impressão ou GUI.

### US-03 — Liberar por ID e unir buracos

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` verifica o cenário de 24 bytes do enunciado, fusão à esquerda, à direita e dos dois lados, IDs não reutilizados, ponteiro estável, erro sem mutação e falha de alocação com livre total suficiente em `tests/test_simulator.py`.

**História e descrição:** como estudante, quero liberar uma alocação pelo seu ID para reutilizar a memória e observar a coalescência.

**Dependências:** US-02.

**Passo a passo:** localizar ID ativo; convertê-lo em bloco livre; unir vizinhos livres dos dois lados; registrar a liberação e as fusões.

**Critérios de aceite:**

- O bloco indicado é liberado, e buracos adjacentes à esquerda, à direita ou em ambos os lados são unidos em um único intervalo.
- Após `init 24`, três alocações de 8 bytes e liberações dos IDs 1, 3 e 2, resta um único buraco `@0 +24B`.
- IDs inexistentes ou já liberados retornam erro e preservam o estado.
- Liberar não altera próximo ID ou ponteiro; nova alocação usa um ID novo, sem reaproveitar o liberado.
- O resultado conserva os intervalos anteriores e o intervalo final da coalescência, permitindo destacar a mudança visualmente.

### US-04 — Liberar pelo endereço inicial

**Estado:** concluída na API do núcleo. **Evidência:** `python -m unittest discover -s tests -v` compara estado e `OperationResult` de `free_addr` e `free_id`, verifica coalescência e rejeita endereço interno, livre, negativo, fora do limite e anterior a `init` em `tests/test_simulator.py`. `tests/test_compaction.py` confirma a liberação pelo endereço atual após `defrag` e rejeita o endereço antigo.

**História e descrição:** como estudante, quero liberar um bloco pelo endereço mostrado no mapa para relacionar a posição física à operação de liberação.

**Dependências:** US-03.

**Passo a passo:** localizar bloco pelo início exato; reutilizar a mesma regra de liberação e coalescência; verificar endereços inválidos e blocos movidos.

**Critérios de aceite:**

- `free_addr` aceita apenas o endereço inicial de um bloco ocupado e produz a mesma mudança de `free_id` para esse bloco.
- Endereço interno, negativo, fora da memória, início de buraco livre ou fim exclusivo da memória retorna erro sem alteração do estado.
- Após compactação, a operação considera o endereço atual do bloco; um endereço antigo só é válido se for início de um bloco atualmente ocupado.
- A liberação por endereço preserva contador e ponteiro e registra fusões como a liberação por ID.

### US-05 — Escolher Best Fit e Worst Fit

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` compara as três escolhas partindo de buracos `@0 +10B`, `@20 +6B` e `@40 +14B`, verifica desempate pelo menor endereço, rastreio completo, IDs e ponteiro após sucesso e snapshot preservado em falha em `tests/test_allocation.py`.

**História e descrição:** como estudante, quero alternar os critérios de encaixe para comparar quais buracos cada algoritmo utiliza.

**Dependências:** US-02 e US-03.

**Passo a passo:** selecionar menor/maior buraco suficiente; aplicar desempate por endereço; reutilizar a transição de alocação; testar diferenças entre estratégias.

**Critérios de aceite:**

- Com buracos `@0 +10B`, `@20 +6B` e `@40 +14B`, um pedido de 5 bytes usa `@0` com First Fit, `@20` com Best Fit e `@40` com Worst Fit, partindo do mesmo estado em cada execução.
- Entre buracos suficientes de mesmo tamanho, Best Fit e Worst Fit usam o menor endereço.
- Divisão, IDs, atualização do ponteiro e falha seguem o mesmo contrato de US-02.
- O resultado informa o buraco escolhido e os examinados; testar as três estratégias não exige duplicar o código que modifica blocos.

### US-06 — Alocar com Next Fit

**Estado:** concluída na API do núcleo. **Evidência:** `python -m unittest discover -s tests -v` reproduz o roteiro oficial de 32 bytes, verifica ordem circular, ponteiro dentro do buraco e no fim da memória, falha sem mutação e reinicialização de ID/ponteiro em `tests/test_allocation.py`. `tests/test_compaction.py` confirma o reset do ponteiro após `defrag` e a alocação Next Fit subsequente.

**História e descrição:** como estudante, quero continuar a busca a partir do ponteiro para entender a diferença entre Next Fit e First Fit.

**Dependências:** US-02 e US-03.

**Passo a passo:** ordenar a busca a partir do primeiro buraco cujo fim ultrapassa o ponteiro; fazer uma volta circular; aplicar a alocação comum; verificar ponteiro e fronteiras.

**Critérios de aceite:**

- O roteiro oficial de 32 bytes termina com ID 5 `@0 +6B`, ID 2 `@8 +8B`, ID 3 `@16 +8B` e ID 4 `@24 +4B`; ponteiro final 6.
- O buraco que contém o ponteiro é examinado inteiro, e a alocação ocorre no início dele, mesmo quando esse início antecede o ponteiro.
- Ponteiro no fim exclusivo da memória provoca retorno ao início. Cada buraco é examinado no máximo uma vez; falta de espaço encerra a busca.
- Alocações bem-sucedidas por qualquer estratégia atualizam o ponteiro para o fim do novo bloco; liberações e falhas o preservam. `init` e `defrag` o zeram.
- O rastreio expõe a ordem circular examinada.

### US-07 — Consultar uso e fragmentação externa

**Estado:** concluída na API do núcleo. **Evidência:** `python -m unittest discover -s tests -v` verifica memória livre e cheia, o exemplo de 64 bytes, o estado final de Next Fit (26 ocupados, 6 livres, dois buracos, maior buraco 4 e 81,25%), imutabilidade dos dados, consulta sem mutação e erro antes de `init` em `tests/test_simulator.py`.

**História e descrição:** como estudante, quero consultar métricas de memória para avaliar o efeito de alocações e liberações.

**Dependências:** US-01 a US-03.

**Passo a passo:** calcular métricas a partir dos blocos; devolver dados tipados; verificar memória livre, cheia e fragmentada.

**Critérios de aceite:**

- As métricas incluem total, ocupado, livre, número de buracos, maior buraco e uso efetivo; ocupado mais livre é igual ao total.
- Em memória cheia, buracos e maior buraco são zero; em memória inicialmente livre, há um buraco do tamanho total e uso zero.
- O estado final de US-06 apresenta ocupado 26, livre 6, dois buracos, maior buraco 4 e uso 81,25%.
- Não há arredondamento de tamanhos nem fragmentação interna: o tamanho usado de cada bloco ocupado é igual ao solicitado.
- A consulta não altera blocos, IDs ou ponteiro e é compartilhada pelos dois modos de apresentação.

## E2 — Compactação

Objetivo: recuperar espaço contíguo, preservando identidade e ordem dos blocos. Arquivos principais: `memory_simulator/core/compaction.py`, `memory_simulator/core/simulator.py` e `tests/test_compaction.py`. As três histórias podem ser verificadas pela API sem CLI ou GUI.

### US-08 — Compactar deixando espaço livre no fim

**Estado:** concluída na API do núcleo. **Evidência:** `python -m unittest discover -s tests -v` verifica o exemplo oficial de 64 bytes, movimentos, custo, buraco final, endereço atual para `free_addr`, memória vazia/cheia/já compactada, reset do ponteiro e erro sem mutação em `tests/test_compaction.py`.

**História e descrição:** como estudante, quero executar `defrag end` para reunir os buracos após os blocos ocupados.

**Dependências:** US-01 a US-03.

**Passo a passo:** calcular destinos a partir do endereço zero; montar o novo estado; registrar movimentos e custo; testar casos sem movimento.

**Critérios de aceite:**

- Partindo de 64 bytes com ID 1 `@0 +10B` e ID 3 `@18 +6B`, o resultado é ID 1 `@0` e ID 3 `@10`; um bloco movido e 6 bytes deslocados.
- A ordem, os tamanhos e os IDs são preservados; o espaço livre final é um único buraco de 48 bytes.
- Um bloco só conta como movido se seu início mudar; o custo soma seus tamanhos, e não as distâncias.
- Memória vazia, cheia ou já compactada é tratada sem bloco de tamanho zero; o ponteiro é zerado mesmo sem movimentos. O próximo ID é preservado.

### US-09 — Compactar deixando espaço livre no início

**Estado:** concluída na API do núcleo. **Evidência:** `python -m unittest discover -s tests -v` verifica o exemplo oficial de 64 bytes (`@48`/`@58`, dois movimentos e 16 bytes), casos vazio, cheio e já compactado, além da preservação de ID e reset do ponteiro em `tests/test_compaction.py`.

**História e descrição:** como estudante, quero executar `defrag init` para observar os mesmos blocos agrupados no fim da memória.

**Dependências:** US-01 a US-03; compartilha com US-08 o contrato de movimentos e custos, mas pode ser implementada separadamente.

**Passo a passo:** calcular o total ocupado; posicionar os blocos ao fim mantendo ordem; reutilizar relatório de movimentos; verificar layout e custo.

**Critérios de aceite:**

- No estado inicial de US-08, o resultado é ID 1 `@48 +10B` e ID 3 `@58 +6B`; dois blocos movidos e 16 bytes deslocados.
- O buraco livre de 48 bytes começa em zero; IDs, ordem e próximo ID são preservados e o ponteiro é zerado.
- Casos vazio, cheio ou sem deslocamento seguem as mesmas regras de contagem de US-08.

### US-10 — Compactar com menor custo de movimentação

**Estado:** concluída na API do núcleo. **Evidência:** `python -m unittest discover -s tests -v` verifica o empate oficial com `k=2` e custo 6, corte intermediário com buraco preservado e custo zero, memória vazia/cheia, relatório de movimentos, IDs e reset do ponteiro em `tests/test_compaction.py`.

**História e descrição:** como estudante, quero executar `defrag opt` para obter um único buraco com o menor volume de bytes movidos.

**Dependências:** US-01 a US-03; usa o mesmo contrato de destinos e movimentos de US-08/US-09, sem exigir que esses modos estejam implementados.

**Passo a passo:** avaliar cortes de zero até o número de blocos; calcular início/fim de cada grupo; comparar custos e desempatar; registrar corte e movimentos.

**Critérios de aceite:**

- Todos os cortes `k` são considerados: primeiros `k` blocos colados no início, demais colados no fim; vence o menor custo em bytes e, no empate, o maior `k`.
- No estado inicial de US-08, vence `k=2`, em empate com `k=1`, com um bloco movido e custo 6 bytes.
- Um caso de teste com melhor corte intermediário confirma que o algoritmo pode deixar o único buraco entre os grupos, sem se limitar a `init` e `end`.
- O relatório permite conferir destinos, corte, quantidade de blocos movidos e soma dos tamanhos; IDs, ordem e próximo ID são preservados e o ponteiro é zerado.
- Memória vazia/cheia e custo zero são aceitos sem blocos livres de tamanho zero.

## E3 — Comandos compartilhados

Objetivo: interpretar uma única linguagem de comandos e executá-la nos dois modos. Arquivos principais: `memory_simulator/application/commands.py`, `memory_simulator/application/session.py` e `tests/test_commands_session.py`.

### US-11 — Interpretar comandos e validar roteiros

**Estado:** concluída na API do parser. **Evidência:** `python -m unittest discover -s tests -v` verifica todos os comandos e opções, texto/linha de origem, brancos e comentários, quantidade de argumentos, inteiros inválidos, opções desconhecidas e validação integral do roteiro em `tests/test_commands_session.py`.

**História e descrição:** como usuário, quero escrever comandos iguais no terminal e no arquivo para reaproveitar meus experimentos.

**Dependências:** nenhuma para o parser; contratos dos comandos definidos na arquitetura.

**Passo a passo:** definir comandos tipados; validar nomes, argumentos e opções; ler linhas com sua numeração; tratar comentários e erros de sintaxe.

**Critérios de aceite:**

- São reconhecidos `init N`, `alloc N first|best|worst|next`, `freeid ID`, `freeaddr ENDERECO`, `show`, `stats` e `defrag init|end|opt`.
- Comando desconhecido, argumento ausente/excedente, inteiro inválido e algoritmo/opção desconhecido recebem diagnóstico claro; erros em arquivo incluem número da linha original.
- Linhas vazias e linhas cujo primeiro caractere após espaços é `#` são ignoradas; o parser preserva o comando original para apresentação.
- Um roteiro visual é validado sintaticamente por inteiro antes da execução; falha de sintaxe não executa parcialmente o roteiro. Não se confunde sintaxe inválida com falta de espaço ou ID inexistente.

### US-12 — Executar comandos sem acumular histórico

**Estado:** concluída na API de despacho. **Evidência:** `python -m unittest discover -s tests -v` compara o roteiro oficial com chamadas diretas ao núcleo, despacha os sete comandos e os três modos de `defrag`, verifica consultas sem mutação, falhas antes/depois de `init` e continuidade da sessão; `vars(Session())` contém somente a referência ao simulador em `tests/test_commands_session.py`.

**História e descrição:** como usuário, quero obter o mesmo resultado para um comando em qualquer interface para confiar na simulação.

**Dependências:** US-11; operações de E1/E2 conforme o comando.

**Passo a passo:** implementar despacho em `Session`; encaminhar comando ao método apropriado; devolver resultados e erros estruturados; integrar todas as operações.

**Critérios de aceite:**

- Cada comando corresponde à mesma operação do núcleo nos dois modos; nenhuma regra de escolha ou compactação é reimplementada no despacho.
- `Session` mantém apenas a referência ao simulador/estado atual, sem lista de snapshots ou resultados anteriores.
- Erro de execução é devolvido como resultado sem mutação, permitindo apresentar a falha e continuar a sessão.
- `show` e `stats` são consultas; quem os ignora no modo visual é a preparação do roteiro pelo `Player`, não o núcleo.
- A integração completa despacha todos os comandos obrigatórios, inclusive os três modos de `defrag`.

## E4 — Interface textual

Objetivo: entregar um modo de uso completo no terminal, sem instalação obrigatória. Arquivos principais: `memory_simulator/__main__.py`, `memory_simulator/presentation/cli.py`, `memory_simulator/presentation/text_view.py` e `tests/test_presentations.py`.

### US-13 — Exibir mapa e estatísticas no terminal

**Estado:** concluída na apresentação textual. **Evidência:** `python -m unittest discover -s tests -v` verifica as duas linhas e métricas do exemplo oficial de 64 bytes, consulta sem mutação, mapa de 130 bytes em três trechos e IDs ≥ 10 em `tests/test_presentations.py`. `cli.show()` imprime o mapa consultado na `Session`.

**História e descrição:** como estudante, quero executar `show` e `stats` para conferir posições, IDs e fragmentação após cada operação.

**Dependências:** US-07 e US-12.

**Passo a passo:** formatar duas linhas por trecho; listar blocos e métricas; expor `show()` na CLI chamando núcleo e formatador; verificar exemplos e IDs longos.

**Critérios de aceite:**

- A sessão de 64 bytes do primeiro exemplo oficial produz ID 1 `@0 +10B` e ID 3 `@10 +6B`, 16 bytes ocupados, 48 livres, um buraco e uso `25.00%` na saída textual.
- O mapa contém a linha `#`/`.` e a linha de identificadores, além da lista de blocos com ID, endereço, tamanho e usado. `show` apresenta também as estatísticas, como no exemplo; `stats` permite consultá-las diretamente.
- Até 64 bytes e IDs de um dígito preservam o formato do exemplo. Mapas maiores são divididos em trechos de até 64 bytes com intervalos de endereço, sem omissão de bytes.
- IDs ≥ 10 são exibidos integralmente por ampliação igual das células nas duas linhas; essa decisão local permanece documentada.
- O formatador não modifica estado; a função `show()` de `memory_simulator/presentation/cli.py` efetivamente exibe o mapa.

### US-14 — Executar uma sessão interativa após o clone

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` executa `python -m memory_simulator cli` em subprocesso com o exemplo oficial, verifica `--help`, falha de alocação literal, `defrag`, continuidade após erro, interrupção e nova sessão vazia em `tests/test_cli.py`. A CLI não importa PySide6.

**História e descrição:** como avaliador, quero abrir a CLI diretamente da raiz do projeto para testar os comandos sem preparar um pacote instalado.

**Dependências:** US-12 e US-13; E1/E2 completos para aceite final.

**Passo a passo:** criar ponto de entrada; iniciar modo interativo; ler e despachar comandos; apresentar resultados e tratar encerramento.

**Critérios de aceite:**

- Em Python 3.10+, `python -m memory_simulator cli` abre o terminal interativo a partir da raiz sem instalação nem `PYTHONPATH`; `--help` informa os modos disponíveis.
- O modo textual funciona sem importar/inicializar PySide6; os comandos obrigatórios estão acessíveis e erros de usuário não encerram a sessão com traceback.
- Falha de alocação exibe a mensagem exata do enunciado, com os valores do estado; `defrag` exibe quantidade de blocos movidos e bytes deslocados.
- A sessão pode encerrar por fim de entrada ou interrupção do usuário sem traceback; uma nova execução começa sem memória inicializada.

### US-15 — Executar arquivo de roteiro pela CLI

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` executa `python -m memory_simulator run <arquivo>` com o exemplo oficial de Next Fit e consultas `show`/`stats`; verifica arquivo ausente, UTF-8 inválido, erro sintático antes de qualquer mutação, erros de execução com número de linha e continuidade, e igualdade de snapshots/IDs/ponteiro entre `run_script()` e `run_interactive()` em `tests/test_cli.py`. `examples/primeiro-exemplo.cmd` reproduz a sessão de 64 bytes documentada no README.

**História e descrição:** como estudante, quero executar um roteiro no terminal para reproduzir experimentos e comparar a execução textual com a visual.

**Dependências:** US-11, US-12 e US-14.

**Passo a passo:** aceitar caminho de arquivo; ler e validar roteiro; despachar sequencialmente; apresentar saídas e diagnósticos; verificar resultado final.

**Critérios de aceite:**

- `python -m memory_simulator run <arquivo>` usa a mesma sintaxe e operações da sessão interativa, executando também `show` e `stats`.
- Arquivo ausente, ilegível ou sintaticamente inválido recebe mensagem clara; um erro de sintaxe detectado antes da execução não altera estado.
- Erros de execução são mostrados na linha correspondente e a execução prossegue para o comando seguinte; uma operação antes de `init` não cria memória implicitamente.
- O mesmo roteiro, executado do início nas duas interfaces, produz os mesmos estados de memória, IDs e ponteiro em cada comando de alteração, mesmo que as apresentações difiram.
- A execução textual não acumula histórico de estados.

## E5 — Histórico visual

Objetivo: fornecer navegação reversível sem acoplar o histórico à biblioteca gráfica ou à CLI. Arquivos principais: `memory_simulator/application/player.py` e `tests/test_player.py`.

### US-16 — Preparar roteiro e avançar um comando

**Estado:** concluída na API do reprodutor. **Evidência:** `python -m unittest discover -s tests -v` verifica sete passos do roteiro oficial Next Fit com comentários, brancos, `show` e `stats` filtrados; passo zero sem memória, avanço único, estatísticas e rastreio, falha que conta como passo e avanço inerte no fim/roteiro vazio em `tests/test_player.py`.

**História e descrição:** como estudante, quero percorrer um roteiro um comando por vez para observar cada transição isoladamente.

**Dependências:** US-11 e US-12.

**Passo a passo:** filtrar linhas não executáveis para o visual; iniciar `Player` no passo zero; executar por `Session`; guardar resultado e estado de cada passo.

**Critérios de aceite:**

- Comentários, linhas vazias, `show` e `stats` não contam no total visual; o roteiro oficial Next Fit contém sete passos.
- Antes do primeiro passo, não há memória inicializada; cada avanço executa exatamente um comando e atualiza índice, comando atual, estado e resultado.
- Um comando que falha em execução conta como passo, mostra seu resultado e mantém estado; é possível continuar para o seguinte.
- Avançar no fim ou em roteiro vazio não executa comando adicional nem altera estado. Roteiro vazio tem apresentação de ausência de passos.

### US-17 — Voltar com restauração exata

**Estado:** concluída na API do reprodutor. **Evidência:** `python -m unittest discover -s tests -v` verifica volta passo a passo por alocação, coalescência, falha, `defrag` e segundo `init`, incluindo identidade dos snapshots, próximo ID, ponteiro, comando e resultado atual; o avanço repetido reutiliza o mesmo resultado/rastreio em `tests/test_player.py`.

**História e descrição:** como estudante, quero desfazer o último passo para revisar uma decisão sem perder a sequência de IDs ou a posição do ponteiro.

**Dependências:** US-16.

**Passo a passo:** guardar estados imutáveis; restaurar o snapshot anterior; recuperar a anotação daquele passo; reutilizar resultados ao avançar novamente.

**Critérios de aceite:**

- Voltar restaura blocos, tamanho total, próximo ID, ponteiro, índice e resultado exibido do passo anterior.
- Funciona após alocação, liberação com coalescência, falha, `defrag` e um segundo `init` com outro tamanho.
- Voltar do primeiro passo retorna ao estado sem memória; voltar no passo zero não altera nada.
- Voltar e avançar novamente reproduz exatamente o estado e o rastreio já registrados, incluindo IDs de alocações e movimentos.

### US-18 — Reiniciar ou substituir o roteiro

**Estado:** concluída na API do reprodutor. **Evidência:** `python -m unittest discover -s tests -v` verifica passo zero sem memória após reinício, repetição exata de IDs/ponteiro e resultados, troca válida sem resíduos, seleção cancelada e erros de leitura, UTF-8 e sintaxe que preservam comandos, histórico e estado em `tests/test_player.py`.

**História e descrição:** como estudante, quero reiniciar um experimento ou escolher outro roteiro sem carregar resultados da execução anterior.

**Dependências:** US-17.

**Passo a passo:** redefinir índice e estado inicial; limpar dados ao trocar roteiro; proteger carregamento atual contra erro de leitura/validação.

**Critérios de aceite:**

- Reiniciar retorna ao estado anterior ao primeiro comando, com passo zero e sem anotação do passo anterior.
- Reexecutar desde o início produz os mesmos IDs e ponteiros; reiniciar não equivale a executar automaticamente o primeiro `init`.
- Um novo roteiro válido substitui comandos e histórico anteriores; cancelar seleção ou carregar arquivo inválido não substitui o roteiro atual.
- Após reiniciar ou trocar roteiro, nenhum resultado do roteiro anterior aparece na nova execução.

## E6 — Interface visual

Objetivo: apresentar memória e alterações com todos os controles exigidos. Arquivos principais: `memory_simulator/presentation/visual.py` e `memory_simulator/presentation/memory_canvas.py`. US-19 a US-22 registram a primeira entrega em Tkinter; a US-25 documenta a interface PySide6 atual. O aceite inclui inspeção visual; zoom permanece fora do escopo obrigatório.

### US-19 — Abrir roteiro e inspecionar o mapa completo

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` verifica escala até o limite da memória, proporção, cores estáveis, mapa vazio, blocos estreitos, atualização de lista/comando/estatísticas, redimensionamento e erro de arquivo sem perda do roteiro em `tests/test_visual.py`. A janela Tkinter real foi aberta em display virtual temporário: `visual` mostrou o seletor; com o exemplo de 64 bytes, o passo 5 mostrou ID 1 `@0 +10B`, ID 3 `@10 +6B`, buraco `@16 +48B`, uso `25.00%` e régua `0–64`. Uma segunda inspeção em `720×520`, com 10.000 bytes e 80 blocos, manteve lista rolável e estatísticas visíveis. O Python padrão deste ambiente não inclui Tkinter; a inspeção usou cópias temporárias das bibliotecas em `/tmp`, sem mudar o projeto.

**História e descrição:** como estudante, quero escolher um roteiro e ver toda a memória com endereços e blocos identificados para acompanhar a simulação.

**Dependências:** US-07, US-16 e US-18.

**Passo a passo:** abrir janela e seletor; conectar `Player`; desenhar mapa proporcional e régua; listar blocos e estatísticas.

**Critérios de aceite:**

- `python -m memory_simulator visual` abre a janela com seletor de arquivo; `visual <arquivo>` permite carregar o caminho informado. Falha de leitura ou sintaxe é mostrada sem traceback.
- O mapa representa toda a memória inicializada, com escala de endereços, buracos distinguíveis e cor distinta e estável por ID entre passos.
- ID, endereço inicial e tamanho de cada bloco estão disponíveis; rótulos que não cabem no mapa continuam legíveis na lista lateral. A régua inclui os limites da memória.
- Comando atual, contador `passo/total` e todas as métricas de `stats` ficam visíveis e se atualizam a partir do estado do `Player`.
- Antes de `init`, a tela indica ausência de memória; redimensionamento e memórias grandes não ocultam dados essenciais da lista e das estatísticas.

### US-20 — Entender o que mudou em cada passo

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` (70 testes) verifica busca circular, buraco escolhido, contornos, ponteiro em `total_size`, liberação/coalescência, movimentos/custos, falha sem alteração e limpeza ao voltar, reiniciar e trocar roteiro em `tests/test_visual.py`. A janela Tkinter real foi executada em display virtual temporário no tamanho `720×520`: no passo 11 de 11, exibiu movimentos de ID 3 `@16 → @0`, ID 4 `@24 → @8`, custo de 12 bytes e ponteiro `@0`; voltar mostrou a liberação anterior e reiniciar limpou mapa e rastreio. O Python padrão deste ambiente não inclui Tkinter; a inspeção usou bibliotecas temporárias em `/tmp`, sem mudar o projeto.

**História e descrição:** como estudante, quero ver a alteração e o motivo da escolha do buraco para distinguir os algoritmos além do mapa final.

**Dependências:** US-19; rastreios de E1 e E2.

**Passo a passo:** consumir `OperationResult`; destacar alocação/liberação e fusões; mostrar busca e ponteiro; apresentar movimentos e falhas.

**Critérios de aceite:**

- Alocação destaca o buraco escolhido e o bloco criado; a ordem dos buracos examinados também é apresentada, melhoria recomendada pelo professor e adotada neste projeto.
- Liberação identifica o bloco anterior e os buracos unidos, mesmo que o bloco já não exista no mapa atual; defrag informa origem/destino dos blocos movidos e os custos.
- O ponteiro Next Fit aparece como marca na régua e como endereço numérico, inclusive quando vale o fim exclusivo da memória.
- Falha de alocação mostra a mensagem exigida e mantém o mapa anterior; a tela distingue passo sem alteração de passo com movimento.
- Voltar, reiniciar e trocar roteiro atualizam ou limpam os destaques, sem resíduos de passos posteriores. Texto/contorno complementam o uso de cores.

### US-21 — Usar controles manuais na janela

**Estado:** concluída. **Evidência:** os botões já estavam ligados ao `Player` desde US-19; `python -m unittest discover -s tests -v` (71 testes) confirma limites, estados de botões, restauração de ID/ponteiro, contador, comando, métricas e rastreio, além da limpeza no reinício e na troca de arquivo em `tests/test_visual.py`. Em Tkinter real, no display virtual temporário e janela de `720×520`, os botões foram acionados por `invoke()`: avanço, volta e repetição recuperaram o ponteiro `@16`/`@8`, o último avanço desabilitou o botão, e reiniciar voltou ao passo zero. Rótulos e painéis permaneceram visíveis. O ambiente padrão não inclui Tkinter; a inspeção usou bibliotecas temporárias em `/tmp`.

**História e descrição:** como estudante, quero avançar, voltar e reiniciar por controles visíveis para explorar o roteiro no meu ritmo.

**Dependências:** US-17 a US-20.

**Passo a passo:** conectar botões ao `Player`; atualizar painéis após ação; tratar limites de navegação e troca de arquivo.

**Critérios de aceite:**

- Avançar, Voltar e Reiniciar estão disponíveis e produzem os mesmos estados verificados nos testes de E5.
- O contador e o comando exibido correspondem ao estado restaurado; nos limites, controles ficam desabilitados ou não produzem alteração indevida.
- Reiniciar e carregar outro arquivo retornam ao passo zero e atualizam mapa, estatísticas e destaques juntos.
- As ações não executam regras de alocação na GUI; o estado vem do `Player` e da sessão compartilhada.

### US-22 — Reproduzir e pausar automaticamente

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` (76 testes) verifica conversão de `0,5`/`0.5`, atraso mínimo, valores inválidos, um callback por vez, pausa, parada no fim e cancelamento por controles manuais, troca de roteiro e fechamento em `tests/test_visual.py`. Em Tkinter real num display virtual temporário, a janela `720×520` avançou ao passo 1 após o intervalo, permaneceu nele durante a pausa e terminou no passo 3 após retomar; os botões foram desabilitados no fim, o ponteiro chegou a `@8` e todos os rótulos continuaram visíveis. O Python padrão deste ambiente não inclui Tkinter; a inspeção usou bibliotecas temporárias em `/tmp`, sem mudar o projeto.

**História e descrição:** como estudante, quero definir um intervalo e reproduzir os passos automaticamente, com a possibilidade de interromper para examiná-los.

**Dependências:** US-21.

**Passo a passo:** validar intervalo; agendar um avanço por `Tk.after`; cancelar agendamento ao pausar; integrar ações manuais e fim do roteiro.

**Critérios de aceite:**

- Há controles Reproduzir e Pausar e campo de intervalo; `0,5` e `0.5` resultam em um passo a cada 0,5 segundo, respeitada a precisão do laço gráfico.
- Texto inválido, zero, negativo, infinito e NaN são rejeitados com mensagem; o intervalo usa `float`, e o agendamento convertido tem mínimo de 1 ms.
- Pausar impede novos avanços até Reproduzir; repetidos cliques em Reproduzir não criam temporizadores concorrentes.
- No último passo, a reprodução para sozinha. Avançar ou Voltar manualmente pausa antes de agir; Reiniciar, trocar roteiro e fechar a janela também cancelam agendamentos pendentes.
- O laço gráfico permanece responsivo; não há espera bloqueante com `sleep` nem threads de simulação.

## E7 — Comparação e entrega

Objetivo: tornar os comportamentos demonstráveis e entregar os dois modos documentados, com evidência de validação.

### US-23 — Reproduzir exemplos e comparar estratégias

**Estado:** concluída. **Evidência:** `python -m unittest discover -s tests -v` (80 testes) verifica o roteiro oficial de sete passos Next Fit, incluindo endereços, ponteiro e uso `81.25%`; recria estado idêntico antes de `defrag init/end/opt` e confere custos `16/6/6` bytes; verifica falha sem mutação, coalescência e quatro escolhas distintas (`@0`, `@36`, `@22`, `@12`) ao mudar somente o algoritmo do pedido em `compare.cmd`. `tests/test_examples.py` compara resultados de `Session`, `Player` e `run_script()` para todos os exemplos. Os três novos arquivos foram executados por `python -m memory_simulator run`; a janela Tkinter real, em display virtual temporário, carregou e concluiu os mesmos arquivos em 7, 26 e 17 passos, respectivamente. O Python padrão deste ambiente não inclui Tkinter; a inspeção usou bibliotecas temporárias em `/tmp`.

**História e descrição:** como estudante e avaliador, quero roteiros curtos e reproduzíveis para conferir os exemplos oficiais e comparar as escolhas dos quatro algoritmos.

**Dependências:** E1 a E6.

**Passo a passo:** preparar exemplos Next Fit e compactação; fornecer cenário com buracos diferentes; executar variantes mudando apenas a estratégia de `alloc`; conferir estados e métricas.

**Critérios de aceite:**

- `examples/nextfit.cmd` reproduz o roteiro oficial e seus endereços, ponteiros e estatísticas. `examples/defrag.cmd` demonstra os três modos a partir de estados iniciais equivalentes, reinicializando/recriando o cenário entre opções.
- Um roteiro documentado de comparação, por exemplo `examples/compare.cmd`, permite repetir o mesmo cenário com `first`, `best`, `worst` e `next`, alterando os argumentos dos comandos, sem alterar código.
- CLI e GUI aceitam os mesmos arquivos; resultados das operações coincidem e o usuário consegue comparar buracos escolhidos, métricas e ponteiro. Não é necessário um painel comparativo adicional.
- Os cenários incluem coalescência, falha por falta de espaço contíguo e defrag; testes automatizados conferem os exemplos oficiais e a igualdade dos estados produzidos pelos caminhos compartilhados.

### US-24 — Entregar projeto executável e documentado

**Estado:** concluída na entrega original. **Evidência histórica:** `python -m unittest discover -s tests -v` passou com 80 testes em Python 3.12 e Python 3.9. Uma cópia limpa formada apenas por arquivos versionados foi montada somente para leitura em contêiner Python 3.9 sem rede: testes, `--help`, `cli` e `run examples/nextfit.cmd` terminaram com código zero, sem instalação. A janela Tkinter real foi conferida em display virtual temporário a `720×520`: os 26 passos de `defrag.cmd` exibiram custos, falha de alocação, coalescência, estatísticas e rótulos visíveis; as verificações de US-19 a US-23 registram mapa, destaques, controles, temporização e carregamento dos outros roteiros. O Python padrão deste ambiente não inclui Tkinter; a inspeção gráfica usou bibliotecas temporárias em `/tmp`. README, arquitetura, decisões, AGENTS e matriz de cobertura foram revisados; `git ls-files` confirmou os PDFs de `context/` e nenhum cache, ambiente ou log versionado. `.gitignore` cobre também arquivos temporários de edição.

**História e descrição:** como avaliador, quero obter o código, executar ambos os modos e entender as decisões de implementação para analisar o atendimento ao trabalho.

**Dependências:** US-01 a US-23.

**Passo a passo:** executar testes e revisão visual; revisar comentários e documentos; conferir execução a partir de clone limpo; preparar instruções e registrar evidências.

**Critérios de aceite:**

- Na versão mínima atual Python 3.10, os modos CLI/roteiro executam da raiz sem instalação. A GUI executa com PySide6-Essentials instalado; o README explica a venv e esse pré-requisito. A evidência histórica acima registra a entrega anterior em Python 3.9 e Tkinter.
- O README apresenta os comandos reais dos três modos, sintaxe dos comandos, seleção/carregamento de arquivo, intervalo decimal, exemplos e comando de execução da suíte (`python -m unittest discover -s tests`).
- O código está comentado para análise, e `implementation-decisions.md` descreve as classes, os campos de controle dos blocos, estruturas de dados e decisões efetivamente implementadas, incluindo padrões adotados quando aplicáveis.
- Arquitetura, AGENTS, README, decisões e backlog estão coerentes com os arquivos e comportamentos reais; não apresentam features planejadas como entregues. `context/` permanece intacto.
- As verificações automatizadas e a inspeção manual dos controles, destaques, escala e mensagens são registradas neste backlog junto ao estado das histórias. Não há critério obrigatório pendente na matriz de cobertura abaixo.
- O `.gitignore` exclui ambientes locais, caches, logs e temporários, preservando fontes, documentação, testes e exemplos necessários à avaliação.

### US-25 — Explorar a simulação em uma interface clara e didática

**Estado:** concluída. **Evidência:** `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v` passou com 75 testes em Python 3.12, incluindo mapa proporcional, seleção sincronizada de blocos estreitos, orientação inicial, arquivos válidos/inválidos, histórico, rastreio e temporização Qt. A janela PySide6 foi inspecionada em `1180×780` e `720×520` com o exemplo oficial de 64 bytes e um roteiro de 10.000 bytes com 80 blocos. Em tamanho padrão, mapa, lista, estatísticas, explicação e controles permanecem visíveis; em tamanho reduzido, o conteúdo rola e os controles seguem acessíveis. Uma venv temporária contendo apenas `PySide6-Essentials==6.12.0` e `shiboken6` também passou nos 75 testes e abriu `run_visual(Path("examples/nextfit.cmd"))`. Sem PySide6, a suíte passou com oito testes gráficos ignorados, e `python -m memory_simulator visual` mostrou a instrução de instalação. A CLI continua executável sem PySide6.

**História e descrição:** como estudante, quero entender como iniciar o roteiro e identificar rapidamente o efeito de cada comando para acompanhar a alocação sem procurar informações espalhadas pela janela.

**Dependências:** US-19 a US-22.

**Passo a passo:** migrar a apresentação para Qt; organizar orientação, progresso, mapa, métricas, lista, rastreio e controles; conectar seleção de blocos; adaptar agendamento e testes; inspecionar tamanhos e roteiros diferentes.

**Critérios de aceite:**

- O estado vazio explica como abrir, executar e inspecionar; o roteiro carregado mostra o próximo comando e o progresso antes de executar `init`.
- Os botões usam rótulos explícitos e ficam agrupados por navegação e reprodução; controles impossíveis são desabilitados e permanecem acessíveis em janela estreita.
- O mapa mantém escala integral, cores por ID, buracos distintos, ponteiro e contornos do resultado. Lista e mapa compartilham a seleção, permitindo inspecionar ID, limites e tamanho mesmo em blocos estreitos.
- Comando, mensagem, estatísticas e rastreio acompanham o snapshot atual. Falha de operação não altera mapa; arquivo inválido preserva roteiro e passo.
- Reprodução aceita vírgula/ponto, mantém um temporizador, pausa antes de ação manual e termina no último passo. A CLI não carrega a dependência gráfica.
- README, arquitetura, decisões e AGENTS descrevem a janela atual, sua venv e a versão mínima atual de Python; os registros históricos das histórias anteriores continuam identificáveis.

## Matriz de cobertura do trabalho

| Requisito do enunciado ou decisão arquitetural | Histórias responsáveis | Evidência de aceite |
| --- | --- | --- |
| Inicialização obrigatória e reinicialização | US-01, US-12 | Testes de estado inicial, reset e erro antes de init |
| First/Best/Worst Fit, desempates e divisão | US-02, US-05 | Testes com buracos diferentes, iguais e encaixe exato |
| Next Fit circular, ponteiro e busca do buraco inteiro | US-06 | Exemplo oficial e casos de fronteira |
| IDs sequenciais e falha sem consumo/mutação | US-02, US-03, US-06 | Estado completo comparado antes/depois de erros |
| Liberação por ID/endereço e coalescência | US-03, US-04 | Casos com fusão de ambos os lados e endereço interno inválido |
| Mapa textual, blocos ativos e estatísticas | US-07, US-13 | Exemplo de 64 bytes, memória cheia/livre e IDs longos |
| Defrag INIT/END/OPT, custos, ordem e IDs | US-08 a US-10 | Exemplos oficiais, melhor corte intermediário e empate de k |
| CLI interativa e execução do mesmo roteiro | US-11 a US-15 | Execução dos comandos e arquivos pelos dois caminhos |
| Filtragem de comentários, brancos, show e stats | US-11, US-16 | Contagem de sete passos no exemplo oficial |
| Escolha de arquivo e validação antes do visual | US-11, US-18, US-19 | Arquivo válido, inválido e seleção cancelada |
| Mapa visual completo, régua, cores, identificação, métricas e passo | US-19, US-25 | Inspeção visual com memória pequena e grande |
| Mudanças, coalescência, busca, movimentos e erro | US-20 | Inspeção dos rastreios, falhas e destaques |
| Avançar, voltar e restaurar IDs/ponteiro | US-16, US-17, US-21 | Testes de snapshots e operação pelos botões |
| Reiniciar ao estado anterior ao primeiro comando | US-18, US-21 | Teste de passo zero e repetição do roteiro |
| Reprodução decimal, pausa, parada no fim e ação manual | US-22 | Testes do agendamento e inspeção dos controles |
| Comparação dos quatro algoritmos | US-05, US-06, US-23 | Variantes reproduzíveis do mesmo cenário |
| Interface didática, seleção entre mapa e lista e controles organizados | US-25 | Testes Qt e inspeção em janelas padrão e reduzida |
| Código comentado, decisões e README para os dois modos | Critérios comuns, US-24, US-25 | Revisão de código e execução das instruções |
| Python 3.10+, CLI sem instalação e GUI opcional, Session/Player separados | US-12, US-14, US-17, US-24, US-25 | Testes do núcleo e da GUI com dependência gráfica |

As 25 histórias e seus critérios comuns e específicos estão aceitos. A evidência da interface Tkinter permanece como registro histórico; a US-25 descreve a versão atual em PySide6. Zoom não integra o escopo obrigatório.
