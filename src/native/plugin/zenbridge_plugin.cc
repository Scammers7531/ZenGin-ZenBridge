// ZenBridge native backend - Union plugin.
//
// Mechanism taken from ZenGin DevBridge (src/Plugin_g2a.cpp, Plugin.ipp):
// Union::CreateHook with SIGNATURE_OF from gothic-api, inside HOOKSPACE for Gothic II
// Night of the Raven. Union chains hooks on the same function, so this does not
// overwrite other hooks (for example from Spacer.NET). No raw address patching.
//
// Engine-thread command queue (priority 1): the hooks of zCMenu::HandleFrame and
// oCGame::RenderBlit run on the engine thread. Each call polls a command file
// (System\zenbridge-command.txt) at most every 200 ms, executes it on the engine
// thread, and writes System\zenbridge-response.json. Nothing reads engine objects
// from another thread.
//
// Commands so far: "ping", "state" (priority 2: pointers and counters from the engine).

#include <Union/Hook.h>
#include <ZenGin/zGothicAPI.h>

#include <windows.h>
#include <cstdio>
#include <cstdint>
#include <string>

namespace {

unsigned long g_frames = 0;

// Path of a file next to the plugin's folder: System\<name> for
// System\Autorun\ZenBridgeNative.dll. Absolute, because Gothic changes the working
// directory after load (a relative path silently writes elsewhere).
std::string PluginFolderFile(const char* name) {
  HMODULE self = nullptr;
  GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                     reinterpret_cast<LPCSTR>(&PluginFolderFile), &self);
  char dll[MAX_PATH] = {};
  GetModuleFileNameA(self, dll, MAX_PATH);
  std::string dir(dll);
  for (int up = 0; up < 2; ++up) {  // Autorun\ZenBridgeNative.dll -> System
    const auto cut = dir.find_last_of("\\/");
    if (cut == std::string::npos) break;
    dir.resize(cut);
  }
  return dir + "\\" + name;
}

// WinAPI only (no C runtime calls on the engine thread path).
void AppendLog(const char* message) {
  const std::string path = PluginFolderFile("zenbridge-native.log");
  HANDLE f = CreateFileA(path.c_str(), FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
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

// Writes the response file (replaced whole on each command).
void WriteResponse(const char* json) {
  const std::string path = PluginFolderFile("zenbridge-response.json");
  HANDLE f = CreateFileA(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (f == INVALID_HANDLE_VALUE) return;
  DWORD len = 0;
  while (json[len]) ++len;
  DWORD written = 0;
  WriteFile(f, json, len, &written, nullptr);
  CloseHandle(f);
}

}  // namespace

#define GOTHIC_NAMESPACE Gothic_II_Addon
HOOKSPACE(Gothic_II_Addon, GetGameVersion() == Engine_G2A);
#include "ZenGin/Gothic_II_Addon/API/oGame.h"
#include "ZenGin/Gothic_II_Addon/API/zMenu.h"
#include "ZenGin/Gothic_II_Addon/API/oGameManager.h"
#include "ZenGin/Gothic_II_Addon/API/oWorld.h"

namespace GOTHIC_NAMESPACE {

// Diagnostic: is the Union hook space active when hooks are created?
static const bool g_hookSpaceDiag = [] {
  char buf[160];
  sprintf_s(buf, "zenbridge-native: HookSpace active=%d", (int)Union::HookSpace::GetCurrentInstance().IsActive());
  AppendLog(buf);
  return true;
}();

unsigned long g_initScreenMenus = 0;
unsigned long g_menuHandleFrames = 0;
unsigned long g_menuRenders = 0;

// Engine-thread command queue. Called only from engine-thread hooks.
DWORD g_lastCommandPoll = 0;
bool g_commandsEnabled = true;
bool g_inCommand = false;  // loading a world calls RenderBlit again; never re-enter

std::string CurrentWorldName() {
  oCGame* game = ogame;
  if (!game) return {};
  oCWorld* world = reinterpret_cast<oCWorld*>(game->GetGameWorld());
  if (!world) return {};
  zSTRING name = world->GetWorldName();
  return name.ToChar() ? name.ToChar() : "";
}

void ProcessCommandOnEngineThread() {
  if (!g_commandsEnabled || g_inCommand) return;
  const DWORD now = GetTickCount();
  if (static_cast<DWORD>(now - g_lastCommandPoll) < 200) return;
  g_lastCommandPoll = now;

  const std::string cmdPath = PluginFolderFile("zenbridge-command.txt");
  HANDLE h = CreateFileA(cmdPath.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                         nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (h == INVALID_HANDLE_VALUE) return;
  char text[256] = {};
  DWORD got = 0;
  ReadFile(h, text, sizeof(text) - 1, &got, nullptr);
  CloseHandle(h);
  DeleteFileA(cmdPath.c_str());

  std::string cmd(text, got);
  while (!cmd.empty() && (cmd.back() == '\r' || cmd.back() == '\n' || cmd.back() == ' ')) cmd.pop_back();

  char resp[512];
  if (cmd == "ping") {
    wsprintfA(resp, "{\"ok\":true,\"command\":\"ping\",\"engine_thread\":true}");
  } else if (cmd == "state") {
    oCGame* game = ogame;
    const uintptr_t worldPtr = game ? reinterpret_cast<uintptr_t>(game->GetGameWorld()) : 0;
    const std::string worldName = CurrentWorldName();
    wsprintfA(resp,
              "{\"ok\":true,\"command\":\"state\",\"engine_thread\":true,\"gameMan\":\"%08X\",\"ogame\":\"%08X\","
              "\"world\":\"%08X\",\"world_name\":\"%s\",\"camera\":\"%08X\",\"menu_frames\":%u,\"render_frames\":%u}",
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(gameMan)),
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(game)), static_cast<unsigned>(worldPtr),
              worldName.c_str(),
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(game ? game->GetCamera() : nullptr)),
              static_cast<unsigned>(g_menuHandleFrames), static_cast<unsigned>(g_frames));
  } else if (cmd.rfind("open ", 0) == 0) {
    // Same sequence as SpacerNET_Union SpacerApp::LoadWorld: ChangeDir(DIR_WORLD), then
    // ogame->LoadGame(-2, name). Runs on the engine thread from a hook.
    const std::string name = cmd.substr(5);
    g_inCommand = true;
    zoptions->ChangeDir(DIR_WORLD);
    zSTRING worldFile(name.c_str());
    ogame->LoadGame(-2, worldFile);
    g_inCommand = false;
    const std::string loaded = CurrentWorldName();
    wsprintfA(resp, "{\"ok\":true,\"command\":\"open\",\"requested\":\"%s\",\"loaded_world\":\"%s\"}",
              name.c_str(), loaded.c_str());
  } else if (cmd == "render") {
    // Same guard as SpacerNET_Union Spacer_Loop.cpp: a game session, a world and a camera
    // are needed before Render() and RenderBlit() are called.
    oCGame* game = ogame;
    if (!game || !game->GetGameWorld() || !game->GetCamera()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"render\",\"error\":\"no_world_or_camera\"}");
    } else {
      g_inCommand = true;
      game->Render();
      game->RenderBlit();
      g_inCommand = false;
      wsprintfA(resp, "{\"ok\":true,\"command\":\"render\",\"rendered\":true,\"render_frames\":%u}",
                static_cast<unsigned>(g_frames));
    }
  } else {
    wsprintfA(resp, "{\"ok\":false,\"error\":\"unknown_command\",\"command\":\"%s\"}", cmd.c_str());
  }
  WriteResponse(resp);
  AppendLog(resp);
}

