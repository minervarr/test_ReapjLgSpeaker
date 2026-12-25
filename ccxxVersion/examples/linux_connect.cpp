// Minimal library usage example. This is not a product CLI: it has no
// argument parser, no menus and no configuration files. Replace the address
// below, build, and run it while the speaker is paired and not connected to
// the phone app.
//
// It sends only the automatic keepalive/App Connect ack and two read-only
// queries. It does not change volume, lighting or any device setting.

#include "xboom/classify.hpp"
#include "xboom/frame.hpp"
#include "xboom/platform/linux/rfcomm.hpp"
#include "xboom/runner.hpp"
#include "xboom/session.hpp"

#include <chrono>
#include <iostream>
#include <thread>
#include <vector>

int main() {
  using namespace std::chrono_literals;

  const auto address = xboom::BluetoothAddress::parse("AA:BB:CC:DD:EE:FF");
  if (!address.has_value()) {
    std::cerr << "edit the example address first\n";
    return 1;
  }

  xboom::platform::linux_os::ConnectOptions options;
  options.address = *address;
  options.connect_timeout = std::chrono::seconds(8);

  try {
    xboom::platform::linux_os::ConnectedSpeaker speaker =
        xboom::platform::linux_os::connect_speaker(options);

    std::cout << "connected on RFCOMM channel " << speaker.channel << '\n';

    xboom::RunnerCallbacks callbacks;
    callbacks.on_frame = [](const xboom::Frame& frame) {
      const xboom::FrameClassification info =
          xboom::classify(frame, xboom::Direction::Inbound);
      std::cout << "rx " << xboom::to_hex(frame.raw) << "  " << info.label
                << '\n';
    };
    callbacks.on_closed = [] { std::cout << "link closed\n"; };
    callbacks.on_error = [](const xboom::IoResult& error) {
      std::cerr << "transport error " << static_cast<int>(error.status)
                << " errno=" << error.system_error << '\n';
    };

    xboom::SessionRunner runner(std::move(speaker.transport), {}, callbacks);

    // Probe bytes may contain an App Connect request. Feed them before
    // starting the reader so the handshake is not lost.
    std::vector<xboom::Frame> automatic;
    if (!speaker.initial_bytes.empty()) {
      xboom::IngestResult ingested = runner.session().ingest(
          xboom::ByteSpan(speaker.initial_bytes), xboom::Clock::now());
      automatic = std::move(ingested.automatic_outbound);
      for (const xboom::Frame& frame : ingested.frames) {
        callbacks.on_frame(frame);
      }
    }

    runner.start();
    for (const xboom::Frame& frame : automatic) {
      (void)runner.send(frame);
    }

    (void)runner.send(runner.session().build_query_controller());
    (void)runner.send(runner.session().build_query_device());

    std::this_thread::sleep_for(1s);
    runner.stop();
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
  return 0;
}
