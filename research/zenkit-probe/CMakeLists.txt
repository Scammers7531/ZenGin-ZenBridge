# Prototyp badawczy ZenBridge (nie jest kodem produktu).
# Buduje:
#   bsdump  - niezależny od ZenKit zrzut struktury archiwum ZEN BinSafe (własna implementacja z dokumentacji formatu)
#   zkprobe - odczyt, statystyki i test round-trip świata przez ZenKit
cmake_minimum_required(VERSION 3.24)
project(zenbridge_zenkit_probe LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(ZENKIT_SOURCE_DIR "" CACHE PATH "Katalog z kopią źródeł ZenKit (nie reference/ - kopia robocza w build/)")
if (NOT EXISTS "${ZENKIT_SOURCE_DIR}/CMakeLists.txt")
    message(FATAL_ERROR "Ustaw -DZENKIT_SOURCE_DIR=<kopia źródeł ZenKit>")
endif ()

set(ZK_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(ZK_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(ZK_ENABLE_ASAN OFF CACHE BOOL "" FORCE)
set(ZK_ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
add_subdirectory("${ZENKIT_SOURCE_DIR}" zenkit EXCLUDE_FROM_ALL)

add_executable(zkprobe zkprobe.cc)
target_link_libraries(zkprobe PRIVATE zenkit)

add_executable(bsdump bsdump.cc)

if (MSVC)
    target_compile_options(zkprobe PRIVATE /W3 /utf-8)
    target_compile_options(bsdump PRIVATE /W3 /utf-8)
endif ()
