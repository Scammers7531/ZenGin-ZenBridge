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

namespace {

unsigned long g_frames = 0;

void AppendLog(const char* message) {
  FILE* f = nullptr;
  if (fopen_s(&f, "zenbridge-native.log", "a") == 0 && f) {
    fprintf(f, "%s\n", message);
    fclose(f);
  }
}

}  // namespace

#define GOTHIC_NAMESPACE Gothic_II_Addon
HOOKSPACE(Gothic_II_Addon, GetGameVersion() == Engine_G2A);
#include "ZenGin/Gothic_II_Addon/API/oGame.h"
#include "ZenGin/Gothic_II_Addon/API/zMenu.h"

namespace GOTHIC_NAMESPACE {

// Menu hooks: run before any world is loaded (DevBridge uses the same pair).
unsigned long g_menuHandleFrames = 0;
unsigned long g_menuRenders = 0;

void __fastcall ZenBridgeMenuHandleFrame(zCMenu* self, void* edx, int frameTime);
auto MenuHandleFrameHook = Union::CreateHook(
    SIGNATURE_OF(&zCMenu::HandleFrame), &ZenBridgeMenuHandleFrame, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeMenuHandleFrame(zCMenu* self, void* edx, int frameTime) {
  ++g_menuHandleFrames;
  if (g_menuHandleFrames == 1) AppendLog("zenbridge-native: first zCMenu::HandleFrame (menu stage)");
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

// Per-frame engine-thread hook (same method as DevBridge's RenderBlit hook).
void __fastcall ZenBridgeRenderBlit(oCGame* self, void* vtable);
auto RenderBlitHook = Union::CreateHook(
    SIGNATURE_OF(&oCGame::RenderBlit), &ZenBridgeRenderBlit, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeRenderBlit(oCGame* self, void* vtable) {
  ++g_frames;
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
