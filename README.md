# Questão 3 — Cálculo de Métricas de Código por Módulo

Trabalho da disciplina de **Programação Concorrente**, com o objetivo de comparar o desempenho de implementações sequencial, Pthreads e OpenMP na multiplicação de uma matriz por um vetor (`A × v`), aplicada ao cálculo de complexidade ciclomática ponderada de módulos de software.

## Autores

- Johnny da Silva Xavier
- Raissa Martins de Oliveira

## 1. Sobre o projeto

O projeto implementa uma ferramenta simplificada de análise estática que calcula uma métrica ponderada para cada módulo de um sistema.

A matriz `A` representa os módulos nas linhas e os tipos de estruturas nas colunas. O vetor `v` contém os pesos associados a cada tipo de estrutura.

O cálculo realizado é:

$$
resultado_i = \sum_{j=0}^{n-1} A_{ij} \cdot v_j
$$

Onde:

- `resultado_i`: métrica calculada para o módulo `i`;
- `A_ij`: quantidade de estruturas do tipo `j` no módulo `i`;
- `v_j`: peso associado ao tipo de estrutura `j`;
- `n`: quantidade de colunas da matriz.

O projeto compara três abordagens:

- **Sequencial:** realiza o cálculo de cada linha sem paralelismo, servindo como referência para validação e linha de base para a análise de desempenho.
- **Pthreads:** divide as linhas da matriz em blocos contíguos entre múltiplas threads, utilizando `pthread_create` e `pthread_join`.
- **OpenMP:** utiliza a diretiva `parallel for` com escalonamento estático (`schedule(static)`) para distribuir as linhas entre as threads.

## 2. Estratégia de paralelização

A paralelização é realizada por meio da distribuição das linhas da matriz entre as threads.

Cada thread processa um conjunto próprio de linhas e calcula os respectivos produtos escalares. A matriz `A` e o vetor `v` são compartilhados para leitura, enquanto cada posição do vetor de resultado é escrita por apenas uma thread.

Essa estratégia evita conflitos de escrita e elimina a necessidade de mutexes ou locks.

A validação dos resultados e a impressão dos dados são realizadas pela thread principal após a conclusão do processamento paralelo.

## 3. Tecnologias utilizadas

- **Linguagem C:** implementação dos algoritmos.
- **Pthreads:** criação, distribuição e sincronização de threads.
- **OpenMP:** paralelização por diretivas.
- **Python:** automação dos experimentos, análise estatística e geração de gráficos.
- **GNU Make:** compilação e automação das etapas do projeto.
- **CSV e JSON:** armazenamento dos resultados experimentais e informações da plataforma.

## 4. Metodologia experimental

Os experimentos comparam as três implementações utilizando diferentes dimensões de matrizes e quantidades de threads.

### Dimensões utilizadas

| Configuração | Linhas | Colunas |
|---|---:|---:|
| 1 | 200 | 100 |
| 2 | 1.000 | 500 |
| 3 | 2.500 | 1.000 |
| 4 | 5.000 | 2.000 |
| 5 | 10.000 | 2.500 |
| 6 | 15.000 | 4.000 |

As dimensões foram escolhidas para avaliar diferentes volumes de processamento, desde cargas menores, nas quais o custo de criação e gerenciamento das threads pode ter maior influência, até matrizes maiores, que exigem mais memória e processamento.

### Quantidades de threads

As implementações paralelas são avaliadas com:

`2, 4, 8, 16, 32 e 64 threads`.

Essa variação permite observar o comportamento das implementações com diferentes níveis de paralelismo, inclusive em situações de *oversubscription*.

### Repetições

Cada configuração possui:

- 1 execução de aquecimento, desconsiderada nas estatísticas;
- 10 medições válidas, utilizadas na análise.

O total previsto é de **78 configurações**, distribuídas da seguinte forma:

| Implementação | Configurações |
|---|---:|
| Sequencial | 6 |
| Pthreads | 36 |
| OpenMP | 36 |
| **Total** | **78** |

Considerando as 10 repetições por configuração, a campanha contempla **780 medições válidas**, além das 78 execuções de aquecimento.

### Geração e validação dos dados

Os dados são gerados de forma determinística utilizando o algoritmo SplitMix64, com semente padrão `42`. Assim, as implementações utilizam os mesmos dados de entrada, permitindo uma comparação justa.

A validação compara os resultados das implementações paralelas com a referência sequencial, elemento a elemento, utilizando tolerância absoluta e relativa de `1e-9`.

A medição de tempo utiliza `clock_gettime(CLOCK_MONOTONIC)`, mantendo a geração dos dados, alocação, validação, impressão e gravação dos resultados fora do intervalo cronometrado.

