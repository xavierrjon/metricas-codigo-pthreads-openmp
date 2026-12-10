/*
 * Questao 3 - Calculo de Metricas de Codigo por Modulo
 * Utilitarios compartilhados para leitura de parametros, validacao e impressao.
 *
 * Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
 */

#define _GNU_SOURCE

#include "metricas.h"
#include "gerador_dados.h"

#include <errno.h>
#include <getopt.h>
#include <limits.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int converter_long(const char *texto, long *destino)
{
    char *fim = NULL;
    long valor;

    if (texto == NULL || *texto == '\0') {
        return -1;
    }

    errno = 0;
    valor = strtol(texto, &fim, 10);

    if (errno != 0 || fim == texto || *fim != '\0') {
        return -1;
    }

    *destino = valor;
    return 0;
}

static int converter_ull(const char *texto, unsigned long long *destino)
{
    char *fim = NULL;
    unsigned long long valor;

    if (texto == NULL || *texto == '\0' || strchr(texto, '-') != NULL) {
        return -1;
    }

    errno = 0;
    valor = strtoull(texto, &fim, 10);

    if (errno != 0 || fim == texto || *fim != '\0') {
        return -1;
    }

    *destino = valor;
    return 0;
}

void imprimir_uso(const char *programa,
                  int exigir_threads,
                  int permitir_referencia,
                  int permitir_verbose)
{
    fprintf(stderr,
            "Uso: %s --linhas L --colunas C %s [--seed S]%s%s [--imprimir]\n"
            "\n"
            "  --linhas L     quantidade de modulos (obrigatorio, L >= 1)\n"
            "  --colunas C    quantidade de estruturas (obrigatorio, C >= 1)\n"
            "  --threads K    %s\n"
            "  --seed S       semente do gerador (padrao: %llu)\n",
            programa,
            exigir_threads ? "--threads K" : "[--threads 1]",
            permitir_referencia ? " [--referencia]" : "",
            permitir_verbose ? " [--verbose]" : "",
            exigir_threads ? "quantidade de threads (obrigatorio, K >= 1)"
                           : "aceito por compatibilidade; versao sequencial usa 1",
            (unsigned long long)SEMENTE_PADRAO);

    if (permitir_referencia) {
        fprintf(stderr,
                "  --referencia   calcula e imprime apenas a referencia sequencial\n");
    }
    if (permitir_verbose) {
        fprintf(stderr,
                "  --verbose      exibe os intervalos de linhas atribuidos as threads\n");
    }

    fprintf(stderr,
            "  --imprimir     imprime o vetor de complexidades na thread principal\n"
            "  --ajuda        mostra esta mensagem\n");
}

