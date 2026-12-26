/* Registro NAS EPS del lado del dispositivo (TS 24.301, TS 33.401). Sin radio, sin hilos y sin memoria dinamica.
 * Solo anuncia lo que implementa: EEA0, EEA2 y EIA2. */
#ifndef SKYNET_NAS_UE_H
#define SKYNET_NAS_UE_H

#include "../autenticacion/aka.h"

#define NAS_UE_MAX_PDU 512
#define NAS_UE_MAX_REPLY 192
#define NAS_UE_MAX_APN 63

typedef enum {
	NAS_IGNORED,        /* no valido, repetido o ajeno: seguir esperando */
	NAS_REPLY,          /* enviar out */
	NAS_ATTACHED,       /* enviar out; ip ya es valida */
	NAS_DETACHED,       /* enviar out si no esta vacio y liberar */
	NAS_REJECTED,       /* la red nego el servicio; ver cause */
	NAS_FALSE_NETWORK,  /* enviar out; tercer reto seguido fallido: abandonar la celda */
	NAS_LOCAL_ERROR     /* contador SQN no disponible; ver sim_result. No insistir a ciegas */
} nas_event_t;

typedef struct {
	char imsi[16];              /* 6 a 15 digitos */
	char imeisv[17];            /* 16 digitos; el IMEI debe estar asignado legalmente al equipo */
	char apn[NAS_UE_MAX_APN + 1];
	uint8_t serving_plmn[3];    /* PLMN de la celda (SIB1), no el de la SIM: en itinerancia difieren */
} nas_ue_config_t;

typedef struct {
	enum { NAS_UE_IDLE, NAS_UE_WAITING, NAS_UE_REGISTERED } state;
	nas_ue_config_t config;
	aka_sim_t *sim;
	bool fresh;                 /* kasme aun sin activar por la red */
	bool secure;
	uint8_t kasme[32], key_enc[16], key_int[16];
	uint8_t ksi, cipher;
	uint32_t uplink, downlink;  /* siguiente contador NAS de cada sentido */
	uint32_t kenb_count;
	uint8_t guti[11];
	bool has_guti;
	unsigned auth_failures;
	/* Resultado */
	uint8_t bearer, ip[4], dns[4];
	uint16_t mtu;
	uint8_t cause, esm_cause;
	aka_result_t sim_result;
	uint8_t plain[NAS_UE_MAX_PDU];
} nas_ue_t;

/* sim debe estar abierta y vivir mas que ue. */
bool nas_ue_init(nas_ue_t *ue, aka_sim_t *sim, const nas_ue_config_t *config);
/* Empieza de cero: primera PDU de la conexion. El llamador aplica T3410 (15 s) y los reintentos. */
size_t nas_ue_attach(nas_ue_t *ue, uint8_t out[NAS_UE_MAX_REPLY]);
nas_event_t nas_ue_receive(nas_ue_t *ue, const uint8_t *pdu, size_t length, uint8_t out[NAS_UE_MAX_REPLY],
			   size_t *out_length);
/* Baja por apagado, sobre una conexion aun abierta. La red no contesta. */
size_t nas_ue_detach(nas_ue_t *ue, uint8_t out[NAS_UE_MAX_REPLY]);
/* Clave base para la proteccion de radio (PDCP). Valida desde que la red activa la seguridad. */
bool nas_ue_kenb(const nas_ue_t *ue, uint8_t kenb[32]);
void nas_ue_close(nas_ue_t *ue);

/* Primitivas, expuestas para verificarlas por separado. */
void nas_hmac_sha256(const uint8_t *key, size_t key_length, const uint8_t *data, size_t length, uint8_t out[32]);
void nas_eia2(const uint8_t key[16], uint32_t count, unsigned bearer, unsigned downlink, const uint8_t *data,
	      size_t length, uint8_t mac[4]);
void nas_eea2(const uint8_t key[16], uint32_t count, unsigned bearer, unsigned downlink, uint8_t *data, size_t length);

#endif
