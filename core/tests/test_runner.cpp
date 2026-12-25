#include "test.hpp"

#include "xboom/frame.hpp"
#include "xboom/runner.hpp"
#include "xboom/transport.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <deque>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <utility>
#include <vector>

namespace xboom::test {
namespace {

class FakeTransport final : public ITransport {
public:
  IoResult send_all(ByteSpan data) override {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!open_.load()) {
      return {IoStatus::Closed, 0, 0};
    }
    sent_.insert(sent_.end(), data.begin(), data.end());
    data_cv_.notify_all();
    return {IoStatus::Ok, data.size(), 0};
  }

  IoResult receive_some(MutableByteSpan buffer,
                        std::chrono::milliseconds timeout) override {
    std::unique_lock<std::mutex> lock(mutex_);
    const bool ready = data_cv_.wait_for(
        lock, timeout, [this] { return !open_.load() || !incoming_.empty(); });
    if (!ready) {
      return {IoStatus::Timeout, 0, 0};
    }
    if (incoming_.empty()) {
      return {IoStatus::Closed, 0, 0};
    }

    std::vector<Byte> chunk = std::move(incoming_.front());
    incoming_.pop_front();
    const std::size_t count = std::min(buffer.size(), chunk.size());
    for (std::size_t index = 0; index < count; ++index) {
      buffer[index] = chunk[index];
    }
    if (count < chunk.size()) {
      incoming_.push_front(std::vector<Byte>(
          chunk.begin() + static_cast<std::ptrdiff_t>(count), chunk.end()));
    }
    return {IoStatus::Ok, count, 0};
  }

  void close() noexcept override {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      open_.store(false);
    }
    data_cv_.notify_all();
  }

  bool is_open() const noexcept override {
    return open_.load();
  }

  void inject(std::vector<Byte> bytes) {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      incoming_.push_back(std::move(bytes));
    }
    data_cv_.notify_all();
  }

  bool wait_for_sent(std::size_t count,
                     std::chrono::milliseconds timeout) const {
    std::unique_lock<std::mutex> lock(mutex_);
    return data_cv_.wait_for(lock, timeout,
                             [this, count] { return sent_.size() >= count; });
  }

  std::vector<Byte> sent() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return sent_;
  }

  std::size_t sent_size() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return sent_.size();
  }

private:
  mutable std::mutex mutex_;
  mutable std::condition_variable data_cv_;
  std::deque<std::vector<Byte>> incoming_;
  std::vector<Byte> sent_;
  std::atomic<bool> open_{true};
};

std::vector<Byte> raw(Byte model, Byte cmd, std::vector<Byte> payload = {}) {
  return build_frame(model, cmd, payload);
}

bool ends_with(const std::vector<Byte>& bytes,
               const std::vector<Byte>& suffix) {
  return bytes.size() >= suffix.size() &&
         std::equal(suffix.begin(), suffix.end(),
                    bytes.end() - static_cast<std::ptrdiff_t>(suffix.size()));
}

} // namespace

