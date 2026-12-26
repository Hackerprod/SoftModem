#include "ip_lab.h"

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
#include <string.h>
#include <unistd.h>

#if !CHECKSUM_CHECK_IP || !CHECKSUM_CHECK_UDP || LWIP_TCPIP_CORE_LOCKING
#error "El banco requiere checksums de entrada y callbacks en la cola TCPIP"
#endif

enum {
    NONCE = 16, QUESTION = 1 + NONCE, ANSWER = QUESTION + NONCE,
    HEADERS = 20 + 8, FRAME = HEADERS + ANSWER,
    SOURCE_PORT = 41000, PEER_PORT = 42000, UART_WAIT_MS = 5000
};

typedef struct {
    uint16_t size;
    uint8_t data[FRAME];
} packet_t;

static struct netif link_ip;
static QueueHandle_t outgoing;
static const nas_ue_t *session;
static bool installed, before_ok, active_ok;

/* Solo permite el transporte con la portadora registrada y la interfaz instalada. */
static bool online(void)
{
    return session && session->state == NAS_UE_REGISTERED && installed && outgoing;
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
static bool closed_link(const nas_ue_t *ue)
{
    uint8_t data[FRAME] = { 0x45 };
    struct pbuf probe = { .payload = data, .len = FRAME, .tot_len = FRAME };
    const err_t rx = inject(data);
    const err_t tx = write_packet(&link_ip, &probe, NULL);
    return ue->state == NAS_UE_IDLE && !installed && !outgoing && rx == ERR_IF && tx == ERR_IF;
}

/* Interpreta ambos alfabetos hexadecimales y rechaza cualquier otro caracter. */
static int digit(uint8_t c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/* Lee una linea RX completa con un plazo compartido entre todos sus bytes. */
static bool read_packet(uint8_t *data)
{
    uint8_t line[3 + FRAME * 2 + 1];
    size_t used = 0;
    const TickType_t start = xTaskGetTickCount();
    const TickType_t limit = pdMS_TO_TICKS(UART_WAIT_MS);
    for (;;) {
        const TickType_t elapsed = xTaskGetTickCount() - start;
        uint8_t c;
        if (elapsed >= limit || uart_read_bytes(UART_NUM_0, &c, 1, limit - elapsed) != 1)
            return false;
        if (c == '\n') break;
        if (used == sizeof(line)) return false;
        line[used++] = c;
    }
    if (used && line[used - 1] == '\r') --used;
    if (used != 3 + FRAME * 2 || memcmp(line, "RX ", 3)) return false;
    for (unsigned i = 0; i < FRAME; ++i) {
        int a = digit(line[3 + 2 * i]), b = digit(line[4 + 2 * i]);
        if (a < 0 || b < 0) return false;
        data[i] = (uint8_t)(a * 16 + b);
    }
    return true;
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

/* Procesa tres negativos y un positivo en orden sin reintentar respuestas fallidas. */
static bool exchange(int fd)
{
    struct sockaddr_in local = { .sin_family = AF_INET, .sin_port = htons(SOURCE_PORT) };
    struct sockaddr_in peer = { .sin_family = AF_INET, .sin_port = htons(PEER_PORT) };
    memcpy(&local.sin_addr.s_addr, session->ip, sizeof(session->ip));
    peer.sin_addr.s_addr = htonl(0xc0000201u);
    if (bind(fd, (struct sockaddr *)&local, sizeof(local)) ||
        connect(fd, (struct sockaddr *)&peer, sizeof(peer))) return false;
    uint8_t payload[ANSWER + 1] = { 'Q' };
    esp_fill_random(payload + 1, NONCE);
    if (!send_packet(fd, payload, QUESTION)) return false;
    payload[0] = 'R';
    uint8_t frame[FRAME], tails[4][NONCE];
    for (unsigned i = 0; i < 4; ++i) {
        if (!read_packet(frame) || memcmp(frame + HEADERS, payload, QUESTION)) return false;
        memcpy(tails[i], frame + HEADERS + QUESTION, NONCE);
        for (unsigned j = 0; j < i; ++j)
            if (!memcmp(tails[i], tails[j], NONCE)) return false;
        const err_t expected = i == 2 ? ERR_VAL : ERR_OK;
        if (inject(frame) != expected || tcpip_callback_wait(barrier, NULL) != ERR_OK)
            return false;
        if (i < 3 && !empty_socket(fd)) return false;
    }
    if (recv(fd, payload, sizeof(payload), MSG_DONTWAIT) != ANSWER ||
        memcmp(payload, frame + HEADERS, ANSWER) || !empty_socket(fd)) return false;
    payload[0] = 'A';
    return send_packet(fd, payload, ANSWER);
}

/* El estado de la transcripcion permanece estable mientras se ejecuta la prueba. */
void ip_lab_before(const nas_ue_t *ue)
{
    session = ue;
    before_ok = closed_link(ue);
}

/* Reserva los recursos solo despues de validar la fase de alta completa. */
void ip_lab_active(const nas_ue_t *ue)
{
    if (!before_ok || ue != session || ue->state != NAS_UE_REGISTERED ||
        esp_netif_init() != ESP_OK ||
        uart_driver_install(UART_NUM_0, 1024, 0, 0, NULL, 0) != ESP_OK) return;
    outgoing = xQueueCreate(1, sizeof(packet_t));
    if (outgoing && tcpip_callback_wait(add_link, NULL) == ERR_OK && installed) {
        int fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
        if (fd >= 0) {
            active_ok = exchange(fd);
            if (close(fd) != 0) active_ok = false;
        }
        if (tcpip_callback_wait(remove_link, NULL) != ERR_OK) active_ok = false;
    }
    if (outgoing && !installed) {
        /* No descarta en silencio un paquete extra producido durante el cierre. */
        if (uxQueueMessagesWaiting(outgoing) != 0) active_ok = false;
        vQueueDelete(outgoing);
        outgoing = NULL;
    }
    if (uart_driver_delete(UART_NUM_0) != ESP_OK) active_ok = false;
}

/* El resultado IP depende de la baja validada sin alterar las cuentas NAS. */
void ip_lab_after(const nas_ue_t *ue, bool nas_ok)
{
    const bool post = nas_ok && closed_link(ue);
    printf("IPLAB pre=%d active=%d post=%d %s\n", before_ok, active_ok, post,
           before_ok && active_ok && post ? "PASS" : "FAIL");
}
