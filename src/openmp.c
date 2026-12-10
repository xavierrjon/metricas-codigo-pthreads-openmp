/*
 * Questao 3 - Calculo de Metricas de Codigo por Modulo
 * Implementacao paralela com OpenMP para multiplicacao matriz-vetor.
 *
 * Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
 *
 * Uso:
 *   ./bin/openmp --linhas L --colunas C --threads K [--seed S] [--imprimir]
 *
 * Utiliza #pragma omp parallel for com default(none), shared(...) e
 * schedule(static). Cada thread calcula linhas distintas e escreve em
 * posicoes exclusivas do vetor resultado, sem locks ou condicoes de corrida.
 */

#include <limits.h>
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>

#include "gerador_dados.h"
#include "metricas.h"
#include "temporizador.h"

int main(int argc, char **argv)
{
    ParametrosExecucao params;
    int mostrar_ajuda = 0;
    double *A = NULL;
    double *v = NULL;
    double *resultado = NULL;
    double *resultado_ref = NULL;

    if (analisar_argumentos(argc, argv, 1, 0, 0, &params, &mostrar_ajuda) != 0) {
        return EXIT_FAILURE;
    }
    if (mostrar_ajuda) {
        return EXIT_SUCCESS;
    }

    if (params.threads > (size_t)INT_MAX) {
        fprintf(stderr, "Numero de threads excede o limite suportado pelo OpenMP.\n");
        return EXIT_FAILURE;
    }

    A = gerar_matriz_metricas(params.linhas, params.colunas, params.semente);
    v = gerar_vetor_pesos(params.colunas, params.semente);
    resultado = malloc(params.linhas * sizeof(*resultado));
    resultado_ref = malloc(params.linhas * sizeof(*resultado_ref));

    if (A == NULL || v == NULL || resultado == NULL || resultado_ref == NULL) {
        fprintf(stderr, "Erro ao alocar memoria para matriz, vetor ou resultado.\n");
        free(A);
        free(v);
        free(resultado);
        free(resultado_ref);
        return EXIT_FAILURE;
    }

    // Fixa exatamente K threads fora da medicao, desabilitando ajuste dinamico.
    omp_set_dynamic(0);
    omp_set_num_threads((int)params.threads);

    {
        const size_t linhas = params.linhas;
        const size_t colunas = params.colunas;
        int64_t inicio_ns;
        int64_t fim_ns;
        double segundos;
        size_t i;

        // Medicao cobre a regiao paralela completa e sua barreira implicita.
        inicio_ns = tempo_agora_ns();

        #pragma omp parallel for default(none) \
            shared(A, v, resultado, linhas, colunas) schedule(static)
        for (i = 0; i < linhas; i++) {
            double soma = 0.0;
            const double *linha = &A[i * colunas];
            size_t j;

            for (j = 0; j < colunas; j++) {
                soma += linha[j] * v[j];
            }

            resultado[i] = soma;
        }

        fim_ns = tempo_agora_ns();
        segundos = ns_para_segundos(fim_ns - inicio_ns);

        // Validacao e impressao na thread principal, fora do intervalo medido.
        multiplicar_matriz_vetor_referencia(A, v, resultado_ref,
                                            linhas, colunas);
        {
            double erro_maximo = 0.0;
            int valido = validar_vetor_resultado(resultado, resultado_ref,
                                                 linhas, &erro_maximo);
            double soma_total = 0.0;
            double assinatura = 0.0;

            resumir_vetor_resultado(resultado, linhas,
                                    &soma_total, &assinatura);

            if (!valido) {
                fprintf(stderr,
                        "Divergencia na validacao OpenMP (erro max: %.3e).\n",
                        erro_maximo);
            }

            printf("RESULTADO|openmp|%zu|%zu|%zu|%.9f|%.17g|%.17g|%s\n",
                   linhas, colunas, params.threads,
                   segundos, soma_total, assinatura,
                   valido ? "OK" : "FALHA");
        }

        if (params.imprimir_resultado) {
            imprimir_complexidades(resultado, linhas);
        }
    }

    free(A);
    free(v);
    free(resultado);
    free(resultado_ref);
    return EXIT_SUCCESS;
}
