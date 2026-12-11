// ZenBridge native backend - minimal Union plugin (step 1).
//
// Purpose: verify that a ZenBridge-built DLL placed in System/Autorun is
// loaded by Union (Gothic II 2.6 fix + Union 1.0m) and receives
// DLL_PROCESS_ATTACH. It writes a small log file next to the executable
// and does nothing else. No engine hooks are installed here.
//
// Build: see src/native/CMakeLists.txt (32-bit, MSVC).

#include <windows.h>
#include <cstdio>

namespace {

void AppendLog(const char* message) {
  // Log file is written to the current directory of the game process
  // (the game's System folder). Path is relative; no machine paths.
  FILE* f = nullptr;
  if (fopen_s(&f, "zenbridge-native.log", "a") == 0 && f) {
    fprintf(f, "%s\n", message);
    fclose(f);
  }
}

}  // namespace

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID /*reserved*/) {
  switch (reason) {
    case DLL_PROCESS_ATTACH:
      DisableThreadLibraryCalls(module);
      AppendLog("zenbridge-native: DLL_PROCESS_ATTACH");
      break;
    case DLL_PROCESS_DETACH:
      AppendLog("zenbridge-native: DLL_PROCESS_DETACH");
      break;
    default:
      break;
  }
  return TRUE;
}
