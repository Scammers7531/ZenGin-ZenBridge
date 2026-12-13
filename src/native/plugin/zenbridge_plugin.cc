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
#include <memory>
#include <string>
#include <vector>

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
#include "ZenGin/Gothic_II_Addon/API/zZone.h"
#include "ZenGin/Gothic_II_Addon/API/zVobMisc.h"
#include "ZenGin/Gothic_II_Addon/API/zCsCamera.h"
#include "ZenGin/Gothic_II_Addon/API/oMobInter.h"
#include "ZenGin/Gothic_II_Addon/API/zRenderer.h"
#include "ZenGin/Gothic_II_Addon/API/zTexConvert.h"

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
// When on: the main menu is neither handled nor drawn, and the world is rendered from
// the menu-frame hook (as SpacerNET_Union's own loop does: Render() then RenderBlit()).
bool g_suppressMenu = false;
// When on: oCWorldTimer::Timer is skipped, so world time, NPC routines and the world's
// time-driven updates stop (same mechanism as SpacerNET_Union Spacer_Hooks.cpp
// oCWorldTimer::Timer_Hook with theApp.holdTime). Used for deterministic screenshots.
bool g_freezeWorldTimer = false;
// VOb last created by vob_add (only this plugin's own test objects are ever removed).
zCVob* g_addedVob = nullptr;

