#include "nas_ue.h"
#include "../nas/nas_auth.h"

#include <string.h>

enum {
	EMM = 0x07, ESM = 0x02, PTI = 1,
	ATTACH_REQUEST = 0x41, ATTACH_ACCEPT = 0x42, ATTACH_COMPLETE = 0x43, ATTACH_REJECT = 0x44,
	DETACH_REQUEST = 0x45, DETACH_ACCEPT = 0x46, SERVICE_REJECT = 0x4e,
	AUTH_REQUEST = 0x52, AUTH_REJECT = 0x54, IDENTITY_REQUEST = 0x55, IDENTITY_RESPONSE = 0x56,
	SECURITY_COMMAND = 0x5d, SECURITY_COMPLETE = 0x5e, SECURITY_REJECT = 0x5f,
	PDN_REQUEST = 0xd0, PDN_REJECT = 0xd1, INFORMATION_REQUEST = 0xd9, INFORMATION_RESPONSE = 0xda,
	BEARER_REQUEST = 0xc1, BEARER_ACCEPT = 0xc2,
	PROTECTED = 1, CIPHERED = 2, NEW_CONTEXT = 3, NEW_CONTEXT_CIPHERED = 4,
	CAPABILITY_EEA = 0xa0, CAPABILITY_EIA = 0x20, /* EEA0 y EEA2; EIA2 */
	NO_KEY = 7
};

static void wipe(void *data, size_t size)
{
	volatile uint8_t *p = data;
	while (size--) *p++ = 0;
}

static bool equal(const uint8_t *a, const uint8_t *b, size_t size)
{
	uint8_t diff = 0;
	while (size--) diff |= (uint8_t)(*a++ ^ *b++);
	return diff == 0;
}

static size_t digits(const char *text, size_t max)
{
	size_t n = 0;
	while (n <= max && text[n] >= '0' && text[n] <= '9') n++;
	return n <= max && !text[n] ? n : 0;
}

/* Identidad BCD: longitud, primer digito con paridad y tipo, resto en parejas. */
static uint8_t *put_digits(uint8_t *p, const char *text, uint8_t type)
{
	const size_t n = strlen(text);
	*p++ = (uint8_t)(n / 2 + 1);
	*p++ = (uint8_t)((text[0] - '0') << 4 | (n & 1u) << 3 | type);
	for (size_t i = 1; i < n; i += 2)
		*p++ = (uint8_t)((i + 1 < n ? text[i + 1] - '0' : 0xf) << 4 | (text[i] - '0'));
	return p;
}

static uint8_t *put_identity(const nas_ue_t *ue, uint8_t *p)
{
	if (!ue->has_guti) return put_digits(p, ue->config.imsi, 1);
	*p++ = sizeof(ue->guti);
	memcpy(p, ue->guti, sizeof(ue->guti));
	return p + sizeof(ue->guti);
}

bool nas_ue_init(nas_ue_t *ue, aka_sim_t *sim, const nas_ue_config_t *config)
{
	if (!ue || !sim || !config || digits(config->imsi, 15) < 6 || digits(config->imeisv, 16) != 16) return false;
	const char *label = config->apn;
	for (const char *p = config->apn;; p++) {
		if (p - config->apn > NAS_UE_MAX_APN) return false;
		if (*p && *p != '.') continue;
		if (p == label && (*p || label != config->apn)) return false; /* etiqueta vacia */
		if (!*p) break;
		label = p + 1;
	}
	memset(ue, 0, sizeof(*ue));
	ue->sim = sim;
	ue->config = *config;
	return true;
}

size_t nas_ue_attach(nas_ue_t *ue, uint8_t out[NAS_UE_MAX_REPLY])
{
	const nas_ue_config_t config = ue->config;
	aka_sim_t *sim = ue->sim;
	nas_ue_close(ue);
	ue->sim = sim;
	ue->config = config;
	ue->state = NAS_UE_WAITING;
	ue->ksi = NO_KEY;
	aka_forget_challenge(sim);

	uint8_t *p = out;
	*p++ = EMM;
	*p++ = ATTACH_REQUEST;
	*p++ = NO_KEY << 4 | 1;
	p = put_identity(ue, p);
	*p++ = 2;
	*p++ = CAPABILITY_EEA;
	*p++ = CAPABILITY_EIA;
	/* PDN CONNECTIVITY REQUEST: IPv4, inicial, con el APN reservado para cuando haya cifrado. */
	static const uint8_t pdn[] = { 0, 5, ESM, PTI, PDN_REQUEST, 0x11, 0xd1 };
	memcpy(p, pdn, sizeof(pdn));
	return (size_t)(p + sizeof(pdn) - out);
}

