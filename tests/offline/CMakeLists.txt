# doctest jest dostarczany przez ZenKit (vendor/doctest, pinowany przez jego podmoduł).
add_executable(zenbridge_offline_tests offline_tests.cc)
target_include_directories(zenbridge_offline_tests PRIVATE "${ZENBRIDGE_ZENKIT_DIR}/vendor/doctest")
target_link_libraries(zenbridge_offline_tests PRIVATE zenbridge_offline)
if(MSVC)
  # Plik testow przekracza limit sekcji zwyklego .obj przy statycznym CRT (C1128 w CI paczki).
  target_compile_options(zenbridge_offline_tests PRIVATE /bigobj)
endif()
find_package(Python3 QUIET COMPONENTS Interpreter)
set(ZB_PYTHON "")
if(Python3_Interpreter_FOUND)
  set(ZB_PYTHON "${Python3_EXECUTABLE}")
else()
  # Testy z Pythonem zglaszaja blad (nie pomijaja sie po cichu); patrz scripts/tools/New-LocalPython.ps1.
  message(WARNING "Python 3 nie znaleziony: testy przykladow i klientow zakoncza sie bledem. Ustaw Python3_EXECUTABLE.")
endif()
target_compile_definitions(zenbridge_offline_tests PRIVATE
  ZENBRIDGE_VERIFIER_EXE="$<TARGET_FILE:zenbridge-offline>"
  ZENBRIDGE_PYTHON="${ZB_PYTHON}"
  ZENBRIDGE_ACCEPTANCE_SCRIPT="${CMAKE_SOURCE_DIR}/scripts/acceptance-real-worlds.py"
  ZENBRIDGE_EXAMPLES_DIR="${CMAKE_SOURCE_DIR}/examples/agent"
  ZENBRIDGE_EXAMPLES_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_agent_examples.py"
  ZENBRIDGE_CLIENT_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_common_client.py"
  ZENBRIDGE_APP_TEST="${CMAKE_SOURCE_DIR}/tests/app/test_real_offline.py"
  ZENBRIDGE_SHUTDOWN_TEST="${CMAKE_SOURCE_DIR}/tests/app/test_shutdown_recovery.py"
  ZENBRIDGE_UNKNOWN_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_unknown_classes.py"
  ZENBRIDGE_TOOLS_TEST="${CMAKE_SOURCE_DIR}/tests/app/test_real_tools.py"
  ZENBRIDGE_EFFECTS_TEST="${CMAKE_SOURCE_DIR}/scripts/app/suite_effects.py"
  ZENBRIDGE_REFUSALS_TEST="${CMAKE_SOURCE_DIR}/scripts/app/suite_refusals.py"
  ZENBRIDGE_DAMAGED_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_damaged_worlds.py"
  ZENBRIDGE_RAW_VALUES_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_raw_values.py"
  ZENBRIDGE_CHANGESET_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_changeset_input.py"
  ZENBRIDGE_ACCEPTANCE_TEST="${CMAKE_CURRENT_SOURCE_DIR}/test_acceptance_script.py")
add_dependencies(zenbridge_offline_tests zenbridge-offline)
add_test(NAME zenbridge_offline COMMAND zenbridge_offline_tests)
# Testy programu ZenBridge (src/app) na atrapach backendów; wersja z prawdziwym backendem jest przypadkiem w offline_tests.cc.
if(Python3_Interpreter_FOUND)
  add_test(NAME zenbridge_app COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_zenbridge_app.py")
  add_test(NAME zenbridge_worldbuilder COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_worldbuilder.py")
  add_test(NAME zenbridge_workdir COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_workdir.py")
  add_test(NAME zenbridge_bsptree COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_bsptree.py")
  add_test(NAME zenbridge_lightpatch COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_lightpatch.py")
  add_test(NAME zenbridge_remake COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_remake.py")
  add_test(NAME zenbridge_scenario_restore COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/app/test_scenario_restore.py")
endif()
