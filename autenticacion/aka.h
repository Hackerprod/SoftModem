/* Autenticacion EPS-AKA del lado SIM. Referencias: TS 35.206 (Milenage), TS 33.102 6.3 y anexo C, TS 33.401 6.1. */
#ifndef SKYNET_AKA_H
#define SKYNET_AKA_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define AKA_IND_BITS 5
#define AKA_SLOTS (1u << AKA_IND_BITS)
#define AKA_DELTA (1ull << 28)
#define AKA_TAG_SIZE 8
#define AKA_RECORD_SIZE (4 + AKA_TAG_SIZE + 4 + 8 * AKA_SLOTS + 4)

typedef enum {
	AKA_OK = 0,
	AKA_SYNC,        /* contador no valido: enviar auts con causa 21 */
	AKA_MAC,         /* red no autenticada: causa 20 */
	AKA_NOT_EPS,     /* bit de separacion AMF a cero: causa 26 */
	AKA_STORAGE,     /* no se pudo guardar el contador: no responder */
	AKA_STATE_LOST,  /* ambas copias danadas: exige aka_reset_counter explicito */
	AKA_ARGUMENT
} aka_result_t;

typedef struct {
	uint8_t res[8], ck[16], ik[16], auts[14];
} aka_response_t;

/* Dos copias (copy 0 o 1) por SIM; tag distingue las SIM sin revelar su clave ni su IMSI.
 * read: 1 leido, 0 nunca escrito, negativo si falla. write: true solo cuando es duradero. */
typedef struct {
	int (*read)(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy, uint8_t record[AKA_RECORD_SIZE]);
	bool (*write)(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy, const uint8_t record[AKA_RECORD_SIZE]);
	void *arg;
} aka_storage_t;

/* Un solo hilo por instancia. */
typedef struct {
	uint8_t k[16], opc[16], tag[AKA_TAG_SIZE];
	uint64_t seq[AKA_SLOTS];
	uint32_t generation;
	aka_storage_t storage;
	bool ready, lost, cached;
	uint8_t last_rand[16], last_autn[16];
	aka_response_t last;
} aka_sim_t;

aka_result_t aka_open(aka_sim_t *sim, const uint8_t k[16], const uint8_t opc[16], const aka_storage_t *storage);
aka_result_t aka_authenticate(aka_sim_t *sim, const uint8_t rand[16], const uint8_t autn[16], aka_response_t *out);
/* Descarta la respuesta guardada para retransmisiones; llamar al terminar cada conexion. */
void aka_forget_challenge(aka_sim_t *sim);
/* Decision del operador: acepta perder la proteccion contra repeticiones anteriores. */
aka_result_t aka_reset_counter(aka_sim_t *sim);
void aka_close(aka_sim_t *sim);

/* Primitivas, expuestas para verificarlas con TS 35.208. */
void aka_aes128(const uint8_t key[16], const uint8_t in[16], uint8_t out[16]);
void aka_opc(const uint8_t k[16], const uint8_t op[16], uint8_t opc[16]);
void aka_f1(const uint8_t k[16], const uint8_t opc[16], const uint8_t rand[16], const uint8_t sqn[6],
	    const uint8_t amf[2], uint8_t mac_a[8], uint8_t mac_s[8]);
void aka_f2345(const uint8_t k[16], const uint8_t opc[16], const uint8_t rand[16], uint8_t res[8],
	       uint8_t ck[16], uint8_t ik[16], uint8_t ak[6], uint8_t ak_s[6]);

#endif