/* Protege en el sitio: el mensaje simple empieza en out + 6. */
static size_t protect(nas_ue_t *ue, unsigned type, uint8_t *out, size_t length)
{
	if (ue->uplink > 0xffffffu) return 0; /* contador agotado: hace falta otra autenticacion */
	out[0] = (uint8_t)(type << 4 | EMM);
	out[5] = (uint8_t)ue->uplink;
	if (ue->cipher == 2) nas_eea2(ue->key_enc, ue->uplink, 0, 0, out + 6, length);
	nas_eia2(ue->key_int, ue->uplink, 0, 0, out + 5, length + 1, out + 1);
	ue->uplink++;
	return length + 6;
}

static void nas_key(const uint8_t kasme[32], uint8_t type, uint8_t algorithm, uint8_t key[16])
{
	const uint8_t s[7] = { 0x15, type, 0, 1, algorithm, 0, 1 };
	uint8_t full[32];
	nas_hmac_sha256(kasme, 32, s, sizeof(s), full);
	memcpy(key, full + 16, 16);
	wipe(full, sizeof(full));
}

bool nas_ue_kenb(const nas_ue_t *ue, uint8_t kenb[32])
{
	if (!ue || !ue->secure) return false;
	const uint32_t n = ue->kenb_count;
	const uint8_t s[7] = { 0x11, (uint8_t)(n >> 24), (uint8_t)(n >> 16), (uint8_t)(n >> 8), (uint8_t)n, 0, 4 };
	nas_hmac_sha256(ue->kasme, 32, s, sizeof(s), kenb);
	return true;
}

static nas_event_t authenticate(nas_ue_t *ue, const uint8_t *msg, size_t length, uint8_t *out, size_t *out_length)
{
	nas_auth_reply_t reply;
	const aka_result_t result = nas_auth_handle(ue->sim, msg, length, &reply);
	ue->sim_result = result;
	if (result == AKA_ARGUMENT) return NAS_IGNORED;
	if (!reply.length) return NAS_LOCAL_ERROR;
	if (result == AKA_OK) {
		/* El adaptador borra CK e IK; la SIM los conserva para el mismo reto hasta olvidarlo. */
		aka_response_t keys;
		uint8_t both[32], s[14] = { 0x10 };
		if (aka_authenticate(ue->sim, msg + 3, msg + 20, &keys) != AKA_OK) return NAS_LOCAL_ERROR;
		memcpy(both, keys.ck, 16);
		memcpy(both + 16, keys.ik, 16);
		memcpy(s + 1, ue->config.serving_plmn, 3);
		s[5] = 3;
		memcpy(s + 6, msg + 20, 6); /* SQN xor AK */
		s[13] = 6;
		/* Las claves activas siguen en uso hasta la nueva orden de seguridad. */
		nas_hmac_sha256(both, 32, s, sizeof(s), ue->kasme);
		wipe(both, sizeof(both));
		wipe(&keys, sizeof(keys));
		ue->ksi = msg[2] & 7;
		ue->fresh = true;
		ue->auth_failures = 0;
	} else {
		ue->auth_failures++;
	}
	/* Con seguridad activa la respuesta tambien va protegida. */
	uint8_t *p = ue->secure ? out + 6 : out;
	memcpy(p, reply.bytes, reply.length);
	*out_length = ue->secure ? protect(ue, CIPHERED, out, reply.length) : reply.length;
	return ue->auth_failures >= 3 ? NAS_FALSE_NETWORK : NAS_REPLY;
}

/* Un mensaje repetido cae en la vuelta siguiente y falla su autenticacion. */
static uint32_t estimate(const nas_ue_t *ue, uint8_t sequence)
{
	const uint32_t count = (ue->downlink & ~0xffu) | sequence;
	return count < ue->downlink ? count + 0x100 : count;
}

static nas_event_t refuse(uint8_t cause, uint8_t *out, size_t *out_length)
{
	out[0] = EMM;
	out[1] = SECURITY_REJECT;
	out[2] = cause;
	*out_length = 3;
	return NAS_REPLY;
}

