# ZenBridge native backend (Windows, 32-bit: Gothic II is a 32-bit process).
#
# Configure with the x86 MSVC toolchain, e.g. from a "x86 Native Tools" prompt:
#   cmake -S src/native -B build/native -G Ninja -DCMAKE_BUILD_TYPE=Release
#   cmake --build build/native
cmake_minimum_required(VERSION 3.20)
project(ZenBridgeNative CXX)

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
  message(FATAL_ERROR "ZenBridge native plugin must be built as 32-bit (x86).")
endif()

add_library(zenbridge_plugin SHARED plugin/zenbridge_plugin.cc)
set_target_properties(zenbridge_plugin PROPERTIES OUTPUT_NAME "ZenBridgeNative")
target_compile_features(zenbridge_plugin PRIVATE cxx_std_17)
