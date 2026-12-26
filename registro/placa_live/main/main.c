#include "nas_ue.h"

#include "driver/uart.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "lwip/netif.h"
#include "lwip/sockets.h"
#include "lwip/tcpip.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include "lwip/inet.h"
#include <string.h>
#include <unistd.h>

#if !CHECKSUM_CHECK_IP || !CHECKSUM_CHECK_UDP || LWIP_TCPIP_CORE_LOCKING
#error "El banco requiere checksums de entrada y callbacks en la cola TCPIP"
#endif

typedef struct {
    uint8_t copies[2][AKA_RECORD_SIZE];
    bool present[2];
} lab_storage_t;

static lab_storage_t storage;
static aka_sim_t sim;
static nas_ue_t ue;

/* Convierte hex de la fixture sin exponer bytes por UART. */
static size_t parse_hex(const char *hex, uint8_t *out, size_t capacity)
{
    size_t length = 0;
    if (!hex) return 0;
    while (*hex) {
        unsigned value = 0;
        for (unsigned i = 0; i < 2; ++i) {
            const char c = hex[i];
            if (c >= '0' && c <= '9') value = value * 16u + (unsigned)(c - '0');
            else if (c >= 'a' && c <= 'f') value = value * 16u + (unsigned)(c - 'a') + 10u;
            else if (c >= 'A' && c <= 'F') value = value * 16u + (unsigned)(c - 'A') + 10u;
            else return SIZE_MAX;
        }
        if (length >= capacity) return SIZE_MAX;
        out[length++] = (uint8_t)value;
        hex += 2;
    }
    return length;
}

/* Guarda en RAM volatil las copias de contador AKA de esta prueba. */
static int storage_read(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy,
                        uint8_t record[AKA_RECORD_SIZE])
{
    lab_storage_t *mem = arg;
    (void)tag;
    if (copy > 1 || !mem->present[copy]) return 0;
    memcpy(record, mem->copies[copy], AKA_RECORD_SIZE);
    return 1;
}

/* Mantiene en RAM las escrituras AKA; no usa NVS ni almacenamiento persistente. */
static bool storage_write(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy,
                          const uint8_t record[AKA_RECORD_SIZE])
{
    lab_storage_t *mem = arg;
    (void)tag;
    if (copy > 1) return false;
    memcpy(mem->copies[copy], record, AKA_RECORD_SIZE);
    mem->present[copy] = true;
    return true;
}

/* Usa el perfil ficticio de pruebas/prueba.c sin acceder a una SIM externa. */
static bool initialize_lab(void)
{
    static const nas_ue_config_t config = {
        "001010000000001", "0010100000000101", "go.mono", { 0x00, 0xf1, 0x10 }
    };
    uint8_t k[16], opc[16];
    static const aka_storage_t callbacks = { storage_read, storage_write, &storage };
    memset(&storage, 0, sizeof(storage));
    if (parse_hex("465b5ce8b199b49faa5f0a2ee238a6bc", k, sizeof(k)) != sizeof(k)) return false;
    if (parse_hex("cd63cb71954a9f4e48a5994e37a02baf", opc, sizeof(opc)) != sizeof(opc)) return false;
    if (aka_open(&sim, k, opc, &callbacks) != AKA_OK) return false;
    return nas_ue_init(&ue, &sim, &config);
}

enum {
    NONCE = 16, QUESTION = 1 + NONCE, ANSWER = QUESTION + NONCE,
    HEADERS = 20 + 8, FRAME = HEADERS + ANSWER,
    SOURCE_PORT = 41000, PEER_PORT = 42000, UART_WAIT_MS = 20000
};

typedef struct {
    uint16_t size;
    uint8_t data[FRAME];
} packet_t;

static struct netif link_ip;
static QueueHandle_t outgoing;
static const nas_ue_t *const session = &ue;
static bool installed;

/* Sin MTU anunciada se aplica el comportamiento IPv4 por defecto de lwIP. */
static bool registered(void)
{
    return ue.state == NAS_UE_REGISTERED && ue.secure && ue.bearer >= 5 && ue.bearer <= 15 &&
           ue.ip[0] && ue.ip[0] != 127 && ue.ip[0] < 224 && (!ue.mtu || ue.mtu >= FRAME);
}

/* Solo permite el transporte con la portadora registrada y la interfaz instalada. */
static bool online(void)
{
    return installed && outgoing && registered();
}

/* Copia la cadena completa de pbuf antes de que lwIP la libere. */
static err_t write_packet(struct netif *iface, struct pbuf *p, const ip4_addr_t *dst)
{
    (void)dst;
    if (!online() || iface != &link_ip) return ERR_IF;
    packet_t frame = { .size = p->tot_len };
    if (frame.size > FRAME || pbuf_copy_partial(p, frame.data, frame.size, 0) != frame.size)
        return ERR_BUF;
    return xQueueSend(outgoing, &frame, 0) == pdTRUE ? ERR_OK : ERR_MEM;
}

