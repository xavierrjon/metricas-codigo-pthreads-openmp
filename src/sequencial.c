/*
 * Questao 3 - Calculo de Metricas de Codigo por Modulo
 * Implementacao sequencial de referencia para multiplicacao matriz-vetor.
 *
 * Autores: Johnny da Silva Xavier e Raissa Martins de Oliveira
 *
 * Uso:
 *   ./bin/sequencial --linhas L --colunas C [--threads 1] [--seed S] [--imprimir]
 *   ./bin/sequencial --linhas L --colunas C [--seed S] --referencia [--imprimir]
 */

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
    double soma_total = 0.0;
    double assinatura = 0.0;
    double segundos = 0.0;

    if (analisar_argumentos(argc, argv, 0, 1, 0, &params, &mostrar_ajuda) != 0) {
        return EXIT_FAILURE;
    }
    if (mostrar_ajuda) {
        return EXIT_SUCCESS;
    }

    A = gerar_matriz_metricas(params.linhas, params.colunas, params.semente);
    v = gerar_vetor_pesos(params.colunas, params.semente);
    resultado = malloc(params.linhas * sizeof(*resultado));

    if (A == NULL || v == NULL || resultado == NULL) {
        fprintf(stderr, "Erro ao alocar memoria para matriz, vetor ou resultado.\n");
        free(A);
        free(v);
        free(resultado);
        return EXIT_FAILURE;
    }

    if (params.modo_referencia) {
        multiplicar_matriz_vetor_referencia(A, v, resultado,
                                            params.linhas, params.colunas);
        resumir_vetor_resultado(resultado, params.linhas,
                                &soma_total, &assinatura);

        printf("REFERENCIA|%zu|%zu|%.17g|%.17g\n",
               params.linhas, params.colunas, soma_total, assinatura);

        if (params.imprimir_resultado) {
            imprimir_complexidades(resultado, params.linhas);
        }

        free(A);
        free(v);
        free(resultado);
        return EXIT_SUCCESS;
    }

    {
        const size_t linhas = params.linhas;
        const size_t colunas = params.colunas;
        int64_t inicio_ns;
        int64_t fim_ns;
        size_t i;

        // Medicao restrita a multiplicacao matriz-vetor (resultado = A * v).
        inicio_ns = tempo_agora_ns();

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
    }

    resumir_vetor_resultado(resultado, params.linhas, &soma_total, &assinatura);

    printf("RESULTADO|sequencial|%zu|%zu|1|%.9f|%.17g|%.17g|OK\n",
           params.linhas, params.colunas, segundos, soma_total, assinatura);

    if (params.imprimir_resultado) {
        imprimir_complexidades(resultado, params.linhas);
    }

    free(A);
    free(v);
    free(resultado);
    return EXIT_SUCCESS;
}
