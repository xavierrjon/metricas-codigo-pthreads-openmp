# CÁLCULO DE MÉTRICAS DE CÓDIGO POR MÓDULO (MULTIPLICAÇÃO MATRIZ-VETOR)

### Comparação entre implementações sequencial, Pthreads e OpenMP

---

## 1. Introdução

Ferramentas de análise estática de código avaliam continuamente sistemas de software para mensurar qualidade, manutenibilidade e complexidade estrutural. À medida que bases de código crescem para milhares de módulos e dezenas ou centenas de métricas estruturais extraídas por analisadores sintáticos, o cálculo consolidado de indicadores de complexidade demanda processamento sistemático sobre matrizes de métricas de grande porte.

Este trabalho investiga a paralelização do cálculo de complexidade ciclomática ponderada por módulo, modelado como uma multiplicação matriz-vetor `resultado = A × v`. A matriz `A` armazena as métricas extraídas para cada módulo (linhas) e cada tipo de estrutura de código (colunas), enquanto o vetor `v` armazena os pesos atribuídos a cada estrutura.

São avaliadas três implementações em linguagem C: uma versão **sequencial**, usada como referência de corretude e linha de base de desempenho; uma versão paralela com **Pthreads**, baseada em criação explícita de threads e partição contígua de linhas; e uma versão paralela com **OpenMP**, baseada na diretiva `#pragma omp parallel for` com escalonamento estático. A análise compara tempo médio de execução, variabilidade amostral, speed-up e overhead em diferentes dimensões de matriz e quantidades de threads.

## 2. Descrição do problema

Dado um conjunto de `L` módulos de software e `C` tipos de estruturas sintáticas analisadas:

- Cada linha `i` (`0 <= i < L`) da matriz `A` representa um módulo do sistema.
- Cada coluna `j` (`0 <= j < C`) representa um tipo de estrutura de código.
- Cada posição `v[j]` do vetor `v` contém o peso associado à estrutura `j`.
- O resultado desejado é o vetor `resultado` de tamanho `L`, no qual `resultado[i]` representa a complexidade calculada para o módulo `i`.

O problema possui paralelismo natural ao nível das linhas: o cálculo de `resultado[i]` depende exclusivamente da linha `i` de `A` e da leitura compartilhada de `v`, não havendo dependência entre módulos distintos. Além disso, o vetor `v` permanece inalterado durante toda a computação, e cada posição do vetor `resultado` possui um único escritor.

## 3. Objetivo

O objetivo deste trabalho é implementar, validar e comparar o desempenho das abordagens **sequencial**, **Pthreads** e **OpenMP** na resolução do problema de multiplicação matriz-vetor aplicada ao cálculo de métricas de código por módulo, avaliando:

1. A corretude numérica das versões paralelas frente à referência sequencial em dimensões variadas (incluindo dimensões não divisíveis pelo número de threads).
2. O comportamento do tempo de execução ao escalar as dimensões `L × C`.
3. O ganho de desempenho (speed-up) obtido com `K ∈ {2, 4, 8, 16, 32, 64}` threads.
4. O impacto do overhead de criação/sincronização de threads e de *oversubscription* quando `K` excede os 8 processadores lógicos disponíveis no hardware.

## 4. Fundamentação da multiplicação matriz-vetor

Matematicamente, dada uma matriz `A ∈ ℝ^(L × C)` e um vetor coluna `v ∈ ℝ^C`, o produto matriz-vetor `resultado = A × v ∈ ℝ^L` é definido para cada linha `i ∈ {0, 1, ..., L - 1}` como o produto escalar:

```text
resultado[i] = Σ (j = 0 até C - 1) A[i][j] * v[j]
```

A complexidade assintótica de tempo é `Θ(L · C)`, envolvendo `L · C` multiplicações e `L · C` adições em ponto flutuante (`2 · L · C` operações aritméticas). Em termos de acesso à memória:

- A matriz `A` ocupa `L · C · 8` bytes em precisão dupla (`double`), armazenada de forma contígua em ordem por linhas (*row-major*: `A[i * C + j]`). Cada elemento de `A` é lido exatamente uma vez por execução, o que confere baixa reutilização temporal para `A` quando a matriz excede o tamanho da cache L3.
- O vetor `v` ocupa `C · 8` bytes e é reutilizado integralmente em todas as `L` linhas. Para as dimensões estudadas (`C ≤ 4.000`, isto é, no máximo ~31,25 KiB), `v` cabe integralmente na cache L1/L2, favorecendo leitura compartilhada rápida sem contenção.
- O vetor `resultado` ocupa `L · 8` bytes e recebe uma única escrita por linha após a conclusão do laço interno `j`.

