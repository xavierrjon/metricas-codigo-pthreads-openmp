/*
 * Questao 3 - Calculo de Metricas de Codigo por Modulo
 * Implementacao paralela com Pthreads para multiplicacao matriz-vetor.
 *
 * Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
 *
 * Uso:
 *   ./bin/pthread --linhas L --colunas C --threads K [--seed S] [--verbose] [--imprimir]
 *
 * Cada thread processa um subconjunto contiguo e disjunto de linhas da matriz A,
 * le o vetor de pesos v de forma compartilhada (somente leitura) e escreve em
 * posicoes exclusivas do vetor resultado, sem necessidade de locks ou mutexes.
 */

#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "gerador_dados.h"
#include "metricas.h"
#include "temporizador.h"

typedef struct {
    const double *A;
    const double *v;
    double *resultado;
    size_t colunas;
    size_t inicio;
    size_t fim;
} DadosThread;

static void *calcular_complexidade(void *arg)
{
    DadosThread *dados = (DadosThread *)arg;
    size_t i;

    for (i = dados->inicio; i < dados->fim; i++) {
        double soma = 0.0;
        const double *linha = &dados->A[i * dados->colunas];
        size_t j;

        for (j = 0; j < dados->colunas; j++) {
            soma += linha[j] * dados->v[j];
        }

        // Escrita exclusiva na posicao i: nao ha condicao de corrida.
        dados->resultado[i] = soma;
    }

    return NULL;
}

int main(int argc, char **argv)
{
    ParametrosExecucao params;
    int mostrar_ajuda = 0;
    double *A = NULL;
    double *v = NULL;
    double *resultado = NULL;
    double *resultado_ref = NULL;
    pthread_t *threads = NULL;
    DadosThread *dados = NULL;
    size_t i;

    if (analisar_argumentos(argc, argv, 1, 0, 1, &params, &mostrar_ajuda) != 0) {
        return EXIT_FAILURE;
    }
    if (mostrar_ajuda) {
        return EXIT_SUCCESS;
    }

    if (params.threads > SIZE_MAX / sizeof(*threads) ||
        params.threads > SIZE_MAX / sizeof(*dados)) {
        fprintf(stderr, "Quantidade de threads excede o limite de alocacao.\n");
        return EXIT_FAILURE;
    }

    A = gerar_matriz_metricas(params.linhas, params.colunas, params.semente);
    v = gerar_vetor_pesos(params.colunas, params.semente);
    resultado = malloc(params.linhas * sizeof(*resultado));
    resultado_ref = malloc(params.linhas * sizeof(*resultado_ref));
    threads = malloc(params.threads * sizeof(*threads));
    dados = malloc(params.threads * sizeof(*dados));

    if (A == NULL || v == NULL || resultado == NULL ||
        resultado_ref == NULL || threads == NULL || dados == NULL) {
        fprintf(stderr, "Erro ao alocar memoria para os dados ou threads.\n");
        free(A);
        free(v);
        free(resultado);
        free(resultado_ref);
        free(threads);
        free(dados);
        return EXIT_FAILURE;
    }

    // Divisao contigua balanceada: funciona mesmo quando linhas nao e divisivel por K.
    {
        size_t base = params.linhas / params.threads;
        size_t resto = params.linhas % params.threads;
        size_t offset = 0;

        for (i = 0; i < params.threads; i++) {
            size_t quantidade = base + (i < resto ? 1 : 0);

            dados[i].A = A;
            dados[i].v = v;
            dados[i].resultado = resultado;
            dados[i].colunas = params.colunas;
            dados[i].inicio = offset;
            dados[i].fim = offset + quantidade;
            offset += quantidade;
        }
    }

    {
        int64_t inicio_ns;
        int64_t fim_ns;
        double segundos;
        size_t criadas = 0;
        int falha = 0;

        // Medicao inclui criacao das threads, processamento e pthread_join.
        inicio_ns = tempo_agora_ns();

        for (i = 0; i < params.threads; i++) {
            int retorno = pthread_create(&threads[i], NULL,
                                         calcular_complexidade, &dados[i]);
            if (retorno != 0) {
                fprintf(stderr, "Erro ao criar thread %zu: %s\n",
                        i + 1, strerror(retorno));
                falha = 1;
                break;
            }
            criadas++;
        }

        if (falha) {
            size_t j;

            // Finaliza todas as threads ja criadas antes de liberar recursos.
            for (j = 0; j < criadas; j++) {
                pthread_join(threads[j], NULL);
            }

            free(A);
            free(v);
            free(resultado);
            free(resultado_ref);
            free(threads);
            free(dados);
            return EXIT_FAILURE;
        }

        for (i = 0; i < params.threads; i++) {
            int retorno = pthread_join(threads[i], NULL);
            if (retorno != 0) {
                fprintf(stderr, "Erro ao aguardar thread %zu: %s\n",
                        i + 1, strerror(retorno));
                falha = 1;
            }
        }

        if (falha) {
            free(A);
            free(v);
            free(resultado);
            free(resultado_ref);
            free(threads);
            free(dados);
            return EXIT_FAILURE;
        }

        fim_ns = tempo_agora_ns();
        segundos = ns_para_segundos(fim_ns - inicio_ns);

        if (params.modo_verbose) {
            for (i = 0; i < params.threads; i++) {
                fprintf(stderr, "Thread %zu: linhas [%zu, %zu)\n",
                        i + 1, dados[i].inicio, dados[i].fim);
            }
        }

        // Validacao e impressao na thread principal, fora do intervalo medido.
        multiplicar_matriz_vetor_referencia(A, v, resultado_ref,
                                            params.linhas, params.colunas);
        {
            double erro_maximo = 0.0;
            int valido = validar_vetor_resultado(resultado, resultado_ref,
                                                 params.linhas, &erro_maximo);
            double soma_total = 0.0;
            double assinatura = 0.0;

            resumir_vetor_resultado(resultado, params.linhas,
                                    &soma_total, &assinatura);

            if (!valido) {
                fprintf(stderr,
                        "Divergencia na validacao Pthreads (erro max: %.3e).\n",
                        erro_maximo);
            }

            printf("RESULTADO|pthreads|%zu|%zu|%zu|%.9f|%.17g|%.17g|%s\n",
                   params.linhas, params.colunas, params.threads,
                   segundos, soma_total, assinatura,
                   valido ? "OK" : "FALHA");
        }

        if (params.imprimir_resultado) {
            imprimir_complexidades(resultado, params.linhas);
        }
    }

    free(A);
    free(v);
    free(resultado);
    free(resultado_ref);
    free(threads);
    free(dados);
    return EXIT_SUCCESS;
}
