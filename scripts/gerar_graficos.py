#!/usr/bin/env python3
"""Gera os graficos do trabalho a partir dos CSVs reais (Questao 3).

Nenhum dado ficticio e utilizado. Se os CSVs ainda nao existirem, o
script informa que os experimentos precisam ser executados e encerra.

Saida: arquivos PNG em graficos/, com 300 DPI.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DIR_RESULTADOS = RAIZ / "resultados"
DIR_GRAFICOS = RAIZ / "graficos"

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

CORES = {
    "sequencial": "#1f4e79",
    "pthreads": "#c0392b",
    "openmp": "#1e8449",
}

NOMES_IMPLEMENTACOES = {
    "sequencial": "Sequencial",
    "pthreads": "Pthreads",
    "openmp": "OpenMP",
}


def formatar_dimensao(linhas: int, colunas: int) -> str:
    l_fmt = f"{int(linhas):,}".replace(",", ".")
    c_fmt = f"{int(colunas):,}".replace(",", ".")
    return f"{l_fmt}×{c_fmt}"


def configurar_estilo() -> None:
    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "legend.fontsize": 9,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "grid.linestyle": "--",
            "figure.autolayout": False,
        }
    )


def salvar(figura: plt.Figure, dir_saida: Path, nome: str) -> Path:
    dir_saida.mkdir(parents=True, exist_ok=True)
    caminho = dir_saida / nome
    figura.savefig(caminho, dpi=300, bbox_inches="tight")
    plt.close(figura)
    return caminho


def carregar_medias(caminho: Path) -> pd.DataFrame:
    if not caminho.exists():
        raise FileNotFoundError(
            f"arquivo nao encontrado: {caminho}\n"
            "Execute 'make experimentos' e 'make analisar' antes de gerar os graficos."
        )

    dados = pd.read_csv(caminho)
    faltantes = [coluna for coluna in COLUNAS_MEDIAS if coluna not in dados.columns]
    if faltantes:
        raise ValueError(
            f"o arquivo {caminho} nao possui as colunas: {', '.join(faltantes)}"
        )
    if dados.empty:
        raise ValueError(f"o arquivo {caminho} esta vazio")

    dados["implementacao"] = dados["implementacao"].astype(str).str.lower()
    for coluna in ("linhas", "colunas", "elementos", "threads"):
        dados[coluna] = pd.to_numeric(dados[coluna], errors="coerce")
    for coluna in ("tempo_medio", "desvio_padrao", "speedup"):
        dados[coluna] = pd.to_numeric(dados[coluna], errors="coerce")
    dados["validacao"] = dados["validacao"].astype(str).str.upper()

    dados = dados.dropna(subset=["linhas", "colunas", "elementos", "threads", "tempo_medio"])
    for coluna in ("linhas", "colunas", "elementos", "threads"):
        dados[coluna] = dados[coluna].astype(int)
    dados["dimensao"] = dados["linhas"].astype(str) + "x" + dados["colunas"].astype(str)
    return dados


def carregar_melhores(caminho: Path, medias: pd.DataFrame) -> pd.DataFrame:
    if caminho.exists():
        dados = pd.read_csv(caminho)
        if not dados.empty:
            return dados

    paralelos = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & (medias["validacao"] == "OK")
        & (medias["tempo_medio"] > 0)
    ]
    dimensoes = (
        medias[["dimensao", "linhas", "colunas", "elementos"]]
        .drop_duplicates()
        .sort_values(["elementos", "linhas", "colunas"], kind="stable")
    )
    registros = []
    for dim in dimensoes.itertuples():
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
                continue
            melhor = candidatos.loc[candidatos["tempo_medio"].idxmin()]
            registro[f"melhor_k_{implementacao}"] = int(melhor["threads"])
            registro[f"tempo_medio_{implementacao}"] = float(melhor["tempo_medio"])
            registro[f"speedup_{implementacao}"] = float(melhor["speedup"])
        registros.append(registro)
    return pd.DataFrame(registros)


def grafico_1(medias: pd.DataFrame, dir_saida: Path) -> Path | None:
    sequencial = medias[
        (medias["implementacao"] == "sequencial")
        & (medias["validacao"] == "OK")
        & (medias["tempo_medio"] > 0)
    ].sort_values(["elementos", "linhas", "colunas"])

    if sequencial.empty:
        print("  [aviso] grafico 1 ignorado: nao ha dados sequenciais validos.")
        return None

    figura, eixo = plt.subplots(figsize=(8.8, 5.5))
    eixo.plot(
        sequencial["elementos"],
        sequencial["tempo_medio"],
        marker="o",
        markersize=6,
        linewidth=2,
        color=CORES["sequencial"],
        label="Sequencial",
    )
    eixo.set_xscale("log")
    eixo.set_yscale("log")
    eixo.set_title(
        "Gráfico 1 - Tempo de execução sequencial por dimensão da matriz\n"
        "(escala log-log em função do total de elementos L × C)"
    )
    eixo.set_xlabel("Total de elementos da matriz L × C (escala logarítmica)")
    eixo.set_ylabel("Tempo médio de execução (s, escala logarítmica)")
    eixo.grid(True, which="both", alpha=0.25)
    eixo.legend()
    for linha in sequencial.itertuples():
        eixo.annotate(
            formatar_dimensao(int(linha.linhas), int(linha.colunas)),
            (linha.elementos, linha.tempo_medio),
            textcoords="offset points",
            xytext=(6, -12),
            fontsize=8,
        )
    return salvar(figura, dir_saida, "grafico1_tempo_sequencial.png")


def escolher_dimensao_paralela(
    paralelos: pd.DataFrame, dimensao_str: str | None
) -> tuple[int, int] | None:
    if dimensao_str is not None and "x" in dimensao_str.lower():
        l_txt, c_txt = dimensao_str.lower().split("x", 1)
        return int(l_txt.strip()), int(c_txt.strip())

    # Usa a maior dimensao medida (maior L*C), pois evidencia melhor o efeito das threads.
    ordenadas = paralelos.sort_values(["elementos", "linhas", "colunas"])
    ultima = ordenadas.iloc[-1]
    return int(ultima["linhas"]), int(ultima["colunas"])


def grafico_2(
    medias: pd.DataFrame, dir_saida: Path, dimensao_escolhida: str | None
) -> Path | None:
    paralelos = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & (medias["validacao"] == "OK")
    ]

    if paralelos.empty:
        print("  [aviso] grafico 2 ignorado: nao ha dados paralelos validos.")
        return None

    alvo = escolher_dimensao_paralela(paralelos, dimensao_escolhida)
    if alvo is None:
        return None
    linhas_dim, colunas_dim = alvo
    dim_label = formatar_dimensao(linhas_dim, colunas_dim)

    dados_d = paralelos[
        (paralelos["linhas"] == linhas_dim) & (paralelos["colunas"] == colunas_dim)
    ]
    if dados_d.empty:
        print(f"  [aviso] grafico 2 ignorado: nao ha dados para {linhas_dim}x{colunas_dim}.")
        return None

    figura, eixo = plt.subplots(figsize=(8.8, 5.5))

    for implementacao in ("pthreads", "openmp"):
        serie = dados_d[dados_d["implementacao"] == implementacao].sort_values("threads")
        if serie.empty:
            continue
        eixo.errorbar(
            serie["threads"],
            serie["tempo_medio"],
            yerr=serie["desvio_padrao"].fillna(0.0),
            marker="o" if implementacao == "pthreads" else "s",
            markersize=6,
            linewidth=2,
            capsize=4,
            color=CORES[implementacao],
            label=f"{NOMES_IMPLEMENTACOES[implementacao]} (± desvio-padrão)",
        )

    sequencial = medias[
        (medias["implementacao"] == "sequencial")
        & (medias["linhas"] == linhas_dim)
        & (medias["colunas"] == colunas_dim)
        & (medias["validacao"] == "OK")
    ]
    if not sequencial.empty:
        eixo.axhline(
            float(sequencial["tempo_medio"].iloc[0]),
            color=CORES["sequencial"],
            linestyle="--",
            linewidth=1.4,
            label="Sequencial (referência)",
        )

    valores_k = sorted(int(valor) for valor in dados_d["threads"].unique())
    eixo.set_xticks(valores_k)
    eixo.set_xticklabels([str(valor) for valor in valores_k])
    eixo.set_title(
        f"Gráfico 2 - Efeito da quantidade de threads no tempo paralelo ({dim_label})"
    )
    eixo.set_xlabel("Quantidade de threads K")
    eixo.set_ylabel("Tempo médio de execução (s)")
    eixo.legend()
    return salvar(figura, dir_saida, "grafico2_tempo_paralelo_threads.png")


def grafico_3(
    medias: pd.DataFrame, melhores: pd.DataFrame, dir_saida: Path
) -> Path | None:
    sequencial = medias[
        (medias["implementacao"] == "sequencial")
        & (medias["validacao"] == "OK")
    ].sort_values(["elementos", "linhas", "colunas"])

    if sequencial.empty:
        print("  [aviso] grafico 3 ignorado: nao ha dados sequenciais validos.")
        return None

    dimensoes = [
        (int(l.linhas), int(l.colunas))
        for l in sequencial[["linhas", "colunas"]].itertuples()
    ]
    posicoes = np.arange(len(dimensoes))

    figura, eixo = plt.subplots(figsize=(9.2, 5.5))
    eixo.plot(
        posicoes,
        [
            float(
                sequencial[
                    (sequencial["linhas"] == l) & (sequencial["colunas"] == c)
                ]["tempo_medio"].iloc[0]
            )
            for l, c in dimensoes
        ],
        marker="o",
        linewidth=2,
        color=CORES["sequencial"],
        label="Sequencial",
    )

    for implementacao in ("pthreads", "openmp"):
        coluna_tempo = f"tempo_medio_{implementacao}"
        if coluna_tempo not in melhores.columns:
            continue
        valores = []
        for l, c in dimensoes:
            linha = melhores[
                (melhores["linhas"] == l) & (melhores["colunas"] == c)
            ]
            if linha.empty or pd.isna(linha[coluna_tempo].iloc[0]):
                valores.append(np.nan)
            else:
                valores.append(float(linha[coluna_tempo].iloc[0]))
        if all(np.isnan(valor) for valor in valores):
            continue
        eixo.plot(
            posicoes,
            valores,
            marker="o" if implementacao == "pthreads" else "s",
            linewidth=2,
            color=CORES[implementacao],
            label=f"{NOMES_IMPLEMENTACOES[implementacao]} (melhor K por dimensão)",
        )

    eixo.set_yscale("log")
    eixo.set_xticks(posicoes)
    eixo.set_xticklabels([formatar_dimensao(l, c) for l, c in dimensoes], rotation=12)
    eixo.set_title(
        "Gráfico 3 - Comparação entre sequencial, Pthreads e OpenMP\n"
        "(melhor configuração de threads por dimensão; escala logarítmica no eixo Y)"
    )
    eixo.set_xlabel("Dimensão da matriz (linhas × colunas)")
    eixo.set_ylabel("Tempo médio de execução (s, escala logarítmica)")
    eixo.legend()
    return salvar(figura, dir_saida, "grafico3_comparacao_implementacoes.png")


def grafico_speedup(
    medias: pd.DataFrame, implementacao: str, numero: int, dir_saida: Path
) -> Path | None:
    dados = medias[
        (medias["implementacao"] == implementacao)
        & (medias["validacao"] == "OK")
        & medias["speedup"].notna()
    ]
    if dados.empty:
        print(
            f"  [aviso] grafico {numero} ignorado: nao ha speed-ups de {implementacao}."
        )
        return None

    figura, eixo = plt.subplots(figsize=(8.8, 5.5))
    dimensoes = (
        dados[["linhas", "colunas", "elementos"]]
        .drop_duplicates()
        .sort_values(["elementos", "linhas", "colunas"])
    )
    marcadores = ["o", "s", "^", "D", "v", "P", "*"]

    for indice, dim in enumerate(dimensoes.itertuples()):
        serie = dados[
            (dados["linhas"] == dim.linhas) & (dados["colunas"] == dim.colunas)
        ].sort_values("threads")
        eixo.plot(
            serie["threads"],
            serie["speedup"],
            marker=marcadores[indice % len(marcadores)],
            markersize=5,
            linewidth=1.8,
            label=formatar_dimensao(int(dim.linhas), int(dim.colunas)),
        )

    eixo.axhline(1.0, color="black", linestyle="--", linewidth=1.2, label="S = 1")
    valores_k = sorted(int(valor) for valor in dados["threads"].unique())
    eixo.set_xticks(valores_k)
    eixo.set_xticklabels([str(valor) for valor in valores_k])
    eixo.set_title(
        f"Gráfico {numero} - Speed-up {NOMES_IMPLEMENTACOES[implementacao]} "
        "por dimensão e quantidade de threads"
    )
    eixo.set_xlabel("Quantidade de threads K")
    eixo.set_ylabel("Speed-up (T sequencial / T paralelo)")
    eixo.legend(ncol=2)
    return salvar(figura, dir_saida, f"grafico{numero}_speedup_{implementacao}.png")


def grafico_6(melhores: pd.DataFrame, dir_saida: Path) -> Path | None:
    if melhores.empty:
        print("  [aviso] grafico 6 ignorado: nao ha melhores configuracoes.")
        return None

    ordenadas = melhores.sort_values(["elementos", "linhas", "colunas"])
    dimensoes = [(int(r.linhas), int(r.colunas)) for r in ordenadas.itertuples()]
    posicoes = np.arange(len(dimensoes))
    largura = 0.36

    valores_pthreads = []
    valores_openmp = []
    for l, c in dimensoes:
        linha = ordenadas[
            (ordenadas["linhas"] == l) & (ordenadas["colunas"] == c)
        ].iloc[0]
        valores_pthreads.append(
            float(linha["speedup_pthreads"])
            if "speedup_pthreads" in linha and pd.notna(linha["speedup_pthreads"])
            else np.nan
        )
        valores_openmp.append(
            float(linha["speedup_openmp"])
            if "speedup_openmp" in linha and pd.notna(linha["speedup_openmp"])
            else np.nan
        )

    if all(np.isnan(valor) for valor in valores_pthreads + valores_openmp):
        print("  [aviso] grafico 6 ignorado: nenhum speed-up valido.")
        return None

    figura, eixo = plt.subplots(figsize=(9.2, 5.5))
    barras_p = eixo.bar(
        posicoes - largura / 2,
        valores_pthreads,
        largura,
        color=CORES["pthreads"],
        label="Pthreads",
    )
    barras_o = eixo.bar(
        posicoes + largura / 2,
        valores_openmp,
        largura,
        color=CORES["openmp"],
        label="OpenMP",
    )

    eixo.axhline(1.0, color="black", linestyle="--", linewidth=1.2, label="S = 1")
    eixo.set_xticks(posicoes)
    eixo.set_xticklabels([formatar_dimensao(l, c) for l, c in dimensoes], rotation=12)
    eixo.set_title("Gráfico 6 - Comparação do melhor speed-up por dimensão da matriz")
    eixo.set_xlabel("Dimensão da matriz (linhas × colunas)")
    eixo.set_ylabel("Melhor speed-up (T sequencial / T paralelo)")

    for barras in (barras_p, barras_o):
        for barra in barras:
            altura = barra.get_height()
            if pd.notna(altura):
                eixo.annotate(
                    f"{altura:.2f}",
                    xy=(barra.get_x() + barra.get_width() / 2, altura),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                )

    eixo.legend()
    return salvar(figura, dir_saida, "grafico6_melhor_speedup.png")


def grafico_7(
    medias: pd.DataFrame, dir_saida: Path, dimensao_escolhida: str | None
) -> Path | None:
    paralelos = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & (medias["validacao"] == "OK")
        & medias["desvio_padrao"].notna()
    ]
    if paralelos.empty:
        print("  [aviso] grafico 7 ignorado: nao ha desvios-padrao validos.")
        return None

    alvo = escolher_dimensao_paralela(paralelos, dimensao_escolhida)
    if alvo is None:
        return None
    linhas_dim, colunas_dim = alvo
    dim_label = formatar_dimensao(linhas_dim, colunas_dim)

    dados_d = paralelos[
        (paralelos["linhas"] == linhas_dim) & (paralelos["colunas"] == colunas_dim)
    ]
    if dados_d.empty:
        return None

    valores_k = sorted(int(valor) for valor in dados_d["threads"].unique())
    posicoes = np.arange(len(valores_k))
    largura = 0.36

    desvios_p = []
    desvios_o = []
    for k in valores_k:
        p = dados_d[(dados_d["implementacao"] == "pthreads") & (dados_d["threads"] == k)]
        o = dados_d[(dados_d["implementacao"] == "openmp") & (dados_d["threads"] == k)]
        desvios_p.append(float(p["desvio_padrao"].iloc[0]) if not p.empty else np.nan)
        desvios_o.append(float(o["desvio_padrao"].iloc[0]) if not o.empty else np.nan)

    figura, eixo = plt.subplots(figsize=(8.8, 5.5))
    eixo.bar(
        posicoes - largura / 2,
        desvios_p,
        largura,
        color=CORES["pthreads"],
        label="Pthreads",
    )
    eixo.bar(
        posicoes + largura / 2,
        desvios_o,
        largura,
        color=CORES["openmp"],
        label="OpenMP",
    )

    sequencial = medias[
        (medias["implementacao"] == "sequencial")
        & (medias["linhas"] == linhas_dim)
        & (medias["colunas"] == colunas_dim)
        & (medias["validacao"] == "OK")
    ]
    if not sequencial.empty and pd.notna(sequencial["desvio_padrao"].iloc[0]):
        eixo.axhline(
            float(sequencial["desvio_padrao"].iloc[0]),
            color=CORES["sequencial"],
            linestyle="--",
            linewidth=1.4,
            label="Sequencial (desvio-padrão)",
        )

    eixo.set_xticks(posicoes)
    eixo.set_xticklabels([str(valor) for valor in valores_k])
    eixo.set_title(
        f"Gráfico 7 - Desvio-padrão amostral dos tempos de execução ({dim_label})"
    )
    eixo.set_xlabel("Quantidade de threads K")
    eixo.set_ylabel("Desvio-padrão amostral (s)")
    eixo.legend()
    return salvar(figura, dir_saida, "grafico7_desvio_padrao.png")


def principal() -> int:
    parser = argparse.ArgumentParser(
        description="Gera os graficos do trabalho a partir dos CSVs reais."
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
        "--saida-dir",
        type=Path,
        default=DIR_GRAFICOS,
        help="diretorio de destino dos arquivos PNG (padrao: graficos/)",
    )
    parser.add_argument(
        "--dimensao-grafico2",
        default=None,
        help="dimensao LxC usada nos graficos 2 e 7 (padrao: maior dimensao medida)",
    )
    argumentos = parser.parse_args()

    try:
        medias = carregar_medias(argumentos.medias)
        melhores = carregar_melhores(argumentos.melhores, medias)
    except (FileNotFoundError, ValueError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1

    configurar_estilo()
    gerados: list[Path] = []

    print("Gerando graficos a partir dos resultados reais...")
    for caminho in (
        grafico_1(medias, argumentos.saida_dir),
        grafico_2(medias, argumentos.saida_dir, argumentos.dimensao_grafico2),
        grafico_3(medias, melhores, argumentos.saida_dir),
        grafico_speedup(medias, "pthreads", 4, argumentos.saida_dir),
        grafico_speedup(medias, "openmp", 5, argumentos.saida_dir),
        grafico_6(melhores, argumentos.saida_dir),
        grafico_7(medias, argumentos.saida_dir, argumentos.dimensao_grafico2),
    ):
        if caminho is not None:
            gerados.append(caminho)
            print(f"  gerado: {caminho}")

    if not gerados:
        print("ERRO: nenhum grafico pode ser gerado.", file=sys.stderr)
        return 1

    print(f"Total de graficos gerados: {len(gerados)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
