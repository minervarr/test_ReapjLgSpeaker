#include "test.hpp"

#include "xboom/frame.hpp"

#include <cstddef>
#include <stdexcept>
#include <string>
#include <vector>

namespace xboom::test {
namespace {

std::vector<Byte> bytes(std::initializer_list<Byte> values) {
  return std::vector<Byte>(values);
}

} // namespace

void frame_tests() {
  CHECK_EQ(checksum(0, ByteSpan()), Byte{0x00});
  CHECK_EQ(checksum(2, ByteSpan(bytes({0x1E, 0x0F}))), Byte{0xD1});

  const std::vector<Byte> volume =
      build_frame(0x07, 0x02, ByteSpan(bytes({0x1E, 0x0F})));
  CHECK_EQ(volume, bytes({0x41, 0x54, 0x07, 0x02, 0x02, 0x1E, 0x0F, 0xD1}));
  CHECK_EQ(to_hex(ByteSpan(volume)), std::string("41 54 07 02 02 1e 0f d1"));
  CHECK_EQ(to_hex(ByteSpan()), std::string(""));

  const std::vector<Byte> keepalive = build_frame(0x00, 0x0B, {});
  CHECK_EQ(keepalive, bytes({0x41, 0x54, 0x00, 0x0B, 0x00, 0x00}));
  CHECK_EQ(ByteSpan(keepalive).size(), keepalive_bytes().size());
  for (std::size_t index = 0; index < keepalive.size(); ++index) {
    CHECK_EQ(keepalive[index], keepalive_bytes()[index]);
  }
  const Frame keepalive_frame = make_keepalive_frame();
  CHECK_EQ(keepalive_frame.model, Byte{0x00});
  CHECK_EQ(keepalive_frame.cmd, Byte{0x0B});
  CHECK(keepalive_frame.checksum_ok);

  std::vector<Byte> too_long(256, 0x00);
  CHECK_THROWS_AS(build_frame(0x07, 0x02, ByteSpan(too_long)),
                  std::invalid_argument);

  const ParseResult parsed = parse_stream(ByteSpan(volume));
  CHECK_EQ(parsed.frames.size(), std::size_t{1});
  CHECK(parsed.remainder.empty());
  CHECK_EQ(parsed.frames[0].model, Byte{0x07});
  CHECK_EQ(parsed.frames[0].cmd, Byte{0x02});
  CHECK_EQ(parsed.frames[0].payload, bytes({0x1E, 0x0F}));
  CHECK_EQ(parsed.frames[0].raw, volume);
  CHECK(parsed.frames[0].checksum_ok);

  // Every split point must reassemble into one frame.
  for (std::size_t split = 0; split <= volume.size(); ++split) {
    FrameParser parser;
    std::vector<Frame> frames = parser.feed(ByteSpan(volume.data(), split));
    const std::vector<Frame> rest =
        parser.feed(ByteSpan(volume.data() + split, volume.size() - split));
    frames.insert(frames.end(), rest.begin(), rest.end());
    CHECK_EQ(frames.size(), std::size_t{1});
    CHECK_EQ(frames[0].raw, volume);
    CHECK(parser.buffered().empty());
  }

  // Garbage before and between frames is skipped.
  std::vector<Byte> noisy = bytes({0x00, 0xFF, 0x41});
  noisy.insert(noisy.end(), volume.begin(), volume.end());
  noisy.push_back(0x99);
  noisy.insert(noisy.end(), keepalive.begin(), keepalive.end());
  const ParseResult noisy_result = parse_stream(ByteSpan(noisy));
  CHECK_EQ(noisy_result.frames.size(), std::size_t{2});
  CHECK_EQ(noisy_result.frames[0].raw, volume);
  CHECK_EQ(noisy_result.frames[1].raw, keepalive);
  CHECK(noisy_result.remainder.empty());

  // A lone trailing 'A' is kept for the next read.
  const ParseResult lone = parse_stream(ByteSpan(bytes({0x99, 0x41})));
  CHECK(lone.frames.empty());
  CHECK_EQ(lone.remainder, bytes({0x41}));

  const std::vector<Byte> partial_header = bytes({0x41, 0x54, 0x07});
  const ParseResult partial = parse_stream(ByteSpan(partial_header));
  CHECK(partial.frames.empty());
  CHECK_EQ(partial.remainder, partial_header);

  std::vector<Byte> partial_payload =
      bytes({0x41, 0x54, 0x07, 0x02, 0x02, 0x1E});
  const ParseResult partial_payload_result =
      parse_stream(ByteSpan(partial_payload));
  CHECK(partial_payload_result.frames.empty());
  CHECK_EQ(partial_payload_result.remainder, partial_payload);

  // A bad checksum is reported, not discarded.
  std::vector<Byte> corrupt = volume;
  corrupt.back() ^= 0xFF;
  const ParseResult corrupt_result = parse_stream(ByteSpan(corrupt));
  CHECK_EQ(corrupt_result.frames.size(), std::size_t{1});
  CHECK(!corrupt_result.frames[0].checksum_ok);
  CHECK_EQ(corrupt_result.frames[0].raw, corrupt);

  // A 255-byte payload is the largest representable frame.
  std::vector<Byte> max_payload(255, 0x01);
  const std::vector<Byte> max_frame =
      build_frame(0x07, 0x49, ByteSpan(max_payload));
  CHECK_EQ(max_frame.size(), std::size_t{261});
  const ParseResult max_result = parse_stream(ByteSpan(max_frame));
  CHECK_EQ(max_result.frames.size(), std::size_t{1});
  CHECK_EQ(max_result.frames[0].payload.size(), std::size_t{255});
  CHECK(max_result.frames[0].checksum_ok);

  // The parser must not retain an unbounded amount of noise.
  FrameParser bounded_parser;
  std::vector<Byte> noise(10'000, 0x99);
  bounded_parser.feed(ByteSpan(noise));
  CHECK(bounded_parser.buffered().empty());

  // A declared 255-byte candidate is retained only up to its frame size.
  std::vector<Byte> candidate = bytes({0x41, 0x54, 0x07, 0x49, 0xFF});
  candidate.resize(205, 0x00);
  bounded_parser.feed(ByteSpan(candidate));
  CHECK_EQ(bounded_parser.buffered().size(), std::size_t{205});
  std::vector<Byte> remainder(56, 0x00);
  bounded_parser.feed(ByteSpan(remainder));
  CHECK(bounded_parser.buffered().empty());

  FrameParser reset_parser;
  reset_parser.feed(ByteSpan(partial_header));
  CHECK(!reset_parser.buffered().empty());
  reset_parser.reset();
  CHECK(reset_parser.buffered().empty());
}

} // namespace xboom::test
