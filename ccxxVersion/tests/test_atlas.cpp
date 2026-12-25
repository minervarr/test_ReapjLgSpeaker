#include "test.hpp"

#include "xboom/atlas.hpp"
#include "xboom/frame.hpp"

#include <algorithm>
#include <cstddef>
#include <string_view>
#include <vector>

namespace xboom::test {

void atlas_tests() {
  CHECK_EQ(outbound_commands().size(), std::size_t{99});
  CHECK(!outbound_commands().empty());
  CHECK(!inbound_commands().empty());

  for (const CommandInfo& command : outbound_commands()) {
    CHECK(!command.name.empty());
    CHECK(!command.feature.empty());
    if (command.major_policy == MajorPolicy::Fixed) {
      CHECK(command.fixed_major == 0x00 || command.fixed_major == 0x0C ||
            command.fixed_major == 0x0D || command.fixed_major == 0x0E ||
            command.fixed_major == 0x41);
    }
  }

  const CommandInfo* volume = find_outbound(0x02, std::nullopt);
  CHECK(volume != nullptr);
  CHECK_EQ(volume->name, std::string_view("volume"));
  CHECK(volume->major_policy == MajorPolicy::Device);
  CHECK(volume->evidence == Evidence::Observed);

  const CommandInfo* sleep = find_outbound(0x14, 0x0D);
  CHECK(sleep != nullptr);
  CHECK_EQ(sleep->name, std::string_view("sleep_timer"));
  const CommandInfo* ack = find_outbound(0x14, 0x00);
  CHECK(ack != nullptr);
  CHECK_EQ(ack->name, std::string_view("app_connect_ack"));
  CHECK(find_outbound(0x14, 0x07) == nullptr);

  const CommandInfo* healing = find_outbound(0x47, std::nullopt);
  CHECK(healing != nullptr);
  CHECK_EQ(healing->name, std::string_view("healing_query"));
  const CommandInfo* healing_fixed = find_outbound(0x47, 0x0D);
  CHECK(healing_fixed != nullptr);
  CHECK_EQ(healing_fixed->name, std::string_view("healing_color"));

  const CommandInfo* lighting = find_outbound(0x49, std::nullopt);
  CHECK(lighting != nullptr);
  CHECK_EQ(lighting->name, std::string_view("lighting_theme"));
  const CommandInfo* led_display = find_outbound(0x49, 0x0D);
  CHECK(led_display != nullptr);
  CHECK_EQ(led_display->name, std::string_view("led_display"));

  CHECK_EQ(find_outbound(0x20, 0x00)->name, std::string_view("peer_info"));
  CHECK_EQ(find_outbound(0x20, 0x0D)->name, std::string_view("karaoke_query"));

  const CommandInfo* info = find_outbound(0x00, 0x0C);
  CHECK(info != nullptr);
  CHECK_EQ(info->name, std::string_view("info_00"));
  const CommandInfo* firmware = find_outbound(0x00, 0x0E);
  CHECK(firmware != nullptr);
  CHECK_EQ(firmware->name, std::string_view("firmware_data"));
  CHECK(find_outbound(0x00, 0x00) == nullptr);

  CHECK_EQ(find_outbound_any(0x46)->name, std::string_view("folder_select"));
  CHECK_EQ(find_outbound(0x46, std::nullopt)->name,
           std::string_view("folder_select"));

  CHECK_EQ(find_outbound(0x10, std::nullopt)->name,
           std::string_view("media_nav_10"));
  CHECK_EQ(find_outbound(0x10, 0x00)->name, std::string_view("list_long_10"));
  CHECK_EQ(find_outbound(0x5A, 0x0D)->name, std::string_view("one_touch_mode"));
  CHECK_EQ(find_outbound(0x5A, 0x41)->name, std::string_view("usb_one_touch"));

  CHECK_EQ(find_inbound(0x0B)->name,
           std::string_view("pause request (inbound)"));
  CHECK_EQ(find_inbound(0x49)->name, std::string_view("lighting state"));
  CHECK(find_inbound(0x99) == nullptr);

  CHECK_EQ(major_for(*sleep, 0x07), Byte{0x0D});
  CHECK_EQ(major_for(*volume, 0x07), Byte{0x07});

  const Risk firmware_risk = risk_of(0x0E, ByteSpan());
  CHECK(firmware_risk.risky);
  CHECK_EQ(firmware_risk.reason, std::string_view("firmware file transfer"));

  const Risk factory_risk = risk_of(0x46, ByteSpan(std::vector<Byte>{1, 0, 0}));
  CHECK(factory_risk.risky);
  CHECK_EQ(factory_risk.reason, std::string_view("factory/reset action"));

  const Risk family_risk = risk_of(0x46, ByteSpan(std::vector<Byte>{0, 1, 2}));
  CHECK(family_risk.risky);
  CHECK_EQ(family_risk.reason,
           std::string_view("factory/reset command family (0x46)"));

  CHECK(!risk_of(0x49, ByteSpan()).risky);

  const std::vector<std::string_view> feature_names = features();
  CHECK(std::is_sorted(feature_names.begin(), feature_names.end()));
  CHECK(std::find(feature_names.begin(), feature_names.end(), "lighting") !=
        feature_names.end());
  CHECK(std::find(feature_names.begin(), feature_names.end(), "settings") !=
        feature_names.end());
  CHECK(std::find(feature_names.begin(), feature_names.end(), "firmware") !=
        feature_names.end());

  CHECK_EQ(static_cast<Byte>(LightingTheme::Party), Byte{16});
  CHECK_EQ(static_cast<Byte>(LightingTheme::Jellybean), Byte{26});
  CHECK_EQ(static_cast<Byte>(LightingMood::Party), Byte{3});
  CHECK_EQ(static_cast<Byte>(JellybeanColor::SourLemon), Byte{22});
  CHECK_EQ(static_cast<Byte>(MyStyleColor::Random), Byte{7});
  CHECK_EQ(static_cast<Byte>(Eq::ChangeSpecificBandLevel), Byte{1});

  CHECK_EQ(to_string(LightingTheme::MyStyle), std::string_view("my style"));
  CHECK_EQ(to_string(LightingMood::NatureBrightness),
           std::string_view("nature brightness"));
  CHECK_EQ(to_string(JellybeanColor::VeryBlue), std::string_view("very blue"));
  CHECK_EQ(to_string(MyStyleColor::RedPurple), std::string_view("red-purple"));
  CHECK_EQ(to_string(static_cast<LightingTheme>(0xEE)),
           std::string_view("unknown"));
}

} // namespace xboom::test
