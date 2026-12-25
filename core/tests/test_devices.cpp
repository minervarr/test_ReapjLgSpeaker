#include "test.hpp"

#include "xboom/devices.hpp"

namespace xboom::test {

void device_tests() {
  using xboom::devices::DeviceInfo;
  namespace dev = xboom::devices;

  CHECK(dev::is_target_name("LG XBOOM Go PL7"));
  CHECK(dev::is_target_name("lg-speaker"));
  CHECK(dev::is_target_name("A501 something"));
  CHECK(dev::is_target_name("XBOOM 360"));
  CHECK(!dev::is_target_name("Headphones"));
  CHECK(!dev::is_target_name(""));

  DeviceInfo speaker;
  speaker.name = "LG XBOOM Go";
  speaker.paired = true;
  speaker.connected = true;
  speaker.has_spp = true;
  CHECK_EQ(dev::tier(speaker), 0);
  CHECK_EQ(dev::score(speaker), 100 + 40 + 30 + 10);

  DeviceInfo other;
  other.name = "Kitchen radio";
  other.paired = true;
  CHECK_EQ(dev::tier(other), 6);
  other.has_spp = true;
  CHECK_EQ(dev::tier(other), 3);

  DeviceInfo unknown;
  CHECK_EQ(dev::label(unknown), std::string("(no name)"));
  CHECK_EQ(dev::tier(unknown), 8);
  unknown.alias = "xboom party";
  CHECK(dev::is_lg(unknown));
  CHECK_EQ(dev::tier(unknown), 7);
}

} // namespace xboom::test
