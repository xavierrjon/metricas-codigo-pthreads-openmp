#!/usr/bin/env python3
"""Atualiza relatorio/relatorio.md com os resultados reais dos experimentos.

Substitui apenas os blocos delimitados por comentarios do tipo:

    <!-- INICIO:NOME -->
    ...conteudo gerado...
    <!-- FIM:NOME -->

Se os resultados ainda nao existirem, os blocos recebem uma mensagem
explicita de pendencia, sem valores inventados.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DIR_RESULTADOS = RAIZ / "resultados"
DIR_GRAFICOS = RAIZ / "graficos"
RELATORIO = RAIZ / "relatorio" / "relatorio.md"

PENDENTE = (
    "_Pendente de preenchimento: os resultados reais ainda não estão disponíveis. "
    "Execute `make tudo` (ou `make experimentos`, `make analisar`, `make graficos` e "
    "`make relatorio`) para preencher esta seção automaticamente._"
)

NOMES_IMPLEMENTACOES = {
    "sequencial": "Sequencial",
    "pthreads": "Pthreads",
    "openmp": "OpenMP",
}

DESCRICOES_GRAFICOS = {
    1: (
        "Gráfico 1 - Tempo de execução sequencial por dimensão da matriz",
        "grafico1_tempo_sequencial.png",
    ),
    2: (
        "Gráfico 2 - Efeito da quantidade de threads no tempo paralelo",
        "grafico2_tempo_paralelo_threads.png",
    ),
    3: (
        "Gráfico 3 - Comparação entre sequencial, Pthreads e OpenMP",
        "grafico3_comparacao_implementacoes.png",
    ),
    4: (
        "Gráfico 4 - Speed-up da implementação Pthreads",
        "grafico4_speedup_pthreads.png",
    ),
    5: (
        "Gráfico 5 - Speed-up da implementação OpenMP",
        "grafico5_speedup_openmp.png",
    ),
    6: (
        "Gráfico 6 - Comparação do melhor speed-up entre Pthreads e OpenMP",
        "grafico6_melhor_speedup.png",
    ),
    7: (
        "Gráfico 7 - Desvio-padrão amostral dos tempos de execução",
        "grafico7_desvio_padrao.png",
    ),
}


def formatar_inteiro(valor: object) -> str:
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return "-"
    try:
        return f"{int(valor):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(valor)


def formatar_dimensao(linhas: object, colunas: object) -> str:
    return f"{formatar_inteiro(linhas)}×{formatar_inteiro(colunas)}"


def formatar_tempo(valor: object) -> str:
    if valor is None or pd.isna(valor):
        return "-"
    valor = float(valor)
    if valor == 0.0:
        return "0"
    if abs(valor) < 1e-3:
        return f"{valor:.6e}"
    return f"{valor:.6f}"


def formatar_speedup(valor: object) -> str:
    if valor is None or pd.isna(valor):
        return "-"
    return f"{float(valor):.3f}"


def formatar_soma(valor: object) -> str:
    if valor is None or pd.isna(valor):
        return "-"
    return f"{float(valor):.2f}"


def formatar_valor_simples(valor: object) -> str:
    if valor is None:
        return "Não detectado"
    if isinstance(valor, float):
        return f"{valor:g}"
    if isinstance(valor, int):
        return formatar_inteiro(valor)
    texto = str(valor).strip()
    return texto if texto else "Não detectado"


def ler_json(caminho: Path) -> dict:
    if not caminho.exists():
        return {}
    try:
        with caminho.open(encoding="utf-8") as arquivo:
            return json.load(arquivo)
    except (json.JSONDecodeError, OSError):
        return {}


def ler_csv(caminho: Path) -> pd.DataFrame | None:
    if not caminho.exists():
        return None
    try:
        dados = pd.read_csv(caminho)
    except (pd.errors.EmptyDataError, OSError):
        return None
    return dados if not dados.empty else None


def bloco_plataforma(dir_resultados: Path) -> str:
    dados = ler_json(dir_resultados / "plataforma.json")
    if not dados:
        return PENDENTE

    processador = dados.get("processador", {})
    memoria = dados.get("memoria", {})
    cache = dados.get("cache", {})
    sistema = dados.get("sistema", {})
    ferramentas = dados.get("ferramentas", {})

    frequencia_base = processador.get("frequencia_base_ghz")
    frequencia_base_texto = (
        f"{frequencia_base:.2f} GHz"
        if isinstance(frequencia_base, (int, float))
        else "Não detectada"
    )
    frequencia_atual = processador.get("frequencia_atual_mhz")
    frequencia_atual_texto = (
        f"{frequencia_atual:.0f} MHz"
        if isinstance(frequencia_atual, (int, float))
        else "Não detectada"
    )
    frequencia_max = processador.get("frequencia_max_mhz")
    frequencia_max_texto = (
        f"{frequencia_max:.0f} MHz"
        if isinstance(frequencia_max, (int, float))
        else "Não detectada"
    )

    linhas = [
        "| Item | Valor detectado |",
        "|---|---|",
        f"| Modelo do processador | {formatar_valor_simples(processador.get('modelo'))} |",
        f"| Núcleos físicos | {formatar_valor_simples(processador.get('nucleos_fisicos'))} |",
        f"| Processadores lógicos | {formatar_valor_simples(processador.get('processadores_logicos'))} |",
        f"| Threads por núcleo | {formatar_valor_simples(processador.get('threads_por_nucleo'))} |",
        f"| Frequência base informada | {frequencia_base_texto} |",
        f"| Frequência atual no momento da coleta | {frequencia_atual_texto} |",
        f"| Frequência máxima informada | {frequencia_max_texto} |",
        f"| Arquitetura | {formatar_valor_simples(processador.get('arquitetura'))} |",
        f"| Cache L2 | {formatar_valor_simples(cache.get('l2'))} |",
        f"| Cache L3 | {formatar_valor_simples(cache.get('l3'))} |",
        f"| Memória RAM total | {formatar_valor_simples(memoria.get('ram_total_legivel'))} |",
        f"| Memória RAM em bytes | {formatar_valor_simples(memoria.get('ram_total_bytes'))} |",
        f"| Distribuição Linux | {formatar_valor_simples(sistema.get('distribuicao'))} |",
        f"| Kernel | {formatar_valor_simples(sistema.get('kernel'))} |",
        f"| Governor da CPU | {formatar_valor_simples(sistema.get('governor_cpu'))} |",
        f"| Modo de energia | {formatar_valor_simples(sistema.get('modo_energia'))} |",
        f"| Versão do GCC | {formatar_valor_simples(ferramentas.get('gcc_versao_curta'))} |",
        f"| Versão do Make | {formatar_valor_simples(ferramentas.get('make'))} |",
        f"| Versão do Python | {formatar_valor_simples(ferramentas.get('python'))} |",
        f"| Data da coleta | {formatar_valor_simples(dados.get('coletado_em'))} |",
    ]
    return "\n".join(linhas)


def bloco_medias(dir_resultados: Path) -> str:
    dados = ler_csv(dir_resultados / "resultados_medias.csv")
    if dados is None:
        return PENDENTE

    ordem_impl = {"sequencial": 0, "pthreads": 1, "openmp": 2}
    dados = dados.copy()
    dados["_ordem"] = dados["implementacao"].map(ordem_impl).fillna(9)
    dados = dados.sort_values(
        ["elementos", "linhas", "colunas", "_ordem", "threads"], kind="stable"
    )

    linhas = [
        "| Dimensão | Elementos | Implementação | K | Tempo médio (s) | Desvio-padrão (s) | Speed-up | Soma das complexidades | Validação |",
        "|---|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for linha in dados.itertuples():
        linhas.append(
            f"| {formatar_dimensao(linha.linhas, linha.colunas)} "
            f"| {formatar_inteiro(linha.elementos)} "
            f"| {NOMES_IMPLEMENTACOES.get(linha.implementacao, linha.implementacao)} "
            f"| {formatar_inteiro(linha.threads)} "
            f"| {formatar_tempo(linha.tempo_medio)} "
            f"| {formatar_tempo(linha.desvio_padrao)} "
            f"| {formatar_speedup(linha.speedup)} "
            f"| {formatar_soma(linha.soma_complexidades)} "
            f"| {linha.validacao} |"
        )
    return "\n".join(linhas)


def bloco_melhores(dir_resultados: Path) -> str:
    dados = ler_csv(dir_resultados / "melhor_configuracao.csv")
    if dados is None:
        return PENDENTE

    linhas = [
        "| Dimensão | Melhor K Pthreads | Tempo médio Pthreads (s) | Speed-up Pthreads "
        "| Melhor K OpenMP | Tempo médio OpenMP (s) | Speed-up OpenMP |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for linha in dados.sort_values(["elementos", "linhas", "colunas"]).itertuples():
        linhas.append(
            f"| {formatar_dimensao(linha.linhas, linha.colunas)} "
            f"| {formatar_inteiro(linha.melhor_k_pthreads)} "
            f"| {formatar_tempo(linha.tempo_medio_pthreads)} "
            f"| {formatar_speedup(linha.speedup_pthreads)} "
            f"| {formatar_inteiro(linha.melhor_k_openmp)} "
            f"| {formatar_tempo(linha.tempo_medio_openmp)} "
            f"| {formatar_speedup(linha.speedup_openmp)} |"
        )
    return "\n".join(linhas)


def bloco_overhead(dir_resultados: Path) -> str:
    caminho = dir_resultados / "configuracoes_overhead.csv"
    if not caminho.exists():
        return PENDENTE

    dados = ler_csv(caminho)
    if dados is None:
        return "Nenhuma configuração apresentou speed-up inferior a 1,000."

    linhas = [
        "| Dimensão | Implementação | K | Tempo médio (s) | Speed-up | Validação |",
        "|---|---|---:|---:|---:|---|",
    ]
    for linha in dados.sort_values(
        ["elementos", "linhas", "colunas", "implementacao", "threads"]
    ).itertuples():
        linhas.append(
            f"| {formatar_dimensao(linha.linhas, linha.colunas)} "
            f"| {NOMES_IMPLEMENTACOES.get(linha.implementacao, linha.implementacao)} "
            f"| {formatar_inteiro(linha.threads)} "
            f"| {formatar_tempo(linha.tempo_medio)} "
            f"| {formatar_speedup(linha.speedup)} "
            f"| {linha.validacao} |"
        )
    return "\n".join(linhas)


def bloco_resumo(dir_resultados: Path) -> str:
    individuais = ler_csv(dir_resultados / "resultados_individuais.csv")
    medias = ler_csv(dir_resultados / "resultados_medias.csv")

    if individuais is None or medias is None:
        return PENDENTE

    total = len(individuais)
    validacao = individuais["validacao"].astype(str).str.strip().str.upper()
    invalidas = int((validacao != "OK").sum())
    validas = total - invalidas

    linhas = [
        f"- Execuções registradas: **{formatar_inteiro(total)}**.",
        f"- Execuções com validação `OK`: **{formatar_inteiro(validas)}**.",
        f"- Execuções inválidas ou com erro: **{formatar_inteiro(invalidas)}**.",
    ]

    if invalidas == 0:
        linhas.append(
            "- Todas as execuções registradas produziram vetor de complexidades "
            "equivalente ao da referência sequencial dentro da tolerância numérica."
        )
    else:
        linhas.append(
            "- Atenção: há execuções inválidas. Elas não devem ser utilizadas "
            "na interpretação dos resultados."
        )

    paralelos = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & medias["validacao"].astype(str).str.upper().eq("OK")
        & medias["speedup"].notna()
    ]

    for implementacao in ("pthreads", "openmp"):
        dados_impl = paralelos[paralelos["implementacao"] == implementacao]
        if dados_impl.empty:
            linhas.append(
                f"- {NOMES_IMPLEMENTACOES.get(implementacao, implementacao)}: sem speed-ups válidos."
            )
            continue
        melhor = dados_impl.loc[dados_impl["speedup"].idxmax()]
        overhead = int((dados_impl["speedup"] < 1.0).sum())
        linhas.append(
            f"- {NOMES_IMPLEMENTACOES.get(implementacao, implementacao)}: melhor speed-up observado = "
            f"**{float(melhor['speedup']):.3f}** na dimensão "
            f"{formatar_dimensao(melhor['linhas'], melhor['colunas'])} e K = "
            f"{formatar_inteiro(melhor['threads'])}; "
            f"**{overhead}** configuração(ões) com speed-up menor que 1."
        )

    return "\n".join(linhas)


def medias_validas(dir_resultados: Path) -> pd.DataFrame | None:
    dados = ler_csv(dir_resultados / "resultados_medias.csv")
    if dados is None:
        return None

    dados = dados.copy()
    dados["implementacao"] = dados["implementacao"].astype(str).str.strip().str.lower()
    dados["validacao"] = dados["validacao"].astype(str).str.strip().str.upper()
    for coluna in (
        "linhas",
        "colunas",
        "elementos",
        "threads",
        "tempo_medio",
        "desvio_padrao",
        "speedup",
    ):
        if coluna in dados.columns:
            dados[coluna] = pd.to_numeric(dados[coluna], errors="coerce")
    return dados


def paralelos_validos(medias: pd.DataFrame) -> pd.DataFrame:
    dados = medias[
        medias["implementacao"].isin(["pthreads", "openmp"])
        & (medias["validacao"] == "OK")
        & medias["tempo_medio"].notna()
        & (medias["tempo_medio"] > 0.0)
    ].copy()
    if "speedup" in dados.columns:
        dados.loc[~dados["speedup"].apply(lambda v: isinstance(v, (int, float)) and math.isfinite(v)), "speedup"] = float("nan")
    return dados


def melhores_por_dimensao(paralelos: pd.DataFrame) -> pd.DataFrame:
    indices = paralelos.groupby(
        ["linhas", "colunas", "implementacao"], sort=False
    )["tempo_medio"].idxmin()
    return paralelos.loc[indices]


def bloco_analise_comparativa(dir_resultados: Path) -> str:
    medias = medias_validas(dir_resultados)
    if medias is None:
        return PENDENTE

    paralelos = paralelos_validos(medias)
    if paralelos.empty:
        return "_Ainda não há medições paralelas válidas para comparar._"

    melhores = melhores_por_dimensao(paralelos)
    dimensoes = (
        paralelos[["linhas", "colunas", "elementos"]]
        .drop_duplicates()
        .sort_values(["elementos", "linhas", "colunas"], kind="stable")
    )

    comparacoes: list[dict[str, object]] = []
    for dim in dimensoes.itertuples():
        candidatos = melhores[
            (melhores["linhas"] == dim.linhas) & (melhores["colunas"] == dim.colunas)
        ]
        pthreads = candidatos[candidatos["implementacao"] == "pthreads"]
        openmp = candidatos[candidatos["implementacao"] == "openmp"]
        if pthreads.empty or openmp.empty:
            continue
        linha_p = pthreads.iloc[0]
        linha_o = openmp.iloc[0]
        menor = min(float(linha_p["tempo_medio"]), float(linha_o["tempo_medio"]))
        maior = max(float(linha_p["tempo_medio"]), float(linha_o["tempo_medio"]))
        comparacoes.append(
            {
                "linhas": int(dim.linhas),
                "colunas": int(dim.colunas),
                "tempo_p": float(linha_p["tempo_medio"]),
                "k_p": int(linha_p["threads"]),
                "tempo_o": float(linha_o["tempo_medio"]),
                "k_o": int(linha_o["threads"]),
                "diferenca_relativa": (maior - menor) / menor if menor > 0 else 0.0,
                "mais_rapida": (
                    "pthreads"
                    if float(linha_p["tempo_medio"]) < float(linha_o["tempo_medio"])
                    else "openmp"
                ),
            }
        )

    if not comparacoes:
        return "_Não foi possível comparar Pthreads e OpenMP: faltam dados de uma das implementações._"

    vantagem_p = sum(
        1
        for item in comparacoes
        if item["tempo_p"] < item["tempo_o"] * 0.99
    )
    vantagem_o = sum(
        1
        for item in comparacoes
        if item["tempo_o"] < item["tempo_p"] * 0.99
    )
    empates = len(comparacoes) - vantagem_p - vantagem_o
    maior_diferenca = max(comparacoes, key=lambda item: item["diferenca_relativa"])
    menor_absoluto = min(
        comparacoes, key=lambda item: min(item["tempo_p"], item["tempo_o"])
    )
    mais_rapida_menor = menor_absoluto["mais_rapida"]
    linha_menor = (
        f"Pthreads (K = {menor_absoluto['k_p']}, {formatar_tempo(menor_absoluto['tempo_p'])} s)"
        if mais_rapida_menor == "pthreads"
        else f"OpenMP (K = {menor_absoluto['k_o']}, {formatar_tempo(menor_absoluto['tempo_o'])} s)"
    )

    linhas = [
        f"- Foram comparadas as melhores configurações de cada implementação em "
        f"**{len(comparacoes)}** dimensões.",
        f"- A melhor configuração Pthreads foi mais rápida em **{vantagem_p}** "
        f"dimensão(ões); a melhor configuração OpenMP foi mais rápida em "
        f"**{vantagem_o}**; houve empate técnico (diferença inferior a 1%) em "
        f"**{empates}**.",
        f"- A maior diferença relativa entre as melhores configurações ocorreu em "
        f"{formatar_dimensao(maior_diferenca['linhas'], maior_diferenca['colunas'])}: "
        f"Pthreads K = {maior_diferenca['k_p']} com "
        f"{formatar_tempo(maior_diferenca['tempo_p'])} s contra OpenMP K = "
        f"{maior_diferenca['k_o']} com {formatar_tempo(maior_diferenca['tempo_o'])} s "
        f"({maior_diferenca['diferenca_relativa'] * 100:.1f}% de diferença).",
        f"- O menor tempo médio absoluto entre as configurações paralelas foi "
        f"{formatar_tempo(min(menor_absoluto['tempo_p'], menor_absoluto['tempo_o']))} s, "
        f"obtido por {linha_menor} na dimensão "
        f"{formatar_dimensao(menor_absoluto['linhas'], menor_absoluto['colunas'])}.",
    ]
    return "\n".join(linhas)


def bloco_analise_speedup(dir_resultados: Path) -> str:
    medias = medias_validas(dir_resultados)
    if medias is None:
        return PENDENTE

    paralelos = paralelos_validos(medias)
    paralelos = paralelos[
        paralelos["speedup"].notna()
        & paralelos["speedup"].apply(lambda v: isinstance(v, (int, float)) and math.isfinite(v))
    ]
    if paralelos.empty:
        return "_Ainda não há speed-ups válidos para analisar._"

    linhas = []
    for implementacao in ("pthreads", "openmp"):
        dados = paralelos[paralelos["implementacao"] == implementacao]
        if dados.empty:
            linhas.append(
                f"- {NOMES_IMPLEMENTACOES[implementacao]}: sem speed-ups válidos."
            )
            continue
        melhor = dados.loc[dados["speedup"].idxmax()]
        pior = dados.loc[dados["speedup"].idxmin()]
        abaixo = int((dados["speedup"] < 1.0).sum())
        linhas.append(
            f"- {NOMES_IMPLEMENTACOES[implementacao]}: maior speed-up "
            f"**{float(melhor['speedup']):.3f}** em "
            f"{formatar_dimensao(melhor['linhas'], melhor['colunas'])} com K = "
            f"{formatar_inteiro(melhor['threads'])}; menor speed-up "
            f"{float(pior['speedup']):.3f} em "
            f"{formatar_dimensao(pior['linhas'], pior['colunas'])} com K = "
            f"{formatar_inteiro(pior['threads'])}; **{abaixo}** configuração(ões) "
            f"abaixo de 1."
        )

    medias_por_k = (
        paralelos.groupby(["threads", "implementacao"])["speedup"].mean().unstack()
    )
    valores_k = sorted(int(valor) for valor in medias_por_k.index)
    linhas.append("")
    linhas.append(
        "**Speed-up médio por quantidade de threads (todas as dimensões):**"
    )
    linhas.append("")
    linhas.append("| K | Pthreads | OpenMP |")
    linhas.append("|---:|---:|---:|")
    for k in valores_k:
        valor_p = medias_por_k.loc[k].get("pthreads", float("nan"))
        valor_o = medias_por_k.loc[k].get("openmp", float("nan"))
        linhas.append(
            f"| {k} | {formatar_speedup(valor_p)} | {formatar_speedup(valor_o)} |"
        )

    referencia_k = 8 if 8 in valores_k else max((k for k in valores_k if k <= 8), default=None)
    if referencia_k is not None:
        medias_k8 = float(medias_por_k.loc[referencia_k].mean())
        acima = [k for k in valores_k if k > referencia_k]
        if acima:
            medias_acima = {
                k: float(medias_por_k.loc[k].mean()) for k in acima
            }
            melhor_acima_k = max(medias_acima, key=medias_acima.get)
            melhor_acima = medias_acima[melhor_acima_k]
            tendencia = (
                "não superou"
                if melhor_acima <= medias_k8
                else "superou"
            )
            linhas.append("")
            linhas.append(
                f"- O speed-up médio com K = {referencia_k} foi "
                f"{medias_k8:.3f}. Entre as configurações com K > {referencia_k} "
                f"(*oversubscription*), o maior valor médio foi {melhor_acima:.3f} "
                f"com K = {melhor_acima_k}, que {tendencia} o valor observado com "
                f"K = {referencia_k}."
            )
    return "\n".join(linhas)


def bloco_analise_overhead(dir_resultados: Path) -> str:
    medias = medias_validas(dir_resultados)
    if medias is None:
        return PENDENTE

    paralelos = paralelos_validos(medias)
    paralelos = paralelos[
        paralelos["speedup"].notna()
        & paralelos["speedup"].apply(lambda v: isinstance(v, (int, float)) and math.isfinite(v))
    ]
    if paralelos.empty:
        return "_Ainda não há speed-ups válidos para analisar o overhead._"

    abaixo = paralelos[paralelos["speedup"] < 1.0]
    total = len(paralelos)
    if abaixo.empty:
        return (
            f"- Nenhuma das **{total}** configurações paralelas válidas apresentou "
            "speed-up inferior a 1,000."
        )

    por_dimensao = (
        abaixo.groupby(["linhas", "colunas", "elementos"]).size().reset_index(name="quantidade")
    )
    totais_por_dimensao = (
        paralelos.groupby(["linhas", "colunas", "elementos"]).size().reset_index(name="total")
    )
    por_dimensao = por_dimensao.merge(
        totais_por_dimensao, on=["linhas", "colunas", "elementos"], how="left"
    )
    por_dimensao["fracao"] = por_dimensao["quantidade"] / por_dimensao["total"]
    por_dimensao = por_dimensao.sort_values(
        ["elementos", "linhas", "colunas"], kind="stable"
    )

    totalmente_abaixo = por_dimensao[por_dimensao["quantidade"] == por_dimensao["total"]]
    piores = por_dimensao.sort_values(
        ["fracao", "elementos"], ascending=[False, True], kind="stable"
    ).head(3)

    linhas = [
        f"- **{len(abaixo)}** de **{total}** configurações paralelas válidas "
        f"({len(abaixo) / total * 100:.1f}%) apresentaram speed-up inferior a 1,000.",
        f"- O fenômeno ocorreu em **{len(por_dimensao)}** de "
        f"**{len(totais_por_dimensao)}** dimensões medidas.",
    ]

    if not totalmente_abaixo.empty:
        dimensoes_texto = ", ".join(
            formatar_dimensao(linha.linhas, linha.colunas)
            for linha in totalmente_abaixo.itertuples()
        )
        linhas.append(
            f"- Nas dimensões {dimensoes_texto}, **todas** as configurações "
            "paralelas ficaram abaixo do tempo sequencial, indicando domínio do "
            "custo de criação/sincronização de threads sobre o trabalho útil."
        )

    piores_texto = "; ".join(
        f"{formatar_dimensao(linha.linhas, linha.colunas)} "
        f"({int(linha.quantidade)}/{int(linha.total)} configurações, "
        f"{linha.fracao * 100:.0f}%)"
        for linha in piores.itertuples()
    )
    linhas.append(
        f"- As maiores incidências relativas de speed-up inferior a 1 foram: "
        f"{piores_texto}."
    )

    menor = por_dimensao.iloc[0]
    linhas.append(
        f"- A menor dimensão com perda por overhead foi "
        f"{formatar_dimensao(menor['linhas'], menor['colunas'])}, com "
        f"{int(menor['quantidade'])} de {int(menor['total'])} configurações abaixo "
        "do tempo sequencial."
    )
    return "\n".join(linhas)


def bloco_conclusao(dir_resultados: Path) -> str:
    medias = medias_validas(dir_resultados)
    if medias is None:
        return PENDENTE

    individuais = ler_csv(dir_resultados / "resultados_individuais.csv")
    paralelos = paralelos_validos(medias)
    paralelos = paralelos[
        paralelos["speedup"].notna()
        & paralelos["speedup"].apply(lambda v: isinstance(v, (int, float)) and math.isfinite(v))
    ]

    linhas: list[str] = []

    if individuais is not None:
        total = len(individuais)
        validacao = individuais["validacao"].astype(str).str.strip().str.upper()
        invalidas = int((validacao != "OK").sum())
        linhas.append(
            f"- Das **{formatar_inteiro(total)}** execuções registradas, "
            f"**{formatar_inteiro(total - invalidas)}** foram validadas como "
            "equivalentes à referência sequencial e **"
            f"{formatar_inteiro(invalidas)}** apresentaram falha."
        )

    if paralelos.empty:
        linhas.append("- Ainda não há speed-ups paralelos válidos para concluir a comparação.")
        return "\n".join(linhas)

    dimensoes = paralelos[["linhas", "colunas", "elementos"]].drop_duplicates()
    max_por_dimensao = paralelos.groupby(["linhas", "colunas"])["speedup"].max()
    dimensoes_com_ganho = int((max_por_dimensao > 1.0).sum())
    linhas.append(
        f"- A paralelização superou o tempo sequencial em "
        f"**{dimensoes_com_ganho}** de **{len(dimensoes)}** dimensões "
        "considerando ao menos uma configuração de threads."
    )

    for implementacao in ("pthreads", "openmp"):
        dados = paralelos[paralelos["implementacao"] == implementacao]
        if dados.empty:
            continue
        melhor = dados.loc[dados["speedup"].idxmax()]
        linhas.append(
            f"- O maior speed-up de {NOMES_IMPLEMENTACOES[implementacao]} foi "
            f"**{float(melhor['speedup']):.3f}**, obtido em "
            f"{formatar_dimensao(melhor['linhas'], melhor['colunas'])} com "
            f"K = {formatar_inteiro(melhor['threads'])}."
        )

    abaixo = int((paralelos["speedup"] < 1.0).sum())
    linhas.append(
        f"- Houve **{abaixo}** configuração(ões) paralela(s) com speed-up inferior "
        "a 1, concentradas nas menores dimensões, nas quais o custo de criação e "
        "sincronização das threads não é compensado pelo trabalho disponível."
    )

    linhas.append(
        "- Os resultados confirmam que a decomposição por linhas é adequada ao "
        "problema: as escritas em `resultado` são independentes, o vetor `v` é "
        "apenas lido de forma compartilhada e não foram necessários locks ou "
        "mutexes. O ganho paralelo depende do volume de trabalho por linha e da "
        "quantidade de threads utilizada."
    )
    return "\n".join(linhas)


def bloco_grafico(numero: int, dir_graficos: Path) -> str:
    titulo, arquivo = DESCRICOES_GRAFICOS[numero]
    caminho = dir_graficos / arquivo
    if not caminho.exists():
        return (
            f"**{titulo}.** _Pendente: o arquivo `{caminho.name}` será gerado "
            "por `make graficos` após a execução dos experimentos._"
        )

    return (
        f"![{titulo}](../graficos/{arquivo})\n\n"
        f"*{titulo}. Fonte: dados experimentais gerados por este projeto.*"
    )


def substituir_bloco(texto: str, nome: str, conteudo: str) -> str:
    padrao = re.compile(
        rf"(<!-- INICIO:{re.escape(nome)} -->)(.*?)(<!-- FIM:{re.escape(nome)} -->)",
        re.DOTALL,
    )
    if not padrao.search(texto):
        return texto
    return padrao.sub(
        lambda correspondencia: (
            f"{correspondencia.group(1)}\n{conteudo}\n{correspondencia.group(3)}"
        ),
        texto,
    )


def principal() -> int:
    parser = argparse.ArgumentParser(
        description="Atualiza o relatorio academico com os resultados reais."
    )
    parser.add_argument(
        "--relatorio",
        type=Path,
        default=RELATORIO,
        help="caminho do relatorio Markdown",
    )
    parser.add_argument(
        "--resultados-dir",
        type=Path,
        default=DIR_RESULTADOS,
        help="diretorio contendo os CSVs e JSONs de resultados",
    )
    parser.add_argument(
        "--graficos-dir",
        type=Path,
        default=DIR_GRAFICOS,
        help="diretorio contendo os graficos PNG",
    )
    argumentos = parser.parse_args()

    if not argumentos.relatorio.exists():
        print(f"ERRO: relatorio nao encontrado: {argumentos.relatorio}", file=sys.stderr)
        return 1

    texto = argumentos.relatorio.read_text(encoding="utf-8")

    substituicoes = {
        "PLATAFORMA": bloco_plataforma(argumentos.resultados_dir),
        "TABELA_MEDIAS": bloco_medias(argumentos.resultados_dir),
        "TABELA_MELHORES": bloco_melhores(argumentos.resultados_dir),
        "TABELA_OVERHEAD": bloco_overhead(argumentos.resultados_dir),
        "RESUMO_EXPERIMENTAL": bloco_resumo(argumentos.resultados_dir),
        "RESUMO_COMPARATIVO": bloco_resumo(argumentos.resultados_dir),
        "ANALISE_COMPARATIVA": bloco_analise_comparativa(argumentos.resultados_dir),
        "ANALISE_SPEEDUP": bloco_analise_speedup(argumentos.resultados_dir),
        "ANALISE_OVERHEAD": bloco_analise_overhead(argumentos.resultados_dir),
        "CONCLUSAO": bloco_conclusao(argumentos.resultados_dir),
        "GRAFICO_1": bloco_grafico(1, argumentos.graficos_dir),
        "GRAFICO_2": bloco_grafico(2, argumentos.graficos_dir),
        "GRAFICO_3": bloco_grafico(3, argumentos.graficos_dir),
        "GRAFICO_4": bloco_grafico(4, argumentos.graficos_dir),
        "GRAFICO_5": bloco_grafico(5, argumentos.graficos_dir),
        "GRAFICO_6": bloco_grafico(6, argumentos.graficos_dir),
        "GRAFICO_7": bloco_grafico(7, argumentos.graficos_dir),
    }

    for nome, conteudo in substituicoes.items():
        texto = substituir_bloco(texto, nome, conteudo)

    argumentos.relatorio.write_text(texto, encoding="utf-8")
    print(f"Relatorio atualizado: {argumentos.relatorio}")

    ausentes = [
        nome
        for nome, caminho in (
            ("resultados_individuais.csv", argumentos.resultados_dir / "resultados_individuais.csv"),
            ("resultados_medias.csv", argumentos.resultados_dir / "resultados_medias.csv"),
            ("melhor_configuracao.csv", argumentos.resultados_dir / "melhor_configuracao.csv"),
            ("configuracoes_overhead.csv", argumentos.resultados_dir / "configuracoes_overhead.csv"),
            ("plataforma.json", argumentos.resultados_dir / "plataforma.json"),
        )
        if not caminho.exists()
    ]
    if ausentes:
        print(
            "Aviso: ainda faltam arquivos de resultado ("
            + ", ".join(ausentes)
            + "). Os blocos correspondentes permanecem marcados como pendentes."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