Por apresentar baixa razão aritmética por byte transferido da memória principal (*arithmetic intensity*), a operação tende a ser limitada inicialmente pelo overhead de threads (em matrizes pequenas) e posteriormente pela largura de banda de memória RAM (em matrizes que superam a cache L3).

## 5. Implementação sequencial

A implementação sequencial (`src/sequencial.c`) percorre linearmente todas as `L` linhas da matriz `A`. Para cada linha `i`, acumula o produto escalar em uma variável local `double soma = 0.0` ao longo das `C` colunas e armazena o resultado em `resultado[i]`.

Essa implementação cumpre dois papéis no projeto:

- **Referência de corretude:** por meio da opção `--referencia`, calcula o vetor resultante fora da campanha cronometrada e fornece a soma total e a assinatura ponderada esperadas para validação pela automação.
- **Linha de base de desempenho:** executada nas mesmas condições de entrada e semente, fornece `T_sequencial` para o cálculo do speed-up de cada dimensão.

## 6. Implementação com Pthreads

A implementação Pthreads (`src/pthread.c`) preserva a estrutura do código de referência usando criação explícita de threads (`pthread_create`) e sincronização final (`pthread_join`):

- Uma estrutura `DadosThread` armazena os ponteiros compartilhados somente leitura `A` e `v`, o ponteiro de escrita `resultado`, a largura `colunas` e o intervalo semiaberto de linhas `[inicio, fim)` atribuído à thread.
- Cada thread executa a função `calcular_complexidade`, acumulando cada produto escalar em uma variável local `soma` e gravando apenas nas posições `resultado[i]` pertencentes ao seu intervalo `[inicio, fim)`.
- A thread principal cria todas as `K` threads, trata eventuais falhas de criação aguardando as threads já inicializadas antes de liberar a memória, e realiza `pthread_join` em todas elas.
- Somente após o término de todas as threads trabalhadoras a thread principal executa a validação frente à referência sequencial e, quando solicitado via `--imprimir`, imprime o vetor resultante.

## 7. Implementação com OpenMP

A implementação OpenMP (`src/openmp.c`) utiliza programação declarativa por diretivas sobre o laço externo das linhas, preservando integralmente a diretiva do modelo original:

```c
#pragma omp parallel for default(none) \
    shared(A, v, resultado, linhas, colunas) schedule(static)
```

- `omp_set_dynamic(0)` e `omp_set_num_threads(K)` fixam exatamente `K` threads antes da região cronometrada.
- `default(none)` exige declaração explícita do escopo de compartilhamento de todas as variáveis usadas no bloco paralelo, aumentando a segurança contra compartilhamentos acidentais.
- `shared(A, v, resultado, linhas, colunas)` compartilha a matriz, o vetor de pesos, o vetor de saída e as dimensões. A variável de iteração `i`, assim como `soma`, `linha` e `j` declaradas dentro do laço, são privadas por iteração/thread.
- `schedule(static)` distribui blocos contíguos de iterações entre as threads de forma determinística e com baixo custo de escalonamento.
- A validação e a eventual impressão dos resultados ocorrem na thread principal após a barreira implícita ao fim da região paralela.

## 8. Estratégia de distribuição das linhas

Como cada linha `i` representa um módulo independente, a decomposição do trabalho é feita por linhas (*row-wise decomposition*), garantindo localidade espacial no acesso contíguo a `A[i * colunas + j]`:

- **Em Pthreads:** utiliza-se partição contígua balanceada:
  ```text
  base = L / K
  resto = L % K
  ```
  As primeiras `resto` threads recebem `base + 1` linhas e as demais recebem `base` linhas, mantendo os intervalos contíguos e disjuntos. Essa estratégia evita overflow aritmético e funciona corretamente tanto quando `L` não é divisível por `K` quanto no caso extremo `K > L` (no qual as threads excedentes recebem intervalos vazios `[offset, offset)`).
- **Em OpenMP:** a cláusula `schedule(static)` sem tamanho de *chunk* explícito divide as `L` iterações em blocos contíguos aproximadamente iguais entre as `K` threads, cobrindo igualmente casos em que `L` não é múltiplo de `K`.

## 9. Compartilhamento de dados e ausência de condições de corrida

Os dados são classificados conforme o padrão de acesso durante a execução paralela:

- **Somente leitura (`A`, `v`, `linhas`, `colunas`):** todas as threads leem a matriz `A` e o vetor de pesos `v` concorrentemente sem modificar nenhuma posição dessas estruturas. Leituras concorrentes sem escrita concorrente são livres de condições de corrida.
- **Escrita particionada (`resultado`):** como os intervalos `[inicio, fim)` (Pthreads) e as iterações `i` (OpenMP) formam uma partição disjunta de `{0, 1, ..., L - 1}`, cada posição `resultado[i]` é escrita por exatamente uma thread.
- **Acumulador privado (`soma`):** o somatório parcial da linha é mantido em variável local na pilha de cada thread, sendo escrito na memória compartilhada apenas uma vez ao fim de cada linha, o que elimina a necessidade de *locks*, *mutexes* ou operações atômicas e minimiza o efeito de *false sharing*.

