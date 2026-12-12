# ZenBridge – komponenty offline (C++20, CMake). Robocze rozwiązanie dla src/offline/,
# nie przesądza technologii całego programu. Patrz docs/OFFLINE_BACKEND.md.
cmake_minimum_required(VERSION 3.20)

project(ZenBridgeOffline VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(ZENBRIDGE_BUILD_TESTS "Build offline unit and integration tests" ON)
set(ZENBRIDGE_ZENKIT_DIR "${CMAKE_SOURCE_DIR}/reference/ZenKit" CACHE PATH
    "Katalog ZenKit po scripts/fetch-zenkit.sh (rewizja b2fb9e19 + patches/zenkit)")

if(NOT EXISTS "${ZENBRIDGE_ZENKIT_DIR}/CMakeLists.txt")
  message(FATAL_ERROR "Brak ZenKit w ${ZENBRIDGE_ZENKIT_DIR}. Uruchom scripts/fetch-zenkit.sh.")
endif()

# ZenKit (MIT) – tylko biblioteka, bez jego testów i przykładów.
set(ZK_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(ZK_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(ZK_ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
add_subdirectory("${ZENBRIDGE_ZENKIT_DIR}" "${CMAKE_BINARY_DIR}/zenkit" EXCLUDE_FROM_ALL)

include(FetchContent)
set(FETCHCONTENT_QUIET OFF)

# Pakiet źródłowy (scripts/package-portable.py) zawiera nlohmann/json w third_party/json: budowanie bez dostępu do sieci.
if(EXISTS "${CMAKE_SOURCE_DIR}/third_party/json/CMakeLists.txt")
  set(FETCHCONTENT_SOURCE_DIR_NLOHMANN_JSON "${CMAKE_SOURCE_DIR}/third_party/json" CACHE PATH "" FORCE)
endif()

# nlohmann/json v3.11.3 (MIT) – parsowanie i serializacja JSON w interfejsie poleceń.
FetchContent_Declare(nlohmann_json
  GIT_REPOSITORY https://github.com/nlohmann/json.git
  GIT_TAG 9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03)
set(JSON_BuildTests OFF CACHE BOOL "" FORCE)
set(JSON_Install OFF CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(nlohmann_json)

add_subdirectory(src/offline)

if(ZENBRIDGE_BUILD_TESTS)
  enable_testing()
  add_subdirectory(tests/offline)
endif()