/* El enlace UART transporta IPv4 directamente sin cabecera Ethernet ni ARP. */
static err_t init_link(struct netif *iface)
{
    iface->name[0] = 'u';
    iface->name[1] = 's';
    iface->mtu = session->mtu;
    iface->flags = 0;
    iface->output = write_packet;
    return ERR_OK;
}

/* El hilo TCPIP es el unico que modifica la interfaz y la ruta del banco. */
static void add_link(void *arg)
{
    (void)arg;
    ip4_addr_t ip, mask, gw;
    IP4_ADDR(&ip, session->ip[0], session->ip[1], session->ip[2], session->ip[3]);
    IP4_ADDR(&mask, 255, 255, 255, 255);
    ip4_addr_set_zero(&gw);
    if (!netif_add(&link_ip, &ip, &mask, &gw, NULL, init_link, tcpip_input)) return;
    netif_set_default(&link_ip);
    netif_set_link_up(&link_ip);
    netif_set_up(&link_ip);
    installed = true;
}

/* Retira la ruta antes de destruir la cola usada por el callback de salida. */
static void remove_link(void *arg)
{
    (void)arg;
    netif_set_down(&link_ip);
    netif_set_link_down(&link_ip);
    netif_remove(&link_ip);
    installed = false;
}

/* La prueba exige checksum UDP presente aun cuando IPv4 admite el valor cero. */
static err_t inject(const uint8_t *data)
{
    if (!online()) return ERR_IF;
    if (data[0] != 0x45 || data[9] != IPPROTO_UDP || (!data[26] && !data[27])) return ERR_VAL;
    struct pbuf *p = pbuf_alloc(PBUF_RAW, FRAME, PBUF_RAM);
    if (!p) return ERR_MEM;
    err_t status = pbuf_take(p, data, FRAME);
    if (status == ERR_OK) status = link_ip.input(p, &link_ip);
    if (status != ERR_OK) pbuf_free(p);
    return status;
}

/* Ejercita ambas puertas antes del alta y despues de retirar el enlace. */
static bool closed_link(const nas_ue_t *device)
{
    uint8_t data[FRAME] = { 0x45 };
    struct pbuf probe = { .payload = data, .len = FRAME, .tot_len = FRAME };
    const err_t rx = inject(data);
    const err_t tx = write_packet(&link_ip, &probe, NULL);
    return device->state != NAS_UE_REGISTERED && !installed && !outgoing && rx == ERR_IF && tx == ERR_IF;
}

/* El paquete publicado debe proceder del socket y conservar el contenido enviado. */
static bool send_packet(int fd, const uint8_t *payload, size_t length)
{
    packet_t frame;
    if (send(fd, payload, length, 0) != (ssize_t)length ||
        xQueueReceive(outgoing, &frame, pdMS_TO_TICKS(1000)) != pdTRUE ||
        frame.size != HEADERS + length || memcmp(frame.data + HEADERS, payload, length))
        return false;
    printf("TX ");
    for (unsigned i = 0; i < frame.size; ++i) printf("%02x", frame.data[i]);
    printf("\n");
    return fflush(stdout) == 0;
}

/* El callback queda detras de tcpip_input en la misma cola FIFO de lwIP. */
static void barrier(void *arg)
{
    (void)arg;
}

/* Comprueba la ausencia de datagramas sin consumir silenciosamente un duplicado. */
static bool empty_socket(int fd)
{
    uint8_t byte;
    return recv(fd, &byte, 1, MSG_DONTWAIT) == -1 && (errno == EAGAIN || errno == EWOULDBLOCK);
}


/* Una sola UART recibe comandos y paquetes. Descarta lineas invalidas completas. */
static char line[2 * NAS_UE_MAX_PDU + 64];
static int read_line(TickType_t limit)
{
    static bool discard;
    size_t used = 0;
    const TickType_t start = xTaskGetTickCount();
    for (;;) {
        const TickType_t elapsed = xTaskGetTickCount() - start;
        uint8_t c;
        if ((limit != portMAX_DELAY && elapsed >= limit) ||
            uart_read_bytes(UART_NUM_0, &c, 1, limit == portMAX_DELAY ? limit : limit - elapsed) != 1) {
            if (used) discard = true;
            return 0;
        }
        if (c == '\n') {
            if (discard) {
                discard = false;
                return -1;
            }
            if (used && line[used - 1] == '\r') --used;
            line[used] = 0;
            return 1;
        }
        if (!c || used == sizeof(line) - 1) discard = true;
        if (!discard) line[used++] = (char)c;
    }
}

