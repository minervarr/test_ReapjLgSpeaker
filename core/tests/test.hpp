#pragma once

// A deliberately tiny test harness. No third-party dependency, no hidden
// global initialization and no test discovery magic.

#include <stdexcept>
#include <string>

#define CHECK(condition)                                                       \
  do {                                                                         \
    if (!(condition)) {                                                        \
      throw std::runtime_error(std::string(__FILE__) + ":" +                   \
                               std::to_string(__LINE__) +                      \
                               ": CHECK failed: " #condition);                 \
    }                                                                          \
  } while (false)

#define CHECK_EQ(actual, expected)                                             \
  do {                                                                         \
    const auto& xboom_actual = (actual);                                       \
    const auto& xboom_expected = (expected);                                   \
    if (!(xboom_actual == xboom_expected)) {                                   \
      throw std::runtime_error(                                                \
          std::string(__FILE__) + ":" + std::to_string(__LINE__) +             \
          ": CHECK_EQ failed: " #actual " != " #expected);                     \
    }                                                                          \
  } while (false)

#define CHECK_THROWS(expression)                                               \
  do {                                                                         \
    bool xboom_threw = false;                                                  \
    try {                                                                      \
      (void)(expression);                                                      \
    } catch (...) {                                                            \
      xboom_threw = true;                                                      \
    }                                                                          \
    if (!xboom_threw) {                                                        \
      throw std::runtime_error(std::string(__FILE__) + ":" +                   \
                               std::to_string(__LINE__) +                      \
                               ": expected exception: " #expression);          \
    }                                                                          \
  } while (false)

#define CHECK_THROWS_AS(expression, type)                                      \
  do {                                                                         \
    bool xboom_threw = false;                                                  \
    try {                                                                      \
      (void)(expression);                                                      \
    } catch (const type&) {                                                    \
      xboom_threw = true;                                                      \
    }                                                                          \
    if (!xboom_threw) {                                                        \
      throw std::runtime_error(std::string(__FILE__) + ":" +                   \
                               std::to_string(__LINE__) +                      \
                               ": expected " #type ": " #expression);          \
    }                                                                          \
  } while (false)

namespace xboom::test {

void frame_tests();
void atlas_tests();
void classify_tests();
void session_tests();
void runner_tests();
void type_tests();
void command_tests();
void device_tests();
void rfcomm_tests();

} // namespace xboom::test
