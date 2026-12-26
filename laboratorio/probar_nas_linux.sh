#!/bin/bash
set -euo pipefail

# Compilar desde cualquier directorio y retirar solo los archivos de esta prueba.
cd -- "$(dirname -- "$0")/.."
temporal=$(mktemp -d /tmp/nas-linux.XXXXXXXX)
trap 'rm -rf -- "$temporal"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export TMPDIR="$temporal"
ulimit -c 0

gcc --version
opciones=(-std=c11 -Wall -Wextra -Werror -UNDEBUG)

# En glibc se usa sscanf para la unica conversion numerica %2x de la prueba.
# Esta conversion recibe los mismos argumentos en ambas funciones.
gcc "${opciones[@]}" -Dsscanf_s=sscanf -c nas/prueba.c -o "$temporal/prueba.o"
gcc "${opciones[@]}" "$temporal/prueba.o" nas/nas_auth.c \
    autenticacion/aka.c autenticacion/aes128.c -o "$temporal/prueba"

# El programa imprime PASS al completar todas las aserciones.
"$temporal/prueba"
