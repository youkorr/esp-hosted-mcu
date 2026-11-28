/* Diagnostic request over the existing CustomRpc channel. No background
 * task and no additional traffic until the P4 explicitly asks. */
#include <stdint.h>
#include <stddef.h>
#include "esp_log.h"
#include "eh_cp_feat_peer_data.h"

#define PORTALL_DIAG_REQ  0x50444701u
#define PORTALL_DIAG_RESP 0x50444702u

extern int portall_c6_diag_snapshot(char *out, size_t cap);

static void portall_diag_req(uint32_t id, const uint8_t *data, size_t len, void *ctx)
{
    (void)id; (void)ctx;
    if (len != 1 || data == NULL || data[0] != 1) return;
    char report[512];
    int n = portall_c6_diag_snapshot(report, sizeof(report));
    if (n > 0 && n < sizeof(report))
        (void)eh_cp_feat_peer_data_send(PORTALL_DIAG_RESP, (const uint8_t *)report, (size_t)n);
}

void portall_diag_init(void)
{
    esp_err_t err = eh_cp_feat_peer_data_init();
    if (err == ESP_OK)
        err = eh_cp_feat_peer_data_register_callback(PORTALL_DIAG_REQ, portall_diag_req, NULL);
    if (err != ESP_OK) ESP_LOGW("portall.diag", "registration failed: %d", (int)err);
}

static void __attribute__((constructor)) portall_diag_autoreg(void)
{
    portall_diag_init();
}
