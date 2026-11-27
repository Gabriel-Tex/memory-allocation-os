# Instruções para desenvolvimento neste repositório

Estado atual: US-01 a US-25 concluídas. O núcleo está em `memory_simulator/core/`, parser, `Session` e `Player` em `application/`, e CLI e janela PySide6 em `presentation/`. A janela tem seleção de roteiro, mapa proporcional, régua, lista de blocos, comando, passo, estatísticas, rastreio de alterações, ponteiro Next Fit, navegação manual e reprodução automática com pausa e intervalo decimal. `examples/` contém os roteiros oficiais de Next Fit e compactação e um cenário comparativo dos quatro encaixes. Execute `python -m unittest discover -s tests -v` para verificar a entrega. O modo visual requer PySide6-Essentials de `requirements-gui.txt` no Python usado; a CLI não depende dele.

## Contexto e ordem das fontes

Este repositório implementa, em Python, o simulador de alocação contígua de memória da disciplina de Sistemas Operacionais do professor Fernando Trinta. Antes de alterar código, leia `README.md`, `context/CONTEXT.md`, `context/description/descfinal.pdf`, `docs/architecture.md` e `docs/implementation-decisions.md`. Use `context/slides/` para fundamentação teórica. Os documentos de `docs/` devem acompanhar o comportamento implementado e identificar qualquer extensão futura como planejamento.

Use `docs/user-stories.md` como backlog de implementação: respeite os pré-requisitos da história, verifique seus critérios de aceite e os critérios comuns, e registre a evidência antes de marcá-la concluída. A ordem dos épicos é recomendada; histórias sem dependência entre si podem ser desenvolvidas separadamente. A matriz de cobertura permite conferir a entrega completa.

Siga esta prioridade quando houver dúvida ou divergência:

1. Enunciado em `context/description/descfinal.pdf`: requisitos e exemplos do professor Trinta são o contrato funcional e devem ser seguidos fielmente.
2. Slides fornecidos em `context/slides/` e os livros citados em `context/CONTEXT.md` (Maziero e Tanenbaum): use-os quando o enunciado não resolver uma questão teórica. Se um slide resumir uma regra de modo diferente do enunciado, prevalece o enunciado.
3. `docs/architecture.md` e `docs/implementation-decisions.md`: decisões locais para organizar a implementação, desde que compatíveis com o enunciado.
4. Se as fontes acima ainda não responderem à questão, pesquise uma solução técnica confiável, escolha a opção mais simples compatível com o trabalho e registre a decisão e sua justificativa na documentação. Não atribua aos livros uma regra que você não verificou.

Não altere arquivos em `context/`. Eles são as fontes do trabalho. Não amplie o escopo para paginação, buddy, slab, memória virtual, processos reais, persistência ou outras funções não solicitadas.

## Requisitos que não podem se perder

- Implemente `init`, `alloc`, `freeid`, `freeaddr`, `show`, `stats` e `defrag` na CLI; a simulação visual lê a mesma sintaxe de roteiro e ignora `show`/`stats` como passos.
- First Fit escolhe o primeiro buraco suficiente; Best Fit, o menor suficiente; Worst Fit, o maior suficiente. Empates usam o menor endereço. A alocação sempre começa no início do buraco.
- Next Fit começa no primeiro buraco cujo fim seja maior que o ponteiro, examina o buraco inteiro mesmo quando o ponteiro está dentro dele, percorre os buracos circularmente e examina cada um no máximo uma vez. Uma alocação bem-sucedida, por qualquer algoritmo, coloca o ponteiro após o novo bloco. Liberação e falha não o movem.
- IDs começam em 1, são sequenciais e não são reutilizados. Falha não consome ID. `init` reinicia IDs e ponteiro. `freeaddr` só aceita o início exato de um bloco alocado. Liberação une buracos adjacentes.
- `stats` informa total, ocupado, livre, quantidade de buracos, maior buraco e uso efetivo; não há alinhamento nem fragmentação interna. Uma falha de `alloc` preserva o estado e exibe a mensagem exigida no enunciado.
- `MemorySimulator.show()` pode retornar estado somente para leitura; mantenha também um `show()` em `memory_simulator/presentation/cli.py` que formate e exiba o mapa, para deixar explícito o método de apresentação pedido pelo professor. Em mapas com mais de 64 bytes, imprima trechos de até 64 bytes com seus endereços. O formato de IDs ≥ 10 é uma decisão local registrada em `docs/implementation-decisions.md`.
- `defrag init` deixa o livre no início; `defrag end`, no fim. `defrag opt` considera cada corte `k`, minimiza a soma dos tamanhos dos blocos que mudaram de endereço e, em empate, escolhe o maior `k`. Preserve ordem e IDs; zere o ponteiro após qualquer `defrag`.
- Na visualização, cada comando executável é um passo. Mostre mapa completo com escala, IDs/endereços/tamanhos, buracos, estatísticas, comando, número do passo, alterações, buraco escolhido e ponteiro Next Fit. Implemente avançar, voltar, reproduzir, pausar e reiniciar. Voltar restaura também IDs e ponteiro; reprodução aceita intervalos decimais como `0,5`, para no fim e pausa antes de avanço/volta manuais.

