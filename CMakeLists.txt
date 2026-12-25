# test-lg-speaker-control: every test and example of lg-speaker-control (not a product).
#   - core/tests      portable C++ suites of src-lg-speaker-control (frame, atlas, classify, session, runner, types, commands, devices)
#   - linux/tests     BlueZ RFCOMM suite of src-linux-lg-speaker-control
#   - examples/       linux_connect.cpp, plus the two Python prototypes (prototype-python, gtk-python), each with its tests
# The programs live in SIBLING repositories (src-lg-speaker-control, src-linux-lg-speaker-control); the documentation in
# doc-lg-speaker-control. Override the paths with the cache variables below.
#
#   cmake -S test-lg-speaker-control -B build -G Ninja && cmake --build build && ctest --test-dir build --output-on-failure
#
# The GTK example needs PyGObject for its UI tests (they skip themselves without it) and BlueZ headers to build.
cmake_minimum_required(VERSION 3.20)
project(reapj_lg_speaker_tests VERSION 1.0.0 LANGUAGES CXX)

set(RLS_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src-lg-speaker-control" CACHE PATH
    "Path of the ReapjLgSpeaker program repository (src-lg-speaker-control)")
set(RLS_LINUX_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src-linux-lg-speaker-control" CACHE PATH
    "Path of the GTK application repository (src-linux-lg-speaker-control, with its core submodule checked out)")
get_filename_component(RLS_LINUX_DIR "${RLS_LINUX_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
set(RLS_DOC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../doc-lg-speaker-control" CACHE PATH
    "Path of the ReapjLgSpeaker documentation repository (doc-lg-speaker-control); informational only")
get_filename_component(RLS_SRC_DIR "${RLS_SRC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
get_filename_component(RLS_DOC_DIR "${RLS_DOC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
if(NOT EXISTS "${RLS_SRC_DIR}/CMakeLists.txt" OR NOT EXISTS "${RLS_LINUX_DIR}/CMakeLists.txt" OR NOT EXISTS "${RLS_LINUX_DIR}/core/CMakeLists.txt")
  message(FATAL_ERROR
    "test-lg-speaker-control: src-lg-speaker-control ('${RLS_SRC_DIR}') or src-linux-lg-speaker-control ('${RLS_LINUX_DIR}', with its core submodule) was not found.\n"
    "Place them next to test-lg-speaker-control, or pass -DRLS_SRC_DIR=... -DRLS_LINUX_DIR=....")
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
set(XBOOM_BUILD_FFI ON CACHE BOOL "" FORCE)
add_subdirectory("${RLS_LINUX_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/linux")
if(NOT TARGET xboom_platform_linux)
  message(FATAL_ERROR "BlueZ headers (bluetooth/rfcomm.h) are required")
endif()

enable_testing()
set(_warn -Wall -Wextra -Wpedantic -Wshadow -Wnon-virtual-dtor)

# --- ccxxVersion: same target names and test name as the original ---
add_executable(xboom_linux_example examples/linux_connect.cpp)
target_link_libraries(xboom_linux_example PRIVATE xboom_core xboom_platform_linux)
target_compile_options(xboom_linux_example PRIVATE ${_warn})

# Portable core suites: link only xboom_core (no operating-system dependency).
add_executable(xboom_tests
  core/tests/test_main.cpp
  core/tests/test_frame.cpp
  core/tests/test_atlas.cpp
  core/tests/test_classify.cpp
  core/tests/test_session.cpp
  core/tests/test_runner.cpp
  core/tests/test_types.cpp
  core/tests/test_commands.cpp
  core/tests/test_devices.cpp)
target_link_libraries(xboom_tests PRIVATE xboom_core Threads::Threads)
target_include_directories(xboom_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/core/tests)
target_compile_options(xboom_tests PRIVATE ${_warn})
add_test(NAME xboom_tests COMMAND xboom_tests)

# Linux-only suite: the BlueZ RFCOMM transport (src-linux-lg-speaker-control).
add_executable(xboom_linux_tests
  core/tests/test_main.cpp
  linux/tests/test_rfcomm.cpp)
target_link_libraries(xboom_linux_tests PRIVATE xboom_core xboom_platform_linux Threads::Threads)
target_include_directories(xboom_linux_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/core/tests)
target_compile_definitions(xboom_linux_tests PRIVATE XBOOM_HAVE_PLATFORM_LINUX=1 XBOOM_TESTS_LINUX=1)
target_compile_options(xboom_linux_tests PRIVATE ${_warn})
add_test(NAME xboom_linux_tests COMMAND xboom_linux_tests)

# --- Python examples (prototypes, not products) ---
# examples/prototype-python: the original stdlib-only prototype (180 tests). Its tests read
# evidence/*.btsnoop relative to the working directory.
add_test(NAME py_prototype_unittest
         COMMAND ${Python3_EXECUTABLE} -B -m unittest discover -s ${CMAKE_CURRENT_SOURCE_DIR}/examples/prototype-python/tests
         WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/examples/prototype-python)
set_tests_properties(py_prototype_unittest PROPERTIES
  ENVIRONMENT "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/examples/prototype-python;PYTHONDONTWRITEBYTECODE=1")

# examples/gtk-python: the GTK front end over the C ABI (84 tests). The profile selects the developer
# surfaces (debug|release); XB_FFI_LIB points at the library built from src-linux-lg-speaker-control.
if(CMAKE_BUILD_TYPE STREQUAL "Release")
  set(_xb_profile release)
else()
  set(_xb_profile debug)
endif()
add_test(NAME py_gtk_unittest
         COMMAND ${Python3_EXECUTABLE} -B -m unittest discover -s ${CMAKE_CURRENT_SOURCE_DIR}/examples/gtk-python/tests
         WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/examples/gtk-python)
set_tests_properties(py_gtk_unittest PROPERTIES
  ENVIRONMENT "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/examples/gtk-python;PYTHONDONTWRITEBYTECODE=1;XB_PROFILE=${_xb_profile};XB_FFI_LIB=$<TARGET_FILE:xboom_ffi>")
