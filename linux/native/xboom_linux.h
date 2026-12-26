#ifndef XBOOM_LINUX_H
#define XBOOM_LINUX_H

/*
 * Linux half of the C ABI: opens the Bluetooth RFCOMM link (BlueZ) and hands
 * it to the portable core client declared in xboom/c_api.h.
 */

#include "xboom/c_api.h"

#ifdef __cplusplus
extern "C" {
#endif

/*
 * Connects, probes RFCOMM channels, starts the runner, replays probe bytes and
 * sends the read-only full query. Blocking: run it on a worker thread.
 *
 * channel: 0 selects the preferred-channel plan; 1..30 trusts that channel.
 * scan_all: non-zero appends channels 1..30 after the preferred ones.
 * model / volume_state / volume_max / keepalive_ms: 0 keeps the core default.
 */
int32_t xb_client_connect_rfcomm(xb_client* client, const char* address,
                                 int32_t channel, int32_t scan_all,
                                 int32_t connect_timeout_ms,
                                 int32_t probe_timeout_ms, uint8_t model,
                                 uint8_t volume_state, int32_t volume_max,
                                 int32_t keepalive_ms, xb_error* out_error);

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* XBOOM_LINUX_H */
