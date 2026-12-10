# ---------------------------------------------------------------------------
# Questao 3 - Calculo de Metricas de Codigo por Modulo
# Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
#
# Alvos principais:
#   make              compila as tres implementacoes
#   make experimentos executa a campanha completa (uso posterior)
#   make analisar     calcula medias, desvios-padrao e speed-ups
#   make graficos     gera os graficos a partir dos CSVs
#   make relatorio    atualiza o relatorio com os resultados reais
#   make tudo         fluxo completo (compilar + experimentos + analise + graficos + relatorio)
# ---------------------------------------------------------------------------

CC              := gcc
CFLAGS_BASE     ?= -O2 -Wall -Wextra -std=c11 -Iinclude
CFLAGS_SEQ      ?= $(CFLAGS_BASE)
CFLAGS_PTHREAD  ?= $(CFLAGS_BASE) -pthread
CFLAGS_OPENMP   ?= $(CFLAGS_BASE) -fopenmp
LDLIBS          := -lm

SRC_DIR         := src
INC_DIR         := include
BIN_DIR         := bin
RESULTADOS_DIR  := resultados
GRAFICOS_DIR    := graficos
RELATORIO_DIR   := relatorio

AUXILIARES      := $(SRC_DIR)/gerador_dados.c $(SRC_DIR)/temporizador.c $(SRC_DIR)/metricas.c
CABECALHOS      := $(INC_DIR)/gerador_dados.h $(INC_DIR)/temporizador.h $(INC_DIR)/metricas.h

BIN_SEQUENCIAL  := $(BIN_DIR)/sequencial
BIN_PTHREAD     := $(BIN_DIR)/pthread
BIN_OPENMP      := $(BIN_DIR)/openmp

PYTHON          ?= python3

.PHONY: all clean limpar-resultados plataforma experimentos analisar \
        graficos relatorio tudo teste-rapido verificar-scripts ajuda

all: $(BIN_SEQUENCIAL) $(BIN_PTHREAD) $(BIN_OPENMP)

$(BIN_DIR):
	mkdir -p $(BIN_DIR)

$(BIN_SEQUENCIAL): $(SRC_DIR)/sequencial.c $(AUXILIARES) $(CABECALHOS) | $(BIN_DIR)
	$(CC) $(CFLAGS_SEQ) -o $@ $(SRC_DIR)/sequencial.c $(AUXILIARES) $(LDLIBS)

$(BIN_PTHREAD): $(SRC_DIR)/pthread.c $(AUXILIARES) $(CABECALHOS) | $(BIN_DIR)
	$(CC) $(CFLAGS_PTHREAD) -o $@ $(SRC_DIR)/pthread.c $(AUXILIARES) $(LDLIBS)

$(BIN_OPENMP): $(SRC_DIR)/openmp.c $(AUXILIARES) $(CABECALHOS) | $(BIN_DIR)
	$(CC) $(CFLAGS_OPENMP) -o $@ $(SRC_DIR)/openmp.c $(AUXILIARES) $(LDLIBS)

clean:
	rm -f $(BIN_SEQUENCIAL) $(BIN_PTHREAD) $(BIN_OPENMP)
	rm -rf scripts/__pycache__
	rm -f $(SRC_DIR)/*.o
	@echo "Binarios e arquivos temporarios removidos."
	@echo "Resultados e graficos foram preservados. Use 'make limpar-resultados' para remove-los."

limpar-resultados:
	rm -f $(RESULTADOS_DIR)/*.csv $(RESULTADOS_DIR)/*.json $(RESULTADOS_DIR)/*.txt
	rm -f $(GRAFICOS_DIR)/*.png
	@echo "CSVs, JSONs e graficos gerados foram removidos."

plataforma:
	mkdir -p $(RESULTADOS_DIR)
	bash scripts/coletar_plataforma.sh

experimentos: all plataforma
	mkdir -p $(RESULTADOS_DIR)
	$(PYTHON) scripts/executar_experimentos.py --sem-plataforma

analisar:
	$(PYTHON) scripts/analisar_resultados.py

graficos:
	mkdir -p $(GRAFICOS_DIR)
	$(PYTHON) scripts/gerar_graficos.py

relatorio:
	$(PYTHON) scripts/gerar_relatorio.py

tudo: experimentos analisar graficos relatorio
	@echo ""
	@echo "Fluxo completo concluido."
	@echo "Consulte resultados/, graficos/ e relatorio/relatorio.md."

teste-rapido: all
	@echo "Teste pontual de corretude (nao faz parte da campanha oficial):"
	./$(BIN_SEQUENCIAL) --linhas 13 --colunas 7 --threads 1 --seed 42 --imprimir
	./$(BIN_PTHREAD) --linhas 13 --colunas 7 --threads 4 --seed 42 --verbose --imprimir
	./$(BIN_OPENMP) --linhas 13 --colunas 7 --threads 4 --seed 42 --imprimir
	./$(BIN_SEQUENCIAL) --linhas 1000 --colunas 500 --threads 1 --seed 42 --referencia
	./$(BIN_SEQUENCIAL) --linhas 1000 --colunas 500 --threads 1 --seed 42
	./$(BIN_PTHREAD) --linhas 1000 --colunas 500 --threads 8 --seed 42
	./$(BIN_OPENMP) --linhas 1000 --colunas 500 --threads 8 --seed 42

verificar-scripts:
	$(PYTHON) -m py_compile scripts/executar_experimentos.py \
		scripts/analisar_resultados.py scripts/gerar_graficos.py \
		scripts/gerar_relatorio.py
	bash -n scripts/coletar_plataforma.sh
	@echo "Sintaxe dos scripts verificada."

ajuda:
	@echo "Alvos disponiveis:"
	@echo "  make                  - compila sequencial, pthread e openmp"
	@echo "  make clean            - remove binarios e temporarios"
	@echo "  make limpar-resultados - remove CSVs, JSONs e graficos gerados"
	@echo "  make plataforma       - coleta dados da maquina em resultados/plataforma.json"
	@echo "  make experimentos     - executa a campanha completa (10 repeticoes)"
	@echo "  make analisar         - calcula medias, desvio-padrao e speed-ups"
	@echo "  make graficos         - gera os graficos em graficos/"
	@echo "  make relatorio        - atualiza relatorio/relatorio.md com os resultados"
	@echo "  make tudo             - executa o fluxo completo"
	@echo "  make teste-rapido     - teste pontual de corretude"
	@echo "  make verificar-scripts - verifica a sintaxe dos scripts Python e shell"
