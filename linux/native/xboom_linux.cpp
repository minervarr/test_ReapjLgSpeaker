#include "xboom_linux.h"

#include "xboom/c_api_link.hpp"
#include "xboom/platform/linux/rfcomm.hpp"
#include "xboom/types.hpp"

#include <chrono>
#include <exception>
#include <memory>
#include <optional>

namespace {

constexpr int32_t kDefaultConnectTimeoutMs = 8000;
constexpr int32_t kDefaultProbeTimeoutMs = 1500;

} // namespace

extern "C" {

int32_t xb_client_connect_rfcomm(xb_client* client, const char* address,
                                 int32_t channel, int32_t scan_all,
                                 int32_t connect_timeout_ms,
                                 int32_t probe_timeout_ms, uint8_t model,
                                 uint8_t volume_state, int32_t volume_max,
                                 int32_t keepalive_ms, xb_error* out_error) {
  using xboom::capi::report_error;
  if (client == nullptr) {
    report_error(out_error, XB_ERR_INVALID_ARGUMENT, "client is null");
    return XB_ERR_INVALID_ARGUMENT;
  }
  if (address == nullptr || *address == '\0') {
    report_error(out_error, XB_ERR_INVALID_ADDRESS, "address is empty");
    return XB_ERR_INVALID_ADDRESS;
  }
  if (channel < 0 || channel > 30) {
    report_error(out_error, XB_ERR_INVALID_ARGUMENT, "channel must be 0..30");
    return XB_ERR_INVALID_ARGUMENT;
  }
  if (volume_max < 0 || volume_max > 255) {
    report_error(out_error, XB_ERR_INVALID_ARGUMENT,
                 "volume_max must be 0..255");
    return XB_ERR_INVALID_ARGUMENT;
  }
  const std::optional<xboom::BluetoothAddress> parsed =
      xboom::BluetoothAddress::parse(address);
  if (!parsed.has_value()) {
    report_error(out_error, XB_ERR_INVALID_ADDRESS,
                 "expected AA:BB:CC:DD:EE:FF");
    return XB_ERR_INVALID_ADDRESS;
  }
  if (xb_client_connected(client) != 0) {
    report_error(out_error, XB_ERR_ALREADY_CONNECTED, "already connected");
    return XB_ERR_ALREADY_CONNECTED;
  }

  xboom::platform::linux_os::ConnectOptions options;
  options.address = *parsed;
  if (channel > 0) {
    options.channel = channel;
  }
  options.scan_all = scan_all != 0;
  options.connect_timeout = std::chrono::milliseconds{
      connect_timeout_ms > 0 ? connect_timeout_ms : kDefaultConnectTimeoutMs};
  options.probe_timeout = std::chrono::milliseconds{
      probe_timeout_ms > 0 ? probe_timeout_ms : kDefaultProbeTimeoutMs};

  xboom::platform::linux_os::ConnectedSpeaker speaker;
  try {
    speaker = xboom::platform::linux_os::connect_speaker(options);
  } catch (const xboom::platform::linux_os::RfcommError& failure) {
    report_error(out_error, XB_ERR_CONNECT, failure.what(),
                 failure.system_error());
    return XB_ERR_CONNECT;
  } catch (const std::exception& failure) {
    report_error(out_error, XB_ERR_CONNECT, failure.what());
    return XB_ERR_CONNECT;
  }

  xboom::capi::LinkParams params;
  params.model = model;
  params.volume_state = volume_state;
  params.volume_max = volume_max;
  params.keepalive_ms = keepalive_ms;
  params.channel = speaker.channel;
  return xboom::capi::attach_link(client, std::move(speaker.transport),
                                  speaker.initial_bytes, params, out_error);
}

} // extern "C"