/* pdu: cabecera de 6 octetos y orden en claro, integra con las claves que ella misma elige. */
static nas_event_t secure(nas_ue_t *ue, const uint8_t *pdu, size_t length, uint8_t *out, size_t *out_length)
{
	const uint8_t *msg = pdu + 6;
	const size_t size = length - 6;
	uint8_t key_int[16], mac[4];
	/* La red la repite con otro contador si pierde nuestra confirmacion. */
	const bool again = !ue->fresh;
	if (size < 5 || msg[0] != EMM || msg[1] != SECURITY_COMMAND || (again && !ue->secure) || (msg[3] & 0xf) != ue->ksi)
		return NAS_IGNORED;
	const uint32_t count = again ? estimate(ue, pdu[5]) : pdu[5];
	const uint8_t cipher = msg[2] >> 4 & 7, integrity = msg[2] & 7, replayed = msg[4];
	if (replayed < 2 || size < 5u + replayed) return NAS_IGNORED;
	/* Solo EIA2: aceptar EIA0 dejaria la conexion sin autenticar. */
	if (integrity != 2 || (cipher != 0 && cipher != 2)) return refuse(23, out, out_length);
	nas_key(ue->kasme, 2, integrity, key_int);
	nas_eia2(key_int, count, 0, 1, pdu + 5, length - 5, mac);
	if (!equal(mac, pdu + 1, 4)) {
		wipe(key_int, sizeof(key_int));
		return again ? NAS_IGNORED : refuse(24, out, out_length);
	}
	/* Lo que la red dice haber recibido debe ser lo que enviamos, o alguien rebajo las capacidades. */
	uint8_t altered = (uint8_t)((msg[5] ^ CAPABILITY_EEA) | (msg[6] ^ CAPABILITY_EIA));
	for (unsigned i = 2; i < replayed; i++) altered |= msg[5 + i];
	if (altered) { wipe(key_int, sizeof(key_int)); return refuse(23, out, out_length); }

	memcpy(ue->key_int, key_int, 16);
	wipe(key_int, sizeof(key_int));
	nas_key(ue->kasme, 1, cipher, ue->key_enc);
	ue->cipher = cipher;
	ue->downlink = count + 1;
	if (!again) ue->uplink = 0;
	ue->kenb_count = ue->uplink;
	ue->secure = true;
	ue->fresh = false;
	aka_forget_challenge(ue->sim);

	uint8_t *p = out + 6;
	*p++ = EMM;
	*p++ = SECURITY_COMPLETE;
	for (size_t i = 5u + replayed; i < size; i++) if (msg[i] == 0xc1) {
		*p++ = 0x23;
		p = put_digits(p, ue->config.imeisv, 3);
		break;
	}
	*out_length = protect(ue, NEW_CONTEXT_CIPHERED, out, (size_t)(p - out - 6));
	return NAS_REPLY;
}

/* Recorre IE opcionales. fixed enumera los de un valor sin longitud, como pares tipo y tamano total. */
static const uint8_t *next_ie(const uint8_t **p, const uint8_t *end, const uint8_t *fixed, uint8_t *type, size_t *size)
{
	while (*p < end) {
		const uint8_t *ie = *p;
		size_t total = 1, value = 0;
		*type = *ie;
		if (*ie < 0x80) {
			const uint8_t *f = fixed;
			while (*f && *f != *ie) f += 2;
			if (*f) { total = f[1]; value = 1; }
			else if (end - ie < 2) return NULL;
			else if ((*ie & 0x78) == 0x78) {
				if (end - ie < 3) return NULL;
				value = 3;
				total = 3u + ((size_t)ie[1] << 8 | ie[2]);
			} else { value = 2; total = 2u + ie[1]; }
		}
		if (total > (size_t)(end - ie)) return NULL;
		*p = ie + total;
		if (!value) continue;
		*size = total - value;
		return ie + value;
	}
	return NULL;
}

static void read_options(nas_ue_t *ue, const uint8_t *p, const uint8_t *end)
{
	if (p >= end) return;
	p++; /* protocolo de configuracion */
	while (end - p >= 3 && end - p >= 3 + p[2]) {
		const unsigned id = (unsigned)p[0] << 8 | p[1];
		if (id == 0x000d && p[2] == 4) memcpy(ue->dns, p + 3, 4);
		if (id == 0x0010 && p[2] == 2) ue->mtu = (uint16_t)(p[3] << 8 | p[4]);
		p += 3 + p[2];
	}
}

