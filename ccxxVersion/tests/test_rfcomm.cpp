#include "test.hpp"

#include "xboom/frame.hpp"
#include "xboom/types.hpp"

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <deque>
#include <utility>
#include <vector>

#ifdef XBOOM_HAVE_PLATFORM_LINUX
#include "xboom/platform/linux/rfcomm.hpp"
#endif

namespace xboom::test {
namespace {

#ifdef XBOOM_HAVE_PLATFORM_LINUX
class ProbeTransport final : public ITransport {
public:
  IoResult send_all(ByteSpan data) override {
    sent.insert(sent.end(), data.begin(), data.end());
    return {IoStatus::Ok, data.size(), 0};
  }

  IoResult receive_some(MutableByteSpan buffer,
                        std::chrono::milliseconds) override {
    if (incoming.empty()) {
      return {IoStatus::Timeout, 0, 0};
    }
    std::vector<Byte> chunk = std::move(incoming.front());
    incoming.pop_front();
    const std::size_t count = std::min(buffer.size(), chunk.size());
    for (std::size_t index = 0; index < count; ++index) {
      buffer[index] = chunk[index];
    }
    if (count < chunk.size()) {
      incoming.push_front(std::vector<Byte>(
          chunk.begin() + static_cast<std::ptrdiff_t>(count), chunk.end()));
    }
    return {IoStatus::Ok, count, 0};
  }

  void close() noexcept override {
    open = false;
  }
  bool is_open() const noexcept override {
    return open;
  }

  std::vector<Byte> sent;
  std::deque<std::vector<Byte>> incoming;
  bool open = true;
};
#endif

} // namespace

void rfcomm_tests() {
#ifdef XBOOM_HAVE_PLATFORM_LINUX
  using xboom::platform::linux_os::channel_plan;
  using xboom::platform::linux_os::ConnectOptions;
  using xboom::platform::linux_os::RfcommError;
  using xboom::platform::linux_os::RfcommErrorCode;

  const auto address = BluetoothAddress::parse("54:15:89:22:C5:D9");
  CHECK(address.has_value());

  ConnectOptions options;
  options.address = *address;

  const std::vector<int> default_plan = channel_plan(options);
  CHECK_EQ(default_plan.size(), std::size_t{30});
  CHECK_EQ(default_plan[0], 1);
  CHECK_EQ(default_plan[1], 2);
  CHECK_EQ(default_plan[2], 4);
  CHECK_EQ(default_plan[3], 13);
  for (int channel = 1; channel <= 30; ++channel) {
    CHECK_EQ(std::count(default_plan.begin(), default_plan.end(), channel),
             std::ptrdiff_t{1});
  }

  options.scan_all = false;
  const std::vector<int> preferred_only = channel_plan(options);
  CHECK_EQ(preferred_only, std::vector<int>({1, 2, 4, 13}));

  options.channel = 5;
  CHECK_EQ(channel_plan(options), std::vector<int>({5}));

  options.channel = 0;
  CHECK_THROWS_AS(channel_plan(options), RfcommError);
  try {
    (void)channel_plan(options);
  } catch (const RfcommError& error) {
    CHECK(error.code() == RfcommErrorCode::InvalidChannel);
  }

  options.channel = 31;
  CHECK_THROWS_AS(channel_plan(options), RfcommError);

  options.channel = 0;
  CHECK_THROWS_AS(xboom::platform::linux_os::RfcommTransport::connect(
                      *address, 0, std::chrono::milliseconds(1)),
                  RfcommError);

  {
    ProbeTransport transport;
    const std::vector<Byte> volume =
        build_frame(0x07, 0x02, std::vector<Byte>{0x1E, 0x0F});
    transport.incoming.push_back(volume);
    std::vector<Byte> received;
    CHECK(xboom::platform::linux_os::probe_protocol(
        transport, std::chrono::milliseconds(100), &received));
    CHECK_EQ(transport.sent, build_frame(0x00, 0x0B));
    CHECK_EQ(received, volume);
  }

  {
    ProbeTransport transport;
    std::vector<Byte> received;
    CHECK(!xboom::platform::linux_os::probe_protocol(
        transport, std::chrono::milliseconds(5), &received));
    CHECK_EQ(transport.sent, build_frame(0x00, 0x0B));
    CHECK(received.empty());
  }
#else
  // The Linux platform target is optional. Keep the test group present so the
  // harness output stays stable on systems without BlueZ headers.
  CHECK(true);
#endif
}

} // namespace xboom::test
