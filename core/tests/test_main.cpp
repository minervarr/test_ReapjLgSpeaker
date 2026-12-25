#include "test.hpp"

#include <chrono>
#include <exception>
#include <iostream>
#include <string>

namespace {

struct TestCase {
  const char* name;
  void (*run)();
};

} // namespace

int main() {
  // XBOOM_TESTS_LINUX selects the Linux-only suite (BlueZ RFCOMM transport);
  // otherwise the portable core suites run.
  const TestCase tests[] = {
#ifdef XBOOM_TESTS_LINUX
      {"rfcomm", &xboom::test::rfcomm_tests},
#else
      {"types", &xboom::test::type_tests},
      {"frame", &xboom::test::frame_tests},
      {"atlas", &xboom::test::atlas_tests},
      {"classify", &xboom::test::classify_tests},
      {"session", &xboom::test::session_tests},
      {"runner", &xboom::test::runner_tests},
      {"commands", &xboom::test::command_tests},
      {"devices", &xboom::test::device_tests},
#endif
  };

  int failures = 0;
  for (const TestCase& test : tests) {
    const auto start = std::chrono::steady_clock::now();
    try {
      test.run();
      const auto elapsed =
          std::chrono::duration_cast<std::chrono::milliseconds>(
              std::chrono::steady_clock::now() - start);
      std::cout << "[PASS] " << test.name << " (" << elapsed.count()
                << " ms)\n";
    } catch (const std::exception& error) {
      ++failures;
      std::cerr << "[FAIL] " << test.name << ": " << error.what() << '\n';
    } catch (...) {
      ++failures;
      std::cerr << "[FAIL] " << test.name << ": unknown exception\n";
    }
  }

  if (failures != 0) {
    std::cerr << failures << " test group(s) failed\n";
    return 1;
  }
  std::cout << "all test groups passed\n";
  return 0;
}