// Pre-gameplay hook: CGameManager::InitScreen_Menu (gothic-api signature).
void __fastcall ZenBridgeInitScreenMenu(CGameManager* self, void* edx);
auto InitScreenMenuHook = Union::CreateHook(
    SIGNATURE_OF(&CGameManager::InitScreen_Menu), &ZenBridgeInitScreenMenu, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeInitScreenMenu(CGameManager* self, void* edx) {
  ++g_initScreenMenus;
  if (g_initScreenMenus == 1) AppendLog("zenbridge-native: first CGameManager::InitScreen_Menu (pre-gameplay)");
  InitScreenMenuHook(self, edx);
}

void __fastcall ZenBridgeMenuHandleFrame(zCMenu* self, void* edx, int frameTime);
auto MenuHandleFrameHook = Union::CreateHook(
    SIGNATURE_OF(&zCMenu::HandleFrame), &ZenBridgeMenuHandleFrame, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeMenuHandleFrame(zCMenu* self, void* edx, int frameTime) {
  ++g_menuHandleFrames;
  if (g_menuHandleFrames == 1) AppendLog("zenbridge-native: first zCMenu::HandleFrame (menu stage)");
  ProcessCommandOnEngineThread();
  MenuHandleFrameHook(self, edx, frameTime);
}

void __fastcall ZenBridgeMenuRender(zCMenu* self, void* edx);
auto MenuRenderHook = Union::CreateHook(
    SIGNATURE_OF(&zCMenu::Render), &ZenBridgeMenuRender, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeMenuRender(zCMenu* self, void* edx) {
  ++g_menuRenders;
  if (g_menuRenders == 1) AppendLog("zenbridge-native: first zCMenu::Render (menu stage)");
  MenuRenderHook(self, edx);
}

void __fastcall ZenBridgeRenderBlit(oCGame* self, void* vtable);
auto RenderBlitHook = Union::CreateHook(
    SIGNATURE_OF(&oCGame::RenderBlit), &ZenBridgeRenderBlit, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeRenderBlit(oCGame* self, void* vtable) {
  ++g_frames;
  if (g_frames == 1) AppendLog("zenbridge-native: first engine-thread oCGame::RenderBlit");
  ProcessCommandOnEngineThread();
  RenderBlitHook(self, vtable);
}

}  // namespace GOTHIC_NAMESPACE

#undef GOTHIC_NAMESPACE
HOOKSPACE(Global, true);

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
