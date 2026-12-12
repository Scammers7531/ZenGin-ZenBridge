// ZenBridge native backend - Union plugin, step 4.
//
// Mechanism taken from ZenGin DevBridge (src/Plugin_g2a.cpp, Plugin.ipp):
// Union::CreateHook with SIGNATURE_OF(&oCGame::RenderBlit) from gothic-api,
// inside HOOKSPACE for Gothic II Night of the Raven. Union chains hooks on the
// same function, so this does not overwrite other hooks (for example from
// Spacer.NET). No raw address or byte patching here.
//
// Diagnostics only so far: counts engine-thread frames of oCGame::RenderBlit
// and writes "zenbridge-native.log" (relative path) every 600 frames.

#include <Union/Hook.h>
#include <ZenGin/zGothicAPI.h>

#include <windows.h>
#include <cstdio>
#include <string>

namespace {

unsigned long g_frames = 0;

// Log writes use WinAPI only (no C runtime), so logging from the readout
// thread cannot block on CRT locks.
// The log lives next to the plugin's folder (System\zenbridge-native.log for
// System\Autorun\ZenBridgeNative.dll). It must not be relative: Gothic changes the
// working directory after load, so a relative path silently writes elsewhere.
void AppendLog(const char* message) {
  static char logPath[MAX_PATH] = {};
  if (logPath[0] == '\0') {
    HMODULE self = nullptr;
    GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCSTR>(&AppendLog), &self);
    char dll[MAX_PATH] = {};
    GetModuleFileNameA(self, dll, MAX_PATH);
    std::string dir(dll);
    for (int up = 0; up < 2; ++up) {  // Autorun\ZenBridgeNative.dll -> System
      const auto cut = dir.find_last_of("\\/");
      if (cut == std::string::npos) break;
      dir.resize(cut);
    }
    std::snprintf(logPath, sizeof(logPath), "%s\\zenbridge-native.log", dir.c_str());
  }
  HANDLE f = CreateFileA(logPath, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
                         nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (f == INVALID_HANDLE_VALUE) return;
  SetFilePointer(f, 0, nullptr, FILE_END);
  DWORD len = 0;
  while (message[len]) ++len;
  DWORD written = 0;
  WriteFile(f, message, len, &written, nullptr);
  WriteFile(f, "\r\n", 2, &written, nullptr);
  CloseHandle(f);
}

}  // namespace

#define GOTHIC_NAMESPACE Gothic_II_Addon
HOOKSPACE(Gothic_II_Addon, GetGameVersion() == Engine_G2A);
#include "ZenGin/Gothic_II_Addon/API/oGame.h"
#include "ZenGin/Gothic_II_Addon/API/zMenu.h"
#include "ZenGin/Gothic_II_Addon/API/oGameManager.h"

// Starts the state readout thread once, from inside an engine hook (not DllMain).
void EnsureReadoutThread();

namespace GOTHIC_NAMESPACE {

// Diagnostic: is the Union hook space active when hooks are created?
// If it is not, CreateHook silently returns a no-op hook.
static const bool g_hookSpaceDiag = [] {
  char buf[160];
  sprintf_s(buf, "zenbridge-native: HookSpace active=%d", (int)Union::HookSpace::GetCurrentInstance().IsActive());
  AppendLog(buf);
  return true;
}();

// Pre-gameplay hook: CGameManager::InitScreen_Menu (gothic-api signature).
unsigned long g_initScreenMenus = 0;
void __fastcall ZenBridgeInitScreenMenu(CGameManager* self, void* edx);
auto InitScreenMenuHook = Union::CreateHook(
    SIGNATURE_OF(&CGameManager::InitScreen_Menu), &ZenBridgeInitScreenMenu, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeInitScreenMenu(CGameManager* self, void* edx) {
  ++g_initScreenMenus;
  EnsureReadoutThread();
  if (g_initScreenMenus == 1) AppendLog("zenbridge-native: first CGameManager::InitScreen_Menu (pre-gameplay)");
  InitScreenMenuHook(self, edx);
}

// Menu hooks: run before any world is loaded (DevBridge uses the same pair).
unsigned long g_menuHandleFrames = 0;
unsigned long g_menuRenders = 0;

void __fastcall ZenBridgeMenuHandleFrame(zCMenu* self, void* edx, int frameTime);
auto MenuHandleFrameHook = Union::CreateHook(
    SIGNATURE_OF(&zCMenu::HandleFrame), &ZenBridgeMenuHandleFrame, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeMenuHandleFrame(zCMenu* self, void* edx, int frameTime) {
  ++g_menuHandleFrames;
  EnsureReadoutThread();
  if (g_menuHandleFrames == 1) AppendLog("zenbridge-native: first zCMenu::HandleFrame (menu stage)");
  MenuHandleFrameHook(self, edx, frameTime);
}

void __fastcall ZenBridgeMenuRender(zCMenu* self, void* edx);
auto MenuRenderHook = Union::CreateHook(
    SIGNATURE_OF(&zCMenu::Render), &ZenBridgeMenuRender, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeMenuRender(zCMenu* self, void* edx) {
  ++g_menuRenders;
  EnsureReadoutThread();
  if (g_menuRenders == 1) AppendLog("zenbridge-native: first zCMenu::Render (menu stage)");
  MenuRenderHook(self, edx);
}

// Per-frame engine-thread hook (same method as DevBridge's RenderBlit hook).
void __fastcall ZenBridgeRenderBlit(oCGame* self, void* vtable);
auto RenderBlitHook = Union::CreateHook(
    SIGNATURE_OF(&oCGame::RenderBlit), &ZenBridgeRenderBlit, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeRenderBlit(oCGame* self, void* vtable) {
  ++g_frames;
  EnsureReadoutThread();
  if (g_frames == 1) AppendLog("zenbridge-native: first engine-thread oCGame::RenderBlit");
  if (g_frames % 600 == 0) {
    char buf[128];
    sprintf_s(buf, "zenbridge-native: RenderBlit frames=%lu", g_frames);
    AppendLog(buf);
  }
  RenderBlitHook(self, vtable);
}

}  // namespace GOTHIC_NAMESPACE

#undef GOTHIC_NAMESPACE
HOOKSPACE(Global, true);

// Diagnostic state readout from a plugin thread (every 5 s): reads the engine
// globals and the hook counters, so the log shows which stage the game is in.
DWORD WINAPI StateReadoutThread(LPVOID) {
  AppendLog("zenbridge-native: state readout thread entered");
  for (;;) {
    Sleep(5000);
    char buf[256];
    wsprintfA(buf, "zenbridge-native: state gameMan=%08X ogame=%08X menuHandleFrame=%u menuRender=%u initScreenMenu=%u renderBlit=%u",
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(Gothic_II_Addon::gameMan)),
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(Gothic_II_Addon::ogame)),
              static_cast<unsigned>(Gothic_II_Addon::g_menuHandleFrames),
              static_cast<unsigned>(Gothic_II_Addon::g_menuRenders),
              static_cast<unsigned>(Gothic_II_Addon::g_initScreenMenus),
              static_cast<unsigned>(g_frames));
    AppendLog(buf);
  }
  return 0;
}

void EnsureReadoutThread() {
  static volatile LONG started = 0;
  if (InterlockedCompareExchange(&started, 1, 0) != 0) return;
  HANDLE readout = CreateThread(nullptr, 0, StateReadoutThread, nullptr, 0, nullptr);
  char buf[128];
  wsprintfA(buf, "zenbridge-native: readout thread started from hook, handle=%08X",
            static_cast<unsigned>(reinterpret_cast<uintptr_t>(readout)));
  AppendLog(buf);
}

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