## 5. Ambiente de execução

Os experimentos são planejados para execução no seguinte ambiente:

| Componente | Especificação |
|---|---|
| Sistema operacional | Fedora Linux 44 Workstation |
| Arquitetura | x86_64 |
| Processador | Intel Core i5-1135G7 |
| Núcleos físicos | 4 |
| Processadores lógicos | 8 |
| Frequência base | 2,4 GHz |
| Frequência máxima | Até 4,2 GHz |
| Memória RAM disponível | Aproximadamente 7,5 GiB |
| Compilador | GCC 16.2.1 |
| Opções de compilação | `-O2 -Wall -Wextra -std=c11` |

## 6. Estrutura do projeto

```text
trabalho3-concorrente/
├── src/
│   ├── sequencial.c
│   ├── pthread.c
│   ├── openmp.c
│   ├── gerador_dados.c
│   ├── temporizador.c
│   └── metricas.c
│
├── include/
│   ├── gerador_dados.h
│   ├── temporizador.h
│   └── metricas.h
│
├── scripts/
│   ├── executar_experimentos.py
│   ├── analisar_resultados.py
│   ├── gerar_graficos.py
│   ├── gerar_relatorio.py
│   └── coletar_plataforma.sh
│
├── bin/
├── resultados/
├── graficos/
├── relatorio/
│   └── relatorio.md
│
├── Makefile
├── .gitignore
├── requirements.txt
└── README.md
```

## 7. Pré-requisitos

Para compilar e executar o projeto, são necessários:

- GCC com suporte a Pthreads e OpenMP;
- GNU Make;
- Python 3;
- `venv` para criação do ambiente virtual Python.

## 8. Compilação e testes

Todos os comandos devem ser executados na raiz do projeto.

### Compilar as três implementações

```bash
make
```

Esse comando compila os programas sequencial, Pthreads e OpenMP, gerando os executáveis na pasta `bin/`.

### Executar os testes rápidos

```bash
make teste-rapido
```

Executa testes pontuais de corretude com dimensões pequenas e médias, comparando as implementações e verificando a geração dos resultados.

Esses testes não fazem parte da campanha experimental oficial.

### Verificar os scripts

```bash
make verificar-scripts
```

Verifica a sintaxe dos scripts Python e do script Bash utilizado para coletar informações da plataforma.

## 9. Execução manual

Também é possível executar cada implementação individualmente.

**Sequencial:**

```bash
./bin/sequencial --linhas 8 --colunas 4 --seed 42 --imprimir
```

**Pthreads:**

```bash
./bin/pthread --linhas 8 --colunas 4 --threads 4 --seed 42 --verbose --imprimir
```

**OpenMP:**

```bash
./bin/openmp --linhas 8 --colunas 4 --threads 4 --seed 42 --imprimir
```

Os parâmetros permitem definir as dimensões da matriz, a quantidade de threads, a semente utilizada na geração dos dados e a exibição dos resultados.

## 10. Execução da campanha experimental

Antes de executar os experimentos, configure o ambiente virtual Python e instale as dependências:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### Executar o fluxo completo

```bash
make PYTHON=.venv/bin/python tudo
```

Esse comando executa automaticamente todas as etapas:

1. Compilação das três implementações;
2. Coleta das informações da plataforma;
3. Execução da campanha experimental;
4. Análise estatística dos resultados;
5. Geração dos gráficos;
6. Atualização do relatório.

A campanha completa contempla 780 medições válidas, além das execuções de aquecimento.

### Executar as etapas separadamente

Caso seja necessário executar cada etapa individualmente, utilize:

**1. Coletar informações da plataforma:**

```bash
make plataforma
```

**2. Executar os experimentos:**

```bash
make PYTHON=.venv/bin/python experimentos
```

**3. Realizar a análise estatística:**

```bash
make PYTHON=.venv/bin/python analisar
```

**4. Gerar os gráficos:**

```bash
make PYTHON=.venv/bin/python graficos
```

**5. Atualizar o relatório:**

```bash
make PYTHON=.venv/bin/python relatorio
```

## 11. Análise dos resultados

Após a execução da campanha, os dados coletados são utilizados para calcular métricas estatísticas e comparar as implementações.

A análise contempla:

- Tempo médio de execução;
- Desvio padrão amostral;
- Speed-up das implementações paralelas em relação à sequencial;
- Comparação de desempenho entre Pthreads e OpenMP;
- Identificação das melhores configurações para cada dimensão;
- Identificação de configurações com overhead, nas quais o processamento paralelo apresenta desempenho inferior ao sequencial.