## 10. Metodologia experimental

### 10.1. Geração determinística dos dados

O módulo `src/gerador_dados.c` utiliza um gerador pseudoaleatório próprio baseado no algoritmo **SplitMix64** com estado local e semente padrão **42**. Isso garante que, para qualquer dimensão `L × C`, os binários `sequencial`, `pthread` e `openmp` operem exatamente sobre os mesmos valores de `A` e `v`:

- `A[i][j]`: valores em ponto flutuante (`double`) no intervalo `[0.0, 10.0]` com passo `0,1`.
- `v[j]`: pesos positivos (`double`) no intervalo `[0.5, 5.0]` com passo `0,1`, inicializados por semente derivada (`semente ^ 0xA5A5A5A5A5A5A5A5ULL`).

A geração da matriz e do vetor ocorre antes da abertura do temporizador e é excluída das medições.

### 10.2. Dimensões experimentais e justificativa

Foram selecionadas seis dimensões `L × C` progressivas, projetadas após calibração pontual para o processador Intel Core i5-1135G7 (cache L2 de 5 MiB no total, cache L3 de 8 MiB e 7,5 GiB de RAM):

**Tabela 1 – Dimensões experimentais utilizadas.**

| Identificação | Dimensão (`L × C`) | Total de elementos | Memória da matriz `A` | Papel na análise |
|---|---|---:|---:|---|
| D1 | 200 × 100 | 20.000 | ~156 KiB | Cabe em L2; evidencia o domínio do overhead de criação/sincronização de threads |
| D2 | 1.000 × 500 | 500.000 | ~3,8 MiB | Cabe em L3; região de transição entre overhead e ganho paralelo |
| D3 | 2.500 × 1.000 | 2.500.000 | ~19,1 MiB | Excede L3 (8 MiB); inicia regime limitado por largura de banda de RAM |
| D4 | 5.000 × 2.000 | 10.000.000 | ~76,3 MiB | Carga intermediária fora de cache; paralelismo consolidado |
| D5 | 10.000 × 2.500 | 25.000.000 | ~190,7 MiB | Carga elevada; avalia estabilidade de speed-up e escalonamento |
| D6 | 15.000 × 4.000 | 60.000.000 | ~457,8 MiB | Carga máxima viável em 7,5 GiB de RAM sem paginação |

Note-se também que várias quantidades de linhas (`200`, `1.000`, `2.500`, `5.000`, `10.000` e `15.000`) não são divisíveis por todas as quantidades de threads testadas (especialmente `16`, `32` e `64`), exercitando o balanceamento de restos em cenário real.

### 10.3. Quantidade de threads, repetições e total de medições

**Tabela 2 – Quantidades de threads utilizadas.**

| Identificação | K | Relação com o hardware (4 núcleos físicos / 8 lógicos) |
|---|---:|---|
| K1 | 2 | Metade dos núcleos físicos |
| K2 | 4 | Igual ao número de núcleos físicos |
| K3 | 8 | Igual ao número de processadores lógicos |
| K4 | 16 | 2× os processadores lógicos (*oversubscription*) |
| K5 | 32 | 4× os processadores lógicos (*oversubscription*) |
| K6 | 64 | 8× os processadores lógicos (*oversubscription*) |

Para cada configuração realizam-se **1 execução de aquecimento** (descartada das estatísticas) seguida de **10 repetições medidas**:

- Sequencial: `6 dimensões × 1 configuração × 10 repetições = 60` medições.
- Pthreads: `6 dimensões × 6 valores de K × 10 repetições = 360` medições.
- OpenMP: `6 dimensões × 6 valores de K × 10 repetições = 360` medições.
- **Total oficial da campanha:** `78 configurações × 10 repetições = 780` medições válidas (além de 78 execuções de aquecimento).

### 10.4. Critérios de cronometragem e validação

A cronometragem utiliza `clock_gettime(CLOCK_MONOTONIC, ...)` em nanossegundos, convertidos para segundos sem arredondamento prévio:

- **Sequencial:** mede exclusivamente os laços de multiplicação `resultado = A × v`.
- **Pthreads:** mede desde antes do primeiro `pthread_create` até após o último `pthread_join`, incluindo criação, computação e junção das threads.
- **OpenMP:** mede toda a região `#pragma omp parallel for`, incluindo gerenciamento de threads e barreira implícita do runtime.
- **Exclusões:** alocação de memória, geração determinística de `A` e `v`, leitura de parâmetros, cálculo da referência sequencial, validação, impressão e gravação de CSV ficam fora do intervalo cronometrado.

