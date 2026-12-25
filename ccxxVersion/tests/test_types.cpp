#include "test.hpp"

#include "xboom/types.hpp"

#include <array>
#include <string>
#include <vector>

namespace xboom::test {

void type_tests() {
  const auto address = BluetoothAddress::parse("54:15:89:22:C5:D9");
  CHECK(address.has_value());
  CHECK_EQ(address->to_string(), std::string("54:15:89:22:C5:D9"));
  CHECK_EQ(address->bytes()[0], Byte{0x54});
  CHECK_EQ(address->bytes()[5], Byte{0xD9});

  const auto lower = BluetoothAddress::parse(" 54-15-89-22-c5-d9 ");
  CHECK(lower.has_value());
  CHECK(*lower == *address);

  CHECK(!BluetoothAddress::parse("").has_value());
  CHECK(!BluetoothAddress::parse("54:15:89:22:C5").has_value());
  CHECK(!BluetoothAddress::parse("54:15:89:22:C5:DZ").has_value());
  CHECK(!BluetoothAddress::parse("54:15:89:22:C5:D9:00").has_value());
  CHECK(!BluetoothAddress::parse("54158922C5D9").has_value());

  std::vector<Byte> bytes = {1, 2, 3};
  ByteSpan span(bytes);
  CHECK_EQ(span.size(), std::size_t{3});
  CHECK_EQ(span[1], Byte{2});
  CHECK_EQ(span.data(), bytes.data());

  std::array<Byte, 2> fixed = {4, 5};
  ByteSpan fixed_span(fixed);
  CHECK_EQ(fixed_span.size(), std::size_t{2});
  CHECK_EQ(fixed_span[0], Byte{4});

  MutableByteSpan mutable_span(bytes);
  mutable_span[0] = 9;
  CHECK_EQ(bytes[0], Byte{9});
}

} // namespace xboom::test
