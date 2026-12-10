#ifndef TEMPORIZADOR_H
#define TEMPORIZADOR_H

#include <stdint.h>

/*
 * Retorna o instante atual do relogio monotonico em nanossegundos.
 * Em caso de falha do clock_gettime, encerra o programa com erro.
 */
int64_t tempo_agora_ns(void);

/* Converte uma diferenca de tempo em nanossegundos para segundos. */
double ns_para_segundos(int64_t nanossegundos);

#endif /* TEMPORIZADOR_H */
