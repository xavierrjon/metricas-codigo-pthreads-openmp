#!/usr/bin/env bash
#
# Coleta informacoes da plataforma experimental e grava um JSON.
#
# Uso:
#   bash scripts/coletar_plataforma.sh [arquivo_saida]
#
# O arquivo padrao e resultados/plataforma.json. Nenhum valor e fixado
# no codigo: tudo o que puder ser detectado e lido do sistema operacional.

set -euo pipefail

# Garante nomes de campo e formatos estaveis independentemente do locale.
export LC_ALL=C
export LANG=C

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DESTINO="${1:-${RAIZ}/resultados/plataforma.json}"
mkdir -p "$(dirname "${DESTINO}")"

modelo_cpu="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*Model name:[[:space:]]*//p' | head -n1 || true)"
if [ -z "$modelo_cpu" ]; then
    modelo_cpu="$(awk -F: '/^model name/{gsub(/^[ \t]+|[ \t]+$/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)"
fi

nucleos_fisicos="$(lscpu -p=CORE,SOCKET 2>/dev/null | awk -F, '!/^#/ {print $1","$2}' | sort -u | wc -l | tr -d ' ' || true)"
if [ "${nucleos_fisicos:-0}" -le 0 ]; then
    nucleos_fisicos=""
fi

processadores_logicos="$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || true)"

threads_por_nucleo="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*Thread(s) per core:[[:space:]]*//p' | head -n1 || true)"
soquetes="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*Socket(s):[[:space:]]*//p' | head -n1 || true)"
nucleos_por_soquete="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*Core(s) per socket:[[:space:]]*//p' | head -n1 || true)"
arquitetura="$(uname -m 2>/dev/null || true)"
cache_l3="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*L3\( cache\)\?:[[:space:]]*//p' | head -n1 || true)"
cache_l2="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*L2\( cache\)\?:[[:space:]]*//p' | head -n1 || true)"

frequencia_max_mhz="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*CPU max MHz:[[:space:]]*//p' | head -n1 || true)"
frequencia_min_mhz="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*CPU min MHz:[[:space:]]*//p' | head -n1 || true)"
frequencia_atual_mhz="$(lscpu 2>/dev/null | sed -n 's/^[[:space:]]*CPU MHz:[[:space:]]*//p' | head -n1 || true)"
if [ -z "$frequencia_atual_mhz" ] && [ -r /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq ]; then
    frequencia_atual_mhz="$(awk '{printf "%.3f", $1 / 1000.0}' /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq 2>/dev/null || true)"
fi
if [ -z "$frequencia_atual_mhz" ]; then
    frequencia_atual_mhz="$(awk -F: '/^cpu MHz/{gsub(/^[ \t]+|[ \t]+$/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)"
fi

frequencia_base_ghz=""
if printf '%s' "$modelo_cpu" | grep -Eq '@[[:space:]]*[0-9]+([.,][0-9]+)?[[:space:]]*GHz'; then
    frequencia_base_ghz="$(printf '%s' "$modelo_cpu" | sed -n 's/.*@[[:space:]]*\([0-9][0-9]*\([.,][0-9][0-9]*\)\?\)[[:space:]]*GHz.*/\1/p' | tr ',' '.')"
fi

ram_bytes="$(free -b 2>/dev/null | awk '/^Mem:/{print $2; exit}' || true)"
ram_total="$(free -h 2>/dev/null | awk '/^Mem:/{print $2; exit}' || true)"

distribuicao=""
versao_distribuicao=""
if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    distribuicao="$(. /etc/os-release && printf '%s' "${PRETTY_NAME:-}")"
    versao_distribuicao="$(. /etc/os-release && printf '%s' "${VERSION_ID:-}")"
fi

kernel="$(uname -r 2>/dev/null || true)"
kernel_completo="$(uname -srm 2>/dev/null || true)"

gcc_versao=""
gcc_versao_curta=""
if command -v gcc >/dev/null 2>&1; then
    gcc_versao="$(gcc --version 2>/dev/null | head -n1 || true)"
    gcc_versao_curta="$(gcc -dumpfullversion 2>/dev/null || gcc -dumpversion 2>/dev/null || true)"
fi

make_versao="$(make --version 2>/dev/null | head -n1 || true)"
python_versao="$(python3 --version 2>/dev/null | head -n1 || true)"

governor=""
if [ -r /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor ]; then
    governor="$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || true)"
fi

modo_energia=""
if command -v powerprofilesctl >/dev/null 2>&1; then
    modo_energia="$(powerprofilesctl get 2>/dev/null || true)"
