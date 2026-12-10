#ifndef GERADOR_DADOS_H
#define GERADOR_DADOS_H

#include <stddef.h>

/*
 * Semente fixa utilizada por padrao na geracao deterministica da matriz A
 * e do vetor de pesos v. A mesma semente e o mesmo algoritmo produzem
 * entradas identicas nas tres implementacoes.
 */
#define SEMENTE_PADRAO 42ULL

/*
 * Gera a matriz A (linhas x colunas) em armazenamento contiguo por linhas
 * (row-major). Cada elemento representa uma metrica de codigo por modulo e
 * tipo de estrutura.
 *
 * Retorna NULL em caso de dimensoes invalidas, overflow ou falha de alocacao.
 */
double *gerar_matriz_metricas(size_t linhas, size_t colunas,
                              unsigned long long semente);

/*
 * Gera o vetor de pesos v com "colunas" elementos, utilizando semente derivada
 * para ser independente da ordem de chamada em relacao a matriz A.
 *
 * Retorna NULL em caso de dimensao invalida, overflow ou falha de alocacao.
 */
double *gerar_vetor_pesos(size_t colunas, unsigned long long semente);

#endif /* GERADOR_DADOS_H */
