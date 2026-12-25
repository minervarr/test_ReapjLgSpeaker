#include "test.hpp"

#include "xboom/frame.hpp"
#include "xboom/session.hpp"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <thread>
#include <vector>

namespace xboom::test {
namespace {

std::vector<Byte> raw(Byte model, Byte cmd, std::vector<Byte> payload = {}) {
  return build_frame(model, cmd, payload);
}

void feed(Session& session, const std::vector<Byte>& bytes,
          Clock::time_point now) {
  session.ingest(ByteSpan(bytes), now);
}

} // namespace

void session_tests() {
  const Clock::time_point t0 = Clock::now();

  {
    SessionConfig invalid;
    invalid.volume_max = 0;
    CHECK_THROWS_AS(Session(invalid), std::invalid_argument);

    invalid.volume_max = 300;
    CHECK_THROWS_AS(Session(invalid), std::invalid_argument);

    invalid = SessionConfig{};
    invalid.keepalive_interval = std::chrono::milliseconds(-1);
    CHECK_THROWS_AS(Session(invalid), std::invalid_argument);
  }

  {
    Session session;
    const SessionState state = session.snapshot();
    CHECK_EQ(state.model, Byte{0x07});
    CHECK_EQ(state.volume_state, Byte{0x1E});
    CHECK_EQ(state.volume_max, 30);
    CHECK(!state.peer_id.has_value());
    CHECK_EQ(state.rx_count, std::uint64_t{0});
  }

  {
    // Session keeps its parser across reads.
    Session session;
    const std::vector<Byte> bytes = raw(0x07, 0x02, {0x1E, 0x0F});
    const IngestResult first = session.ingest(ByteSpan(bytes.data(), 3), t0);
    CHECK(first.frames.empty());
    const IngestResult second =
        session.ingest(ByteSpan(bytes.data() + 3, bytes.size() - 3), t0);
    CHECK_EQ(second.frames.size(), std::size_t{1});
    const SessionState state = session.snapshot();
    CHECK_EQ(*state.reported_volume, 15);
  }

  {
    Session session;
    feed(session, raw(0x07, 0x02, {0x1E, 0x0F}), t0);
    const SessionState state = session.snapshot();
    CHECK_EQ(state.volume_state, Byte{0x1E});
    CHECK_EQ(*state.reported_volume, 15);
    CHECK_EQ(*state.last_volume, 15);
    CHECK_EQ(state.rx_count, std::uint64_t{1});
  }

  {
    Session session;
    feed(session, raw(0x07, 0x03, {0xFF, 0x00, 0x1E, 0x0F, 0x00}), t0);
    const SessionState state = session.snapshot();
    CHECK(state.state_block.has_value());
    CHECK_EQ(state.state_block->size(), std::size_t{5});
    CHECK_EQ(state.volume_state, Byte{0x1E});
    CHECK_EQ(*state.reported_volume, 15);
    CHECK_EQ(*state.last_volume, 15);
  }

  {
    Session session;
    feed(session, raw(0x0D, 0x16, {0x00, 0x0A, 0x05}), t0);
    const SessionState state = session.snapshot();
    CHECK(state.peer_id.has_value());
    CHECK_EQ(*state.peer_id, Byte{0x0D});
    CHECK(state.firmware.has_value());
    CHECK_EQ(state.firmware->first, Byte{0x0A});
    CHECK_EQ(state.firmware->second, Byte{0x05});
  }

  {
    Session session;
    feed(session, raw(0x07, 0x67, {0x00, 0x01, 0x02}), t0);
    feed(session, raw(0x07, 0x48, {0x00, 0x01, 0x00, 0x00, 0x03}), t0);
    feed(session, raw(0x07, 0x1F, {0x00, 0x91}), t0);

    const SessionState state = session.snapshot();
    CHECK(state.eq_block.has_value());
    CHECK_EQ(*state.eq_block, std::vector<Byte>({0x00, 0x01, 0x02}));
    CHECK(state.dual_play_block.has_value());
    CHECK_EQ(*state.dual_play_block,
             std::vector<Byte>({0x00, 0x01, 0x00, 0x00, 0x03}));
    CHECK(state.eq_preset.has_value());
    CHECK_EQ(*state.eq_preset, Byte{0x91});
  }

  {
    Session session;
    feed(session, raw(0x07, 0x49, {0x00, 0x10}), t0);
    feed(session, raw(0x07, 0x49, {0x02, 0x10, 0x13, 0x14, 0x1A, 0x00}), t0);
    feed(
        session,
        raw(0x07, 0x49, {0x05, 0x1A, 0x06, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19}),
        t0);
    feed(session, raw(0x07, 0x49, {0x07, 0x02, 0x01, 0x16}), t0);

    const SessionState state = session.snapshot();
    CHECK(state.lighting_theme.has_value());
    CHECK_EQ(*state.lighting_theme, Byte{0x10});
    CHECK(state.lighting_supported.has_value());
    CHECK_EQ(*state.lighting_supported,
             std::vector<Byte>({0x10, 0x13, 0x14, 0x1A, 0x00}));
    CHECK(state.lighting_colors.count(0x1A) == 1);
    CHECK_EQ(state.lighting_colors.at(0x1A),
             std::vector<Byte>({0x14, 0x15, 0x16, 0x17, 0x18, 0x19}));
    CHECK(state.lighting_jellybean.has_value());
    CHECK_EQ(state.lighting_jellybean->speed, Byte{0x02});
    CHECK_EQ(state.lighting_jellybean->beat, Byte{0x01});
    CHECK_EQ(state.lighting_jellybean->color, Byte{0x16});
    CHECK(state.lighting_blocks.count(0x00) == 1);
    CHECK(state.lighting_blocks.count(0x02) == 1);
    CHECK(state.lighting_blocks.count(0x05) == 1);
    CHECK(state.lighting_blocks.count(0x07) == 1);
  }

  {
    Session session;
    feed(session, raw(0x07, 0x69, {0x00, 0x02}), t0);
    feed(session, raw(0x07, 0x69, {0x02, 0x01, 0x02, 0x03}), t0);
    const SessionState state = session.snapshot();
    CHECK(state.mood_supported.has_value());
    CHECK(*state.mood_supported);
    CHECK(state.lighting_mood.has_value());
    CHECK_EQ(*state.lighting_mood, Byte{0x02});
    CHECK(state.mood_list.has_value());
    CHECK_EQ(*state.mood_list, std::vector<Byte>({0x01, 0x02, 0x03}));
  }

  {
    Session session;
    std::vector<Byte> corrupt = raw(0x07, 0x02, {0x28, 0x2A});
    corrupt.back() ^= 0xFF;
    const IngestResult result = session.ingest(ByteSpan(corrupt), t0);
    CHECK_EQ(result.frames.size(), std::size_t{1});
    CHECK(!result.frames[0].checksum_ok);
    CHECK(result.automatic_outbound.empty());
    const SessionState state = session.snapshot();
    CHECK_EQ(state.volume_state, Byte{0x1E});
    CHECK(!state.reported_volume.has_value());
    CHECK_EQ(state.rx_count, std::uint64_t{1});
  }

  {
    Session session;
    std::vector<Byte> corrupt = raw(0x00, 0x14, {1, 2, 3, 4, 5, 6});
    corrupt.back() ^= 0xFF;
    const IngestResult result = session.ingest(ByteSpan(corrupt), t0);
    CHECK_EQ(result.frames.size(), std::size_t{1});
    CHECK(result.automatic_outbound.empty());
  }

  {
    Session session;
    const std::vector<Byte> request = raw(0x00, 0x14, {1, 2, 3, 4, 5, 6});
    const IngestResult first = session.ingest(ByteSpan(request), t0);
    CHECK_EQ(first.automatic_outbound.size(), std::size_t{1});
    CHECK_EQ(first.automatic_outbound[0].payload,
             std::vector<Byte>({0x01, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06}));
    CHECK_EQ(first.automatic_outbound[0].raw,
             raw(0x00, 0x14, {0x01, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06}));

    const IngestResult early =
        session.ingest(ByteSpan(request), t0 + std::chrono::seconds(1));
    CHECK(early.automatic_outbound.empty());

    const IngestResult late =
        session.ingest(ByteSpan(request), t0 + std::chrono::seconds(6));
    CHECK_EQ(late.automatic_outbound.size(), std::size_t{1});
  }

  {
    SessionConfig config;
    config.auth_ack_enabled = false;
    Session session(config);
    const IngestResult result =
        session.ingest(ByteSpan(raw(0x00, 0x14, {1, 2, 3, 4, 5, 6})), t0);
    CHECK(result.automatic_outbound.empty());
  }

  {
    Session session;
    const std::optional<Frame> first = session.poll(t0);
    CHECK(first.has_value());
    CHECK_EQ(first->raw,
             std::vector<Byte>({0x41, 0x54, 0x00, 0x0B, 0x00, 0x00}));
    CHECK(!session.poll(t0 + std::chrono::seconds(2)).has_value());
    CHECK(session.poll(t0 + std::chrono::seconds(3)).has_value());
  }

  {
    SessionConfig config;
    config.keepalive_enabled = false;
    Session session(config);
    CHECK(!session.poll(t0).has_value());
  }

  {
    SessionConfig config;
    config.volume_max = 100;
    Session session(config);
    const Frame frame = session.build_volume(150);
    CHECK_EQ(frame.payload, std::vector<Byte>({0x1E, 0x64}));
    CHECK_EQ(frame.raw, raw(0x07, 0x02, {0x1E, 0x64}));
    CHECK(frame.checksum_ok);
    session.note_sent(frame);
    const SessionState after_send = session.snapshot();
    CHECK_EQ(*after_send.last_volume, 100);
    CHECK_EQ(after_send.tx_count, std::uint64_t{1});

    const Frame negative = session.build_volume(-5);
    CHECK_EQ(negative.payload, std::vector<Byte>({0x1E, 0x00}));
  }

  {
    Session session;
    CHECK(!session.next_volume_step(1).has_value());
    feed(session, raw(0x07, 0x02, {0x1E, 0x0F}), t0);
    const std::optional<int> up = session.next_volume_step(1);
    const std::optional<int> down = session.next_volume_step(-20);
    const std::optional<int> maximum = session.next_volume_step(100);
    CHECK(up.has_value());
    CHECK(down.has_value());
    CHECK(maximum.has_value());
    CHECK_EQ(*up, 16);
    CHECK_EQ(*down, 0);
    CHECK_EQ(*maximum, 30);
  }

  {
    Session session;
    const std::vector<Byte> payload = {0x01};
    const Frame device = session.build_command(0x06, payload);
    CHECK_EQ(device.model, Byte{0x07});
    CHECK_EQ(device.payload, payload);
    const Frame settings = session.build_command(0x06, payload, 0x0D);
    CHECK_EQ(settings.model, Byte{0x0D});
    CHECK_EQ(settings.payload, payload);
    CHECK_EQ(settings.raw, raw(0x0D, 0x06, {0x01}));
  }

  {
    Session session;
    const std::vector<Frame> query = session.build_full_query();
    CHECK_EQ(query.size(), std::size_t{10});
    CHECK_EQ(query[0].model, Byte{0x00});
    CHECK_EQ(query[0].cmd, Byte{0x16});
    CHECK_EQ(query[1].model, Byte{0x0D});
    CHECK_EQ(query[1].cmd, Byte{0x16});
    CHECK_EQ(query[2].model, Byte{0x07});
    CHECK_EQ(query[2].cmd, Byte{0x03});
    CHECK_EQ(query[3].cmd, Byte{0x67});
    CHECK_EQ(query[3].payload, std::vector<Byte>({0x00}));
    CHECK_EQ(query[4].cmd, Byte{0x48});
    CHECK_EQ(query[5].payload, std::vector<Byte>({0x02}));
    CHECK_EQ(query[6].payload, std::vector<Byte>({0x05}));
    CHECK(query[7].payload.empty());
    CHECK_EQ(query[8].payload, std::vector<Byte>({0x00}));
    CHECK_EQ(query[9].payload, std::vector<Byte>({0x02}));
    for (const Frame& frame : query) {
      CHECK(frame.checksum_ok);
    }
  }

  {
    // The Session lock must make concurrent readers/builders safe.
    Session session;
    std::vector<std::thread> threads;
    for (int index = 0; index < 4; ++index) {
      threads.emplace_back([&session] {
        for (int iteration = 0; iteration < 200; ++iteration) {
          (void)session.snapshot();
          (void)session.build_volume(iteration % 31);
        }
      });
    }
    for (std::thread& thread : threads) {
      thread.join();
    }
  }
}

} // namespace xboom::test
