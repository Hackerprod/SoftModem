/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Dobles de PC. Distinguir un intento sin paquete de una escritura corta.
 * El indice ticks cuenta llamadas a la espera y no tiempo transcurrido. */
static bool pending;

/* Predecir la salida desde el caso del banco, sin leer el emisor.
 * El desborde de calibracion invalida dos parejas por ronda. El de una
 * observacion invalida solo la pareja correspondiente. */
static const char *expected_line(void)
{
    const int rows = fault == PARTIAL ? 103 : 104;
    const int pairs = fault == PARTIAL ? 0 : 48;
    const int missing = fault == OVER_CAL ? 4 : fault == OVER_OBS ? 21 : -1;
    assert(reporting && ticks >= 0 && ticks < 2 * (pairs + rows + 1));
    if (ticks < 2 * pairs) {
        const int pair = ticks % pairs;
        const int first = 8 + 2 * pair;
        if (missing == first || missing == first + 1 || (pair < 16 && missing == pair / 2))
            return NULL;
        return "T1 %s\n";
    }
    if (ticks == 2 * pairs) return "T1END count=%u err=%u\n";
    const int row = ticks - 2 * pairs - 1;
    if (row == 2 * rows) return "Y1END count=%d err=%u\n";
    return row % rows == missing ? NULL : "Y1 %s\n";
}

/* Mantener todos los bytes del banco incluso al simular una devolucion corta. */
static int write_line(const char *format, ...)
{
    const char *expected = expected_line();
    assert(!pending && expected && !strcmp(format, expected));
    pending = true;
    va_list args;
    va_start(args, format);
    int n = vprintf(format, args);
    va_end(args);
    assert(n > 0);
    if (!strncmp(format, "T1 ", 3)) {
        assert(n + 1 == 101);
        if (++sent == 5 && fault == SHORT_WRITE) return n - 1;
    }
    if (!strncmp(format, "Y1 ", 3)) assert(n + 1 == 145);
#ifdef PACED_ALL_SHORT
    return n - 1;
#else
    return n;
#endif
}

/* Una unica espera tras cada intento, incluso sin paquete o tras el cierre. */
static void vTaskDelay(int n)
{
    assert(n == 27 && pending == (expected_line() != NULL));
    pending = false;
    ++ticks;
}