Para validação em ponto flutuante (`double`), cada execução paralela compara todos os elementos `resultado[i]` com a referência sequencial usando a tolerância relativa/absoluta `1e-9`:

```text
|obtido[i] - referencia[i]| <= 1e-9 * max(1.0, |referencia[i]|)
```

Adicionalmente, o orquestrador Python compara a soma total e a assinatura ponderada do vetor contra `sequencial --referencia`. Apenas execuções com estado `OK` e tempos finitos não negativos compõem as estatísticas.

### 10.5. Métricas estatísticas

Para cada configuração calculam-se:

- **Tempo médio:** média aritmética das 10 execuções válidas.
- **Desvio-padrão amostral:** calculado com `ddof = 1` (`n - 1` no denominador).
- **Speed-up:** `Speedup = T_medio_sequencial(L, C) / T_medio_paralelo(L, C, K)`, utilizando exclusivamente a média sequencial da mesma dimensão `(L, C)`.

## 11. Características do ambiente de execução

O ambiente de referência do projeto é o Fedora Linux 44 Workstation em processador Intel Core i5-1135G7 (4 núcleos físicos, 8 processadores lógicos, 2,4 GHz base, até 4,2 GHz máximo, x86_64, ~7,5 GiB RAM, GCC 16.2.1). A Tabela 3 apresenta os valores efetivamente coletados por `scripts/coletar_plataforma.sh`.

**Tabela 3 – Informações da plataforma detectadas automaticamente.**

<!-- INICIO:PLATAFORMA -->
| Item | Valor detectado |
|---|---|
| Modelo do processador | 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz |
| Núcleos físicos | 4 |
| Processadores lógicos | 8 |
| Threads por núcleo | 2 |
| Frequência base informada | 2.40 GHz |
| Frequência atual no momento da coleta | 2974 MHz |
| Frequência máxima informada | 4200 MHz |
| Arquitetura | x86_64 |
| Cache L2 | 5 MiB (4 instances) |
| Cache L3 | 8 MiB (1 instance) |
| Memória RAM total | 7.5Gi |
| Memória RAM em bytes | 8.076.279.808 |
| Distribuição Linux | Fedora Linux 44 (Workstation Edition) |
| Kernel | 7.3.6-200.fc44.x86_64 |
| Governor da CPU | powersave |
| Modo de energia | balanced |
| Versão do GCC | 16.2.1 |
| Versão do Make | GNU Make 4.4.1 |
| Versão do Python | Python 3.14.10 |
| Data da coleta | 2026-12-07T04:12:14.251191+00:00 |
<!-- FIM:PLATAFORMA -->

## 12. Resultados experimentais

Esta seção é preenchida automaticamente por `scripts/gerar_relatorio.py` após a execução da campanha oficial (`make experimentos`, `make analisar`, `make graficos` e `make relatorio`).

### 12.1. Resumo e validação da campanha

<!-- INICIO:RESUMO_EXPERIMENTAL -->
- Execuções registradas: **780**.
- Execuções com validação `OK`: **780**.
- Execuções inválidas ou com erro: **0**.
- Todas as execuções registradas produziram vetor de complexidades equivalente ao da referência sequencial dentro da tolerância numérica.
- Pthreads: melhor speed-up observado = **4.278** na dimensão 15.000×4.000 e K = 8; **8** configuração(ões) com speed-up menor que 1.
- OpenMP: melhor speed-up observado = **4.319** na dimensão 15.000×4.000 e K = 8; **8** configuração(ões) com speed-up menor que 1.
<!-- FIM:RESUMO_EXPERIMENTAL -->

### 12.2. Melhores configurações por dimensão

**Tabela 4 – Melhor configuração de threads por dimensão da matriz.**

<!-- INICIO:TABELA_MELHORES -->
| Dimensão | Melhor K Pthreads | Tempo médio Pthreads (s) | Speed-up Pthreads | Melhor K OpenMP | Tempo médio OpenMP (s) | Speed-up OpenMP |
|---|---:|---:|---:|---:|---:|---:|
| 200×100 | 2 | 7.978750e-05 | 0.174 | 2 | 5.851260e-05 | 0.238 |
| 1.000×500 | 4 | 2.666221e-04 | 1.921 | 8 | 2.869919e-04 | 1.784 |
| 2.500×1.000 | 8 | 7.989605e-04 | 3.219 | 8 | 8.713200e-04 | 2.952 |
| 5.000×2.000 | 8 | 0.002607 | 3.698 | 8 | 0.002519 | 3.827 |
| 10.000×2.500 | 8 | 0.006053 | 4.010 | 8 | 0.005870 | 4.135 |
| 15.000×4.000 | 8 | 0.013701 | 4.278 | 8 | 0.013571 | 4.319 |
<!-- FIM:TABELA_MELHORES -->