/* Exige una respuesta del socket conectado y comprueba el eco antes de confirmar. */
static const char *exchange(int fd)
{
    struct sockaddr_in local = { .sin_family = AF_INET, .sin_port = htons(SOURCE_PORT) };
    struct sockaddr_in peer = { .sin_family = AF_INET, .sin_port = htons(PEER_PORT) };
    memcpy(&local.sin_addr.s_addr, ue.ip, sizeof(ue.ip));
    if (inet_pton(AF_INET, "10.45.0.1", &peer.sin_addr) != 1 ||
        bind(fd, (struct sockaddr *)&local, sizeof(local)) ||
        connect(fd, (struct sockaddr *)&peer, sizeof(peer))) return "LOCAL_ERROR";
    uint8_t question[QUESTION] = { 'Q' };
    esp_fill_random(question + 1, NONCE);
    if (!send_packet(fd, question, QUESTION)) return "LOCAL_ERROR";
    int status = read_line(pdMS_TO_TICKS(UART_WAIT_MS));
    if (!status || (status > 0 && !strcmp(line, "TIMEOUT"))) return "NOREPLY";
    uint8_t frame[FRAME], payload[ANSWER + 1];
    if (status < 0 || strncmp(line, "RX ", 3) ||
        parse_hex(line + 3, frame, sizeof(frame)) != FRAME ||
        frame[2] || frame[3] != FRAME || (frame[6] & 0xbf) || frame[7] ||
        frame[24] || frame[25] != ANSWER + 8 || inject(frame) != ERR_OK) return "REJECTED";
    if (tcpip_callback_wait(barrier, NULL) != ERR_OK) return "LOCAL_ERROR";
    if (recv(fd, payload, sizeof(payload), MSG_DONTWAIT) != ANSWER ||
        !empty_socket(fd) || payload[0] != 'R' ||
        memcmp(payload + 1, question + 1, NONCE)) return "REJECTED";
    payload[0] = 'A';
    return send_packet(fd, payload, ANSWER) ? "DONE" : "LOCAL_ERROR";
}

/* Cada DATA instala una ruta temporal que se retira antes de emitir el resultado. */
static const char *data_test(void)
{
    if (!registered()) return closed_link(&ue) ? "BLOCKED" : "LOCAL_ERROR";
    if (installed || outgoing) return "LOCAL_ERROR";
    outgoing = xQueueCreate(1, sizeof(packet_t));
    if (!outgoing) return "LOCAL_ERROR";
    const char *result = "LOCAL_ERROR";
    if (tcpip_callback_wait(add_link, NULL) == ERR_OK && installed) {
        int fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
        if (fd >= 0) {
            result = exchange(fd);
            if (close(fd)) result = "LOCAL_ERROR";
        }
        if (tcpip_callback_wait(remove_link, NULL) != ERR_OK) abort();
    }
    if (uxQueueMessagesWaiting(outgoing)) result = "LOCAL_ERROR";
    vQueueDelete(outgoing);
    outgoing = NULL;
    return result;
}

/* Publica solo la respuesta NAS y los datos de la portadora del banco. */
static void command(void)
{
    static const char *const names[] = {
        "IGNORED", "REPLY", "ATTACHED", "DETACHED", "REJECTED", "FALSE_NETWORK", "LOCAL_ERROR"
    };
    uint8_t pdu[NAS_UE_MAX_PDU], out[NAS_UE_MAX_REPLY];
    size_t length = 0;
    nas_event_t event = NAS_REPLY;
    if (!strcmp(line, "DATA")) {
        puts(data_test());
        return;
    }
    if (!strcmp(line, "ATTACH")) length = nas_ue_attach(&ue, out);
    else if (!strcmp(line, "DETACH")) length = nas_ue_detach(&ue, out);
    else if (!strncmp(line, "DOWN ", 5)) {
        size_t n = parse_hex(line + 5, pdu, sizeof(pdu));
        event = n == SIZE_MAX || !n ? NAS_LOCAL_ERROR : nas_ue_receive(&ue, pdu, n, out, &length);
    } else event = NAS_LOCAL_ERROR;
    printf("%s", names[event]);
    if (length) {
        printf(" out=");
        for (size_t i = 0; i < length; ++i) printf("%02x", out[i]);
    }
    if (ue.state == NAS_UE_REGISTERED)
        printf(" ip=%u.%u.%u.%u bearer=%u mtu=%u", ue.ip[0], ue.ip[1], ue.ip[2], ue.ip[3], ue.bearer, ue.mtu);
    printf(" cause=%u esm=%u sim=%d\n", ue.cause, ue.esm_cause, (int)ue.sim_result);
}

/* Inicializa la consola una sola vez antes de aceptar ordenes del anfitrion. */
void app_main(void)
{
    if (uart_driver_install(UART_NUM_0, 4096, 0, 0, NULL, 0) != ESP_OK ||
        esp_netif_init() != ESP_OK || !initialize_lab()) {
        puts("LOCAL_ERROR");
        fflush(stdout);
        return;
    }
    puts("READY");
    for (;;) {
        fflush(stdout);
        if (read_line(portMAX_DELAY) == 1) command();
        else puts("LOCAL_ERROR");
    }
}

