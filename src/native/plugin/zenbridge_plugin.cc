// ZenBridge native backend - Union plugin, step 2.
//
// Loaded by Union from System/Autorun (see src/native/README in docs).
// - Hooks CGameManager::Run (Gothic II 2.6 fix, address from gothic-api),
//   which runs on the engine thread every loop iteration. Detours (MIT).
// - On each engine-thread iteration, drains a tiny command file
//   "zenbridge-cmd.txt" (cwd = game System folder). Commands are executed on
//   the engine thread, never on the caller's thread. Supported:
//     ping        -> log "pong"
//     status      -> log frame counter and whether the engine global exists
// - Logs to "zenbridge-native.log" (relative path, no machine paths).
//
// No world loading, VOB or render code here yet.

#include <windows.h>
#include <detours.h>
#include <cstdio>
#include <cstring>

namespace {

// CGameManager::Run (gothic-api, Gothic II 2.6 fix). thiscall, no args.
constexpr uintptr_t kCGameManagerRunAddr = 0x00425830;
// ogame global (gothic-api, Gothic II 2.6 fix).
constexpr uintptr_t kOgameGlobalAddr = 0x00AB0884;

using RunFn = void(__thiscall*)(void* self);
RunFn g_originalRun = nullptr;
unsigned long g_frames = 0;

void AppendLog(const char* message) {
  FILE* f = nullptr;
  if (fopen_s(&f, "zenbridge-native.log", "a") == 0 && f) {
    fprintf(f, "%s\n", message);
    fclose(f);
  }
}

void LogFmt(const char* fmt, unsigned long value) {
  char buf[256];
  sprintf_s(buf, fmt, value);
  AppendLog(buf);
}

// Runs one command line on the engine thread.
void ExecuteCommand(const char* line) {
  if (strcmp(line, "ping") == 0) {
    AppendLog("zenbridge-native: pong");
  } else if (strcmp(line, "status") == 0) {
    void* ogame = *reinterpret_cast<void**>(kOgameGlobalAddr);
    char buf[256];
    sprintf_s(buf, "zenbridge-native: status frame=%lu ogame=%s", g_frames,
              ogame ? "present" : "null");
    AppendLog(buf);
  } else {
    char buf[256];
    sprintf_s(buf, "zenbridge-native: unknown command '%s'", line);
    AppendLog(buf);
  }
}

// Reads and removes zenbridge-cmd.txt, if present. One command per line.
void DrainCommandFile() {
  FILE* f = nullptr;
  if (fopen_s(&f, "zenbridge-cmd.txt", "r") != 0 || !f) return;
  char line[128];
  while (fgets(line, sizeof(line), f)) {
    size_t n = strlen(line);
    while (n > 0 && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = '\0';
    if (n > 0) ExecuteCommand(line);
  }
  fclose(f);
  remove("zenbridge-cmd.txt");
}

// __fastcall: ECX carries `this` exactly as the thiscall original expects.
void __fastcall HookedRun(void* self, void* /*edx*/) {
  ++g_frames;
  if (g_frames == 1) AppendLog("zenbridge-native: first engine-thread call of CGameManager::Run");
  if (g_frames % 600 == 0) LogFmt("zenbridge-native: frame %lu", g_frames);
  DrainCommandFile();
  g_originalRun(self);
}

// Logs the first 8 bytes at an address as hex (diagnostics only).
void LogBytes(const char* label, uintptr_t addr) {
  const unsigned char* p = reinterpret_cast<const unsigned char*>(addr);
  char buf[160];
  sprintf_s(buf, "zenbridge-native: %s %02X %02X %02X %02X %02X %02X %02X %02X", label,
            p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7]);
  AppendLog(buf);
}

bool InstallRunHook() {
  LogBytes("bytes before attach at CGameManager::Run:", kCGameManagerRunAddr);
  g_originalRun = reinterpret_cast<RunFn>(kCGameManagerRunAddr);
  if (DetourTransactionBegin() != NO_ERROR) return false;
  DetourUpdateThread(GetCurrentThread());
  DetourAttach(reinterpret_cast<PVOID*>(&g_originalRun), reinterpret_cast<PVOID>(&HookedRun));
  LONG rc = DetourTransactionCommit();
  LogBytes("bytes after attach at CGameManager::Run:", kCGameManagerRunAddr);
  return rc == NO_ERROR;
}

}  // namespace

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID /*reserved*/) {
  switch (reason) {
    case DLL_PROCESS_ATTACH:
      DisableThreadLibraryCalls(module);
      AppendLog("zenbridge-native: DLL_PROCESS_ATTACH");
      AppendLog(InstallRunHook() ? "zenbridge-native: Run hook installed"
                                 : "zenbridge-native: Run hook FAILED");
      break;
    case DLL_PROCESS_DETACH:
      AppendLog("zenbridge-native: DLL_PROCESS_DETACH");
      break;
    default:
      break;
  }
  return TRUE;
}