### 12.3. Tempos médios, desvios-padrão e speed-ups

**Tabela 5 – Consolidação estatística completa por dimensão, implementação e K.**

<!-- INICIO:TABELA_MEDIAS -->
| Dimensão | Elementos | Implementação | K | Tempo médio (s) | Desvio-padrão (s) | Speed-up | Soma das complexidades | Validação |
|---|---:|---|---:|---:|---:|---:|---:|---|
| 200×100 | 20.000 | Sequencial | 1 | 1.389680e-05 | 1.133329e-06 | 1.000 | 305421.71 | OK |
| 200×100 | 20.000 | Pthreads | 2 | 7.978750e-05 | 1.556966e-05 | 0.174 | 305421.71 | OK |
| 200×100 | 20.000 | Pthreads | 4 | 9.248730e-05 | 1.095292e-05 | 0.150 | 305421.71 | OK |
| 200×100 | 20.000 | Pthreads | 8 | 1.620778e-04 | 2.537074e-05 | 0.086 | 305421.71 | OK |
| 200×100 | 20.000 | Pthreads | 16 | 2.641085e-04 | 1.691800e-05 | 0.053 | 305421.71 | OK |
| 200×100 | 20.000 | Pthreads | 32 | 5.091282e-04 | 7.046944e-05 | 0.027 | 305421.71 | OK |
| 200×100 | 20.000 | Pthreads | 64 | 9.523438e-04 | 4.656746e-05 | 0.015 | 305421.71 | OK |
| 200×100 | 20.000 | OpenMP | 2 | 5.851260e-05 | 1.309958e-05 | 0.238 | 305421.71 | OK |
| 200×100 | 20.000 | OpenMP | 4 | 1.022802e-04 | 3.099800e-05 | 0.136 | 305421.71 | OK |
| 200×100 | 20.000 | OpenMP | 8 | 0.001091 | 0.003033 | 0.013 | 305421.71 | OK |
| 200×100 | 20.000 | OpenMP | 16 | 2.525708e-04 | 5.422803e-05 | 0.055 | 305421.71 | OK |
| 200×100 | 20.000 | OpenMP | 32 | 4.488642e-04 | 5.040055e-05 | 0.031 | 305421.71 | OK |
| 200×100 | 20.000 | OpenMP | 64 | 9.220179e-04 | 1.238390e-04 | 0.015 | 305421.71 | OK |
| 1.000×500 | 500.000 | Sequencial | 1 | 5.120530e-04 | 8.987185e-06 | 1.000 | 7024772.73 | OK |
| 1.000×500 | 500.000 | Pthreads | 2 | 4.272624e-04 | 5.534838e-05 | 1.198 | 7024772.73 | OK |
| 1.000×500 | 500.000 | Pthreads | 4 | 2.666221e-04 | 2.114660e-05 | 1.921 | 7024772.73 | OK |
| 1.000×500 | 500.000 | Pthreads | 8 | 2.717711e-04 | 3.999059e-05 | 1.884 | 7024772.73 | OK |
| 1.000×500 | 500.000 | Pthreads | 16 | 3.983101e-04 | 5.357847e-05 | 1.286 | 7024772.73 | OK |
| 1.000×500 | 500.000 | Pthreads | 32 | 5.574574e-04 | 2.546410e-05 | 0.919 | 7024772.73 | OK |
| 1.000×500 | 500.000 | Pthreads | 64 | 9.712946e-04 | 2.311387e-05 | 0.527 | 7024772.73 | OK |
| 1.000×500 | 500.000 | OpenMP | 2 | 3.783646e-04 | 4.207373e-05 | 1.353 | 7024772.73 | OK |
| 1.000×500 | 500.000 | OpenMP | 4 | 2.977335e-04 | 2.839061e-05 | 1.720 | 7024772.73 | OK |
| 1.000×500 | 500.000 | OpenMP | 8 | 2.869919e-04 | 1.864413e-05 | 1.784 | 7024772.73 | OK |
| 1.000×500 | 500.000 | OpenMP | 16 | 3.915899e-04 | 3.304235e-05 | 1.308 | 7024772.73 | OK |
| 1.000×500 | 500.000 | OpenMP | 32 | 6.012707e-04 | 3.462020e-05 | 0.852 | 7024772.73 | OK |
| 1.000×500 | 500.000 | OpenMP | 64 | 9.659779e-04 | 3.641336e-05 | 0.530 | 7024772.73 | OK |
| 2.500×1.000 | 2.500.000 | Sequencial | 1 | 0.002572 | 9.744315e-05 | 1.000 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | Pthreads | 2 | 0.001526 | 6.105824e-05 | 1.685 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | Pthreads | 4 | 9.126471e-04 | 6.902022e-05 | 2.818 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | Pthreads | 8 | 7.989605e-04 | 2.157718e-05 | 3.219 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | Pthreads | 16 | 9.098315e-04 | 1.952493e-05 | 2.827 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | Pthreads | 32 | 0.001039 | 7.142648e-05 | 2.475 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | Pthreads | 64 | 0.001302 | 3.621077e-05 | 1.975 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | OpenMP | 2 | 0.001464 | 5.257061e-05 | 1.757 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | OpenMP | 4 | 8.914095e-04 | 2.621690e-05 | 2.885 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | OpenMP | 8 | 8.713200e-04 | 2.783903e-04 | 2.952 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | OpenMP | 16 | 0.001092 | 1.240558e-04 | 2.356 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | OpenMP | 32 | 0.001356 | 1.689728e-04 | 1.897 | 34129459.30 | OK |
| 2.500×1.000 | 2.500.000 | OpenMP | 64 | 0.002072 | 2.430132e-04 | 1.241 | 34129459.30 | OK |
| 5.000×2.000 | 10.000.000 | Sequencial | 1 | 0.009641 | 6.194213e-05 | 1.000 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | Pthreads | 2 | 0.005347 | 1.111239e-04 | 1.803 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | Pthreads | 4 | 0.003073 | 6.605294e-05 | 3.137 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | Pthreads | 8 | 0.002607 | 1.885972e-04 | 3.698 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | Pthreads | 16 | 0.002671 | 1.434242e-04 | 3.609 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | Pthreads | 32 | 0.002899 | 4.633325e-05 | 3.326 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | Pthreads | 64 | 0.003229 | 1.419610e-04 | 2.986 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | OpenMP | 2 | 0.005276 | 1.369889e-04 | 1.827 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | OpenMP | 4 | 0.003137 | 1.722994e-04 | 3.073 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | OpenMP | 8 | 0.002519 | 1.389417e-04 | 3.827 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | OpenMP | 16 | 0.003073 | 1.565322e-04 | 3.137 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | OpenMP | 32 | 0.003242 | 1.539894e-04 | 2.973 | 138299321.22 | OK |
| 5.000×2.000 | 10.000.000 | OpenMP | 64 | 0.003401 | 1.084202e-04 | 2.835 | 138299321.22 | OK |
| 10.000×2.500 | 25.000.000 | Sequencial | 1 | 0.024273 | 2.432132e-04 | 1.000 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | Pthreads | 2 | 0.012899 | 1.307039e-04 | 1.882 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | Pthreads | 4 | 0.007442 | 2.206541e-04 | 3.262 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | Pthreads | 8 | 0.006053 | 4.446916e-04 | 4.010 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | Pthreads | 16 | 0.006420 | 2.297097e-04 | 3.781 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | Pthreads | 32 | 0.006566 | 1.819643e-04 | 3.697 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | Pthreads | 64 | 0.006714 | 2.074713e-04 | 3.615 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | OpenMP | 2 | 0.012878 | 2.066747e-04 | 1.885 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | OpenMP | 4 | 0.007405 | 1.174765e-04 | 3.278 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | OpenMP | 8 | 0.005870 | 1.873684e-04 | 4.135 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | OpenMP | 16 | 0.006681 | 2.761853e-04 | 3.633 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | OpenMP | 32 | 0.006781 | 3.712808e-04 | 3.580 | 345046608.43 | OK |
| 10.000×2.500 | 25.000.000 | OpenMP | 64 | 0.007005 | 2.663163e-04 | 3.465 | 345046608.43 | OK |
| 15.000×4.000 | 60.000.000 | Sequencial | 1 | 0.058613 | 9.853779e-04 | 1.000 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | Pthreads | 2 | 0.030932 | 4.142695e-04 | 1.895 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | Pthreads | 4 | 0.017427 | 1.682556e-04 | 3.363 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | Pthreads | 8 | 0.013701 | 2.678822e-04 | 4.278 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | Pthreads | 16 | 0.014575 | 3.584662e-04 | 4.021 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | Pthreads | 32 | 0.014468 | 4.158174e-04 | 4.051 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | Pthreads | 64 | 0.014532 | 4.118267e-04 | 4.033 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | OpenMP | 2 | 0.030617 | 3.183703e-04 | 1.914 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | OpenMP | 4 | 0.017425 | 1.622500e-04 | 3.364 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | OpenMP | 8 | 0.013571 | 1.843206e-04 | 4.319 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | OpenMP | 16 | 0.014607 | 5.342155e-04 | 4.013 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | OpenMP | 32 | 0.014726 | 2.998325e-04 | 3.980 | 831627864.17 | OK |
| 15.000×4.000 | 60.000.000 | OpenMP | 64 | 0.014711 | 2.535161e-04 | 3.984 | 831627864.17 | OK |
<!-- FIM:TABELA_MEDIAS -->

