/*
 * Questao 3 - Calculo de Metricas de Codigo por Modulo
 * Modulo de medicao de tempo com clock_gettime(CLOCK_MONOTONIC).
 *
 * Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
 */

#define _GNU_SOURCE

#include "temporizador.h"

#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int64_t tempo_agora_ns(void)
{
    struct timespec instante;

    if (clock_gettime(CLOCK_MONOTONIC, &instante) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }

    return (int64_t)instante.tv_sec * 1000000000LL +
           (int64_t)instante.tv_nsec;
}

double ns_para_segundos(int64_t nanossegundos)
{
    return (double)nanossegundos / 1000000000.0;
}