static nas_event_t accept(nas_ue_t *ue, const uint8_t *msg, size_t length, uint8_t *out, size_t *out_length)
{
	static const uint8_t emm_fixed[] = { 0x13, 6, 0x53, 2, 0x17, 2, 0x59, 2, 0 };
	static const uint8_t esm_fixed[] = { 0x58, 2, 0x32, 2, 0 };
	const uint8_t *p = msg + 2, *const end = msg + length, *value;
	uint8_t type, guti[11] = { 0 }, address[4] = { 0 };
	size_t size;
	bool new_guti = false;
	/* Resultado, T3412, lista TAI y contenedor ESM. */
	if (end - p < 3 || ((*p & 7) != 1 && (*p & 7) != 2) || end - p < 5 + p[2]) return NAS_IGNORED;
	p += 3 + p[2];
	const size_t inner = (size_t)p[0] << 8 | p[1];
	const uint8_t *e = p + 2;
	if (inner > (size_t)(end - e)) return NAS_IGNORED;
	const uint8_t *const esm_end = e + inner;
	/* Portadora predeterminada: QoS, APN y direccion, los tres con longitud. */
	if (inner < 3 || (e[0] & 0xf) != ESM || e[0] >> 4 < 5 || e[1] != PTI || e[2] != BEARER_REQUEST) return NAS_IGNORED;
	const uint8_t bearer = e[0] >> 4;
	e += 3;
	for (unsigned i = 0; i < 2; i++) {
		if (e >= esm_end || esm_end - e < 1 + e[0]) return NAS_IGNORED;
		e += 1 + e[0];
	}
	if (esm_end - e < 6 || e[0] != 5 || (e[1] & 7) != 1) return NAS_IGNORED;
	memcpy(address, e + 2, 4);
	e += 6;
	if (!(address[0] | address[1] | address[2] | address[3])) return NAS_IGNORED;

	p = esm_end;
	while ((value = next_ie(&p, end, emm_fixed, &type, &size)) != NULL)
		if (type == 0x50 && size == sizeof(guti) && (value[0] & 7) == 6) { memcpy(guti, value, size); new_guti = true; }
	while ((value = next_ie(&e, esm_end, esm_fixed, &type, &size)) != NULL)
		if (type == 0x27) read_options(ue, value, value + size);

	if (new_guti) { memcpy(ue->guti, guti, sizeof(guti)); ue->has_guti = true; }
	memcpy(ue->ip, address, 4);
	ue->bearer = bearer;
	ue->state = NAS_UE_REGISTERED;
	const uint8_t reply[] = { EMM, ATTACH_COMPLETE, 0, 3, (uint8_t)(bearer << 4 | ESM), 0, BEARER_ACCEPT };
	memcpy(out + 6, reply, sizeof(reply));
	*out_length = protect(ue, CIPHERED, out, sizeof(reply));
	return *out_length ? NAS_ATTACHED : NAS_IGNORED;
}

static nas_event_t information(nas_ue_t *ue, const uint8_t *msg, uint8_t *out, size_t *out_length)
{
	/* DNS, direccion por NAS y MTU; nada mas que lo que se usa. */
	static const uint8_t options[] = { 0x27, 10, 0x80, 0, 0x0a, 0, 0, 0x0d, 0, 0, 0x10, 0 };
	const char *apn = ue->config.apn;
	uint8_t *p = out + 6;
	*p++ = ESM;
	*p++ = msg[1];
	*p++ = INFORMATION_RESPONSE;
	if (*apn) {
		*p++ = 0x28;
		*p++ = (uint8_t)(strlen(apn) + 1);
		uint8_t *label = p++;
		*label = 0;
		for (; *apn; apn++) {
			if (*apn == '.') { label = p++; *label = 0; }
			else { *p++ = (uint8_t)*apn; ++*label; }
		}
	}
	memcpy(p, options, sizeof(options));
	p += sizeof(options);
	*out_length = protect(ue, CIPHERED, out, (size_t)(p - out - 6));
	return *out_length ? NAS_REPLY : NAS_IGNORED;
}

static nas_event_t reject(nas_ue_t *ue, const uint8_t *msg, size_t length)
{
	ue->cause = msg[1] == AUTH_REJECT ? 0 : msg[2];
	if (msg[1] == ATTACH_REJECT && length >= 10 && msg[3] == 0x78 && msg[8] == PDN_REJECT) ue->esm_cause = msg[9];
	ue->state = NAS_UE_IDLE;
	return NAS_REJECTED;
}

static nas_event_t identity(nas_ue_t *ue, uint8_t type, bool protected, uint8_t *out, size_t *out_length)
{
	/* Sin seguridad solo se entrega la IMSI, nunca el equipo (TS 24.301 4.4.4.2). */
	uint8_t *start = protected ? out + 6 : out, *p = start;
	if (type != 1 && !(protected && type == 3)) return NAS_IGNORED;
	*p++ = EMM;
	*p++ = IDENTITY_RESPONSE;
	p = put_digits(p, type == 1 ? ue->config.imsi : ue->config.imeisv, type);
	*out_length = protected ? protect(ue, CIPHERED, out, (size_t)(p - start)) : (size_t)(p - start);
	return *out_length ? NAS_REPLY : NAS_IGNORED;
}

