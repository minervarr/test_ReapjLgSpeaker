# test-lg-speaker-control: builds the C++ core + GTK native facade and registers ALL the tests of the original.
# The program lives in a SIBLING repository (src-lg-speaker-control); the documentation in doc-lg-speaker-control.
# Nothing is nested; override the paths with the cache variables below.
#
#   cmake -S test-lg-speaker-control -B build -G Ninja && cmake --build build && ctest --test-dir build --output-on-failure
#
# Original tests: C++ `xboom_tests` (ctest of ccxxVersion), Python unittest suites of prototype/ (180) and of
# gtkVersion/ (84). The Python suites were not ctest tests in the original; here each is one ctest test.
# The GTK suite needs PyGObject for its UI tests (they skip themselves without it) and BlueZ headers to build.
cmake_minimum_required(VERSION 3.20)
project(reapj_lg_speaker_tests VERSION 1.0.0 LANGUAGES CXX)

set(RLS_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src-lg-speaker-control" CACHE PATH
    "Path of the ReapjLgSpeaker program repository (src-lg-speaker-control)")
set(RLS_DOC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../doc-lg-speaker-control" CACHE PATH
    "Path of the ReapjLgSpeaker documentation repository (doc-lg-speaker-control); informational only")
get_filename_component(RLS_SRC_DIR "${RLS_SRC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
get_filename_component(RLS_DOC_DIR "${RLS_DOC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
if(NOT EXISTS "${RLS_SRC_DIR}/ccxxVersion/CMakeLists.txt" OR NOT EXISTS "${RLS_SRC_DIR}/gtkVersion/CMakeLists.txt")
  message(FATAL_ERROR
    "test-lg-speaker-control: the program (src-lg-speaker-control) was not found at '${RLS_SRC_DIR}'.\n"
    "Clone/place src-lg-speaker-control next to test-lg-speaker-control, or pass -DRLS_SRC_DIR=/path/to/src-lg-speaker-control.")
endif()
if(NOT EXISTS "${RLS_DOC_DIR}/AGENTS.md")
  message(STATUS "test-lg-speaker-control: doc-lg-speaker-control not found at '${RLS_DOC_DIR}' (no test needs it).")
endif()

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "" FORCE)
endif()
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
find_package(Threads REQUIRED)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

# gtkVersion builds xboom_ffi and pulls ccxxVersion (xboom_core, xboom_platform_linux) as a subdirectory.
add_subdirectory("${RLS_SRC_DIR}/gtkVersion" "${CMAKE_CURRENT_BINARY_DIR}/gtkVersion")
if(NOT TARGET xboom_platform_linux)
  message(FATAL_ERROR "BlueZ headers (bluetooth/rfcomm.h) are required")
endif()

enable_testing()
set(_warn -Wall -Wextra -Wpedantic -Wshadow -Wnon-virtual-dtor)

# --- ccxxVersion: same target names and test name as the original ---
add_executable(xboom_linux_example ccxxVersion/examples/linux_connect.cpp)
target_link_libraries(xboom_linux_example PRIVATE xboom_core xboom_platform_linux)
target_compile_options(xboom_linux_example PRIVATE ${_warn})

add_executable(xboom_tests
  ccxxVersion/tests/test_main.cpp
  ccxxVersion/tests/test_frame.cpp
  ccxxVersion/tests/test_atlas.cpp
  ccxxVersion/tests/test_classify.cpp
  ccxxVersion/tests/test_session.cpp
  ccxxVersion/tests/test_runner.cpp
  ccxxVersion/tests/test_types.cpp
  ccxxVersion/tests/test_rfcomm.cpp)
target_link_libraries(xboom_tests PRIVATE xboom_core xboom_platform_linux Threads::Threads)
target_include_directories(xboom_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/ccxxVersion/tests)
target_compile_definitions(xboom_tests PRIVATE XBOOM_HAVE_PLATFORM_LINUX=1)
target_compile_options(xboom_tests PRIVATE ${_warn})
add_test(NAME xboom_tests COMMAND xboom_tests)

# --- Python suites (were `python3 -m unittest discover -s tests` in the original) ---
# prototype: stdlib only. Its tests read evidence/*.btsnoop relative to the working directory
# (the two captures live in this repository, prototype/evidence/).
add_test(NAME py_prototype_unittest
         COMMAND ${Python3_EXECUTABLE} -B -m unittest discover -s ${CMAKE_CURRENT_SOURCE_DIR}/prototype/tests
         WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/prototype)
set_tests_properties(py_prototype_unittest PROPERTIES
  ENVIRONMENT "PYTHONPATH=${RLS_SRC_DIR}/prototype;PYTHONDONTWRITEBYTECODE=1")

# gtkVersion: the profile selects the developer surfaces like the original (debug|release presets);
# XB_FFI_LIB points at the library built here.
if(CMAKE_BUILD_TYPE STREQUAL "Release")
  set(_xb_profile release)
else()
  set(_xb_profile debug)
endif()
add_test(NAME py_gtk_unittest
         COMMAND ${Python3_EXECUTABLE} -B -m unittest discover -s ${CMAKE_CURRENT_SOURCE_DIR}/gtkVersion/tests
         WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/gtkVersion)
set_tests_properties(py_gtk_unittest PROPERTIES
  ENVIRONMENT "PYTHONPATH=${RLS_SRC_DIR}/gtkVersion;PYTHONDONTWRITEBYTECODE=1;XB_PROFILE=${_xb_profile};XB_FFI_LIB=$<TARGET_FILE:xboom_ffi>")