fi
if [ -z "$modo_energia" ] && command -v tuned-adm >/dev/null 2>&1; then
    modo_energia="$(tuned-adm active 2>/dev/null | sed -n 's/^Current active profile:[[:space:]]*//p' | head -n1 || true)"
fi
if [ -z "$modo_energia" ] && [ -r /sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference ]; then
    modo_energia="$(cat /sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference 2>/dev/null || true)"
fi

export MODELO_CPU="$modelo_cpu"
export NUCLEOS_FISICOS="$nucleos_fisicos"
export PROCESSADORES_LOGICOS="$processadores_logicos"
export THREADS_POR_NUCLEO="$threads_por_nucleo"
export SOQUETES="$soquetes"
export NUCLEOS_POR_SOQUETE="$nucleos_por_soquete"
export ARQUITETURA="$arquitetura"
export CACHE_L3="$cache_l3"
export CACHE_L2="$cache_l2"
export FREQUENCIA_BASE_GHZ="$frequencia_base_ghz"
export FREQUENCIA_ATUAL_MHZ="$frequencia_atual_mhz"
export FREQUENCIA_MAX_MHZ="$frequencia_max_mhz"
export FREQUENCIA_MIN_MHZ="$frequencia_min_mhz"
export RAM_BYTES="$ram_bytes"
export RAM_TOTAL="$ram_total"
export DISTRIBUICAO="$distribuicao"
export VERSAO_DISTRIBUICAO="$versao_distribuicao"
export KERNEL="$kernel"
export KERNEL_COMPLETO="$kernel_completo"
export GCC_VERSAO="$gcc_versao"
export GCC_VERSAO_CURTA="$gcc_versao_curta"
export MAKE_VERSAO="$make_versao"
export PYTHON_VERSAO="$python_versao"
export GOVERNOR="$governor"
export MODO_ENERGIA="$modo_energia"

python3 - "$DESTINO" <<'PY'
import datetime
import json
import os
import sys


def texto(nome):
    valor = os.environ.get(nome, "").strip()
    return valor if valor else None


def inteiro(nome):
    valor = texto(nome)
    if valor is None:
        return None
    try:
        return int(valor)
    except ValueError:
        return None


def real(nome):
    valor = texto(nome)
    if valor is None:
        return None
    try:
        return float(valor.replace(",", "."))
    except ValueError:
        return None


dados = {
    "coletado_em": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "processador": {
        "modelo": texto("MODELO_CPU"),
        "nucleos_fisicos": inteiro("NUCLEOS_FISICOS"),
        "processadores_logicos": inteiro("PROCESSADORES_LOGICOS"),
        "threads_por_nucleo": inteiro("THREADS_POR_NUCLEO"),
        "soquetes": inteiro("SOQUETES"),
        "nucleos_por_soquete": inteiro("NUCLEOS_POR_SOQUETE"),
        "arquitetura": texto("ARQUITETURA"),
        "frequencia_base_ghz": real("FREQUENCIA_BASE_GHZ"),
        "frequencia_atual_mhz": real("FREQUENCIA_ATUAL_MHZ"),
        "frequencia_max_mhz": real("FREQUENCIA_MAX_MHZ"),
        "frequencia_min_mhz": real("FREQUENCIA_MIN_MHZ"),
    },
    "memoria": {
        "ram_total_bytes": inteiro("RAM_BYTES"),
        "ram_total_legivel": texto("RAM_TOTAL"),
    },
    "cache": {
        "l2": texto("CACHE_L2"),
        "l3": texto("CACHE_L3"),
    },
    "sistema": {
        "distribuicao": texto("DISTRIBUICAO"),
        "versao_distribuicao": texto("VERSAO_DISTRIBUICAO"),
        "kernel": texto("KERNEL"),
        "uname": texto("KERNEL_COMPLETO"),
        "governor_cpu": texto("GOVERNOR"),
        "modo_energia": texto("MODO_ENERGIA"),
    },
    "ferramentas": {
        "gcc": texto("GCC_VERSAO"),
        "gcc_versao_curta": texto("GCC_VERSAO_CURTA"),
        "make": texto("MAKE_VERSAO"),
        "python": texto("PYTHON_VERSAO"),
    },
}

with open(sys.argv[1], "w", encoding="utf-8") as arquivo:
    json.dump(dados, arquivo, indent=2, ensure_ascii=False)
    arquivo.write("\n")
PY

echo "Informacoes da plataforma gravadas em: ${DESTINO}"
