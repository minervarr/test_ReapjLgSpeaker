#include "test.hpp"

#include "xboom/types.hpp"

#include <array>
#include <string>
#include <vector>

namespace xboom::test {

void type_tests() {
  const auto address = BluetoothAddress::parse("AA:BB:CC:DD:EE:01");
  CHECK(address.has_value());
  CHECK_EQ(address->to_string(), std::string("AA:BB:CC:DD:EE:01"));
  CHECK_EQ(address->bytes()[0], Byte{0xAA});
  CHECK_EQ(address->bytes()[5], Byte{0x01});

  const auto lower = BluetoothAddress::parse(" AA-BB-CC-DD-EE-01 ");
  CHECK(lower.has_value());
  CHECK(*lower == *address);

  CHECK(!BluetoothAddress::parse("").has_value());
  CHECK(!BluetoothAddress::parse("AA:BB:CC:DD:EE").has_value());
  CHECK(!BluetoothAddress::parse("AA:BB:CC:DD:EE:0Z").has_value());
  CHECK(!BluetoothAddress::parse("AA:BB:CC:DD:EE:01:00").has_value());
  CHECK(!BluetoothAddress::parse("AABBCCDDEE01").has_value());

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
