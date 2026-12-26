#ifdef NDEBUG
#error Las pruebas requieren assert activo
#endif
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "lte_ue.h"

typedef struct lte_ue_sim Sim;
_Static_assert(sizeof(((Sim *)0)->imsi) == 16, "imsi");
_Static_assert(sizeof(((Sim *)0)->k) == 16, "k");
_Static_assert(sizeof(((Sim *)0)->opc) == 16, "opc");
_Static_assert(sizeof(Sim) == 48, "sim");

// El doble conserva una copia y permite inyectar fallos sin radio
struct lte_ue {
    Sim copy;
    bool loaded;
    bool active;
    bool fail_clear;
    unsigned calls;
    void (*on_clear)(void);
};

// Nunca lee fuera del campo aunque falte el terminador
static bool valid(const Sim *sim)
{
    for (size_t i = 0; i < sizeof sim->imsi; ++i) {
        char c = sim->imsi[i];
        if (!c) return i >= 6;
        if (c < '0' || c > '9') return false;
    }
    return false;
}

// La firma se comprueba contra la declaracion de NoModem
lte_ue_err_t lte_ue_load_sim(lte_ue_t *ue, const Sim *sim)
{
    if (!ue) return LTE_UE_ERR_INVALID_ARGUMENT;
    ++ue->calls;
    if (ue->active) return LTE_UE_ERR_RADIO_BUSY;
    if (sim) {
        if (!valid(sim)) return LTE_UE_ERR_INVALID_ARGUMENT;
        ue->copy = *sim;
    } else {
        if (ue->on_clear) ue->on_clear();
        if (ue->fail_clear) return LTE_UE_ERR_RADIO_BUSY;
        memset(&ue->copy, 0, sizeof ue->copy);
    }
    ue->loaded = sim != NULL;
    return LTE_UE_OK;
}

enum Phase { READY, ACTIVE, STOPPING, WRITING, BLOCKED };
struct Bench {
    lte_ue_t ue;
    enum Phase phase;
    unsigned generation;
};

// Solo la respuesta vigente permite volver al reposo
static void stopped(struct Bench *b, unsigned generation)
{
    if (b->phase == STOPPING && b->generation == generation) {
        b->ue.active = false;
        b->phase = READY;
    }
}

// El vencimiento se simula sin esperas ni reloj externo
static void expire(struct Bench *b)
{
    if (b->phase == STOPPING) b->phase = BLOCKED;
}

// Una carga nueva requiere un borrado explicito si existe una copia
static bool change(struct Bench *b, const Sim *sim)
{
    if (b->phase != READY || (sim && (b->ue.loaded || !valid(sim)))) return false;
    b->phase = WRITING;
    lte_ue_err_t result = lte_ue_load_sim(&b->ue, sim);
    b->phase = result == LTE_UE_OK ? READY : BLOCKED;
    return result == LTE_UE_OK;
}

// Datos sinteticos sin entrada externa
static Sim fixture(char digit)
{
    Sim s = {0};
    memset(s.imsi, digit, sizeof s.imsi - 1);
    memset(s.k, digit, sizeof s.k);
    memset(s.opc, digit + 1, sizeof s.opc);
    return s;
}

// Comprueba los limites inferiores y superiores del IMSI
static void dimensions(void)
{
    lte_ue_t ue = {0};
    Sim s = fixture('0');
    s.imsi[15] = '0';
    assert(lte_ue_load_sim(&ue, &s) == LTE_UE_ERR_INVALID_ARGUMENT);
    s.imsi[6] = 0;
    assert(lte_ue_load_sim(&ue, &s) == LTE_UE_OK);
    s.imsi[5] = 0;
    assert(lte_ue_load_sim(&ue, &s) == LTE_UE_ERR_INVALID_ARGUMENT);
    s.imsi[5] = 'x';
    assert(lte_ue_load_sim(&ue, &s) == LTE_UE_ERR_INVALID_ARGUMENT);
}

static struct Bench flow;

// Reentrada determinista durante el borrado
static void concurrent_change(void)
{
    Sim other = fixture('2');
    assert(flow.phase == WRITING);
    assert(!change(&flow, &other));
    assert(!change(&flow, NULL));
    flow.ue.on_clear = NULL;
}

// Valida la copia y la secuencia de llamadas junto con la parada
static void sequence(void)
{
    Sim a = fixture('0'), b = fixture('1'), empty = {0};
    assert(change(&flow, &a));
    a.imsi[0] = '9';
    assert(flow.ue.copy.imsi[0] == '0');
    assert(!change(&flow, &b));
    flow.phase = ACTIVE;
    flow.ue.active = true;
    assert(!change(&flow, NULL) && !change(&flow, &b));
    assert(flow.ue.calls == 1);
    assert(lte_ue_load_sim(&flow.ue, NULL) == LTE_UE_ERR_RADIO_BUSY);
    flow.phase = STOPPING;
    ++flow.generation;
    stopped(&flow, flow.generation - 1);
    assert(!change(&flow, NULL));
    stopped(&flow, flow.generation);
    flow.ue.on_clear = concurrent_change;
    assert(change(&flow, NULL));
    assert(!flow.ue.on_clear && !flow.ue.loaded);
    assert(memcmp(&flow.ue.copy, &empty, sizeof empty) == 0);
    assert(change(&flow, &b));
    assert(flow.ue.calls == 4 && flow.ue.loaded);
    assert(memcmp(&flow.ue.copy, &b, sizeof b) == 0);
}

// Ni una respuesta tardia ni retirar el fallo reabren el banco
static void failures(void)
{
    struct Bench pending = {0}, failed = {0};
    Sim a = fixture('0'), b = fixture('1');
    assert(change(&pending, &a));
    pending.phase = STOPPING;
    pending.ue.active = true;
    assert(!change(&pending, NULL));
    expire(&pending);
    assert(!change(&pending, NULL));
    stopped(&pending, pending.generation);
    assert(pending.phase == BLOCKED && !change(&pending, NULL));
    assert(!change(&pending, &b) && pending.ue.calls == 1);
    assert(change(&failed, &a));
    failed.ue.fail_clear = true;
    assert(!change(&failed, NULL));
    failed.ue.fail_clear = false;
    assert(failed.phase == BLOCKED && !change(&failed, NULL));
    assert(!change(&failed, &b) && failed.ue.calls == 2);
    assert(memcmp(&failed.ue.copy, &a, sizeof a) == 0);
}

int main(void)
{
    dimensions();
    sequence();
    failures();
    puts("PASS contrato offline lte_ue_sim");
    return 0;
}

