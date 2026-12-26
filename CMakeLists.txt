# test_LgSpeakerControl: every test and example of lg-speaker-control (not a product).
#   - core/tests      portable C++ suites of src_LgSpeakerControl (frame, atlas, classify, session, runner, types, commands, devices)
#   - linux/          the Linux transport (BlueZ RFCOMM, rfcomm/), the C ABI shim (native/) and its suite (tests/);
#                     this code used to be the repo src_linux_LgSpeakerControl, which no longer exists as a product
#   - examples/       linux_connect.cpp, plus the two Python prototypes (prototype-python, gtk-python), each with its tests
# The driver lives in the SIBLING repository src_LgSpeakerControl; the documentation in doc_LgSpeakerControl. Override the paths with the cache variables below.
#
#   cmake -S test_LgSpeakerControl -B build -G Ninja && cmake --build build && ctest --test-dir build --output-on-failure
#
# The GTK example needs PyGObject for its UI tests (they skip themselves without it) and BlueZ headers to build.
cmake_minimum_required(VERSION 3.20)
project(reapj_lg_speaker_tests VERSION 1.0.0 LANGUAGES CXX)

set(RLS_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src_LgSpeakerControl" CACHE PATH
    "Path of the ReapjLgSpeaker program repository (src_LgSpeakerControl)")
set(RLS_DOC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../doc_LgSpeakerControl" CACHE PATH
    "Path of the ReapjLgSpeaker documentation repository (doc_LgSpeakerControl); informational only")
get_filename_component(RLS_SRC_DIR "${RLS_SRC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
get_filename_component(RLS_DOC_DIR "${RLS_DOC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
if(NOT EXISTS "${RLS_SRC_DIR}/CMakeLists.txt")
  message(FATAL_ERROR
    "test_LgSpeakerControl: src_LgSpeakerControl ('${RLS_SRC_DIR}') was not found.\n"
    "Place it next to test_LgSpeakerControl, or pass -DRLS_SRC_DIR=....")
endif()
if(NOT EXISTS "${RLS_DOC_DIR}/AGENTS.md")
  message(STATUS "test_LgSpeakerControl: doc_LgSpeakerControl not found at '${RLS_DOC_DIR}' (no test needs it).")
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

# The essential driver (xboom_core, xboom_c), built standalone from its own CMakeLists.txt.
add_subdirectory("${RLS_SRC_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/src")
# The Linux transport (BlueZ RFCOMM) and libxboom_ffi.so live here, in linux/ (they used to be the repo
# src_linux_LgSpeakerControl; see doc_LgSpeakerControl for the recipe to connect the driver to Linux).
set(XBOOM_BUILD_FFI ON CACHE BOOL "" FORCE)
add_subdirectory(linux)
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

# Linux-only suite: the BlueZ RFCOMM transport (linux/rfcomm).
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
# surfaces (debug|release); XB_FFI_LIB points at the library built from linux/native.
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
