#!/usr/bin/env python3
"""Calcula estatisticas a partir de resultados_individuais.csv (Questao 3).

Gera:
  * resultados/resultados_medias.csv
  * resultados/melhor_configuracao.csv
  * resultados/configuracoes_overhead.csv

O desvio-padrao utilizado e o amostral (ddof=1), calculado sobre as
repeticoes validas de cada configuracao. Nenhum valor e arredondado
antes dos calculos; a formatacao ocorre apenas na impressao e na geracao
do relatorio.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DIR_RESULTADOS = RAIZ / "resultados"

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

COLUNAS_MEDIAS = [
    "dimensao",
    "linhas",
    "colunas",
    "elementos",
    "implementacao",
    "threads",
    "tempo_medio",
    "desvio_padrao",
    "speedup",
    "soma_complexidades",
    "validacao",
]

COLUNAS_MELHORES = [
    "dimensao",
    "linhas",
    "colunas",
    "elementos",
    "melhor_k_pthreads",
    "tempo_medio_pthreads",
    "speedup_pthreads",
    "melhor_k_openmp",
    "tempo_medio_openmp",
    "speedup_openmp",
]

COLUNAS_OVERHEAD = [
    "dimensao",
    "linhas",
    "colunas",
    "elementos",
    "implementacao",
    "threads",
    "tempo_medio",
    "speedup",
    "validacao",
]


class DadosAusentes(RuntimeError):
    """Erro de dados ausentes ou invalidos."""


def carregar_individuais(caminho: Path) -> pd.DataFrame:
    if not caminho.exists():
        raise DadosAusentes(
            f"arquivo nao encontrado: {caminho}\n"
            "Execute 'make experimentos' antes de analisar os resultados."
        )

    dados = pd.read_csv(caminho)
    faltantes = [coluna for coluna in COLUNAS_INDIVIDUAIS if coluna not in dados.columns]
    if faltantes:
        raise DadosAusentes(
            f"o CSV nao possui as colunas obrigatorias: {', '.join(faltantes)}"
        )

    if dados.empty:
        raise DadosAusentes(f"o CSV esta vazio: {caminho}")

    dados["linhas"] = pd.to_numeric(dados["linhas"], errors="coerce")
    dados["colunas"] = pd.to_numeric(dados["colunas"], errors="coerce")
    dados["elementos"] = pd.to_numeric(dados["elementos"], errors="coerce")
    dados["threads"] = pd.to_numeric(dados["threads"], errors="coerce")
    dados["execucao"] = pd.to_numeric(dados["execucao"], errors="coerce")
    dados["tempo_segundos"] = pd.to_numeric(dados["tempo_segundos"], errors="coerce")
    dados["soma_complexidades"] = pd.to_numeric(dados["soma_complexidades"], errors="coerce")
    dados["assinatura"] = pd.to_numeric(dados["assinatura"], errors="coerce")
    dados["implementacao"] = dados["implementacao"].astype(str).str.strip().str.lower()
    dados["validacao"] = dados["validacao"].astype(str).str.strip().str.upper()

    dados = dados.dropna(subset=["linhas", "colunas", "threads", "execucao", "implementacao"])
    dados = dados[(dados["linhas"] > 0) & (dados["colunas"] > 0) & (dados["threads"] > 0)]
    dados["linhas"] = dados["linhas"].astype(int)
    dados["colunas"] = dados["colunas"].astype(int)
    dados["elementos"] = dados["linhas"] * dados["colunas"]
    dados["dimensao"] = dados["linhas"].astype(str) + "x" + dados["colunas"].astype(str)
    dados["threads"] = dados["threads"].astype(int)
    dados["execucao"] = dados["execucao"].astype(int)

    return dados


def calcular_medias(dados: pd.DataFrame) -> pd.DataFrame:
    registros: list[dict[str, object]] = []

    agrupado = dados.groupby(
        ["dimensao", "linhas", "colunas", "elementos", "implementacao", "threads"],
        sort=False,
    )

    for (dimensao, linhas, colunas, elementos, implementacao, threads), grupo in agrupado:
        validos = grupo[grupo["validacao"] == "OK"]
        tempos = validos["tempo_segundos"].dropna()
        tempos = tempos[np.isfinite(tempos) & (tempos >= 0.0)]

        if tempos.empty:
            continue

        tempo_medio = float(tempos.mean())
        desvio_padrao = float(tempos.std(ddof=1)) if len(tempos) > 1 else 0.0

        somas = validos["soma_complexidades"].dropna()
        somas = somas[np.isfinite(somas)]
        soma_media = float(somas.mean()) if not somas.empty else np.nan

        validacao = "OK" if len(validos) == len(grupo) and len(tempos) == len(grupo) else "FALHA"

        registros.append(
            {
                "dimensao": str(dimensao),
                "linhas": int(linhas),
                "colunas": int(colunas),
                "elementos": int(elementos),
                "implementacao": str(implementacao),
                "threads": int(threads),
                "tempo_medio": tempo_medio,
                "desvio_padrao": desvio_padrao,
                "speedup": np.nan,
                "soma_complexidades": soma_media,
                "validacao": validacao,
            }
        )

    if not registros:
        raise DadosAusentes(
            "nenhuma execucao valida foi encontrada. Verifique o campo 'validacao' "
            "do CSV de resultados individuais."
        )

    medias = pd.DataFrame(registros)

    sequenciais = medias[
        (medias["implementacao"] == "sequencial") & (medias["validacao"] == "OK")
    ]
    tempo_sequencial = {
        (int(linha.linhas), int(linha.colunas)): float(linha.tempo_medio)
        for linha in sequenciais.itertuples()
        if np.isfinite(linha.tempo_medio) and linha.tempo_medio > 0.0
    }

    for indice, linha in medias.iterrows():
        if linha["implementacao"] == "sequencial":
            medias.at[indice, "speedup"] = 1.0
            continue

        chave = (int(linha["linhas"]), int(linha["colunas"]))
        referencia = tempo_sequencial.get(chave)
        tempo_paralelo = float(linha["tempo_medio"])
        if (
            referencia is not None
            and np.isfinite(referencia)
            and referencia > 0.0
            and np.isfinite(tempo_paralelo)
            and tempo_paralelo > 0.0
        ):
            medias.at[indice, "speedup"] = referencia / tempo_paralelo
        else:
            medias.at[indice, "speedup"] = np.nan

    medias = medias[COLUNAS_MEDIAS]
    ordem_implementacao = {"sequencial": 0, "pthreads": 1, "openmp": 2}
    medias["_ordem"] = medias["implementacao"].map(ordem_implementacao).fillna(9)
    medias = medias.sort_values(
        ["elementos", "linhas", "colunas", "_ordem", "threads"], kind="stable"
    ).drop(columns="_ordem")
    medias = medias.reset_index(drop=True)

    return medias


def calcular_melhores(medias: pd.DataFrame) -> pd.DataFrame:
    paralelos = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & (medias["validacao"] == "OK")
        & medias["tempo_medio"].notna()
        & np.isfinite(medias["tempo_medio"])
        & (medias["tempo_medio"] > 0.0)
    ]

    dimensoes_unicas = (
        medias[["dimensao", "linhas", "colunas", "elementos"]]
        .drop_duplicates()
        .sort_values(["elementos", "linhas", "colunas"], kind="stable")
    )

    registros: list[dict[str, object]] = []

    for dim in dimensoes_unicas.itertuples():
        registro: dict[str, object] = {
            "dimensao": dim.dimensao,
            "linhas": int(dim.linhas),
            "colunas": int(dim.colunas),
            "elementos": int(dim.elementos),
        }

        for implementacao in ("pthreads", "openmp"):
            candidatos = paralelos[
                (paralelos["linhas"] == dim.linhas)
                & (paralelos["colunas"] == dim.colunas)
                & (paralelos["implementacao"] == implementacao)
            ]
            if candidatos.empty:
                registro[f"melhor_k_{implementacao}"] = ""
                registro[f"tempo_medio_{implementacao}"] = np.nan
                registro[f"speedup_{implementacao}"] = np.nan
                continue

            melhor = candidatos.loc[candidatos["tempo_medio"].idxmin()]
            registro[f"melhor_k_{implementacao}"] = int(melhor["threads"])
            registro[f"tempo_medio_{implementacao}"] = float(melhor["tempo_medio"])
            registro[f"speedup_{implementacao}"] = float(melhor["speedup"])

        registros.append(registro)

    return pd.DataFrame(registros, columns=COLUNAS_MELHORES)


def calcular_overhead(medias: pd.DataFrame) -> pd.DataFrame:
    """Lista as configuracoes paralelas com speed-up menor que 1."""
    dados = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & (medias["validacao"] == "OK")
        & medias["speedup"].notna()
        & np.isfinite(medias["speedup"])
        & (medias["speedup"] < 1.0)
    ].copy()
    return dados.sort_values(
        ["elementos", "linhas", "colunas", "implementacao", "threads"], kind="stable"
    )[COLUNAS_OVERHEAD]


def gravar_csv(caminho: Path, dados: pd.DataFrame) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    dados.to_csv(caminho, index=False, encoding="utf-8")


def imprimir_resumo(
    caminho_individuais: Path,
    medias: pd.DataFrame,
    melhores: pd.DataFrame,
) -> None:
    individuais = pd.read_csv(caminho_individuais)
    total = len(individuais)
    invalidas = int(
        (individuais["validacao"].astype(str).str.strip().str.upper() != "OK").sum()
    )
    validas = total - invalidas

    print()
    print("=" * 74)
    print("Resumo da analise estatistica")
    print("=" * 74)
    print(f"Execucoes registradas: {total}")
    print(f"Execucoes validas:     {validas}")
    print(f"Execucoes invalidas:   {invalidas}")

    if invalidas:
        print("ATENCAO: existem execucoes invalidas; elas foram excluidas dos calculos.")

    if not melhores.empty:
        print()
        print("Melhor configuracao por dimensao:")
        for linha in melhores.itertuples():
            k_p = linha.melhor_k_pthreads if pd.notna(linha.melhor_k_pthreads) and linha.melhor_k_pthreads != "" else "-"
            k_o = linha.melhor_k_openmp if pd.notna(linha.melhor_k_openmp) and linha.melhor_k_openmp != "" else "-"
            s_p = (
                f"{linha.speedup_pthreads:.3f}"
                if pd.notna(linha.speedup_pthreads)
                else "-"
            )
            s_o = (
                f"{linha.speedup_openmp:.3f}"
                if pd.notna(linha.speedup_openmp)
                else "-"
            )
            print(
                f"  {linha.dimensao:>13} | "
                f"Pthreads: K={k_p:>2}, speed-up={s_p:>7} | "
                f"OpenMP: K={k_o:>2}, speed-up={s_o:>7}"
            )

    paralelos = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & medias["speedup"].notna()
        & (medias["validacao"] == "OK")
    ]

    print()
    for implementacao in ("pthreads", "openmp"):
        dados_impl = paralelos[paralelos["implementacao"] == implementacao]
        if dados_impl.empty:
            print(f"{implementacao}: sem dados validos.")
            continue
        melhor = dados_impl.loc[dados_impl["speedup"].idxmax()]
        pior = dados_impl.loc[dados_impl["speedup"].idxmin()]
        overhead = int((dados_impl["speedup"] < 1.0).sum())
        print(
            f"{implementacao}: melhor speed-up = {melhor['speedup']:.3f} "
            f"({melhor['dimensao']}, K={int(melhor['threads'])}); "
            f"pior = {pior['speedup']:.3f} "
            f"({pior['dimensao']}, K={int(pior['threads'])}); "
            f"configuracoes com speed-up < 1: {overhead}"
        )

    print("=" * 74)


def analisar(
    caminho_individuais: Path,
    caminho_medias: Path,
    caminho_melhores: Path,
    caminho_overhead: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    dados = carregar_individuais(caminho_individuais)
    medias = calcular_medias(dados)
    melhores = calcular_melhores(medias)
    overhead = calcular_overhead(medias)

    gravar_csv(caminho_medias, medias)
    gravar_csv(caminho_melhores, melhores)

    print(f"Medias gravadas em: {caminho_medias}")
    print(f"Melhores configuracoes gravadas em: {caminho_melhores}")

    if caminho_overhead is not None:
        gravar_csv(caminho_overhead, overhead)
        print(f"Configuracoes com overhead gravadas em: {caminho_overhead}")

    imprimir_resumo(caminho_individuais, medias, melhores)

    return medias, melhores


def principal() -> int:
    parser = argparse.ArgumentParser(
        description="Calcula medias, desvios-padrao, speed-ups e melhores configuracoes."
    )
    parser.add_argument(
        "--individuais",
        type=Path,
        default=DIR_RESULTADOS / "resultados_individuais.csv",
    )
    parser.add_argument(
        "--medias",
        type=Path,
        default=DIR_RESULTADOS / "resultados_medias.csv",
    )
    parser.add_argument(
        "--melhores",
        type=Path,
        default=DIR_RESULTADOS / "melhor_configuracao.csv",
    )
    parser.add_argument(
        "--overhead",
        type=Path,
        default=DIR_RESULTADOS / "configuracoes_overhead.csv",
    )
    argumentos = parser.parse_args()

    try:
        analisar(
            argumentos.individuais,
            argumentos.medias,
            argumentos.melhores,
            argumentos.overhead,
        )
    except DadosAusentes as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1
    except pd.errors.EmptyDataError as erro:
        print(f"ERRO: CSV vazio ou invalido: {erro}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