Consulte o PDF para a formulação exata e os exemplos. Não substitua o contrato do professor por uma interpretação genérica de sistemas operacionais.

## Arquitetura e Python

Mantenha um único núcleo de simulação compartilhado entre CLI e interface visual. Parser, seleção de buracos, compactação, estado, formatação textual e desenho da interface têm responsabilidades separadas conforme `docs/architecture.md`. A UI nunca deve recalcular decisões de alocação, e o núcleo não deve depender de PySide6, imprimir ou ler arquivos.

Use Python 3.10+ e biblioteca padrão para o núcleo e a CLI. A GUI usa PySide6-Essentials 6.12.0, fixado em `requirements-gui.txt` e importado somente no modo visual; mantenha a CLI executável sem instalar dependências. Mantenha o pacote em `memory_simulator/` na raiz e `__main__.py` como entrada para que `python -m memory_simulator` funcione logo após o clone. Organize regras de memória em `core/`, interpretação e execução de comandos em `application/` e interfaces em `presentation/`, com dependências apontando para o núcleo. Não exija instalação do pacote, `PYTHONPATH` ou `pyproject.toml` para a execução básica. Modele `Block` com `start`, `size` e `id` (`None` para livre); `MemoryState` deve conter os blocos ordenados, tamanho total, próximo ID e ponteiro. Prefira `dataclass(frozen=True)`, `Enum`, `typing.Optional`, tuplas, `pathlib`, `argparse` e Qt Widgets onde cabem. Para o intervalo de reprodução, use `float(texto.replace(',', '.'))`, aceite somente valores finitos maiores que zero e agende no mínimo 1 ms. Não mantenha uma segunda memória mutável por byte; derive mapas dos blocos. Toda transição deve preservar as invariantes descritas nos documentos de arquitetura e decisões.

Separe `Session`, que despacha comandos sem histórico e atende a CLI, de `Player`, que guarda snapshots e controla avanço/volta no modo visual. O widget do mapa precisa mostrar toda a memória com proporção, régua, cores por ID, identificação de blocos e lista lateral sincronizada. Mantenha os controles acessíveis em janelas estreitas; zoom só deve ser adicionado se houver necessidade demonstrada.

Evite abstrações sem necessidade concreta. Quatro algoritmos de escolha não justificam uma hierarquia de classes; banco de dados, contêiner de injeção de dependência e framework web não são necessários para este trabalho. Se uma mudança de arquitetura for realmente útil, documente a razão e atualize os arquivos relacionados no mesmo trabalho.

## Código, comentários e escrita

Todo código deve ser devidamente comentado para análise do professor. Documente APIs públicas com docstrings e explique em comentários internos as invariantes, decisões de algoritmo e trechos cuja intenção não seja evidente. Em especial, torne legíveis as regras de Next Fit, do desempate em `defrag opt`, da coalescência e da restauração de snapshots. Comentários que apenas traduzem a linha seguinte não ajudam; prefira explicar o motivo e o contrato. Escreva testes que confirmem essas regras.

Toda documentação e todo comentário devem soar como texto de desenvolvedores experientes: precisos, naturais e proporcionais ao assunto. Não use linguagem promocional, frases genéricas, repetição de requisitos sem explicação, menções a IA ou estrutura artificial de resposta. Use português claro nos documentos e comentários; nomes de símbolos do código podem seguir as convenções usuais de Python. Mantenha exemplos executáveis e caminhos reais.

## Trabalho por feature

1. Confira o requisito no enunciado e as decisões atuais antes de implementar.
2. Faça a menor mudança coesa nos módulos apropriados. Preserve erros sem mutação, IDs, ponteiro, invariantes e compatibilidade entre CLI e visualização.
3. Teste os casos normais, exemplos do professor e bordas relevantes; `tests/test_simulator.py` deve cobrir liberação, coalescência e estatísticas, e `tests/test_player.py` deve cobrir a restauração do histórico. Confira manualmente a interface quando ela mudar e execute os testes Qt com a dependência gráfica instalada. Não declare uma feature pronta sem verificar o comportamento observável.
4. Ao finalizar **cada feature**, revise e altere os documentos mantidos pelo projeto para que fiquem alinhados ao código: `README.md`, `docs/architecture.md`, `docs/implementation-decisions.md`, `docs/user-stories.md` e este `AGENTS.md`. Registre decisões novas, substitua descrições de planejamento por comportamento real e atualize instruções de uso. Não edite `context/`.
5. Verifique o `.gitignore` e não inclua no Git caches, ambientes virtuais, saídas de build, relatórios locais, logs, arquivos temporários, configurações pessoais de editor ou segredos. Preserve os PDFs de `context/`, roteiros de exemplo, código, testes e documentação.

Se uma regra deste arquivo conflitar com o enunciado, corrija a regra e siga o enunciado. Mantenha o resultado simples o suficiente para que outro aluno consiga localizar rapidamente onde cada operação é implementada.
