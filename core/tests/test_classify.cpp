#include "test.hpp"

#include "xboom/classify.hpp"
#include "xboom/frame.hpp"

#include <cstddef>
#include <string_view>
#include <vector>

namespace xboom::test {
namespace {

Frame frame(Byte model, Byte cmd, std::vector<Byte> payload = {}) {
  const std::vector<Byte> raw = build_frame(model, cmd, payload);
  const ParseResult parsed = parse_stream(ByteSpan(raw));
  CHECK_EQ(parsed.frames.size(), std::size_t{1});
  return parsed.frames[0];
}

} // namespace

void classify_tests() {
  const FrameClassification keepalive =
      classify(frame(0x00, 0x0B), Direction::Outbound);
  CHECK(keepalive.kind == FrameKind::Keepalive);
  CHECK_EQ(keepalive.label, std::string_view("keepalive"));

  const FrameClassification pause =
      classify(frame(0x07, 0x0B), Direction::Outbound);
  CHECK(pause.kind == FrameKind::Transport);
  CHECK_EQ(pause.label, std::string_view("pause"));

  const FrameClassification keepalive_reply =
      classify(frame(0x00, 0x0B, {0x07}), Direction::Inbound);
  CHECK(keepalive_reply.kind == FrameKind::KeepaliveReply);
  CHECK_EQ(keepalive_reply.label, std::string_view("keepalive reply"));

  const FrameClassification pause_request =
      classify(frame(0x07, 0x0B, {}), Direction::Inbound);
  CHECK(pause_request.kind == FrameKind::PauseRequest);
  CHECK_EQ(pause_request.label, std::string_view("pause request (inbound)"));

  const FrameClassification app_connect =
      classify(frame(0x00, 0x14, {1, 2, 3, 4, 5, 6}), Direction::Inbound);
  CHECK(app_connect.kind == FrameKind::AppConnect);
  CHECK_EQ(app_connect.label, std::string_view("app-connect request"));

  const FrameClassification ack =
      classify(frame(0x00, 0x14, {1, 2, 3, 4, 5, 6, 7}), Direction::Outbound);
  CHECK(ack.kind == FrameKind::AppConnectAck);
  CHECK_EQ(ack.label, std::string_view("app_connect_ack"));

  const FrameClassification sleep =
      classify(frame(0x0D, 0x14, {1, 30}), Direction::Outbound);
  CHECK(sleep.kind == FrameKind::SleepTimer);
  CHECK_EQ(sleep.label, std::string_view("sleep_timer"));

  const FrameClassification volume =
      classify(frame(0x07, 0x02, {0x1E, 0x0F}), Direction::Outbound);
  CHECK(volume.kind == FrameKind::Volume);
  CHECK_EQ(volume.label, std::string_view("volume"));

  const FrameClassification volume_report =
      classify(frame(0x07, 0x02, {0x1E, 0x0F}), Direction::Inbound);
  CHECK(volume_report.kind == FrameKind::VolumeReport);
  CHECK_EQ(volume_report.label, std::string_view("volume/state report"));

  const FrameClassification state_report =
      classify(frame(0x07, 0x03, {0xFF, 0x00, 0x1E, 0x0F}), Direction::Inbound);
  CHECK(state_report.kind == FrameKind::StateBlock);

  const FrameClassification eq_report =
      classify(frame(0x07, 0x67, {0x00}), Direction::Inbound);
  CHECK(eq_report.kind == FrameKind::EqualizerReport);

  const FrameClassification lighting_report =
      classify(frame(0x07, 0x49, {0x02, 0x10, 0x13}), Direction::Inbound);
  CHECK(lighting_report.kind == FrameKind::LightingReport);
  CHECK_EQ(lighting_report.label, std::string_view("lighting state"));
  CHECK(lighting_report.subtype.has_value());
  CHECK_EQ(*lighting_report.subtype, Byte{0x02});

  const FrameClassification lighting =
      classify(frame(0x07, 0x49, {0x00, 0x10}), Direction::Outbound);
  CHECK(lighting.kind == FrameKind::Lighting);
  CHECK_EQ(lighting.label, std::string_view("lighting_theme"));
  CHECK(lighting.subtype.has_value());
  CHECK_EQ(*lighting.subtype, Byte{0x00});

  const FrameClassification led_display =
      classify(frame(0x0D, 0x49, {0x01}), Direction::Outbound);
  CHECK(led_display.kind == FrameKind::Settings);
  CHECK_EQ(led_display.label, std::string_view("led_display"));

  const FrameClassification query =
      classify(frame(0x00, 0x16, {}), Direction::Outbound);
  CHECK(query.kind == FrameKind::Query);
  CHECK_EQ(query.label, std::string_view("query"));

  const FrameClassification query_reply =
      classify(frame(0x0D, 0x16, {0x00, 0x0A, 0x05}), Direction::Inbound);
  CHECK(query_reply.kind == FrameKind::QueryReply);

  const FrameClassification usb_track =
      classify(frame(0x41, 0x0A, {0x00, 0x01}), Direction::Outbound);
  CHECK(usb_track.kind == FrameKind::Usb);
  CHECK_EQ(usb_track.label, std::string_view("usb_play_track"));

  const FrameClassification usb_mode =
      classify(frame(0x0D, 0x41, {0x01}), Direction::Outbound);
  CHECK(usb_mode.kind == FrameKind::Settings);
  CHECK_EQ(usb_mode.label, std::string_view("usb_stereo"));

  const FrameClassification unknown =
      classify(frame(0x07, 0x99, {}), Direction::Outbound);
  CHECK(unknown.kind == FrameKind::Unknown);
  CHECK(unknown.label.empty());

  const FrameClassification unknown_inbound =
      classify(frame(0x07, 0x99, {}), Direction::Inbound);
  CHECK(unknown_inbound.kind == FrameKind::Other);
  CHECK(unknown_inbound.label.empty());
}

} // namespace xboom::test
