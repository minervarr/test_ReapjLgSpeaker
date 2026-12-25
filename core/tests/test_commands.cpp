#include "test.hpp"

#include "xboom/commands.hpp"

#include <set>
#include <stdexcept>
#include <vector>

namespace xboom::test {

namespace {

using xboom::Byte;
namespace cmd = xboom::commands;

template <typename Fn>
bool throws_invalid(Fn&& fn) {
  try {
    fn();
  } catch (const std::invalid_argument&) {
    return true;
  }
  return false;
}

} // namespace

void command_tests() {
  {
    const auto a = cmd::lighting_theme(16);
    CHECK_EQ(a.size(), std::size_t{1});
    CHECK_EQ(a[0].cmd, Byte{0x49});
    CHECK((a[0].payload == std::vector<Byte>{0x00, 16}));
    CHECK(!a[0].fixed_major.has_value());
    CHECK_EQ(a[0].label, std::string("lighting theme 16"));
  }
  {
    const auto a = cmd::lighting_theme(16, 1);
    CHECK_EQ(a.size(), std::size_t{2});
    CHECK((a[1].payload == std::vector<Byte>{0x03, 0x01}));
    CHECK_EQ(a[1].label, std::string("party beat/flicker on"));
  }
  {
    const auto a = cmd::jellybean(21, 2, true);
    CHECK_EQ(a.size(), std::size_t{2});
    CHECK((a[0].payload == std::vector<Byte>{0x00, 26}));
    CHECK((a[1].payload == std::vector<Byte>{0x07, 2, 1, 21}));
    CHECK(throws_invalid([] { cmd::jellybean(21, 3); }));
  }
  {
    const auto a = cmd::lighting_refresh();
    CHECK_EQ(a.size(), std::size_t{4});
    CHECK(a[2].payload.empty());
  }
  {
    const auto a = cmd::eq_preset(0x88);
    CHECK_EQ(a[0].cmd, Byte{0x1F});
    CHECK((a[0].payload == std::vector<Byte>{0x00, 0x88}));
    CHECK_EQ(a[0].label, std::string("EQ preset 0x88"));
    const auto status = cmd::eq_status();
    CHECK((status[0].payload == std::vector<Byte>{0x00}));
    const auto reset = cmd::eq_reset();
    CHECK_EQ(reset[0].cmd, Byte{0x6B});
  }
  {
    const auto on = cmd::sleep_timer(30);
    CHECK((on[0].payload == std::vector<Byte>{0x01, 30}));
    CHECK(on[0].fixed_major.has_value());
    CHECK_EQ(*on[0].fixed_major, Byte{0x0D});
    const auto off = cmd::sleep_timer(0);
    CHECK((off[0].payload == std::vector<Byte>{0x00, 0x00}));
    CHECK(throws_invalid([] { cmd::sleep_timer(256); }));
    CHECK(throws_invalid([] { cmd::sleep_timer(-1); }));
  }
  {
    const auto t = cmd::settings_toggle(0x06, true);
    CHECK_EQ(t[0].cmd, Byte{0x06});
    CHECK((t[0].payload == std::vector<Byte>{1}));
    CHECK_EQ(*t[0].fixed_major, Byte{0x0D});
    CHECK_EQ(t[0].label, std::string("enable 0x0d/0x06"));
    const auto e = cmd::settings_enum(0x49, 2);
    CHECK_EQ(e[0].label, std::string("set 0x0d/0x49 to 2"));
  }
  {
    std::set<Byte> seen;
    for (const auto& row : cmd::settings()) {
      CHECK(seen.insert(row.cmd).second);
      CHECK(!row.group.empty());
      if (row.kind == cmd::SettingKind::Enum) {
        CHECK(!row.options.empty());
      }
      CHECK(row.minimum <= row.maximum);
    }
    CHECK_EQ(cmd::settings().size(), std::size_t{19});
  }
}

} // namespace xboom::test
