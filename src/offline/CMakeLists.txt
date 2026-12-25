add_library(zenbridge_offline
  errors.hh
  vob_types.hh
  vob_types.cc
  fingerprint.hh
  fingerprint.cc
  process.hh
  process.cc
  class_properties.hh
  class_properties.cc
  waynet_analysis.hh
  waynet_analysis.cc
  asset_catalog.hh
  asset_catalog.cc
  script_catalog.hh
  script_catalog.cc
  world_session.hh
  world_session.cc
  binsafe_raw.hh
  binsafe_raw.cc
  engine_classes.hh
  engine_classes.cc
  source_audit.hh
  source_audit.cc
  sha256.hh
  sha256.cc
  world_navigation.cc
  world_rules.cc
  world_changeset.cc
  model_import.cc
  command_api.hh
  command_api.cc
  backend.hh
  backend.cc
)
target_include_directories(zenbridge_offline PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_link_libraries(zenbridge_offline PUBLIC zenkit nlohmann_json::nlohmann_json)
if(MSVC)
  target_compile_options(zenbridge_offline PRIVATE /W4 /permissive-)
else()
  target_compile_options(zenbridge_offline PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_executable(zenbridge-offline cli_main.cc)
if(MSVC)
  # UTF-8 jako strona kodowa ANSI procesu: sciezki z polskimi literami (profil uzytkownika) dzialaja w pakiecie.
  target_sources(zenbridge-offline PRIVATE zenbridge-utf8.manifest)
endif()
target_link_libraries(zenbridge-offline PRIVATE zenbridge_offline)
