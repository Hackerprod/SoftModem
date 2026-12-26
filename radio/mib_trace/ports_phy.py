# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa las dos actualizaciones de LATE en el demapeo de SI publica."""
from textwrap import indent

import late_phy
from make_gap import once


FLAGS = """enum {
    PORT_X = 1, PORT_Y = 2, PORT_MASK = PORT_X | PORT_Y,
    LATE_PARITY = 4, LATE_ERR = 8, PORT_USED_SHIFT = 4, PORT_DONE = 64
};"""


def _helpers():
    """Conservar las predicciones completas y seleccionar solo las sumas SFBC."""
    helpers = once(late_phy.HELPERS,
                   'enum { LATE_B = 1, LATE_APPLIED = 2, LATE_PARITY = 4, LATE_ERR = 8 };',
                   FLAGS)
    helpers = once(helpers, 'incluso cuando el brazo B no decide',
                   'incluso cuando la actualizacion no se usa')
    helpers = once(helpers, 'const struct quality_row *q, bool second)\n{',
                   '''const struct quality_row *q, struct late_row *row, bool second)
{
    const bool refresh = (row->flags & (second ? PORT_Y : PORT_X)) != 0;
    unsigned used = 0;''')

    # Reutilizar los indices y la interpolacion de LATE solo en la rama renovada.
    start = helpers.index('                int a = base + j * stride')
    stop = helpers.index('                if (second) dst[j].y = sum;', start)
    gain = helpers.index('                if (!smooth_gain(&dst[j]))', stop)
    helpers = once(helpers, helpers[start:gain], '''                if (refresh) {
''' + indent(helpers[start:stop], '    ') + '''                    if (second) {
                        dst[j].y = sum;
                        used = PORT_Y;
                    } else {
                        dst[j].x = sum;
                        dst[j].y = src[j].b.y;
                        used = PORT_X;
                    }
                } else {
                    /* En ocho X ya incluye la decision de cuatro. */
                    if (!second) dst[j].x = src[j].b.x;
                    dst[j].y = src[j].b.y;
                }
''')
    # Publicar cada uso solo despues de validar toda la tabla y sus ganancias.
    marker = '    return true;\n}\n\n/* Los indices limitan'
    helpers = once(helpers, marker, '    row->flags |= used << PORT_USED_SHIFT;\n' + marker)
    return once(helpers, 'return late_pairs(w, early, q, second);',
                'return late_pairs(w, early, q, row, second);')


def transform(text):
    """Exigir una sola salida de make_late.downlink con la interfaz compartida."""
    expected = (late_phy.DECL, late_phy.PREPARE, late_phy.REFRESH,
                'sib_pair_llr(demi, K, rv);', 'float llr = -active[bi] * s * 20.0f;',
                'if (late && !smt->err && result >= 0) {')
    if any(text.count(marker) != 1 for marker in expected):
        raise ValueError('Expected a single paired public LATE decoder')
    text = once(text, late_phy.HELPERS, _helpers())
    begin = once(late_phy.BEGIN, 'LATE_B | LATE_PARITY', 'PORT_MASK | LATE_PARITY')
    text = once(text, late_phy.BEGIN, begin)

    # Desde cuatro el demapeo y la medida usan la misma tercera ruta incluso en 00.
    pair = once(late_phy.PAIR, 'if (late->flags & LATE_B) active = bits_late;',
                'active = bits_late;')
    text = once(text, late_phy.PAIR, pair)
    component = once(late_phy.COMPONENT, 'Tambien observar B cuando A alimenta el demapeo.',
                     'Acumular la tercera ruta sin reutilizar la dispersion de SMT.')
    text = once(text, late_phy.COMPONENT, component)

    # Si falta X se debe reproducir D0 de SMT y si faltan ambas tambien D1.
    marker = '        late->d0 = d0;'
    finish = once(late_phy.FINISH, marker, '''        const unsigned mask = late->flags & PORT_MASK;
        if ((unsigned)(late->flags >> PORT_USED_SHIFT) != mask ||
            (!(mask & PORT_X) && d0 != smt->d0) ||
            (!mask && d1 != smt->d1)) return -EDOM;
''' + marker)
    text = once(text, late_phy.FINISH, finish)
    text = once(text, '''        late->flags = (late->flags & (LATE_B | LATE_PARITY)) |
                      ((late->flags & LATE_B) ? LATE_APPLIED : 0);''',
                '        late->flags = (late->flags & ~LATE_ERR) | PORT_DONE;')

    # Marcar el fallo antes de comprobar capacidad y rechazar filas reutilizadas.
    return once(text, '        if (late_current) late_current->flags |= LATE_ERR;', '''
        if (late_current) {
            const unsigned initial = late_current->flags;
            late_current->flags = (initial & (PORT_MASK | LATE_PARITY)) | LATE_ERR;
            if (initial & ~(PORT_MASK | LATE_PARITY)) {
                gap_session.pre++;
                return -EINVAL;
            }
        }''')
