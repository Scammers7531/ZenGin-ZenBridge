# ZenBridge native backend (Windows, 32-bit: Gothic II is a 32-bit process).
#
# Detours (MIT) is taken from the reference checkout, not copied into src/.
# Configure with the x86 MSVC toolchain (vcvars32), e.g.:
#   cmake -S src/native -B build/native -G Ninja -DCMAKE_BUILD_TYPE=Release
#   cmake --build build/native
cmake_minimum_required(VERSION 3.20)
project(ZenBridgeNative CXX)

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
  message(FATAL_ERROR "ZenBridge native plugin must be built as 32-bit (x86).")
endif()

set(ZB_DETOURS_SRC "${CMAKE_CURRENT_SOURCE_DIR}/../../reference/apis/union-api/dependencies/detours/src"
    CACHE PATH "Detours sources (MIT), from the reference checkout")
if(NOT EXISTS "${ZB_DETOURS_SRC}/detours.cpp")
  message(FATAL_ERROR "Detours sources not found at ${ZB_DETOURS_SRC}")
endif()

add_library(detours STATIC
  ${ZB_DETOURS_SRC}/detours.cpp
  ${ZB_DETOURS_SRC}/modules.cpp
  ${ZB_DETOURS_SRC}/disasm.cpp
  ${ZB_DETOURS_SRC}/image.cpp
  ${ZB_DETOURS_SRC}/creatwth.cpp)
target_include_directories(detours PUBLIC ${ZB_DETOURS_SRC})
target_compile_definitions(detours PRIVATE WIN32_LEAN_AND_MEAN _WIN32_WINNT=0x0501)

add_library(zenbridge_plugin SHARED plugin/zenbridge_plugin.cc)
set_target_properties(zenbridge_plugin PROPERTIES OUTPUT_NAME "ZenBridgeNative")
target_compile_features(zenbridge_plugin PRIVATE cxx_std_17)
target_link_libraries(zenbridge_plugin PRIVATE detours)
