# doctest jest dostarczany przez ZenKit (vendor/doctest, pinowany przez jego podmoduł).
add_executable(zenbridge_offline_tests offline_tests.cc)
target_include_directories(zenbridge_offline_tests PRIVATE "${ZENBRIDGE_ZENKIT_DIR}/vendor/doctest")
target_link_libraries(zenbridge_offline_tests PRIVATE zenbridge_offline)
target_compile_definitions(zenbridge_offline_tests PRIVATE
  ZENBRIDGE_VERIFIER_EXE="$<TARGET_FILE:zenbridge-offline>")
add_dependencies(zenbridge_offline_tests zenbridge-offline)
add_test(NAME zenbridge_offline COMMAND zenbridge_offline_tests)