### Média dos tempos

Para cada configuração, a média é calculada considerando as 10 medições válidas:

$$
\bar{T} = \frac{1}{N}\sum_{i=1}^{N} T_i
$$

Onde:

- `N` representa a quantidade de medições;
- `T_i` representa o tempo da execução `i`;
- `T̄` representa o tempo médio.

### Desvio padrão amostral

O desvio padrão amostral permite avaliar a variação dos tempos medidos em relação à média:

$$
s = \sqrt{\frac{\sum_{i=1}^{N}(T_i-\bar{T})^2}{N-1}}
$$

Um desvio padrão menor indica menor dispersão entre as medições.

### Speed-up

O speed-up representa quantas vezes uma implementação paralela é mais rápida em relação à execução sequencial:

$$
Speedup = \frac{T_{sequencial}}{T_{paralelo}}
$$

Onde:

- `T_sequencial` é o tempo médio da implementação sequencial;
- `T_paralelo` é o tempo médio da implementação paralela.

A interpretação é:

- **Speed-up maior que 1:** houve ganho de desempenho;
- **Speed-up igual a 1:** desempenho equivalente;
- **Speed-up menor que 1:** a implementação paralela foi mais lenta.

## 12. Arquivos gerados

Após a execução completa da campanha, os resultados são organizados nos seguintes arquivos.

### Resultados (`resultados/`)

| Arquivo | Descrição |
|---|---|
| `plataforma.json` | Informações do ambiente de execução |
| `parametros_execucao.json` | Parâmetros utilizados na campanha |
| `resultados_individuais.csv` | Dados de cada medição válida |
| `resultados_medias.csv` | Médias e métricas estatísticas |
| `melhor_configuracao.csv` | Melhores configurações identificadas |
| `configuracoes_overhead.csv` | Configurações com overhead |

### Gráficos (`graficos/`)

São gerados sete gráficos em formato PNG, com resolução de 300 DPI:

- `grafico1_tempo_sequencial.png`
- `grafico2_tempo_paralelo_threads.png`
- `grafico3_comparacao_implementacoes.png`
- `grafico4_speedup_pthreads.png`
- `grafico5_speedup_openmp.png`
- `grafico6_melhor_speedup.png`
- `grafico7_desvio_padrao.png`

### Relatório (`relatorio/`)

O arquivo `relatorio/relatorio.md` reúne a descrição da metodologia, o ambiente experimental, os resultados, as tabelas, os gráficos e as análises comparativas.

As seções de comparação, speed-up, overhead e conclusão são preenchidas automaticamente pelo script de geração do relatório, utilizando os dados efetivamente coletados. Antes da execução da campanha, essas seções permanecem identificadas como pendentes.

> **Importante:** os resultados e as conclusões experimentais dependem da execução da campanha completa. Nenhum resultado deve ser considerado válido sem ter sido efetivamente medido.

## 13. Outros comandos do Makefile

O projeto disponibiliza outros comandos para facilitar a manutenção e a execução das atividades.

| Comando | Descrição |
|---|---|
| `make` | Compila as três implementações |
| `make clean` | Remove os binários e arquivos temporários |
| `make limpar-resultados` | Remove CSVs, JSONs, arquivos TXT e gráficos gerados |
| `make plataforma` | Coleta informações da máquina |
| `make experimentos` | Executa a campanha experimental |
| `make analisar` | Calcula médias, desvios padrão e speed-ups |
| `make graficos` | Gera os gráficos a partir dos CSVs |
| `make relatorio` | Atualiza o relatório com os resultados |
| `make tudo` | Executa o fluxo completo |
| `make teste-rapido` | Executa testes pontuais de corretude |
| `make verificar-scripts` | Verifica a sintaxe dos scripts Python e Bash |
| `make ajuda` | Exibe a lista de comandos disponíveis |

**Observação:** `make clean` preserva os resultados e gráficos. Para removê-los, utilize `make limpar-resultados`.

## 14. Objetivo da comparação

Ao final dos experimentos, espera-se compreender como o tamanho da matriz e a quantidade de threads influenciam o desempenho das implementações concorrentes.

A comparação permite observar os custos envolvidos na criação e sincronização de threads, os efeitos do aumento do paralelismo e as diferenças entre Pthreads e OpenMP na distribuição do trabalho.

Dessa forma, o projeto busca demonstrar, por meio de medições reproduzíveis, que o uso de paralelismo não garante necessariamente um ganho de desempenho em todas as situações, sendo necessário considerar as características da carga de trabalho e do hardware utilizado.