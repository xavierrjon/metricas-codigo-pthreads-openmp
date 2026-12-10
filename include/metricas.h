#ifndef METRICAS_H
#define METRICAS_H

#include <stddef.h>

/*
 * Tolerancia relativa/absoluta utilizada para validar vetores em ponto
 * flutuante (double) produzidos pelas versoes paralelas em relacao a
 * referencia sequencial.
 */
#define TOLERANCIA_VALIDACAO 1e-9

typedef struct {
    size_t linhas;
    size_t colunas;
    size_t threads;
    unsigned long long semente;
    int modo_referencia;
    int modo_verbose;
    int imprimir_resultado;
} ParametrosExecucao;

/*
 * Analisa os argumentos de linha de comando e valida dimensoes, threads e
 * prevencao de overflow para a matriz linhas x colunas.
 * Retorna 0 em sucesso e -1 em caso de parametros invalidos.
 */
int analisar_argumentos(int argc, char **argv,
                        int exigir_threads,
                        int permitir_referencia,
                        int permitir_verbose,
                        ParametrosExecucao *destino,
                        int *mostrar_ajuda);

/* Imprime a mensagem de ajuda padrao do programa. */
void imprimir_uso(const char *programa,
                  int exigir_threads,
                  int permitir_referencia,
                  int permitir_verbose);

/*
 * Calcula sequencialmente resultado = A * v para validar a corretude das
 * implementacoes paralelas fora do intervalo cronometrado.
 */
void multiplicar_matriz_vetor_referencia(const double *A,
                                         const double *v,
                                         double *resultado,
                                         size_t linhas,
                                         size_t colunas);

/*
 * Compara todos os elementos de "obtido" com "referencia" usando
 * TOLERANCIA_VALIDACAO. Retorna 1 se todos forem validos e equivalentes,
 * ou 0 caso contrario.
 */
int validar_vetor_resultado(const double *obtido,
                            const double *referencia,
                            size_t linhas,
                            double *erro_maximo);

/*
 * Calcula a soma total das complexidades e uma assinatura ponderada do vetor
 * para verificacao cruzada entre processos independentes.
 */
void resumir_vetor_resultado(const double *resultado,
                             size_t linhas,
                             double *soma_total,
                             double *assinatura);

/* Imprime o vetor de complexidades na thread principal. */
void imprimir_complexidades(const double *resultado, size_t linhas);

#endif /* METRICAS_H */
