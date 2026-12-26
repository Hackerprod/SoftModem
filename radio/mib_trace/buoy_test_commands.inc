/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* La adquisicion es sintetica. Las ramas a partir de read_cfi y los emisores
 * de los tres canales son los mismos que en el barrido comparado con FOCAL. */
static void buoy_finish_pc(void)
{
    assert(!buoy_active && !focal_fault && !pending && !reporting);
    assert(!phase_count && !anchor_run && !late_rows && !quality_rows);
    assert(filled(&focal_attempt, sizeof focal_attempt, 0));
    /* Unica linea de limpieza de anchors tomada del epilogo de receive. */
#include "buoy_finish.inc"
    assert(filled(&anchors, sizeof anchors, 0));
}

/* Evitar que los emisores lean informacion de adquisicion aun con una
 * cuenta de padres completa. ASan comprueba tambien las lecturas sin salida. */
static void buoy_absent_pc(bool complete_parents, bool interrupted)
{
    prepare(2);
    assert(filled(&anchors, sizeof anchors, 0) && !buoy_active);
    if (interrupted) {
        buoy_begin();
        memset(&anchors, 0x35, BUOY_BYTES);
        buoy_begin();
        assert(!buoy_active && focal_fault && filled(&anchors, BUOY_BYTES, 0));
        buoy_begin();
        assert(!buoy_active && focal_fault);
    }
    const unsigned char mark = complete_parents ? 0x49 : 0x9d;
    memset(&anchors, mark, sizeof anchors);
    buoy_guard_pc(0, true);
    for (int t = 0; t < 96; ++t) {
        assert(!buoy_slot(t, 0) && !buoy_slot(t, 1) && !focal_pair_valid(t));
    }
    for (unsigned group = 0; group < 16; ++group)
        for (unsigned round = 0; round < 2; ++round)
            assert(!focal_emit(group, round, 0));
    buoy_expected_pc = complete_parents ? 1 : 3;
    reporting = 1;
    if (complete_parents) focal_report(NULL, C1_COUNT, 0);
    else span_report();
    reporting = 0;
    assert(ticks == buoy_expected_pc);
    buoy_expected_pc = 0;
    buoy_guard_pc(0, false);
    assert(filled(&anchors, sizeof anchors, mark));
    buoy_finish_pc();
}

/* Dos marcas distintas deben dar paquetes identicos con el mismo estimulo.
 * El barrido interrumpido se cierra sin F1 y limpia el mismo intervalo. */
static void buoy_command_pc(int test, unsigned char mark)
{
    assert(filled(&anchors, sizeof anchors, 0) && !buoy_active);
    fault = test;
    join_inverse = directed = 0;
    prepare(2);
    memset(&anchors, mark, sizeof anchors);
    buoy_guard_pc(960, true);
    struct stats s = {.regs=1};
    midpoint_read(&s, 2, 0, -1, 0);
    balance_pc(103);
    assert(buoy_active && !focal_fault && wipes[960] == 1);
    assert(focal_pair_valid(0) && focal_pair_valid(95));
    if (test == PARTIAL) --phase_count;
    reporting = 1;
    span_report();
    reporting = 0;
    assert(ticks == (test == PARTIAL ? 209 : 339));
    assert(wipes[960] == 2 && filled(&anchors, 960, 0));
    buoy_guard_pc(960, false);
    assert(filled((unsigned char *)&anchors + 960, 192, mark));
    buoy_finish_pc();
}

int main(void)
{
    buoy_absent_pc(false, false);
    buoy_command_pc(NORMAL, 0x55);
    buoy_command_pc(NORMAL, 0xaa);
    buoy_absent_pc(false, false);
    buoy_command_pc(PARTIAL, 0xe7);
    buoy_absent_pc(true, false);
    buoy_absent_pc(true, true);
    buoy_command_pc(NORMAL, 0xd2);
    printf("PASS BUOY ASan=%d\n", BUOY_ASAN_PC);
    return 0;
}
