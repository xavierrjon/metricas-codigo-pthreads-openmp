/*
 * Questao 3 - Calculo de Metricas de Codigo por Modulo
 * Modulo de geracao deterministica da matriz de metricas e do vetor de pesos.
 *
 * Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
 */

#include "gerador_dados.h"

#include <stdint.h>
#include <stdlib.h>

// Gerador SplitMix64 com estado local: garante reprodutibilidade entre
// execucoes e independencia da implementacao de rand() da libc.
static unsigned long long proximo_aleatorio(unsigned long long *estado)
{
    unsigned long long z;

    *estado += 0x9E3779B97F4A7C15ULL;
    z = *estado;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

double *gerar_matriz_metricas(size_t linhas, size_t colunas,
                              unsigned long long semente)
{
    size_t total_elementos;
    double *matriz;
    unsigned long long estado = semente;
    size_t i;

    if (linhas == 0 || colunas == 0) {
        return NULL;
    }

    if (linhas > SIZE_MAX / colunas) {
        return NULL;
    }

    total_elementos = linhas * colunas;
    if (total_elementos > SIZE_MAX / sizeof(*matriz)) {
        return NULL;
    }

    matriz = malloc(total_elementos * sizeof(*matriz));
    if (matriz == NULL) {
        return NULL;
    }

    // Valores nao negativos em [0.0, 10.0] representando metricas estruturais.
    for (i = 0; i < total_elementos; i++) {
        matriz[i] = (double)(proximo_aleatorio(&estado) % 101ULL) / 10.0;
    }

    return matriz;
}

double *gerar_vetor_pesos(size_t colunas, unsigned long long semente)
{
    double *pesos;
    unsigned long long estado = semente ^ 0xA5A5A5A5A5A5A5A5ULL;
    size_t j;

    if (colunas == 0 || colunas > SIZE_MAX / sizeof(*pesos)) {
        return NULL;
    }

    pesos = malloc(colunas * sizeof(*pesos));
    if (pesos == NULL) {
        return NULL;
    }

    // Pesos positivos em [0.5, 5.0] associados a cada tipo de estrutura.
    for (j = 0; j < colunas; j++) {
        pesos[j] = 0.5 + (double)(proximo_aleatorio(&estado) % 46ULL) / 10.0;
    }

    return pesos;
}
