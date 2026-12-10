#!/usr/bin/env python3
"""Executa a campanha completa de experimentos da Questao 3.

Calculo de Metricas de Codigo por Modulo (multiplicacao matriz-vetor):
  resultado = A * v

O processamento pesado e sempre realizado pelos binarios em C. Este script
orquestra as execucoes, valida os resultados em relacao a referencia
sequencial e grava o CSV com os tempos individuais.

Campanha padrao:
  * dimensoes (linhas x colunas):
      200x100, 1000x500, 2500x1000, 5000x2000, 10000x2500, 15000x4000
  * K = 2, 4, 8, 16, 32 e 64 threads para Pthreads e OpenMP;
  * 10 execucoes medidas por configuracao;
  * 1 execucao de aquecimento por configuracao (nao contabilizada).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Iterable

RAIZ = Path(__file__).resolve().parent.parent
DIR_BIN = RAIZ / "bin"
DIR_RESULTADOS = RAIZ / "resultados"

DIMENSOES_PADRAO: list[tuple[int, int]] = [
    (200, 100),
    (1_000, 500),
    (2_500, 1_000),
    (5_000, 2_000),
    (10_000, 2_500),
    (15_000, 4_000),
]
THREADS_PADRAO = [2, 4, 8, 16, 32, 64]
REPETICOES_PADRAO = 10
AQUECIMENTO_PADRAO = 1
SEMENTE_PADRAO = 42
TOLERANCIA_VALIDACAO = 1e-9

COLUNAS_INDIVIDUAIS = [
    "dimensao",
    "linhas",
    "colunas",
    "elementos",
    "implementacao",
    "threads",
    "execucao",
    "tempo_segundos",
    "soma_complexidades",
    "assinatura",
    "validacao",
]


class FalhaExecucao(RuntimeError):
    """Erro ao executar ou interpretar a saida de um binario."""


def lista_inteiros(texto: str) -> list[int]:
    valores = []
    for parte in texto.split(","):
        parte = parte.strip()
        if not parte:
            continue
        valores.append(int(parte))
    return valores


def lista_dimensoes(texto: str) -> list[tuple[int, int]]:
    dimensoes: list[tuple[int, int]] = []
    for parte in texto.split(","):
        parte = parte.strip().lower()
        if not parte:
            continue
        if "x" not in parte:
            raise ValueError(f"dimensao invalida '{parte}'; use o formato LxC")
        linhas_str, colunas_str = parte.split("x", 1)
        linhas = int(linhas_str.strip())
        colunas = int(colunas_str.strip())
        dimensoes.append((linhas, colunas))
    return dimensoes


def valores_equivalentes(obtido: float, esperado: float, tolerancia: float = TOLERANCIA_VALIDACAO) -> bool:
    if not (math.isfinite(obtido) and math.isfinite(esperado)):
        return False
    limite = tolerancia * max(1.0, abs(esperado))
    return abs(obtido - esperado) <= limite


def executar_binario(
    binario: Path,
    linhas: int,
    colunas: int,
    threads: int,
    semente: int,
    *,
    referencia: bool = False,
    timeout: float | None = None,
) -> dict[str, object]:
    """Executa um binario e devolve os campos da linha de resultado."""
    if not binario.exists():
        raise FalhaExecucao(
            f"binario nao encontrado: {binario}. Execute 'make' antes dos experimentos."
        )
    if not binario.is_file():
        raise FalhaExecucao(f"caminho invalido para binario: {binario}")

    comando = [
        str(binario),
        "--linhas",
        str(linhas),
        "--colunas",
        str(colunas),
        "--threads",
        str(threads),
        "--seed",
        str(semente),
    ]
    if referencia:
        comando.append("--referencia")

    try:
        processo = subprocess.run(
            comando,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as erro:
        raise FalhaExecucao(
            f"tempo limite excedido ({timeout}s) ao executar {' '.join(comando)}"
        ) from erro
    except OSError as erro:
        raise FalhaExecucao(f"falha ao executar {binario}: {erro}") from erro

    if processo.returncode != 0:
        detalhe = (processo.stderr or processo.stdout).strip()
        raise FalhaExecucao(
            f"{binario.name} retornou codigo {processo.returncode}: {detalhe}"
        )

    marcador = "REFERENCIA|" if referencia else "RESULTADO|"
    linha = next(
        (item.strip() for item in processo.stdout.splitlines() if item.startswith(marcador)),
        None,
    )
    if linha is None:
        raise FalhaExecucao(
            f"saida inesperada de {binario.name}: {processo.stdout.strip()!r}"
        )

    campos = linha.split("|")

    if referencia:
        if len(campos) != 5:
            raise FalhaExecucao(f"linha de referencia malformada: {linha!r}")
        _, linhas_txt, colunas_txt, soma_txt, assinatura_txt = campos
        if int(linhas_txt) != linhas or int(colunas_txt) != colunas:
            raise FalhaExecucao(
                f"dimensoes divergentes na referencia: esperado {linhas}x{colunas}, "
                f"obtido {linhas_txt}x{colunas_txt}"
            )
        return {
            "linhas": int(linhas_txt),
            "colunas": int(colunas_txt),
            "soma_complexidades": float(soma_txt),
            "assinatura": float(assinatura_txt),
        }

    if len(campos) != 9:
        raise FalhaExecucao(f"linha de resultado malformada: {linha!r}")

    (
        _,
        implementacao,
        linhas_txt,
        colunas_txt,
        threads_txt,
        tempo_txt,
        soma_txt,
        assinatura_txt,
        validacao,
    ) = campos

    if int(linhas_txt) != linhas or int(colunas_txt) != colunas:
        raise FalhaExecucao(
            f"dimensoes divergentes: esperado {linhas}x{colunas}, "
            f"obtido {linhas_txt}x{colunas_txt}"
        )
    if int(threads_txt) != threads:
        raise FalhaExecucao(
            f"quantidade de threads divergente: esperado {threads}, obtido {threads_txt}"
        )

    return {
        "linhas": int(linhas_txt),
        "colunas": int(colunas_txt),
        "implementacao": implementacao,
        "threads": int(threads_txt),
        "tempo_segundos": float(tempo_txt),
        "soma_complexidades": float(soma_txt),
        "assinatura": float(assinatura_txt),
        "validacao": validacao.strip().upper(),
    }


def executar_configuracao(
    binario: Path,
    implementacao: str,
    linhas_dim: int,
    colunas_dim: int,
    threads: int,
    soma_esperada: float,
    assinatura_esperada: float,
    repeticoes: int,
    aquecimento: int,
    semente: int,
    timeout: float | None,
) -> tuple[list[dict[str, object]], int]:
    """Executa uma configuracao (warm-up + repeticoes medidas)."""
    registros: list[dict[str, object]] = []
    erros = 0
    dimensao_str = f"{linhas_dim}x{colunas_dim}"
    elementos = linhas_dim * colunas_dim

    for aquecimento_indice in range(aquecimento):
        try:
            executar_binario(
                binario, linhas_dim, colunas_dim, threads, semente, timeout=timeout
            )
        except FalhaExecucao as erro:
            print(
                f"  [aviso] aquecimento {aquecimento_indice + 1} falhou "
                f"({implementacao}, {dimensao_str}, K={threads}): {erro}",
                file=sys.stderr,
            )

    for execucao in range(1, repeticoes + 1):
        try:
            resultado = executar_binario(
                binario, linhas_dim, colunas_dim, threads, semente, timeout=timeout
            )
            if resultado["implementacao"] != implementacao:
                raise FalhaExecucao(
                    f"implementacao divergente: esperado {implementacao}, "
                    f"obtido {resultado['implementacao']}"
                )

            soma = float(resultado["soma_complexidades"])
            assinatura = float(resultado["assinatura"])
            tempo_segundos = float(resultado["tempo_segundos"])
            tempo_valido = math.isfinite(tempo_segundos) and tempo_segundos >= 0.0

            valido_binario = str(resultado["validacao"]).upper() == "OK"
            valido_soma = valores_equivalentes(soma, soma_esperada)
            valido_assinatura = valores_equivalentes(assinatura, assinatura_esperada)

            validacao = (
                "OK"
                if valido_binario and valido_soma and valido_assinatura and tempo_valido
                else "FALHA"
            )
            if validacao != "OK":
                erros += 1
                print(
                    f"  [ERRO] resultado incorreto em {implementacao}, "
                    f"{dimensao_str}, K={threads}, execucao {execucao}: "
                    f"soma={soma} (esp. {soma_esperada}), assinatura={assinatura} "
                    f"(esp. {assinatura_esperada}), bin={resultado['validacao']}",
                    file=sys.stderr,
                )

            registros.append(
                {
                    "dimensao": dimensao_str,
                    "linhas": linhas_dim,
                    "colunas": colunas_dim,
                    "elementos": elementos,
                    "implementacao": implementacao,
                    "threads": threads,
                    "execucao": execucao,
                    "tempo_segundos": tempo_segundos,
                    "soma_complexidades": soma,
                    "assinatura": assinatura,
                    "validacao": validacao,
                }
            )
        except FalhaExecucao as erro:
            erros += 1
            print(
                f"  [ERRO] falha de execucao em {implementacao}, "
                f"{dimensao_str}, K={threads}, execucao {execucao}: {erro}",
                file=sys.stderr,
            )
            registros.append(
                {
                    "dimensao": dimensao_str,
                    "linhas": linhas_dim,
                    "colunas": colunas_dim,
                    "elementos": elementos,
                    "implementacao": implementacao,
                    "threads": threads,
                    "execucao": execucao,
                    "tempo_segundos": "",
                    "soma_complexidades": "",
                    "assinatura": "",
                    "validacao": "ERRO",
                }
            )

    return registros, erros


def gravar_individuais(caminho: Path, linhas: Iterable[dict[str, object]]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS_INDIVIDUAIS)
        escritor.writeheader()
        for linha in linhas:
            escritor.writerow({coluna: linha.get(coluna, "") for coluna in COLUNAS_INDIVIDUAIS})


def gravar_parametros(
    caminho: Path,
    dimensoes: list[tuple[int, int]],
    threads: list[int],
    repeticoes: int,
    aquecimento: int,
    semente: int,
    inicio: dt.datetime,
    fim: dt.datetime,
) -> None:
    dados = {
        "problema": "Questao 3 - Calculo de Metricas de Codigo por Modulo",
        "inicio": inicio.isoformat(),
        "fim": fim.isoformat(),
        "dimensoes": [
            {"dimensao": f"{l}x{c}", "linhas": l, "colunas": c, "elementos": l * c}
            for l, c in dimensoes
        ],
        "threads": threads,
        "repeticoes_medidas": repeticoes,
        "execucoes_aquecimento": aquecimento,
        "semente": semente,
        "tolerancia_validacao": TOLERANCIA_VALIDACAO,
        "implementacoes": ["sequencial", "pthreads", "openmp"],
        "comando": " ".join([Path(sys.executable).name, *sys.argv]),
    }
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, indent=2, ensure_ascii=False)
        arquivo.write("\n")


def coletar_plataforma() -> None:
    script = RAIZ / "scripts" / "coletar_plataforma.sh"
    if not script.exists():
        print(
            "  [aviso] scripts/coletar_plataforma.sh nao encontrado; "
            "plataforma.json nao sera gerado agora.",
            file=sys.stderr,
        )
        return
    processo = subprocess.run(["bash", str(script)], capture_output=True, text=True, check=False)
    if processo.returncode != 0:
        print(
            "  [aviso] falha ao coletar a plataforma: "
            f"{(processo.stderr or processo.stdout).strip()}",
            file=sys.stderr,
        )
    else:
        print(processo.stdout.strip())


def principal() -> int:
    parser = argparse.ArgumentParser(
        description="Executa a campanha experimental de multiplicacao matriz-vetor (Questao 3)."
    )
    parser.add_argument(
        "--dimensoes",
        default=",".join(f"{l}x{c}" for l, c in DIMENSOES_PADRAO),
        help="lista de dimensoes LxC separada por virgulas (padrao: campanha oficial)",
    )
    parser.add_argument(
        "--threads",
        default=",".join(str(valor) for valor in THREADS_PADRAO),
        help="lista de K separada por virgulas (padrao: campanha oficial)",
    )
    parser.add_argument(
        "--repeticoes",
        type=int,
        default=REPETICOES_PADRAO,
        help=f"execucoes medidas por configuracao (padrao: {REPETICOES_PADRAO})",
    )
    parser.add_argument(
        "--aquecimento",
        type=int,
        default=AQUECIMENTO_PADRAO,
        help=f"execucoes de aquecimento por configuracao (padrao: {AQUECIMENTO_PADRAO})",
    )
    parser.add_argument(
        "--semente",
        type=int,
        default=SEMENTE_PADRAO,
        help=f"semente do gerador de dados (padrao: {SEMENTE_PADRAO})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        help="tempo limite por execucao em segundos; 0 desativa (padrao: 600)",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=DIR_RESULTADOS / "resultados_individuais.csv",
        help="caminho do CSV de resultados individuais",
    )
    parser.add_argument(
        "--sem-plataforma",
        action="store_true",
        help="nao executa a coleta de informacoes da plataforma",
    )
    argumentos = parser.parse_args()

    try:
        dimensoes = lista_dimensoes(argumentos.dimensoes)
    except ValueError as erro:
        parser.error(str(erro))

    threads = lista_inteiros(argumentos.threads)

    if not dimensoes or any(l <= 0 or c <= 0 for l, c in dimensoes):
        parser.error("todas as dimensoes devem ter linhas e colunas positivos")
    if not threads or any(valor <= 0 for valor in threads):
        parser.error("todos os valores de threads devem ser inteiros positivos")
    if argumentos.repeticoes <= 0:
        parser.error("--repeticoes deve ser positivo")
    if argumentos.aquecimento < 0:
        parser.error("--aquecimento nao pode ser negativo")
    if argumentos.timeout is not None and argumentos.timeout <= 0:
        argumentos.timeout = None

    binarios = {
        "sequencial": DIR_BIN / "sequencial",
        "pthreads": DIR_BIN / "pthread",
        "openmp": DIR_BIN / "openmp",
    }
    faltantes = [str(caminho) for caminho in binarios.values() if not caminho.exists()]
    if faltantes:
        print(
            "Binarios ausentes:\n  "
            + "\n  ".join(faltantes)
            + "\nExecute 'make' antes de iniciar os experimentos.",
            file=sys.stderr,
        )
        return 2

    if not argumentos.sem_plataforma:
        print("Coletando informacoes da plataforma...")
        coletar_plataforma()

    inicio = dt.datetime.now().astimezone()
    registros: list[dict[str, object]] = []
    total_erros = 0
    referencia_por_dim: dict[str, tuple[float, float]] = {}

    total_previsto = len(dimensoes) * (1 + 2 * len(threads)) * argumentos.repeticoes

    print()
    print("=" * 74)
    print("Inicio da campanha experimental - Questao 3 (Matriz x Vetor)")
    print(f"  dimensoes: {[f'{l}x{c}' for l, c in dimensoes]}")
    print(f"  threads:   {threads}")
    print(f"  repeticoes medidas: {argumentos.repeticoes}")
    print(f"  aquecimento: {argumentos.aquecimento}")
    print(f"  medicoes previstas: {total_previsto}")
    print(f"  semente: {argumentos.semente}")
    print("=" * 74)

    for linhas_dim, colunas_dim in dimensoes:
        dim_str = f"{linhas_dim}x{colunas_dim}"
        elementos = linhas_dim * colunas_dim
        print()
        print(f"[{dim_str}] obtendo referencia sequencial...")
        try:
            referencia = executar_binario(
                binarios["sequencial"],
                linhas_dim,
                colunas_dim,
                1,
                argumentos.semente,
                referencia=True,
                timeout=argumentos.timeout,
            )
            soma_esperada = float(referencia["soma_complexidades"])
            assinatura_esperada = float(referencia["assinatura"])
            referencia_por_dim[dim_str] = (soma_esperada, assinatura_esperada)
            print(f"  referencia: soma={soma_esperada:.6f} (fora da medicao)")
        except FalhaExecucao as erro:
            total_erros += 1
            print(f"  [ERRO] nao foi possivel obter a referencia: {erro}", file=sys.stderr)
            for implementacao in ("sequencial", "pthreads", "openmp"):
                valores_threads = [1] if implementacao == "sequencial" else threads
                for quantidade_threads in valores_threads:
                    for execucao in range(1, argumentos.repeticoes + 1):
                        registros.append(
                            {
                                "dimensao": dim_str,
                                "linhas": linhas_dim,
                                "colunas": colunas_dim,
                                "elementos": elementos,
                                "implementacao": implementacao,
                                "threads": quantidade_threads,
                                "execucao": execucao,
                                "tempo_segundos": "",
                                "soma_complexidades": "",
                                "assinatura": "",
                                "validacao": "ERRO",
                            }
                        )
            continue

        print(f"[{dim_str}] sequencial...")
        novas, erros = executar_configuracao(
            binarios["sequencial"],
            "sequencial",
            linhas_dim,
            colunas_dim,
            1,
            soma_esperada,
            assinatura_esperada,
            argumentos.repeticoes,
            argumentos.aquecimento,
            argumentos.semente,
            argumentos.timeout,
        )
        registros.extend(novas)
        total_erros += erros

        for implementacao in ("pthreads", "openmp"):
            for quantidade_threads in threads:
                print(f"[{dim_str}] {implementacao} com K = {quantidade_threads}...")
                novas, erros = executar_configuracao(
                    binarios[implementacao],
                    implementacao,
                    linhas_dim,
                    colunas_dim,
                    quantidade_threads,
                    soma_esperada,
                    assinatura_esperada,
                    argumentos.repeticoes,
                    argumentos.aquecimento,
                    argumentos.semente,
                    argumentos.timeout,
                )
                registros.extend(novas)
                total_erros += erros

    fim = dt.datetime.now().astimezone()

    gravar_individuais(argumentos.saida, registros)
    caminho_parametros = argumentos.saida.parent / "parametros_execucao.json"
    gravar_parametros(
        caminho_parametros,
        dimensoes,
        threads,
        argumentos.repeticoes,
        argumentos.aquecimento,
        argumentos.semente,
        inicio,
        fim,
    )

    print()
    print(f"Resultados individuais gravados em: {argumentos.saida}")
    print(f"Total de linhas registradas: {len(registros)}")

    if referencia_por_dim:
        print("Referencias sequenciais (soma total das complexidades por dimensao):")
        for dim_str, (soma_ref, _) in referencia_por_dim.items():
            print(f"  {dim_str:>14}: {soma_ref:.4f}")

    print()
    print("Calculando estatisticas (medias, desvios-padrao e speed-ups)...")
    comando_analise = [
        sys.executable,
        str(RAIZ / "scripts" / "analisar_resultados.py"),
        "--individuais",
        str(argumentos.saida),
    ]
    if argumentos.saida.resolve() != (
        DIR_RESULTADOS / "resultados_individuais.csv"
    ).resolve():
        base_saida = argumentos.saida.parent
        comando_analise.extend(
            [
                "--medias",
                str(base_saida / "resultados_medias.csv"),
                "--melhores",
                str(base_saida / "melhor_configuracao.csv"),
                "--overhead",
                str(base_saida / "configuracoes_overhead.csv"),
            ]
        )

    processo_analise = subprocess.run(comando_analise, check=False)
    if processo_analise.returncode != 0:
        print(
            "  [ERRO] a analise estatistica terminou com erro; "
            "verifique as mensagens acima.",
            file=sys.stderr,
        )

    print()
    if total_erros or processo_analise.returncode != 0:
        if total_erros:
            print(
                f"ATENCAO: {total_erros} execucao(oes) falharam ou produziram "
                "resultado incorreto. Consulte as mensagens de erro acima.",
                file=sys.stderr,
            )
        return 1

    print("Todas as execucoes foram validadas com sucesso.")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