### 12.4. Gráficos de desempenho e variabilidade

<!-- INICIO:GRAFICO_1 -->
![Gráfico 1 - Tempo de execução sequencial por dimensão da matriz](../graficos/grafico1_tempo_sequencial.png)

*Gráfico 1 - Tempo de execução sequencial por dimensão da matriz. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_1 -->

<!-- INICIO:GRAFICO_2 -->
![Gráfico 2 - Efeito da quantidade de threads no tempo paralelo](../graficos/grafico2_tempo_paralelo_threads.png)

*Gráfico 2 - Efeito da quantidade de threads no tempo paralelo. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_2 -->

<!-- INICIO:GRAFICO_7 -->
![Gráfico 7 - Desvio-padrão amostral dos tempos de execução](../graficos/grafico7_desvio_padrao.png)

*Gráfico 7 - Desvio-padrão amostral dos tempos de execução. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_7 -->

## 13. Comparação entre as implementações

<!-- INICIO:RESUMO_COMPARATIVO -->
- Execuções registradas: **780**.
- Execuções com validação `OK`: **780**.
- Execuções inválidas ou com erro: **0**.
- Todas as execuções registradas produziram vetor de complexidades equivalente ao da referência sequencial dentro da tolerância numérica.
- Pthreads: melhor speed-up observado = **4.278** na dimensão 15.000×4.000 e K = 8; **8** configuração(ões) com speed-up menor que 1.
- OpenMP: melhor speed-up observado = **4.319** na dimensão 15.000×4.000 e K = 8; **8** configuração(ões) com speed-up menor que 1.
<!-- FIM:RESUMO_COMPARATIVO -->