// Copies the renderer's front buffer to an uncompressed TGA (same method as DevBridge
// capturePendingScreenshot: zrenderer->Vid_GetFrontBufferCopy, then BGRA_8888 pixels).
// Returns "" on success, otherwise an error code. Runs on the engine thread only.
std::string CaptureFrontBufferTga(const std::string& file) {
  if (file.empty() || file.find_first_of("\\/:") != std::string::npos || file.find("..") != std::string::npos)
    return "bad_file_name";
  if (!zrenderer) return "renderer_unavailable";
  std::unique_ptr<zCTextureConvert> image(zrenderer->CreateTextureConvert());
  if (!image) return "create_texture_convert_failed";
  if (!zrenderer->Vid_GetFrontBufferCopy(*image)) return "front_buffer_copy_failed";
  image->ConvertToNewFormat(zRND_TEX_FORMAT_BGRA_8888);
  const zCTextureInfo info = image->GetTextureInfo();
  if (info.sizeX <= 0 || info.sizeY <= 0 || info.sizeX > 65535 || info.sizeY > 65535 ||
      info.texFormat != zRND_TEX_FORMAT_BGRA_8888)
    return "unsupported_buffer";
  std::vector<unsigned char> pixels(static_cast<std::size_t>(info.sizeX) * info.sizeY * 4);
  if (!image->CopyTextureDataTo(0, pixels.data(), info.sizeX * 4)) return "copy_pixels_failed";

  unsigned char header[18] = {};
  header[2] = 2;  // uncompressed true-color
  header[12] = static_cast<unsigned char>(info.sizeX & 0xff);
  header[13] = static_cast<unsigned char>((info.sizeX >> 8) & 0xff);
  header[14] = static_cast<unsigned char>(info.sizeY & 0xff);
  header[15] = static_cast<unsigned char>((info.sizeY >> 8) & 0xff);
  header[16] = 32;
  header[17] = 0x28;  // 8 alpha bits, top-left origin

  const std::string dir = PluginFolderFile("zenbridge-shots");
  CreateDirectoryA(dir.c_str(), nullptr);
  const std::string path = dir + "\\" + file;
  HANDLE f = CreateFileA(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (f == INVALID_HANDLE_VALUE) return "save_open_failed";
  DWORD written = 0;
  WriteFile(f, header, sizeof(header), &written, nullptr);
  WriteFile(f, pixels.data(), static_cast<DWORD>(pixels.size()), &written, nullptr);
  CloseHandle(f);
  return "";
}

std::string CurrentWorldName() {
  oCGame* game = ogame;
  if (!game) return {};
  oCWorld* world = reinterpret_cast<oCWorld*>(game->GetGameWorld());
  if (!world) return {};
  zSTRING name = world->GetWorldName();
  return name.ToChar() ? name.ToChar() : "";
}

// Number of VOBs in the world's global tree (same walk as list_vobs). Engine thread only.
int CountWorldVobs(oCWorld* world) {
  int n = 0;
  std::vector<zCTree<zCVob>*> stack;
  if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
  while (!stack.empty()) {
    zCTree<zCVob>* node = stack.back();
    stack.pop_back();
    for (zCTree<zCVob>* m = node; m; m = m->next) {
      if (m->data) ++n;
      if (m->firstChild) stack.push_back(m->firstChild);
    }
  }
  return n;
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

  char resp[4096];
  if (cmd == "ping") {
    wsprintfA(resp, "{\"ok\":true,\"command\":\"ping\",\"engine_thread\":true,\"pid\":%lu}",
              static_cast<unsigned long>(GetCurrentProcessId()));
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
    char logBuf[320];
    wsprintfA(logBuf, "zenbridge-native: open received pid=%lu name=%s ogame=%08X gameMan=%08X",
              static_cast<unsigned long>(GetCurrentProcessId()), name.c_str(),
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(ogame)),
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(gameMan)));
    AppendLog(logBuf);
    if (!ogame) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"open\",\"error\":\"no_game_session\"}");
    } else {
      g_inCommand = true;
      zoptions->ChangeDir(DIR_WORLD);
      AppendLog("zenbridge-native: open ChangeDir(DIR_WORLD) returned");
      zSTRING worldFile(name.c_str());
      AppendLog("zenbridge-native: open LoadGame enter");
      ogame->LoadGame(-2, worldFile);
      AppendLog("zenbridge-native: open LoadGame exit");
      g_inCommand = false;
      const std::string loaded = CurrentWorldName();
      wsprintfA(resp, "{\"ok\":true,\"command\":\"open\",\"requested\":\"%s\",\"loaded_world\":\"%s\"}",
                name.c_str(), loaded.c_str());
    }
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
  } else if (cmd.rfind("vob_add_visual ", 0) == 0) {
    // vob_add_visual <x> <y> <z> <index> : new empty VOb at x y z that uses the visual of the VOb
    // with list index <index> (same traversal as list_vobs). Reports whether the visual was shared.
    float x = 0, y = 0, z = 0;
    int index = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 15, "%f %f %f %d", &x, &y, &z, &index) != 4) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add_visual\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      std::vector<zCTree<zCVob>*> stack;
      std::vector<zCVob*> vobs;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) vobs.push_back(n->data);
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (index < 1 || index > static_cast<int>(vobs.size())) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add_visual\",\"error\":\"index_out_of_range\"}");
      } else {
        zCVisual* visual = vobs[index - 1]->GetVisual();
        zCVob* vob = dynamic_cast<zCVob*>(zCVob::_CreateNewInstance());
        if (!vob) {
          wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add_visual\",\"error\":\"create_failed\"}");
        } else {
          world->AddVob(vob);
          vob->SetPositionWorld(zVEC3(x, y, z));
          if (visual) vob->SetVisual(visual);
          g_addedVob = vob;
          std::snprintf(resp, sizeof(resp),
                        "{\"ok\":true,\"command\":\"vob_add_visual\",\"visual_source_index\":%d,\"visual_set\":%s,\"visual_shared\":%s}",
                        index, visual ? "true" : "false", (visual && vob->GetVisual() == visual) ? "true" : "false");
        }
      }
    }
  } else if (cmd.rfind("vob_add ", 0) == 0 || cmd == "vob_remove_added") {
    // vob_add x y z : creates an empty zCVob with the engine's own factory, adds it to the world
    // (zCWorld::AddVob) and places it. vob_remove_added : removes the last vob added by this plugin
    // (zCVob::RemoveVobFromWorld). Both report the world's VOb count before and after.
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    auto countVobs = [&](oCWorld* w) {
      int n = 0;
      std::vector<zCTree<zCVob>*> stack;
      if (w->globalVobTree.firstChild) stack.push_back(w->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n2 = node; n2; n2 = n2->next) {
          if (n2->data) ++n;
          if (n2->firstChild) stack.push_back(n2->firstChild);
        }
      }
      return n;
    };
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_edit\",\"error\":\"no_world\"}");
    } else if (cmd == "vob_remove_added") {
      if (!g_addedVob) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_remove_added\",\"error\":\"nothing_added\"}");
      } else {
        const int before = countVobs(world);
        g_addedVob->RemoveVobFromWorld();
        g_addedVob = nullptr;
        const int after = countVobs(world);
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"vob_remove_added\",\"total_before\":%d,\"total_after\":%d}", before, after);
      }
    } else {
      float x = 0, y = 0, z = 0;
      if (sscanf(cmd.c_str() + 8, "%f %f %f", &x, &y, &z) != 3) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add\",\"error\":\"bad_args\"}");
      } else {
        const int before = countVobs(world);
        zCObject* created = zCVob::_CreateNewInstance();
        zCVob* vob = dynamic_cast<zCVob*>(created);
        if (!vob) {
          wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add\",\"error\":\"create_failed\"}");
        } else {
          world->AddVob(vob);
          vob->SetPositionWorld(zVEC3(x, y, z));
          g_addedVob = vob;
          const int after = countVobs(world);
          std::snprintf(resp, sizeof(resp),
                        "{\"ok\":true,\"command\":\"vob_add\",\"total_before\":%d,\"total_after\":%d,\"pos\":[%.1f,%.1f,%.1f]}",
                        before, after, x, y, z);
        }
      }
    }
  } else if (cmd.rfind("save_world_nohero ", 0) == 0) {
    // Same as save_world, but also takes the player NPC (oCNpc::player) out of the world before
    // saving and puts it back afterwards. Tests whether the player object is what changes at the start.
    const std::string name = cmd.substr(18);
    if (!ogame || name.empty() || name.find_first_of("\\/:") != std::string::npos || name.find("..") != std::string::npos) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world_nohero\",\"error\":\"bad_name\"}");
    } else {
      zCVob* camVob = ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
      zCWorld* camHome = camVob ? camVob->GetHomeWorld() : nullptr;
      zCVob* hero = oCNpc::player;
      zCWorld* heroHome = hero ? hero->GetHomeWorld() : nullptr;
      const bool removedCam = (camVob && camHome);
      const bool removedHero = (hero && heroHome);
      if (removedCam) camHome->RemoveVob(camVob);
      if (removedHero) heroHome->RemoveVob(hero);
      zoptions->ChangeDir(DIR_WORLD);
      zSTRING target(name.c_str());
      ogame->SaveWorld(target, zCWorld::zWLD_SAVE_EDITOR_UNCOMPILED, 0, 0);
      if (removedHero) ogame->GetWorld()->AddVob(hero);
      if (removedCam) ogame->GetWorld()->AddVob(camVob);
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"save_world_nohero\",\"file\":\"%s\",\"camera_removed\":%s,\"hero_removed\":%s}",
                    name.c_str(), removedCam ? "true" : "false", removedHero ? "true" : "false");
    }
  } else if (cmd.rfind("save_world ", 0) == 0) {
    // save_world <name.ZEN> : saves the loaded world as an uncompiled ZEN into the world directory
    // with the engine's oCGame::SaveWorld (zWLD_SAVE_EDITOR_UNCOMPILED), as SpacerNET_Union does
    // (Macros.cpp / World.cpp). The name must be a new file; the caller checks the result.
    const std::string name = cmd.substr(11);
    if (!ogame || name.empty() || name.find_first_of("\\/:") != std::string::npos || name.find("..") != std::string::npos) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world\",\"error\":\"bad_name\"}");
    } else {
      // As SpacerNET_Union HandleWorldBeforeSave / HandleWorldAfterSave: the camera's connected vob
      // is taken out of the world before saving and put back afterwards.
      zCVob* camVob = ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
      zCWorld* home = camVob ? camVob->GetHomeWorld() : nullptr;
      const bool removedCam = (camVob && home);
      if (removedCam) home->RemoveVob(camVob);
      zoptions->ChangeDir(DIR_WORLD);
      zSTRING target(name.c_str());
      ogame->SaveWorld(target, zCWorld::zWLD_SAVE_EDITOR_UNCOMPILED, 0, 0);
      if (removedCam) {
        ogame->GetWorld()->AddVob(camVob);
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"save_world\",\"file\":\"%s\",\"camera_vob_removed\":%s}",
                    name.c_str(), removedCam ? "true" : "false");
    }
  } else if (cmd.rfind("camera_farclip ", 0) == 0) {
    // camera_farclip <z> : sets vobFarClipZ of the game camera (0 clips all geometry).
    int z = 0;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!cam || sscanf(cmd.c_str() + 15, "%d", &z) != 1) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"camera_farclip\",\"error\":\"no_camera_or_bad_args\"}");
    } else {
      const int before = cam->vobFarClipZ;
      cam->vobFarClipZ = z;
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"camera_farclip\",\"before\":%d,\"after\":%d}", before, cam->vobFarClipZ);
    }
  } else if (cmd.rfind("vob_rotate ", 0) == 0) {
    // vob_rotate <index> <heading_y_deg_world_vector x y z> : sets the world heading (Y axis) of
    // the VOb with the given list_vobs index, using zCVob::SetHeadingYWorld(zVEC3).
    int index = 0;
    float x = 0, y = 0, z = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 11, "%d %f %f %f", &index, &x, &y, &z) != 4) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_rotate\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      std::vector<zCTree<zCVob>*> stack;
      std::vector<zCVob*> vobs;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) vobs.push_back(n->data);
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (index < 1 || index > static_cast<int>(vobs.size())) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_rotate\",\"error\":\"index_out_of_range\"}");
      } else {
        zCVob* vob = vobs[index - 1];
        zVEC3 at = vob->GetAtVectorWorld();
        vob->SetHeadingYWorld(zVEC3(x, y, z));
        zVEC3 after = vob->GetAtVectorWorld();
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"vob_rotate\",\"index\":%d,\"at_before\":[%.2f,%.2f,%.2f],\"at_after\":[%.2f,%.2f,%.2f]}",
                      index, at[0], at[1], at[2], after[0], after[1], after[2]);
      }
    }
  } else if (cmd == "camera_matrix") {
    // Writes camMatrix of zCCamera::activeCam and of the game camera (ogame->GetCamera()) to
    // System\zenbridge-camera.txt, with their viewport data, to compare the two cameras.
    zCCamera* game = ogame ? ogame->GetCamera() : nullptr;
    zCCamera* active = zCCamera::activeCam;
    const std::string path = PluginFolderFile("zenbridge-camera.txt");
    std::FILE* out = std::fopen(path.c_str(), "wb");
    auto dump = [&](const char* name, zCCamera* c) {
      if (!out) return;
      if (!c) {
        std::fprintf(out, "%s: null\n", name);
        return;
      }
      std::fprintf(out, "%s: ptr=%08X vob=%08X\n", name, static_cast<unsigned>(reinterpret_cast<uintptr_t>(c)),
                   static_cast<unsigned>(reinterpret_cast<uintptr_t>(c->connectedVob)));
      for (int r = 0; r < 4; ++r)
        std::fprintf(out, "  row%d: %.3f %.3f %.3f %.3f\n", r, c->camMatrix.v[r][0], c->camMatrix.v[r][1],
                     c->camMatrix.v[r][2], c->camMatrix.v[r][3]);
      std::fprintf(out, "  viewport: xmin=%d ymin=%d xdim=%d ydim=%d fmin=%.1f,%.1f fmax=%.1f,%.1f\n",
                   c->vpData.xmin, c->vpData.ymin, c->vpData.xdim, c->vpData.ydim, c->vpData.xminFloat,
                   c->vpData.yminFloat, c->vpData.xmaxFloat, c->vpData.ymaxFloat);
      std::fprintf(out, "  fov: vobFarClipZ=%d\n", c->vobFarClipZ);
    };
    dump("active", active);
    dump("game", game);
    if (out) std::fclose(out);
    std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"camera_matrix\",\"file\":\"System\\\\zenbridge-camera.txt\",\"active_is_game\":%s}",
                  (active == game) ? "true" : "false");
  } else if (cmd.rfind("active_move ", 0) == 0) {
    // active_move x y z : moves the VOb of zCCamera::activeCam (the camera that renders), without
    // Activate(), as SpacerNET_Union's CameraMoving does with its connected vob.
    float x = 0, y = 0, z = 0;
    zCCamera* active = zCCamera::activeCam;
    if (!active || !active->connectedVob || sscanf(cmd.c_str() + 12, "%f %f %f", &x, &y, &z) != 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"active_move\",\"error\":\"no_active_camera_vob_or_bad_args\"}");
    } else {
      float bx = 0, by = 0, bz = 0;
      active->connectedVob->GetPositionWorld(bx, by, bz);
      active->connectedVob->SetPositionWorld(zVEC3(x, y, z));
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"active_move\",\"before\":[%.1f,%.1f,%.1f],\"after\":[%.1f,%.1f,%.1f],\"active_is_game\":%s}",
                    bx, by, bz, x, y, z, (active == ogame->GetCamera()) ? "true" : "false");
    }
  } else if (cmd.rfind("vob_in_front ", 0) == 0) {
    // vob_in_front <distance> <index> : VOb with the visual of VOb <index>, placed <distance> units
    // along the at-vector of the game camera's VOb (zCVob::GetAtVectorWorld).
    float dist = 0;
    int index = 0;
    zCVob* camVob = ogame && ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!camVob || !world || sscanf(cmd.c_str() + 13, "%f %d", &dist, &index) != 2) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_in_front\",\"error\":\"no_camera_vob_or_bad_args\"}");
    } else {
      zVEC3 at = camVob->GetAtVectorWorld();
      float cx = 0, cy = 0, cz = 0;
      camVob->GetPositionWorld(cx, cy, cz);
      zVEC3 p(cx + dist * at[0], cy + dist * at[1], cz + dist * at[2]);
      std::vector<zCTree<zCVob>*> stack;
      std::vector<zCVob*> vobs;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) vobs.push_back(n->data);
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (index < 1 || index > static_cast<int>(vobs.size())) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_in_front\",\"error\":\"index_out_of_range\"}");
      } else {
        zCVisual* visual = vobs[index - 1]->GetVisual();
        zCVob* vob = dynamic_cast<zCVob*>(zCVob::_CreateNewInstance());
        if (!vob) {
          wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_in_front\",\"error\":\"create_failed\"}");
        } else {
          // Counts in the same engine tick as the insert, so the delta is exactly this VOb
          // (list_vobs taken in separate ticks also sees VOBs spawned by the world meanwhile).
          const int totalBefore = CountWorldVobs(world);
          world->AddVob(vob);
          vob->SetPositionWorld(p);
          if (visual) vob->SetVisual(visual);
          g_addedVob = vob;
          const int totalAfter = CountWorldVobs(world);
          std::snprintf(resp, sizeof(resp),
                        "{\"ok\":true,\"command\":\"vob_in_front\",\"at\":[%.3f,%.3f,%.3f],\"pos\":[%.1f,%.1f,%.1f],\"visual_set\":%s,\"total_before\":%d,\"total_after\":%d}",
                        at[0], at[1], at[2], p[0], p[1], p[2], visual ? "true" : "false", totalBefore, totalAfter);
        }
      }
    }
  } else if (cmd == "active_copy_matrix") {
    // Copies the game camera's camMatrix into zCCamera::activeCam, without Activate() and without
    // moving any VOb. Tests whether the rendering camera draws the world when its matrix is right.
    zCCamera* active = zCCamera::activeCam;
    zCCamera* game = ogame ? ogame->GetCamera() : nullptr;
    if (!active || !game) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"active_copy_matrix\",\"error\":\"no_cameras\"}");
    } else if (active == game) {
      wsprintfA(resp, "{\"ok\":true,\"command\":\"active_copy_matrix\",\"same_camera\":true}");
    } else {
      active->SetTransform(zCAM_TRAFO_VIEW, game->GetTransform(zCAM_TRAFO_VIEW));
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"active_copy_matrix\",\"same_camera\":false}");
    }
  } else if (cmd == "camera_pos") {
    // Reads the camera's connected vob position now (engine thread), to see whether the game
    // moves it back after a camera_move (the frame update may re-place it from the player).
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!cam || !cam->connectedVob) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"camera_pos\",\"error\":\"no_camera_vob\"}");
    } else {
      float px = 0, py = 0, pz = 0;
      cam->connectedVob->GetPositionWorld(px, py, pz);
      zCCamera* active = zCCamera::activeCam;
      const bool same = (active == cam);
      float ax = 0, ay = 0, az = 0;
      if (active && active->connectedVob) active->connectedVob->GetPositionWorld(ax, ay, az);
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"camera_pos\",\"pos\":[%.1f,%.1f,%.1f],\"active_is_game_cam\":%s,\"active_pos\":[%.1f,%.1f,%.1f]}",
                    px, py, pz, same ? "true" : "false", ax, ay, az);
    }
  } else if (cmd.rfind("camera_move ", 0) == 0) {
    // Moves the camera's connected vob to a world position (editor camera control, engine thread).
    float x = 0, y = 0, z = 0;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (sscanf(cmd.c_str() + 12, "%f %f %f", &x, &y, &z) != 3 || !cam || !cam->connectedVob) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"camera_move\",\"error\":\"no_camera_vob_or_bad_args\"}");
    } else {
      zCVob* vob = cam->connectedVob;
      float bx = 0, by = 0, bz = 0, ax = 0, ay = 0, az = 0;
      vob->GetPositionWorld(bx, by, bz);
      vob->SetPositionWorld(zVEC3(x, y, z));
      cam->Activate();  // the view matrix is taken from the camera once it is activated
      vob->GetPositionWorld(ax, ay, az);
      // wsprintfA has no %f support, so use snprintf for the float fields
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"camera_move\",\"before\":[%.1f,%.1f,%.1f],\"after\":[%.1f,%.1f,%.1f]}",
                    bx, by, bz, ax, ay, az);
    }
  } else if (cmd.rfind("vob_move ", 0) == 0) {
    // vob_move <index> x y z : index as written by list_vobs (traversal order). Sets world position.
    int index = 0;
    float x = 0, y = 0, z = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 9, "%d %f %f %f", &index, &x, &y, &z) != 4) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_move\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      std::vector<zCTree<zCVob>*> stack;
      std::vector<zCTree<zCVob>*> nodes;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) nodes.push_back(n);
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (index < 1 || index > static_cast<int>(nodes.size())) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_move\",\"error\":\"index_out_of_range\",\"total\":%d}",
                  static_cast<int>(nodes.size()));
      } else {
        zCVob* vob = nodes[index - 1]->data;
        vob->SetPositionWorld(zVEC3(x, y, z));
        float ax = 0, ay = 0, az = 0;
        vob->GetPositionWorld(ax, ay, az);
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"vob_move\",\"index\":%d,\"after\":[%.1f,%.1f,%.1f]}",
                      index, ax, ay, az);
      }
    }
  } else if (cmd.rfind("vob_info ", 0) == 0) {
    // vob_info <name>: read-only. First VOb (depth-first over the global tree) whose engine object name
    // equals <name>. Reports the engine's own view of the fields the offline backend writes.
    const std::string want = cmd.substr(9);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_info\",\"error\":\"no_world\"}");
    } else {
      zCVob* hit = nullptr;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!hit && !stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n && !hit; n = n->next) {
          if (n->data) {
            const char* nm = n->data->GetObjectName().ToChar();
            if (nm && want == nm) hit = n->data;
          }
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (!hit) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_info\",\"found\":false,\"name\":\"%s\"}", want.c_str());
      } else {
        float px = 0, py = 0, pz = 0;
        hit->GetPositionWorld(px, py, pz);
        const char* preset = hit->GetVobPresetName().ToChar();
        zCClassDef* def = hit->_GetClassDef();
        const char* cls = (def && def->className.ToChar()) ? def->className.ToChar() : "";
        std::string visName;
        if (zCVisual* vis = hit->GetVisual()) {
          const char* vn = vis->GetVisualName().ToChar();
          if (vn) visName = vn;
        }
        // Orientacja (wektory swiata: prawy, gorny, przedni) i rodzic w drzewie VObow. Dla swiatel i dzwiekow
        // dodatkowo pola klasy, zeby test mogl porownac je z zapisem offline.
        zVEC3 rightV = hit->GetRightVectorWorld();
        zVEC3 upV = hit->GetUpVectorWorld();
        zVEC3 atV = hit->GetAtVectorWorld();
        std::string parentName;
        if (hit->globalVobTreeNode && hit->globalVobTreeNode->parent && hit->globalVobTreeNode->parent->data) {
          const char* pn = hit->globalVobTreeNode->parent->data->GetObjectName().ToChar();
          if (pn) parentName = pn;
        }
        std::string extra;
        char extraBuf[384];
        if (auto* light = dynamic_cast<zCVobLight*>(hit)) {
          std::snprintf(extraBuf, sizeof(extraBuf),
                        ",\"light\":{\"range\":%.3f,\"color\":[%d,%d,%d],\"on\":%s,\"is_static\":%s}",
                        light->lightData.range, static_cast<int>(light->lightData.lightColor.r),
                        static_cast<int>(light->lightData.lightColor.g), static_cast<int>(light->lightData.lightColor.b),
                        light->lightData.isTurnedOn ? "true" : "false", light->lightData.isStatic ? "true" : "false");
          extra += extraBuf;
        }
        if (auto* snd = dynamic_cast<zCVobSound*>(hit)) {
          const char* sn = snd->soundName.ToChar();
          std::snprintf(extraBuf, sizeof(extraBuf), ",\"sound\":{\"name\":\"%s\",\"radius\":%.3f,\"mode\":%d}",
                        sn ? sn : "", snd->soundRadius, static_cast<int>(snd->soundMode));
          extra += extraBuf;
        }
        if (auto* trg = dynamic_cast<zCTrigger*>(hit)) {
          const char* tg = trg->triggerTarget.ToChar();
          std::snprintf(extraBuf, sizeof(extraBuf),
                        ",\"trigger\":{\"target\":\"%s\",\"max_activation_count\":%d,\"retrigger_delay_sec\":%.3f,\"fire_delay_sec\":%.3f}",
                        tg ? tg : "", static_cast<int>(trg->numCanBeActivated), trg->retriggerWaitSec, trg->fireDelaySec);
          extra += extraBuf;
        }
        if (auto* mov = dynamic_cast<zCMover*>(hit)) {
          std::snprintf(extraBuf, sizeof(extraBuf), ",\"mover\":{\"stay_open_time_sec\":%.3f}", mov->stayOpenTimeSec);
          extra += extraBuf;
        }
        if (auto* cam = dynamic_cast<zCCSCamera*>(hit)) {
          const char* fv = cam->autoCamFocusVobName.ToChar();
          std::snprintf(extraBuf, sizeof(extraBuf), ",\"cutscene_camera\":{\"total_duration\":%.3f,\"auto_focus_vob\":\"%s\"}",
                        cam->totalTime, fv ? fv : "");
          extra += extraBuf;
        }
        if (auto* mob = dynamic_cast<oCMobInter*>(hit)) {
          const char* cf = mob->conditionFunc.ToChar();
          const char* sf = mob->onStateFuncName.ToChar();
          const char* ui = mob->useWithItem.ToChar();
          std::snprintf(extraBuf, sizeof(extraBuf),
                        ",\"interactive\":{\"condition_function\":\"%s\",\"on_state_change_function\":\"%s\",\"item\":\"%s\"}",
                        cf ? cf : "", sf ? sf : "", ui ? ui : "");
          extra += extraBuf;
        }
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"vob_info\",\"found\":true,\"name\":\"%s\",\"class\":\"%s\",\"preset\":\"%s\","
                      "\"pos\":[%.3f,%.3f,%.3f],\"visual\":\"%s\",\"show_visual\":%s,\"vob_static\":%s,"
                      "\"cd_static\":%s,\"cd_dynamic\":%s,\"parent\":\"%s\","
                      "\"right\":[%.5f,%.5f,%.5f],\"up\":[%.5f,%.5f,%.5f],\"at\":[%.5f,%.5f,%.5f]%s}",
                      want.c_str(), cls, preset ? preset : "", px, py, pz, visName.c_str(),
                      hit->showVisual ? "true" : "false", hit->staticVob ? "true" : "false",
                      hit->collDetectionStatic ? "true" : "false", hit->collDetectionDynamic ? "true" : "false",
                      parentName.c_str(),
                      rightV[0], rightV[1], rightV[2], upV[0], upV[1], upV[2], atV[0], atV[1], atV[2],
                      extra.c_str());
      }
    }
  } else if (cmd.rfind("waypoint_info ", 0) == 0) {
    // waypoint_info <name>: read-only. Engine's WayNet waypoint with that name, its position and the names of
    // all waypoints connected to it (walks wayList and the zCWay left/right pointers).
    const std::string want = cmd.substr(14);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCWayNet* wn = world ? world->wayNet : nullptr;
    if (!wn) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"waypoint_info\",\"error\":\"no_waynet\"}");
    } else {
      zCWaypoint* wp = wn->GetWaypoint(zSTRING(want.c_str()));
      if (!wp) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"waypoint_info\",\"found\":false,\"name\":\"%s\"}", want.c_str());
      } else {
        std::string nbrs;
        int count = 0;
        for (zCList<zCWay>* l = &wp->wayList; l; l = l->next) {
          zCWay* w = l->data;
          if (!w) continue;
          zCWaypoint* other = (w->left == wp) ? w->right : w->left;
          const char* on = (other && other->name.ToChar()) ? other->name.ToChar() : "";
          if (count > 0) nbrs += ",";
          nbrs += "\"";
          nbrs += on;
          nbrs += "\"";
          ++count;
        }
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"waypoint_info\",\"found\":true,\"name\":\"%s\",\"pos\":[%.3f,%.3f,%.3f],"
                      "\"edge_count\":%d,\"neighbors\":[%s]}",
                      want.c_str(), wp->pos.n[0], wp->pos.n[1], wp->pos.n[2], count, nbrs.c_str());
      }
    }
  } else if (cmd.rfind("list_vobs", 0) == 0) {
    // Walks the world's global vob tree (first-child / next links) on the engine thread and
    // writes names and world positions to System\zenbridge-vobs.txt. Response carries the totals.
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"list_vobs\",\"error\":\"no_world\"}");
    } else {
      const std::string path = PluginFolderFile("zenbridge-vobs.txt");
      std::FILE* out = std::fopen(path.c_str(), "wb");
      int total = 0;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      // depth-first over siblings and children
      std::vector<zCTree<zCVob>*> nodes;
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          nodes.push_back(n);
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      for (zCTree<zCVob>* n : nodes) {
        zCVob* vob = n->data;
        if (!vob) continue;
        ++total;
        if (out) {
          float px = 0, py = 0, pz = 0;
          vob->GetPositionWorld(px, py, pz);
          zSTRING preset = vob->GetVobPresetName();
          zCClassDef* def = vob->_GetClassDef();
          const char* cls = (def && def->className.ToChar()) ? def->className.ToChar() : "";
          std::fprintf(out, "%d\t%s\t%.1f\t%.1f\t%.1f\t%s\n", total,
                       preset.ToChar() ? preset.ToChar() : "", px, py, pz, cls);
        }
      }
      if (out) std::fclose(out);
      wsprintfA(resp, "{\"ok\":true,\"command\":\"list_vobs\",\"total\":%d,\"file\":\"System\\\\zenbridge-vobs.txt\"}", total);
    }
  } else if (cmd == "screen_views" || cmd == "screen_clear") {
    // screen_views: list the children of the screen view (zCView::childs, intrusive list via next)
    // into System\zenbridge-screen.txt. screen_clear: remove all of them with screen->RemoveItem.
    if (!screen) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"%s\",\"error\":\"no_screen\"}", cmd.c_str());
    } else {
      std::vector<zCView*> kids;
      for (zCView* v = screen->childs.root; v; v = v->next) kids.push_back(v);
      if (cmd == "screen_views") {
        const std::string path = PluginFolderFile("zenbridge-screen.txt");
        std::FILE* out = std::fopen(path.c_str(), "wb");
        for (size_t i = 0; i < kids.size(); ++i) {
          int x1 = 0, y1 = 0, x2 = 0, y2 = 0;
          kids[i]->GetScreenExtends(x1, y1, x2, y2);
          if (out) std::fprintf(out, "%u\t%08X\t%d\t%d\t%d\t%d\n", static_cast<unsigned>(i + 1),
                                static_cast<unsigned>(reinterpret_cast<uintptr_t>(kids[i])), x1, y1, x2, y2);
        }
        if (out) std::fclose(out);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"screen_views\",\"children\":%u,\"file\":\"System\\\\zenbridge-screen.txt\"}",
                      static_cast<unsigned>(kids.size()));
      } else {
        for (zCView* v : kids) screen->RemoveItem(v);
        int left = 0;
        for (zCView* v = screen->childs.root; v; v = v->next) ++left;
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"screen_clear\",\"removed\":%u,\"left\":%d}",
                      static_cast<unsigned>(kids.size()), left);
      }
    }
  } else if (cmd == "remove_menu_views") {
    // Removes the views of every registered zCMenu (window, inner window, info view) from the
    // screen view, with screen->RemoveItem as in SpacerNET_Union Spacer_Loop.cpp.
    int menus = 0;
    int removed = 0;
    if (screen) {
      for (int i = 0; i < zCMenu::menuList.GetNumInList(); ++i) {
        zCMenu* menu = zCMenu::menuList.GetArray()[i];
        if (!menu) continue;
        ++menus;
        zCView* views[] = {menu->m_pWindow, menu->m_pInnerWindow, menu->m_pViewInfo};
        for (zCView* v : views) {
          if (v) {
            screen->RemoveItem(v);
            ++removed;
          }
        }
      }
    }
    wsprintfA(resp, "{\"ok\":%s,\"command\":\"remove_menu_views\",\"menus\":%d,\"removed\":%d}",
              screen ? "true" : "false", menus, removed);
  } else if (cmd == "suppress_menu on") {
    g_suppressMenu = true;
    wsprintfA(resp, "{\"ok\":true,\"command\":\"suppress_menu\",\"on\":true}");
  } else if (cmd == "suppress_menu off") {
    g_suppressMenu = false;
    wsprintfA(resp, "{\"ok\":true,\"command\":\"suppress_menu\",\"on\":false}");
  } else if (cmd == "freeze_world on" || cmd == "freeze_world off") {
    g_freezeWorldTimer = (cmd == "freeze_world on");
    wsprintfA(resp, "{\"ok\":true,\"command\":\"freeze_world\",\"on\":%s}", g_freezeWorldTimer ? "true" : "false");
  } else if (cmd == "drop_menu") {
    // Empties zCMenu::activeList (engine thread), so the game loop no longer draws the main
    // menu over the world. Spacer.NET never enters the menu at all (it runs its own loop),
    // so this is the nearest equivalent inside the original game flow.
    int dropped = 0;
    while (zCMenu::activeList.GetNumInList() > 0 && dropped < 32) {
      zCMenu::activeList.RemoveIndex(zCMenu::activeList.GetNumInList() - 1);
      ++dropped;
    }
    zCMenu* after = zCMenu::GetActive();
    wsprintfA(resp, "{\"ok\":true,\"command\":\"drop_menu\",\"dropped\":%d,\"active_after\":\"%08X\"}", dropped,
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(after)));
  } else if (cmd == "close_menu") {
    // Leaves the active zCMenu (the main menu) so the game session is drawn without it.
    // Engine thread only. Up to 8 steps; reports how many menus were left and what remains.
    zCMenu* before = zCMenu::GetActive();
    int left = 0;
    for (int i = 0; i < 8; ++i) {
      zCMenu* menu = zCMenu::GetActive();
      if (!menu) break;
      menu->Leave();
      ++left;
    }
    zCMenu* after = zCMenu::GetActive();
    wsprintfA(resp,
              "{\"ok\":true,\"command\":\"close_menu\",\"left\":%d,\"active_before\":\"%08X\",\"active_after\":\"%08X\"}",
              left, static_cast<unsigned>(reinterpret_cast<uintptr_t>(before)),
              static_cast<unsigned>(reinterpret_cast<uintptr_t>(after)));
  } else if (cmd.rfind("shot ", 0) == 0) {
    // Render one frame, then copy the front buffer to a TGA file (engine thread).
    const std::string file = cmd.substr(5);
    oCGame* game = ogame;
    if (!game || !game->GetGameWorld() || !game->GetCamera()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"shot\",\"error\":\"no_world_or_camera\"}");
    } else {
      g_inCommand = true;
      game->Render();
      game->RenderBlit();
      const std::string err = CaptureFrontBufferTga(file);
      g_inCommand = false;
      if (err.empty())
        wsprintfA(resp, "{\"ok\":true,\"command\":\"shot\",\"file\":\"zenbridge-shots\\\\%s\"}", file.c_str());
      else
        wsprintfA(resp, "{\"ok\":false,\"command\":\"shot\",\"error\":\"%s\"}", err.c_str());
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
  if (g_suppressMenu) {
    oCGame* game = ogame;
    if (game && game->GetGameWorld() && game->GetCamera() && !g_inCommand) {
      g_inCommand = true;
      game->Render();
      game->RenderBlit();
      g_inCommand = false;
    }
    return;  // skip the main-menu frame
  }
  MenuHandleFrameHook(self, edx, frameTime);
}

void __fastcall ZenBridgeMenuRender(zCMenu* self, void* edx);
auto MenuRenderHook = Union::CreateHook(
    SIGNATURE_OF(&zCMenu::Render), &ZenBridgeMenuRender, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeMenuRender(zCMenu* self, void* edx) {
  ++g_menuRenders;
  if (g_menuRenders == 1) AppendLog("zenbridge-native: first zCMenu::Render (menu stage)");
  if (g_suppressMenu) return;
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

// Time freeze (freeze_world on|off): skips oCWorldTimer::Timer while enabled.
void __fastcall ZenBridgeWorldTimer(oCWorldTimer* self, void* edx);
auto WorldTimerHook = Union::CreateHook(
    SIGNATURE_OF(&oCWorldTimer::Timer), &ZenBridgeWorldTimer, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeWorldTimer(oCWorldTimer* self, void* edx) {
  if (g_freezeWorldTimer) return;
  WorldTimerHook(self, edx);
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