void runner_tests() {
  CHECK_THROWS_AS(SessionRunner(std::unique_ptr<ITransport>(), {}),
                  std::invalid_argument);

  {
    auto closed = std::make_unique<FakeTransport>();
    closed->close();
    SessionRunner runner(std::move(closed), {});
    CHECK_THROWS_AS(runner.start(), std::logic_error);
  }

  {
    SessionConfig config;
    config.keepalive_interval = std::chrono::milliseconds(500);

    auto fake = std::make_unique<FakeTransport>();
    FakeTransport* transport = fake.get();

    std::mutex frames_mutex;
    std::condition_variable frames_cv;
    std::vector<Frame> frames;

    bool closed = false;
    std::mutex closed_mutex;
    std::condition_variable closed_cv;

    RunnerCallbacks callbacks;
    callbacks.on_frame = [&](const Frame& frame) {
      {
        std::lock_guard<std::mutex> lock(frames_mutex);
        frames.push_back(frame);
      }
      frames_cv.notify_all();
    };
    callbacks.on_closed = [&] {
      {
        std::lock_guard<std::mutex> lock(closed_mutex);
        closed = true;
      }
      closed_cv.notify_all();
    };

    SessionRunner runner(std::move(fake), config, callbacks);
    runner.start();
    CHECK(runner.running());

    // The timer sends the first keepalive immediately.
    CHECK(transport->wait_for_sent(6, std::chrono::milliseconds(1000)));
    CHECK(ends_with(transport->sent(), raw(0x00, 0x0B)));

    transport->inject(raw(0x07, 0x02, {0x1E, 0x0F}));
    {
      std::unique_lock<std::mutex> lock(frames_mutex);
      const bool received =
          frames_cv.wait_for(lock, std::chrono::milliseconds(1000),
                             [&frames] { return !frames.empty(); });
      CHECK(received);
      CHECK_EQ(frames[0].cmd, Byte{0x02});
      CHECK_EQ(frames[0].payload, std::vector<Byte>({0x1E, 0x0F}));
    }

    const SessionState after_echo = runner.snapshot();
    CHECK_EQ(*after_echo.reported_volume, 15);

    const Frame volume = runner.session().build_volume(16);
    const IoResult sent = runner.send(volume);
    CHECK(sent.ok());
    CHECK(ends_with(transport->sent(), volume.raw));

    const SessionState after_send = runner.snapshot();
    CHECK_EQ(*after_send.last_volume, 16);
    CHECK(after_send.tx_count >= std::uint64_t{2});

    runner.stop();
    CHECK(!runner.running());
    CHECK(!transport->is_open());

    {
      std::unique_lock<std::mutex> lock(closed_mutex);
      (void)closed_cv.wait_for(lock, std::chrono::milliseconds(100));
      // The reader may observe Closed during stop; either way the callback is
      // not required to fire on a local stop. `closed` is only used to ensure
      // the variable is not optimized away in this test.
      (void)closed;
    }
  }

  {
    SessionConfig config;
    config.keepalive_enabled = false;
    config.auth_ack_interval = std::chrono::milliseconds(50);

    auto fake = std::make_unique<FakeTransport>();
    FakeTransport* transport = fake.get();

    RunnerCallbacks callbacks;
    SessionRunner runner(std::move(fake), config, callbacks);
    runner.start();

    const std::vector<Byte> request = raw(0x00, 0x14, {1, 2, 3, 4, 5, 6});
    transport->inject(request);
    const std::vector<Byte> expected =
        raw(0x00, 0x14, {0x01, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06});
    CHECK(transport->wait_for_sent(expected.size(),
                                   std::chrono::milliseconds(1000)));
    CHECK_EQ(transport->sent(), expected);

    runner.stop();
  }

  {
    // Handshake acks may be sent before start(); this is the intended path
    // for bytes returned by connect_speaker().
    SessionConfig config;
    config.keepalive_enabled = false;

    auto fake = std::make_unique<FakeTransport>();
    FakeTransport* transport = fake.get();
    SessionRunner runner(std::move(fake), config);

    const std::vector<Byte> request = raw(0x00, 0x14, {6, 5, 4, 3, 2, 1});
    const IngestResult handshake =
        runner.session().ingest(ByteSpan(request), Clock::now());
    CHECK_EQ(handshake.automatic_outbound.size(), std::size_t{1});
    CHECK(runner.send(handshake.automatic_outbound[0]).ok());
    CHECK_EQ(transport->sent(), handshake.automatic_outbound[0].raw);

    runner.start();
    runner.stop();
  }

  {
    SessionConfig config;
    config.keepalive_enabled = false;

    auto fake = std::make_unique<FakeTransport>();
    FakeTransport* transport = fake.get();

    bool closed = false;
    std::mutex closed_mutex;
    std::condition_variable closed_cv;

    RunnerCallbacks callbacks;
    callbacks.on_closed = [&] {
      {
        std::lock_guard<std::mutex> lock(closed_mutex);
        closed = true;
      }
      closed_cv.notify_all();
    };

    SessionRunner runner(std::move(fake), config, callbacks);
    runner.start();
    transport->close();

    {
      std::unique_lock<std::mutex> lock(closed_mutex);
      CHECK(closed_cv.wait_for(lock, std::chrono::milliseconds(1000),
                               [&closed] { return closed; }));
    }
    runner.stop();
    CHECK(!runner.running());
  }
}

} // namespace xboom::test