<!-- INICIO:GRAFICO_3 -->
![Gráfico 3 - Comparação entre sequencial, Pthreads e OpenMP](../graficos/grafico3_comparacao_implementacoes.png)

*Gráfico 3 - Comparação entre sequencial, Pthreads e OpenMP. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_3 -->

*Análise comparativa gerada automaticamente a partir das medições reais:*

<!-- INICIO:ANALISE_COMPARATIVA -->
- Foram comparadas as melhores configurações de cada implementação em **6** dimensões.
- A melhor configuração Pthreads foi mais rápida em **2** dimensão(ões); a melhor configuração OpenMP foi mais rápida em **3**; houve empate técnico (diferença inferior a 1%) em **1**.
- A maior diferença relativa entre as melhores configurações ocorreu em 200×100: Pthreads K = 2 com 7.978750e-05 s contra OpenMP K = 2 com 5.851260e-05 s (36.4% de diferença).
- O menor tempo médio absoluto entre as configurações paralelas foi 5.851260e-05 s, obtido por OpenMP (K = 2, 5.851260e-05 s) na dimensão 200×100.
<!-- FIM:ANALISE_COMPARATIVA -->

## 14. Análise do speed-up

<!-- INICIO:GRAFICO_4 -->
![Gráfico 4 - Speed-up da implementação Pthreads](../graficos/grafico4_speedup_pthreads.png)

*Gráfico 4 - Speed-up da implementação Pthreads. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_4 -->

<!-- INICIO:GRAFICO_5 -->
![Gráfico 5 - Speed-up da implementação OpenMP](../graficos/grafico5_speedup_openmp.png)

*Gráfico 5 - Speed-up da implementação OpenMP. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_5 -->

<!-- INICIO:GRAFICO_6 -->
![Gráfico 6 - Comparação do melhor speed-up entre Pthreads e OpenMP](../graficos/grafico6_melhor_speedup.png)

*Gráfico 6 - Comparação do melhor speed-up entre Pthreads e OpenMP. Fonte: dados experimentais gerados por este projeto.*
<!-- FIM:GRAFICO_6 -->

*Análise do speed-up gerada automaticamente a partir das medições reais:*

<!-- INICIO:ANALISE_SPEEDUP -->
- Pthreads: maior speed-up **4.278** em 15.000×4.000 com K = 8; menor speed-up 0.015 em 200×100 com K = 64; **8** configuração(ões) abaixo de 1.
- OpenMP: maior speed-up **4.319** em 15.000×4.000 com K = 8; menor speed-up 0.013 em 200×100 com K = 8; **8** configuração(ões) abaixo de 1.

**Speed-up médio por quantidade de threads (todas as dimensões):**

| K | Pthreads | OpenMP |
|---:|---:|---:|
| 2 | 1.440 | 1.496 |
| 4 | 2.442 | 2.409 |
| 8 | 2.863 | 2.838 |
| 16 | 2.596 | 2.417 |
| 32 | 2.416 | 2.219 |
| 64 | 2.192 | 2.012 |

- O speed-up médio com K = 8 foi 2.850. Entre as configurações com K > 8 (*oversubscription*), o maior valor médio foi 2.506 com K = 16, que não superou o valor observado com K = 8.
<!-- FIM:ANALISE_SPEEDUP -->