static nas_event_t handle(nas_ue_t *ue, const uint8_t *msg, size_t length, bool protected, uint8_t *out, size_t *out_length)
{
	const bool waiting = ue->state == NAS_UE_WAITING;
	if (length < 2) return NAS_IGNORED;
	if ((msg[0] & 0xf) == ESM) {
		if (protected && length >= 3 && waiting && msg[1] == PTI && msg[2] == INFORMATION_REQUEST)
			return information(ue, msg, out, out_length);
		return NAS_IGNORED;
	}
	if (msg[0] != EMM) return NAS_IGNORED;
	switch (msg[1]) {
	case AUTH_REQUEST: return authenticate(ue, msg, length, out, out_length);
	case IDENTITY_REQUEST: return length < 3 ? NAS_IGNORED : identity(ue, msg[2] & 7, protected, out, out_length);
	case AUTH_REJECT: return waiting ? reject(ue, msg, length) : NAS_IGNORED;
	case ATTACH_REJECT:
		/* La causa 25 sin proteccion no es creible (4.4.4.2). */
		return waiting && length >= 3 && (protected || msg[2] != 25) ? reject(ue, msg, length) : NAS_IGNORED;
	case ATTACH_ACCEPT:
		/* Repetido tras el alta: la red no recibio la confirmacion. */
		return protected ? accept(ue, msg, length, out, out_length) : NAS_IGNORED;
	case DETACH_REQUEST:
		if (!protected || ue->state != NAS_UE_REGISTERED) return NAS_IGNORED;
		out[6] = EMM;
		out[7] = DETACH_ACCEPT;
		*out_length = protect(ue, CIPHERED, out, 2);
		ue->state = NAS_UE_IDLE;
		return NAS_DETACHED;
	default: return NAS_IGNORED;
	}
}

nas_event_t nas_ue_receive(nas_ue_t *ue, const uint8_t *pdu, size_t length, uint8_t out[NAS_UE_MAX_REPLY],
			   size_t *out_length)
{
	uint8_t mac[4];
	if (!ue || !out || !out_length) return NAS_IGNORED;
	*out_length = 0;
	if (!pdu || length < 2 || length > NAS_UE_MAX_PDU || ue->state == NAS_UE_IDLE || (pdu[0] & 0xf) != EMM)
		return NAS_IGNORED;
	const unsigned type = pdu[0] >> 4;
	/* Con seguridad activa se descarta todo lo que no venga autenticado. */
	if (type == 0) return ue->secure ? NAS_IGNORED : handle(ue, pdu, length, false, out, out_length);
	if (length < 8) return NAS_IGNORED;
	if (type == NEW_CONTEXT) return secure(ue, pdu, length, out, out_length);
	if (!ue->secure || (type != PROTECTED && type != CIPHERED)) return NAS_IGNORED;

	const uint32_t count = estimate(ue, pdu[5]);
	if (count > 0xffffffu) return NAS_IGNORED;
	nas_eia2(ue->key_int, count, 0, 1, pdu + 5, length - 5, mac);
	if (!equal(mac, pdu + 1, 4)) return NAS_IGNORED;
	ue->downlink = count + 1;
	memcpy(ue->plain, pdu + 6, length - 6);
	if (type == CIPHERED && ue->cipher == 2) nas_eea2(ue->key_enc, count, 0, 1, ue->plain, length - 6);
	const nas_event_t event = handle(ue, ue->plain, length - 6, true, out, out_length);
	wipe(ue->plain, length);
	return event;
}

size_t nas_ue_detach(nas_ue_t *ue, uint8_t out[NAS_UE_MAX_REPLY])
{
	if (!ue || ue->state != NAS_UE_REGISTERED) return 0;
	uint8_t *p = out + 6;
	*p++ = EMM;
	*p++ = DETACH_REQUEST;
	*p++ = (uint8_t)(ue->ksi << 4 | 9);
	p = put_identity(ue, p);
	ue->state = NAS_UE_IDLE;
	return protect(ue, CIPHERED, out, (size_t)(p - out - 6));
}

void nas_ue_close(nas_ue_t *ue)
{
	if (ue) wipe(ue, sizeof(*ue));
}
