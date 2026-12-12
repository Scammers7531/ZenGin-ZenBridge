# ZenBridge native backend (Windows, 32-bit Gothic II Night of the Raven).
#
# Uses the same mechanism as ZenGin DevBridge: Union API (Union::CreateHook)
# and gothic-api signatures (SIGNATURE_OF). Both come from the reference
# checkouts (ignored by Git) and are not copied into src/.
#
# Configure with the x86 MSVC toolchain (vcvars32), e.g.:
#   cmake -S src/native -B build/native -G Ninja -DCMAKE_BUILD_TYPE=Release
#   cmake --build build/native
cmake_minimum_required(VERSION 3.20)
project(ZenBridgeNative CXX)

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
  message(FATAL_ERROR "ZenBridge native plugin must be built as 32-bit (x86).")
endif()

set(ZB_REFERENCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../reference/apis"
    CACHE PATH "Directory with union-api and gothic-api checkouts")

if(NOT EXISTS "${ZB_REFERENCE_DIR}/union-api/CMakeLists.txt")
  message(FATAL_ERROR "union-api not found under ${ZB_REFERENCE_DIR}")
endif()
if(NOT EXISTS "${ZB_REFERENCE_DIR}/gothic-api/CMakeLists.txt")
  message(FATAL_ERROR "gothic-api not found under ${ZB_REFERENCE_DIR}")
endif()

# Gothic II Night of the Raven (Addon) only; the test copy is G2A.
set(GOTHIC_API_G2A ON CACHE BOOL "" FORCE)
set(GOTHIC_API_G1 OFF CACHE BOOL "" FORCE)
set(GOTHIC_API_G1A OFF CACHE BOOL "" FORCE)
set(GOTHIC_API_G2 OFF CACHE BOOL "" FORCE)

add_subdirectory("${ZB_REFERENCE_DIR}/union-api" "${CMAKE_BINARY_DIR}/union-api")
add_subdirectory("${ZB_REFERENCE_DIR}/gothic-api" "${CMAKE_BINARY_DIR}/gothic-api")

add_library(zenbridge_plugin SHARED plugin/zenbridge_plugin.cc)
set_target_properties(zenbridge_plugin PROPERTIES OUTPUT_NAME "ZenBridgeNative" PREFIX "")
target_compile_features(zenbridge_plugin PRIVATE cxx_std_20)
target_compile_options(zenbridge_plugin PRIVATE /EHsc /W4 /permissive- /Zc:__cplusplus)
target_link_libraries(zenbridge_plugin PRIVATE union_api_lib gothic_api)
