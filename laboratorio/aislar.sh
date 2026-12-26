#!/bin/bash
set -euo pipefail

# Usar solo la raiz local de confianza preparada para esta prueba.
if (( EUID != 0 )); then
    echo "Se requiere root para crear el laboratorio." >&2
    exit 1
fi
[[ -d root && ! -L root && -f root/lab/prueba.sh && -c /dev/net/tun ]] || {
    echo "Falta la raiz local, la prueba o el dispositivo TUN." >&2
    exit 1
}

# El PID 1 termina con la prueba y el kernel retira sus descendientes.
# Los montajes privados desaparecen sin desmontar ni borrar rutas del host.
exec unshare --mount --propagation private --pid --fork --mount-proc \
    --net --ipc --kill-child=KILL /bin/bash -eu -o pipefail -c '
    # Verificar la red nueva antes de activar la unica interfaz local.
    interfaces=$(ip -o link show | cut -d: -f2)
    if [[ "$interfaces" != " lo" ]]; then
        echo "La red del laboratorio no contiene exclusivamente lo." >&2
        exit 1
    fi
    ip link set dev lo up

    # Evitar enlaces que redirijan los puntos de montaje fuera de root.
    for ruta in root/proc root/sys root/dev root/dev/net root/dev/net/tun; do
        [[ ! -L "$ruta" ]] || exit 1
    done
    mkdir -p root/proc root/sys root/dev/net
    if [[ ! -e root/dev/net/tun ]]; then
        touch root/dev/net/tun
    fi
    [[ -f root/dev/net/tun || -c root/dev/net/tun ]] || exit 1
    mount -t proc -o nosuid,nodev,noexec proc root/proc
    mount -t sysfs -o ro,nosuid,nodev,noexec sysfs root/sys
    mount --bind /dev/net/tun root/dev/net/tun

    exec chroot root /bin/bash /lab/prueba.sh
'
