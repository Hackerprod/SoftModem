# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generar PACED desde DUAL cambiando solo las pausas de salida de MIDPOINT."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
import make_midpoint


MIDPOINT_SHA256 = '187c8d008da1e3c76e28598722e2161e1f135daaf29a369750f06530df94118e'
MIDPOINT_DL_SHA256 = 'e383dd227741450274d0a85ebb393f0b2d51f5ef7de57fe4542224ffaeb32bc1'
PACED_SHA256 = '1ea305ac18fee4acc6eef1af493a3884bfca0b5cc7e58a85ddc9501172ae400f'
PACED_DL_SHA256 = MIDPOINT_DL_SHA256


PAUSE = '''/* Reservar dos lineas de longitud maxima con prefijo y CRLF en UART 8N1.
 * Redondear hacia arriba y cubrir la fraccion del primer tick de espera. */
_Static_assert(CONFIG_ESP_CONSOLE_UART_DEFAULT && CONFIG_ESP_CONSOLE_UART &&
               CONFIG_ESP_CONSOLE_UART_NUM == 0 && CONFIG_ESP_CONSOLE_SECONDARY_NONE &&
               CONFIG_LIBC_STDOUT_LINE_ENDING_CRLF, "PACED requiere UART0 y CRLF");
_Static_assert(CONFIG_ESP_CONSOLE_UART_BAUDRATE == 115200 && configTICK_RATE_HZ == 1000,
               "PACED requiere 115200 baudios y un tick por milisegundo");
_Static_assert(T1_CHARS + 5 == 101 && Y1_CHARS + 5 == 145, "PACED formato T1 e Y1");
enum {
    PACED_TICKS = 1 + (2 * (Y1_CHARS + 5) * 10 * configTICK_RATE_HZ +
                       CONFIG_ESP_CONSOLE_UART_BAUDRATE - 1) / CONFIG_ESP_CONSOLE_UART_BAUDRATE
};
_Static_assert(PACED_TICKS == 27, "PACED espera de salida inesperada");

'''


def paced(text):
    """Espaciar cada intento de linea y ambos cierres solo al final del barrido."""
    app = make_midpoint.midpoint(text)
    checked(encoded(app), MIDPOINT_SHA256, 'MIDPOINT app_main.c')
    marker = '/* Preservar las filas auditables aun en una sesion vetada.'
    app = once(app, marker, PAUSE + marker)
    for emit, end in (
        ('twin_emit(pair, round)', r'printf("T1END count=%u err=%u\n", count, errors);'),
        ('y1_emit(i, round)', r'printf("Y1END count=%d err=%u\n", phase_count, errors);'),
    ):
        attempt = f'if (!{emit}) errors++;\n                '
        app = once(app, attempt + 'vTaskDelay(1);', attempt + 'vTaskDelay(PACED_TICKS);')
        app = once(app, end, end + '\n    vTaskDelay(PACED_TICKS);')
    return app


def downlink(text):
    """Exigir los mismos bytes del decodificador de MIDPOINT."""
    dl = make_midpoint.downlink(text)
    checked(encoded(dl), MIDPOINT_DL_SHA256, 'MIDPOINT dl_rar.c')
    return dl


def stage(args):
    """Validar las rutas y todas las huellas antes de escribir las dos salidas."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para PACED')
    app = paced(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), PACED_SHA256, 'PACED app_main.c')
    dl_bytes = checked(encoded(phy), PACED_DL_SHA256, 'PACED dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