int analisar_argumentos(int argc, char **argv,
                        int exigir_threads,
                        int permitir_referencia,
                        int permitir_verbose,
                        ParametrosExecucao *destino,
                        int *mostrar_ajuda)
{
    long linhas_lidas = 0;
    long colunas_lidas = 0;
    long threads_lidas = exigir_threads ? 0 : 1;
    unsigned long long semente = SEMENTE_PADRAO;
    int modo_referencia = 0;
    int modo_verbose = 0;
    int imprimir_resultado = 0;
    int opcao;

    static struct option opcoes[] = {
        {"linhas", required_argument, NULL, 'l'},
        {"colunas", required_argument, NULL, 'c'},
        {"threads", required_argument, NULL, 'k'},
        {"seed", required_argument, NULL, 's'},
        {"referencia", no_argument, NULL, 'r'},
        {"verbose", no_argument, NULL, 'v'},
        {"imprimir", no_argument, NULL, 'p'},
        {"ajuda", no_argument, NULL, 'h'},
        {NULL, 0, NULL, 0}
    };

    *mostrar_ajuda = 0;
    optind = 1;

    while ((opcao = getopt_long(argc, argv, "l:c:k:s:rvph", opcoes, NULL)) != -1) {
        switch (opcao) {
        case 'l':
            if (converter_long(optarg, &linhas_lidas) != 0) {
                fprintf(stderr, "Valor invalido para --linhas: %s\n", optarg);
                return -1;
            }
            break;
        case 'c':
            if (converter_long(optarg, &colunas_lidas) != 0) {
                fprintf(stderr, "Valor invalido para --colunas: %s\n", optarg);
                return -1;
            }
            break;
        case 'k':
            if (converter_long(optarg, &threads_lidas) != 0) {
                fprintf(stderr, "Valor invalido para --threads: %s\n", optarg);
                return -1;
            }
            break;
        case 's':
            if (converter_ull(optarg, &semente) != 0) {
                fprintf(stderr, "Valor invalido para --seed: %s\n", optarg);
                return -1;
            }
            break;
        case 'r':
            if (!permitir_referencia) {
                fprintf(stderr, "Opcao --referencia nao suportada neste binario.\n");
                return -1;
            }
            modo_referencia = 1;
            break;
        case 'v':
            if (!permitir_verbose) {
                fprintf(stderr, "Opcao --verbose nao suportada neste binario.\n");
                return -1;
            }
            modo_verbose = 1;
            break;
        case 'p':
            imprimir_resultado = 1;
            break;
        case 'h':
            *mostrar_ajuda = 1;
            imprimir_uso(argv[0], exigir_threads, permitir_referencia, permitir_verbose);
            return 0;
        default:
            imprimir_uso(argv[0], exigir_threads, permitir_referencia, permitir_verbose);
            return -1;
        }
    }

    if (optind < argc) {
        fprintf(stderr, "Argumento nao reconhecido: %s\n", argv[optind]);
        imprimir_uso(argv[0], exigir_threads, permitir_referencia, permitir_verbose);
        return -1;
    }

    if (linhas_lidas <= 0 || colunas_lidas <= 0) {
        fprintf(stderr, "As dimensoes --linhas e --colunas devem ser inteiros positivos.\n");
        imprimir_uso(argv[0], exigir_threads, permitir_referencia, permitir_verbose);
        return -1;
    }

    if (threads_lidas <= 0) {
        fprintf(stderr, "O numero de threads deve ser um inteiro positivo.\n");
        imprimir_uso(argv[0], exigir_threads, permitir_referencia, permitir_verbose);
        return -1;
    }

    {
        const size_t linhas = (size_t)linhas_lidas;
        const size_t colunas = (size_t)colunas_lidas;

        if (linhas > SIZE_MAX / colunas || (linhas * colunas) > SIZE_MAX / sizeof(double)) {
            fprintf(stderr, "Dimensoes excedem o limite seguro de alocacao.\n");
            return -1;
        }

        destino->linhas = linhas;
        destino->colunas = colunas;
        destino->threads = (size_t)threads_lidas;
        destino->semente = semente;
        destino->modo_referencia = modo_referencia;
        destino->modo_verbose = modo_verbose;
        destino->imprimir_resultado = imprimir_resultado;
    }

    return 0;
}

void multiplicar_matriz_vetor_referencia(const double *A,
                                         const double *v,
                                         double *resultado,
                                         size_t linhas,
                                         size_t colunas)
{
    size_t i;

    for (i = 0; i < linhas; i++) {
        double soma = 0.0;
        const double *linha = &A[i * colunas];
        size_t j;

        for (j = 0; j < colunas; j++) {
            soma += linha[j] * v[j];
        }

        resultado[i] = soma;
    }
}

int validar_vetor_resultado(const double *obtido,
                            const double *referencia,
                            size_t linhas,
                            double *erro_maximo)
{
    double maior_erro = 0.0;
    int valido = 1;
    size_t i;

    for (i = 0; i < linhas; i++) {
        double esperado = referencia[i];
        double atual = obtido[i];
        double limite = TOLERANCIA_VALIDACAO * fmax(1.0, fabs(esperado));
        double diferenca;

        if (!isfinite(atual) || !isfinite(esperado)) {
            valido = 0;
            continue;
        }

        diferenca = fabs(atual - esperado);
        if (diferenca > maior_erro) {
            maior_erro = diferenca;
        }
        if (diferenca > limite) {
            valido = 0;
        }
    }

    if (erro_maximo != NULL) {
        *erro_maximo = maior_erro;
    }

    return valido;
}

void resumir_vetor_resultado(const double *resultado,
                             size_t linhas,
                             double *soma_total,
                             double *assinatura)
{
    double soma = 0.0;
    double soma_ponderada = 0.0;
    size_t i;

    for (i = 0; i < linhas; i++) {
        double valor = resultado[i];
        soma += valor;
        soma_ponderada += valor * (double)((i % 1000U) + 1U);
    }

    *soma_total = soma;
    *assinatura = soma_ponderada;
}

void imprimir_complexidades(const double *resultado, size_t linhas)
{
    size_t i;

    printf("\nCOMPLEXIDADE DOS MODULOS\n");
    for (i = 0; i < linhas; i++) {
        printf("Modulo %zu: %.2f\n", i + 1, resultado[i]);
    }
}