## 15. Análise do overhead

**Tabela 6 – Configurações paralelas que apresentaram speed-up inferior a 1,000.**

<!-- INICIO:TABELA_OVERHEAD -->
| Dimensão | Implementação | K | Tempo médio (s) | Speed-up | Validação |
|---|---|---:|---:|---:|---|
| 200×100 | OpenMP | 2 | 5.851260e-05 | 0.238 | OK |
| 200×100 | OpenMP | 4 | 1.022802e-04 | 0.136 | OK |
| 200×100 | OpenMP | 8 | 0.001091 | 0.013 | OK |
| 200×100 | OpenMP | 16 | 2.525708e-04 | 0.055 | OK |
| 200×100 | OpenMP | 32 | 4.488642e-04 | 0.031 | OK |
| 200×100 | OpenMP | 64 | 9.220179e-04 | 0.015 | OK |
| 200×100 | Pthreads | 2 | 7.978750e-05 | 0.174 | OK |
| 200×100 | Pthreads | 4 | 9.248730e-05 | 0.150 | OK |
| 200×100 | Pthreads | 8 | 1.620778e-04 | 0.086 | OK |
| 200×100 | Pthreads | 16 | 2.641085e-04 | 0.053 | OK |
| 200×100 | Pthreads | 32 | 5.091282e-04 | 0.027 | OK |
| 200×100 | Pthreads | 64 | 9.523438e-04 | 0.015 | OK |
| 1.000×500 | OpenMP | 32 | 6.012707e-04 | 0.852 | OK |
| 1.000×500 | OpenMP | 64 | 9.659779e-04 | 0.530 | OK |
| 1.000×500 | Pthreads | 32 | 5.574574e-04 | 0.919 | OK |
| 1.000×500 | Pthreads | 64 | 9.712946e-04 | 0.527 | OK |
<!-- FIM:TABELA_OVERHEAD -->

*Análise do overhead gerada automaticamente a partir das medições reais:*

<!-- INICIO:ANALISE_OVERHEAD -->
- **16** de **72** configurações paralelas válidas (22.2%) apresentaram speed-up inferior a 1,000.
- O fenômeno ocorreu em **2** de **6** dimensões medidas.
- Nas dimensões 200×100, **todas** as configurações paralelas ficaram abaixo do tempo sequencial, indicando domínio do custo de criação/sincronização de threads sobre o trabalho útil.
- As maiores incidências relativas de speed-up inferior a 1 foram: 200×100 (12/12 configurações, 100%); 1.000×500 (4/12 configurações, 33%).
- A menor dimensão com perda por overhead foi 200×100, com 12 de 12 configurações abaixo do tempo sequencial.
<!-- FIM:ANALISE_OVERHEAD -->

## 16. Conclusão

<!-- INICIO:CONCLUSAO -->
- Das **780** execuções registradas, **780** foram validadas como equivalentes à referência sequencial e **0** apresentaram falha.
- A paralelização superou o tempo sequencial em **5** de **6** dimensões considerando ao menos uma configuração de threads.
- O maior speed-up de Pthreads foi **4.278**, obtido em 15.000×4.000 com K = 8.
- O maior speed-up de OpenMP foi **4.319**, obtido em 15.000×4.000 com K = 8.
- Houve **16** configuração(ões) paralela(s) com speed-up inferior a 1, concentradas nas menores dimensões, nas quais o custo de criação e sincronização das threads não é compensado pelo trabalho disponível.
- Os resultados confirmam que a decomposição por linhas é adequada ao problema: as escritas em `resultado` são independentes, o vetor `v` é apenas lido de forma compartilhada e não foram necessários locks ou mutexes. O ganho paralelo depende do volume de trabalho por linha e da quantidade de threads utilizada.
<!-- FIM:CONCLUSAO -->

---

## Referências

- GRAMA, Ananth; GUPTA, Anshul; KARYPIS, George; KUMAR, Vipin. *Introduction to Parallel Computing*. 2. ed. Boston: Addison-Wesley, 2003.
- OPENMP ARCHITECTURE REVIEW BOARD. *OpenMP Application Programming Interface Specification*. Disponível em: <https://www.openmp.org/specifications/>.
- THE OPEN GROUP. *POSIX.1-2017 – Base Specifications, Issue 7*. Disponível em: <https://pubs.opengroup.org/onlinepubs/9699919799/>.
- INTEL CORPORATION. *Intel Core i5-1135G7 Processor – Product Specifications*.
- GNU PROJECT. *GCC – GNU Compiler Collection Documentation*.

## Apêndice – Instruções de reprodução

Consulte o [README.md](../README.md) para instruções resumidas. Comandos principais:

```bash
make
make teste-rapido
make PYTHON=.venv/bin/python tudo
```
