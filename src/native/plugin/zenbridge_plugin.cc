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

#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <Union/Hook.h>
#include <ZenGin/zGothicAPI.h>

#include <windows.h>
#include <psapi.h>
#pragma comment(lib, "psapi.lib")
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <algorithm>
#include <functional>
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
#include "ZenGin/Gothic_II_Addon/API/zBuffer.h"
#include "ZenGin/Gothic_II_Addon/API/zArchiverGeneric.h"

namespace GOTHIC_NAMESPACE {

// G-10 (2026-12-20): dokladny rejestr zywych obiektow zCLightMap (haki na konstruktor i destruktor, ustawiane nizej).
// Pomiar pamieci procesu nie wykrywa wycieku kilku map na przeliczenie, a zCObject::GetMemStats zwraca 0 dla map.
static std::set<zCLightMap*> g_liveLightmaps;
static std::size_t g_lightmapCtors = 0, g_lightmapDtors = 0;

struct LightmapAudit {
  std::size_t live = 0, referenced = 0, unreferenced = 0, refcount_wrong = 0, refcount_low = 0, polys_with_map = 0;
  std::size_t shared_maps = 0, dangling = 0;
};
// Mapy zywe (z rejestru) kontra mapy osiagalne z wielokatow drzewa BSP. Mapa zywa, ale nieosiagalna, to wyciek;
// wielokat wskazujacy na mape spoza rejestru to uzycie po zwolnieniu. Licznik referencji silnika jest rowny liczbie ROZNYCH
// wielokatow z ta mapa (2026-12-24: 30 zrzutow swiatow wczytanych i w pelni przeliczonych). Lista drzewa zawiera ten sam
// wielokat wielokrotnie; liczenie wpisow dawalo pozorne "zanizone liczniki" i zawyzalo licznik po przeliczeniu regionu.
static LightmapAudit AuditLightmaps(zCWorld* world) {
  LightmapAudit a;
  a.live = g_liveLightmaps.size();
  std::map<zCLightMap*, int> users;
  if (world && world->bspTree.treePolyList) {
    std::set<zCPolygon*> seen;
    for (int i = 0; i < world->bspTree.numPolys; ++i) {
      zCPolygon* poly = world->bspTree.treePolyList[i];
      if (poly && poly->lightmap && seen.insert(poly).second) { users[poly->lightmap]++; ++a.polys_with_map; }
    }
  }
  a.referenced = users.size();
  for (const auto& u : users) {
    if (!g_liveLightmaps.count(u.first)) { ++a.dangling; continue; }
    if (u.first->refCtr != u.second) { ++a.refcount_wrong; if (u.first->refCtr < u.second) ++a.refcount_low; }
    if (u.second > 1) ++a.shared_maps;
  }
  for (zCLightMap* m : g_liveLightmaps) if (!users.count(m)) ++a.unreferenced;
  return a;
}

// Materialy poprzedniego swiata (2026-12-24). zCMesh::LoadMSH (0x00570685) i wczytywanie siatek obiektow (0x005CD83E) szukaja
// materialu po nazwie wsrod zywych obiektow i gdy go znajda, POMIJAJA dane z pliku. Material, ktory przezyl podmiane swiata (np. po
// mesh_compile), zastepowal wiec zmieniony material o tej samej nazwie, a zapis z gry (kompilacja, oswietlenie) utrwalal stare
// wlasciwosci. Przed wczytaniem swiata stare materialy dostaja nazwy, ktorych nikt nie szuka; kto je trzyma, trzyma je dalej.
static const char kStaleMaterial[] = "ZBSTALE_";
static std::vector<zCObject*> NamedMaterials(bool stale) {
  std::vector<zCObject*> found;
  zCClassDef* def = zCMaterial::classDef;
  if (!def || !def->hashTable) return found;
  for (int i = 0; i < 1024; ++i)  // rozmiar tablicy: maska 3FFh w 0x005AAE09
    for (zCObject* o = def->hashTable[i]; o; o = o->hashNext)
      if ((std::strncmp(o->objectName.ToChar(), kStaleMaterial, sizeof(kStaleMaterial) - 1) == 0) == stale) found.push_back(o);
  return found;
}
static std::size_t ForgetMaterials() {
  static unsigned serial = 0;
  const std::vector<zCObject*> old = NamedMaterials(false);
  for (zCObject* o : old) {
    char name[32];
    std::snprintf(name, sizeof(name), "%s%u", kStaleMaterial, ++serial);
    o->SetObjectName(zSTRING(name));
  }
  return old.size();
}
// Pamiec, ktora silnik gubi przy kazdej podmianie swiata (audyt A-03, 2026-12-25; ok. 14 MB na wczytanie OLDWORLD albo NEWWORLD):
//  1. ~zCTex_D3D (0x00653930) zwalnia dane tylko przez zCResource::CacheOut (0x005DC7F0), a ta nic nie robi dla tekstury z cacheOutLock.
//     Maja go atlasy lightmap, wiec ich powierzchnie DirectDraw (256x256 RGB565, 128 KB) zostawaly po kazdej podmianie swiata i po kazdym
//     przeliczeniu swiatla. Hak na destruktor (ZenBridgeTextureDtor) wola najpierw ReleaseData. Powierzchnie trafiaja wtedy do
//     global_surfaceCache (0x009D3240) na ponowne uzycie; ClearCache (0x006532D0), funkcja samego silnika, oproznia ja po wczytaniu swiata.
//  2. ~oCInfoManager (0x00702720) zwalnia wezly listy, ale nie obiekty oCInfo (ok. 4100 informacji dialogowych z opisami).
// g_reclaim=false odtwarza zachowanie silnika: kontrola negatywna testu scenario_world_reloads.py.
static bool g_reclaim = true;
static std::size_t g_surfacesReleased = 0;  // tekstury, ktorych powierzchnie zwolnila wtyczka zamiast silnika
static std::vector<oCInfo*> CollectInfos() {
  std::vector<oCInfo*> infos;
  if (!ogame || !ogame->infoman) return infos;
  for (zCListSort<oCInfo>* n = ogame->infoman->infoList.next; n; n = n->next) if (n->data) infos.push_back(n->data);
  return infos;
}
static std::size_t ReclaimAfterWorldChange(oCInfoManager* before, const std::vector<oCInfo*>& infos) {
  if (!g_reclaim) return 0;
  reinterpret_cast<void(__thiscall*)(void*)>(0x006532D0)(reinterpret_cast<void*>(0x009D3240));
  // Tylko gdy silnik naprawde zalozyl nowego menedzera, a nowy ma wlasne obiekty: wtedy starych nikt juz nie zna.
  if (!ogame || !ogame->infoman || (ogame->infoman == before && !infos.empty() && ogame->infoman->infoList.next && ogame->infoman->infoList.next->data == infos.front())) return 0;
  const std::vector<oCInfo*> now = CollectInfos();
  const std::set<oCInfo*> living(now.begin(), now.end());
  if (now.size() < infos.size()) return 0;
  std::size_t freed = 0;
  for (oCInfo* info : infos)
    if (!living.count(info)) { delete info; ++freed; }
  return freed;
}
// zCFile3DS tworzy material z refCtr 1 (0x0055C6FE) i nigdy tego odwolania nie zwalnia: po kazdej kompilacji zostawal komplet
// materialow poziomu. Zwalniamy je tylko, gdy licznik zgadza sie co do sztuki: wielokaty wszystkich siatek + 1.
static std::set<zCMaterial*> LivingMaterials() {
  std::set<zCMaterial*> all;
  zCArray<zCObject*>& list = zCMaterial::classDef->objectList;
  for (int i = 0; i < list.GetNumInList(); ++i) all.insert(static_cast<zCMaterial*>(list[i]));
  return all;
}
static std::vector<zCMesh*> LivingMeshes(zCWorld* world) {
  std::vector<zCMesh*> meshes;
  std::set<zCMesh*> seen;
  for (zCMesh* m = zCMesh::s_meshRoot; m && seen.insert(m).second; m = m->next) meshes.push_back(m);
  if (world && world->bspTree.mesh && seen.insert(world->bspTree.mesh).second) meshes.push_back(world->bspTree.mesh);
  return meshes;
}
static zCPolygon* MeshPolygon(zCMesh* m, int i) {
  return m->polyList ? m->polyList[i] : (m->polyArray ? m->polyArray + i : nullptr);
}
static void ReleaseCreatorReferences(zCWorld* world, const std::set<zCMaterial*>& before, int& released, int& unclear) {
  released = unclear = 0;
  std::map<zCMaterial*, int> uses;
  for (zCMaterial* m : LivingMaterials()) if (!before.count(m)) uses[m] = 0;
  for (zCMesh* mesh : LivingMeshes(world))
    for (int i = 0; i < mesh->numPoly; ++i) {
      zCPolygon* poly = MeshPolygon(mesh, i);
      auto it = poly ? uses.find(poly->material) : uses.end();
      if (it != uses.end()) ++it->second;
    }
  for (const auto& u : uses) {
    if (u.first->refCtr == u.second + 1) { ++released; u.first->Release(); }
    else if (u.first->refCtr != u.second) {
      ++unclear;
      char line[256];
      std::snprintf(line, sizeof(line), "zenbridge-native: material refs unclear name=%.120s ref=%d polygons=%d", u.first->GetName().ToChar(), u.first->refCtr, u.second);
      AppendLog(line);
    }
  }
}

// Nazwa tymczasowa nie moze trafic do pliku swiata: taki zapis nie powstaje, a wywolujacy zglasza save_not_written / brak wyniku.
static void SaveWorldChecked(zSTRING& file, zCWorld::zTWorldSaveMode mode, int a, int b) {
  zCWorld* world = ogame->GetWorld();
  zCMesh* mesh = world ? world->bspTree.mesh : nullptr;
  for (int i = 0; mesh && i < mesh->numPoly; ++i) {
    zCPolygon* poly = mesh->polyList ? mesh->polyList[i] : mesh->polyArray + i;
    if (poly && poly->material && std::strncmp(poly->material->GetName().ToChar(), kStaleMaterial, sizeof(kStaleMaterial) - 1) == 0) {
      AppendLog("zenbridge-native: save refused, level mesh uses a stale material");
      return;
    }
  }
  ogame->SaveWorld(file, mode, a, b);
}

// material_dump <plik>: wszystkie zywe obiekty zCMaterial (pola, refCtr), liczby obiektow klas i kto uzywa ktorego materialu
// (siatka poziomu, siatki, modele, dekale, efekty). "materials":-1 = wskaznik na obiekt, ktory juz nie istnieje.
static std::string JsonText(const zSTRING& s) {
  std::string out;
  for (const char* c = s.ToChar(); c && *c; ++c) {
    const unsigned char u = static_cast<unsigned char>(*c);
    char esc[8];
    if (u < 32 || u > 126 || u == '"' || u == '\\') { std::snprintf(esc, sizeof(esc), "\\u%04x", u); out += esc; } else out += *c;
  }
  return out;
}
// mem_report <plik> [blocks]: skad bierze sie pamiec procesu (audyt A-03). Rozdziela to, co widac z zewnatrz jako jedna liczbe:
// zajete bloki stert, zatwierdzone a wolne strony stert (fragmentacja), pamieci podreczne zasobow silnika i zywe obiekty klas.
// "blocks" dodaje histogram zajetych blokow wedlug pierwszego slowa: adres w obrazie Gothic2.exe to tablica wirtualna, czyli typ obiektu.
static bool MemoryReport(const std::string& path, bool blocks) {
  FILE* f = std::fopen(path.c_str(), "w");
  if (!f) return false;
  PROCESS_MEMORY_COUNTERS_EX pmc;
  std::memset(&pmc, 0, sizeof(pmc));
  pmc.cb = sizeof(pmc);
  GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc), sizeof(pmc));
  std::fprintf(f, "{\"kind\":\"process\",\"private\":%zu,\"working_set\":%zu,\"handles\":", static_cast<std::size_t>(pmc.PrivateUsage), static_cast<std::size_t>(pmc.WorkingSetSize));
  DWORD handles = 0;
  GetProcessHandleCount(GetCurrentProcess(), &handles);
  std::size_t freeTotal = 0, freeLargest = 0, privateCommit = 0, mapped = 0, image = 0;
  MEMORY_BASIC_INFORMATION mbi;
  for (char* at = nullptr; VirtualQuery(at, &mbi, sizeof(mbi)) == sizeof(mbi);) {
    if (mbi.State == MEM_FREE) { freeTotal += mbi.RegionSize; freeLargest = (std::max)(freeLargest, static_cast<std::size_t>(mbi.RegionSize)); }
    else if (mbi.State == MEM_COMMIT) (mbi.Type == MEM_PRIVATE ? privateCommit : mbi.Type == MEM_IMAGE ? image : mapped) += mbi.RegionSize;
    char* next = static_cast<char*>(mbi.BaseAddress) + mbi.RegionSize;
    if (next <= at) break;
    at = next;
  }
  std::fprintf(f, "%lu,\"free\":%zu,\"free_largest\":%zu,\"private_commit\":%zu,\"mapped\":%zu,\"image\":%zu}\n", static_cast<unsigned long>(handles),
               freeTotal, freeLargest, privateCommit, mapped, image);
  HANDLE heaps[256];
  const DWORD count = (std::min)(GetProcessHeaps(256, heaps), static_cast<DWORD>(256));
  const std::uintptr_t exeBegin = reinterpret_cast<std::uintptr_t>(GetModuleHandleA(nullptr)), exeEnd = exeBegin + 0x800000;
  struct Entry { std::uintptr_t type; std::size_t size, count; };
  std::vector<Entry> table;
  if (blocks) table.resize(1u << 18);  // stala tablica: w trakcie przegladania sterty nie wolno z niej przydzielac
  std::size_t overflow = 0;
  for (DWORD i = 0; i < count; ++i) {
    std::size_t busy = 0, busyBlocks = 0, freeInside = 0, overhead = 0, largestBusy = 0, committed = 0;
    if (!HeapLock(heaps[i])) continue;
    PROCESS_HEAP_ENTRY e;
    e.lpData = nullptr;
    while (HeapWalk(heaps[i], &e)) {
      overhead += e.cbOverhead;
      if (e.wFlags & PROCESS_HEAP_REGION) committed += e.Region.dwCommittedSize;
      else if (e.wFlags & PROCESS_HEAP_ENTRY_BUSY) {
        busy += e.cbData;
        ++busyBlocks;
        largestBusy = (std::max)(largestBusy, static_cast<std::size_t>(e.cbData));
        if (blocks) {
          std::uintptr_t first = 0;
          if (e.cbData >= 4) std::memcpy(&first, e.lpData, 4);
          const std::uintptr_t type = first >= exeBegin && first < exeEnd ? first : 0;
          std::size_t slot = (type * 2654435761u ^ static_cast<std::size_t>(e.cbData) * 40503u) & (table.size() - 1), tries = 0;
          while (table[slot].count && (table[slot].type != type || table[slot].size != e.cbData) && ++tries < 4096) slot = (slot + 1) & (table.size() - 1);
          if (tries >= 4096) ++overflow;
          else { table[slot].type = type; table[slot].size = e.cbData; ++table[slot].count; }
        }
      } else if (!(e.wFlags & PROCESS_HEAP_UNCOMMITTED_RANGE)) {
        freeInside += e.cbData;
      }
    }
    HeapUnlock(heaps[i]);
    std::fprintf(f, "{\"kind\":\"heap\",\"index\":%lu,\"busy\":%zu,\"busy_blocks\":%zu,\"free_inside\":%zu,\"overhead\":%zu,\"region_committed\":%zu,\"largest_busy\":%zu}\n",
                 static_cast<unsigned long>(i), busy, busyBlocks, freeInside, overhead, committed, largestBusy);
  }
  if (blocks) {
    std::fprintf(f, "{\"kind\":\"blocks_overflow\",\"count\":%zu}\n", overflow);
    for (const Entry& x : table)
      if (x.count) std::fprintf(f, "{\"kind\":\"block\",\"vtable\":\"%08zX\",\"size\":%zu,\"count\":%zu}\n", static_cast<std::size_t>(x.type), x.size, x.count);
  }
  for (int i = 0; zresMan && i < zresMan->classCacheList.GetNumInList(); ++i) {
    auto& c = zresMan->classCacheList[i];
    std::fprintf(f, "{\"kind\":\"cache\",\"class\":\"%s\",\"resources\":%lu,\"bytes\":%d,\"max_bytes\":%d,\"out_time_ms\":%lu}\n",
                 c.resClassDef ? c.resClassDef->className.ToChar() : "", c.numRes, c.cacheSizeBytes, c.cacheSizeMaxBytes, c.cacheOutTimeMSec);
  }
  zCArraySort<zCClassDef*>* classes = zCClassDef::classDefList;
  for (int i = 0; classes && i < classes->GetNumInList(); ++i) {
    zCClassDef* d = (*classes)[i];
    if (d->numLivingObjects) std::fprintf(f, "{\"kind\":\"class\",\"class\":\"%s\",\"living\":%d,\"size\":%d}\n", d->className.ToChar(), d->numLivingObjects, d->classSize);
  }
  const bool ok = std::ferror(f) == 0;
  return std::fclose(f) == 0 && ok;
}

// mem_sample <rozmiar> <plik>: poczatek i srodek zajetych blokow o podanym rozmiarze (ostatnie 24), do rozpoznania ich zawartosci.
static int SampleBlocks(std::size_t size, const std::string& path) {
  static const int kKeep = 24;
  void* found[kKeep] = {};
  int total = 0;
  HANDLE heaps[256];
  const DWORD count = (std::min)(GetProcessHeaps(256, heaps), static_cast<DWORD>(256));
  for (DWORD i = 0; i < count; ++i) {
    if (!HeapLock(heaps[i])) continue;
    PROCESS_HEAP_ENTRY e;
    e.lpData = nullptr;
    while (HeapWalk(heaps[i], &e))
      if ((e.wFlags & PROCESS_HEAP_ENTRY_BUSY) && e.cbData == size) found[total++ % kKeep] = e.lpData;
    HeapUnlock(heaps[i]);
  }
  FILE* f = std::fopen(path.c_str(), "w");
  if (!f) return -1;
  for (void* block : found) {
    if (!block) continue;
    std::fprintf(f, "{\"address\":\"%08zX\",\"head\":\"", reinterpret_cast<std::size_t>(block));
    const auto* b = static_cast<const unsigned char*>(block);
    for (std::size_t k = 0; k < (std::min)(size, static_cast<std::size_t>(512)); ++k) std::fprintf(f, "%02x", b[k]);
    std::fprintf(f, "\",\"middle\":\"");
    for (std::size_t k = size / 2 / 4 * 4; k < size && k < size / 2 / 4 * 4 + 256; ++k) std::fprintf(f, "%02x", b[k]);
    std::fprintf(f, "\"}\n");
  }
  std::fclose(f);
  return total;
}

static bool DumpMaterials(const std::string& path, int& materials, int& stale, int& dangling) {
  FILE* f = std::fopen(path.c_str(), "w");
  if (!f) return false;
  materials = stale = dangling = 0;
  zCArraySort<zCClassDef*>* classes = zCClassDef::classDefList;  // wszystkie klasy silnika: wzrost dowolnej z nich to wyciek
  for (int i = 0; classes && i < classes->GetNumInList(); ++i) {
    zCClassDef* d = (*classes)[i];
    if (d->numLivingObjects)
      std::fprintf(f, "{\"kind\":\"class\",\"class\":\"%s\",\"living\":%d,\"listed\":%d}\n", d->className.ToChar(), d->numLivingObjects,
                   (d->classFlags & zCLASS_FLAG_SHARED_OBJECTS) ? d->objectList.GetNumInList() : -1);
  }
  std::map<const zCMaterial*, int> ids;
  zCArray<zCObject*>& all = zCMaterial::classDef->objectList;
  for (int i = 0; i < all.GetNumInList(); ++i) ids.emplace(static_cast<zCMaterial*>(all[i]), static_cast<int>(ids.size()));
  auto idOf = [&](const zCMaterial* m) {
    if (!m) return -2;
    auto it = ids.find(m);
    if (it != ids.end()) return it->second;
    ++dangling;
    return -1;
  };
  for (const auto& kv : ids) {
    const zCMaterial* m = kv.first;
    ++materials;
    if (std::strncmp(m->GetName().ToChar(), kStaleMaterial, sizeof(kStaleMaterial) - 1) == 0) ++stale;
    std::fprintf(f, "{\"kind\":\"material\",\"id\":%d,\"name\":\"%s\",\"ref\":%d,\"texture\":\"%s\",\"color\":%u,\"smooth_angle\":%.4f,\"group\":%d,"
                 "\"texture_anim_fps\":%.4f,\"disable_collision\":%d,\"disable_lightmap\":%d,\"dont_collapse\":%d,\"force_occluder\":%d,\"ignore_sun\":%d,"
                 "\"detail_object\":\"%s\",\"wave_mode\":%d,\"wave_speed\":%d,\"wave_amplitude\":%.4f,\"alpha_func\":%d}\n",
                 kv.second, JsonText(m->GetName()).c_str(), m->refCtr, m->texture ? JsonText(m->texture->GetObjectName()).c_str() : "",
                 static_cast<unsigned>(m->color.dword), m->smoothAngle, static_cast<int>(m->matGroup), m->texAniCtrl.aniFPS * 1000.0f,
                 m->noCollDet ? 1 : 0, m->dontUseLightmaps ? 1 : 0, m->lodDontCollapse ? 1 : 0, m->forceOccluder ? 1 : 0, m->m_bIgnoreSun ? 1 : 0,
                 m->detailObjectVisualName ? JsonText(*m->detailObjectVisualName).c_str() : "", static_cast<int>(m->m_enuWaveMode),
                 static_cast<int>(m->m_enuWaveSpeed), m->m_fWaveMaxAmplitude, static_cast<int>(m->rndAlphaBlendFunc));
  }
  auto user = [&](const char* type, const zSTRING& name, const std::vector<int>& used) {
    std::fprintf(f, "{\"kind\":\"user\",\"type\":\"%s\",\"name\":\"%s\",\"materials\":[", type, JsonText(name).c_str());
    for (std::size_t i = 0; i < used.size(); ++i) std::fprintf(f, "%s%d", i ? "," : "", used[i]);
    std::fprintf(f, "]}\n");
  };
  // Lista obiektow istnieje tylko dla klas ze wspoldzieleniem nazw; siatki maja wlasna liste, a reszta wizualizacji jest w VObach.
  zCWorld* world = ogame ? ogame->GetWorld() : nullptr;
  for (zCMesh* mesh : LivingMeshes(world)) {
    std::set<zCMaterial*> seen;
    std::vector<int> used;
    // Pomocnicze siatki silnika do rysowania dekali: material wpisuje im kazde rysowanie, bez odwolania. Poza rysowaniem wskaznik jest
    // nieaktualny z zalozenia, wiec nie liczy sie jako blad.
    const bool scratch = mesh == zCDecal::decalMesh1Sided || mesh == zCDecal::decalMesh2Sided;
    const int danglingBefore = dangling;
    for (int p = 0; p < mesh->numPoly; ++p) {
      zCPolygon* poly = MeshPolygon(mesh, p);
      if (poly && seen.insert(poly->material).second) used.push_back(idOf(poly->material));
    }
    if (scratch) dangling = danglingBefore;
    user(scratch ? "decal_scratch" : world && world->bspTree.mesh == mesh ? "level" : "mesh", mesh->meshName, used);
  }
  std::set<zCVisual*> dumped;
  std::function<void(zCVisual*)> visual = [&](zCVisual* v) {
    if (!v || !dumped.insert(v).second) return;
    if (auto* proto = dynamic_cast<zCProgMeshProto*>(v)) {
      std::vector<int> used;
      for (int s = 0; s < proto->numSubMeshes; ++s) used.push_back(idOf(proto->subMeshList[s].material));
      user(v->_GetClassDef() == zCMeshSoftSkin::classDef ? "softskin" : "progmesh", proto->GetObjectName(), used);
    } else if (auto* decal = dynamic_cast<zCDecal*>(v)) {
      user("decal", decal->GetVisualName(), {idOf(decal->decalMaterial)});
    } else if (auto* morph = dynamic_cast<zCMorphMesh*>(v)) {
      visual(morph->morphMesh);
    } else if (auto* strip = dynamic_cast<zCPolyStrip*>(v)) {
      user("polystrip", strip->GetVisualName(), {idOf(strip->material)});
    } else if (auto* mark = dynamic_cast<zCQuadMark*>(v)) {
      user("quadmark", mark->GetVisualName(), {idOf(mark->material), idOf(mark->actMaterial)});
    } else if (auto* model = dynamic_cast<zCModel*>(v)) {
      for (int k = 0; k < model->meshSoftSkinList.GetNumInList(); ++k) visual(model->meshSoftSkinList[k]);
      for (int k = 0; k < model->nodeList.GetNumInList(); ++k) if (model->nodeList[k]) visual(model->nodeList[k]->nodeVisual);
    }
  };
  zCArray<zCObject*>& protos = zCProgMeshProto::classDef->objectList;  // takze te z pamieci podrecznej, bez VOba
  for (int i = 0; i < protos.GetNumInList(); ++i) visual(static_cast<zCProgMeshProto*>(protos[i]));
  std::vector<zCTree<zCVob>*> pending;
  if (world && world->globalVobTree.firstChild) pending.push_back(world->globalVobTree.firstChild);
  while (!pending.empty()) {
    zCTree<zCVob>* node = pending.back();
    pending.pop_back();
    for (zCTree<zCVob>* n = node; n; n = n->next) {
      if (n->data) visual(n->data->GetVisual());
      if (n->firstChild) pending.push_back(n->firstChild);
    }
  }
  // Flary swiatel: lista klasy zawiera wszystkie (LENSFLARE.ZEN). Czastki rysuja sie przez zCMesh (wyzej).
  zCArray<zCObject*>& flares = zCLensFlareFX::classDef->objectList;
  for (int i = 0; i < flares.GetNumInList(); ++i) {
    zCLensFlareFX* flare = static_cast<zCLensFlareFX*>(flares[i]);
    std::vector<int> used;
    for (int k = 0; k < flare->lensFlareList.GetNumInList(); ++k) used.push_back(idOf(flare->lensFlareList[k].lensFlareMaterial));
    user("lensflare", flare->GetObjectName(), used);
  }
  const bool ok = std::ferror(f) == 0;
  return std::fclose(f) == 0 && ok;
}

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
// --- G-18: podglad efektu PFX z nadpisanymi parametrami emitera (tylko kopia testowa) ---
// Preset emitera (zCParticleEmitter z PARTICLEFX.DAT) jest wspolny dla wszystkich efektow o tej nazwie,
// wiec nadpisania zapisuja poprzednie bajty pola i przywracaja je przy zatrzymaniu podgladu albo zmianie swiata.
namespace pfx_preview {
enum Kind { kFloat = 1, kInt = 2, kVec2 = 3, kVec3 = 4 };
using FieldAddr = void* (*)(zCParticleEmitter*);
struct Field { const char* name; int kind; float lo; float hi; FieldAddr addr; };
#define ZB_PFX_FIELD(NAME, KIND, LO, HI, MEMBER) \
  Field{NAME, KIND, LO, HI, [](zCParticleEmitter* e) -> void* { return &e->MEMBER; }}
// Biala lista pol presetu. Lista musi sie zgadzac z catalog.PFX_FIELDS (test w tests/app).
const Field kFields[] = {
    ZB_PFX_FIELD("ppsValue", kFloat, 0.0f, 500.0f, ppsValue),
    ZB_PFX_FIELD("ppsIsLooping", kInt, 0.0f, 1.0f, ppsIsLooping),
    ZB_PFX_FIELD("ppsCreateEmDelay", kFloat, 0.0f, 60.0f, ppsCreateEmDelay),
    ZB_PFX_FIELD("lspPartAvg", kFloat, 0.0f, 60.0f, lspPartAvg),
    ZB_PFX_FIELD("lspPartVar", kFloat, 0.0f, 60.0f, lspPartVar),
    ZB_PFX_FIELD("velAvg", kFloat, -1000.0f, 1000.0f, velAvg),
    ZB_PFX_FIELD("velVar", kFloat, 0.0f, 1000.0f, velVar),
    ZB_PFX_FIELD("shpCircleSphereRadius", kFloat, 0.0f, 10000.0f, shpCircleSphereRadius),
    ZB_PFX_FIELD("shpLineBoxDim", kVec3, -10000.0f, 10000.0f, shpLineBoxDim),
    ZB_PFX_FIELD("shpOffsetVec", kVec3, -10000.0f, 10000.0f, shpOffsetVec),
    ZB_PFX_FIELD("flyGravity", kVec3, -10000.0f, 10000.0f, flyGravity),
    ZB_PFX_FIELD("dirAngleHead", kFloat, -360.0f, 360.0f, dirAngleHead),
    ZB_PFX_FIELD("dirAngleHeadVar", kFloat, 0.0f, 360.0f, dirAngleHeadVar),
    ZB_PFX_FIELD("dirAngleElev", kFloat, -360.0f, 360.0f, dirAngleElev),
    ZB_PFX_FIELD("dirAngleElevVar", kFloat, 0.0f, 360.0f, dirAngleElevVar),
    ZB_PFX_FIELD("visSizeStart", kVec2, 0.0f, 10000.0f, visSizeStart),
    ZB_PFX_FIELD("visSizeEndScale", kFloat, 0.0f, 100.0f, visSizeEndScale),
    ZB_PFX_FIELD("visAlphaStart", kFloat, 0.0f, 1.0f, visAlphaStart),
    ZB_PFX_FIELD("visAlphaEnd", kFloat, 0.0f, 1.0f, visAlphaEnd),
    ZB_PFX_FIELD("visTexColorRGBAStart", kVec3, 0.0f, 255.0f, visTexColorRGBAStart),
    ZB_PFX_FIELD("visTexColorRGBAEnd", kVec3, 0.0f, 255.0f, visTexColorRGBAEnd),
    ZB_PFX_FIELD("visTexAniFPS", kFloat, 0.0f, 120.0f, visTexAniFPS),
    ZB_PFX_FIELD("trlWidth", kFloat, 0.0f, 1000.0f, trlWidth),
};

int componentCount(int kind) { return kind == kVec3 ? 3 : kind == kVec2 ? 2 : 1; }
int byteCount(int kind) { return kind == kVec3 ? 12 : kind == kVec2 ? 8 : 4; }

const Field* findField(const std::string& name) {
  for (const Field& f : kFields) {
    if (name == f.name) return &f;
  }
  return nullptr;
}

std::string jsonSafe(const std::string& s) {
  std::string out;
  for (char c : s) out += (c == '"' || c == '\\' || static_cast<unsigned char>(c) < 0x20) ? '_' : c;
  return out;
}

struct Override { const Field* field; float v[3]; };

// "nazwa=v" albo "nazwa=x:y:z", oddzielone przecinkami; pusty tekst albo "-" znaczy brak nadpisan.
bool parseOverrides(const std::string& spec, std::vector<Override>& out, std::string& badField) {
  if (spec.empty() || spec == "-") return true;
  size_t pos = 0;
  while (true) {
    size_t comma = spec.find(',', pos);
    if (comma == std::string::npos) comma = spec.size();
    const std::string item = spec.substr(pos, comma - pos);
    const size_t eq = item.find('=');
    if (eq == std::string::npos) { badField = item; return false; }
    const std::string name = item.substr(0, eq);
    const Field* f = findField(name);
    if (!f) { badField = name; return false; }
    const int need = componentCount(f->kind);
    const std::string vals = item.substr(eq + 1);
    Override o {f, {0.0f, 0.0f, 0.0f}};
    int got = 0;
    size_t vpos = 0;
    while (true) {
      size_t colon = vals.find(':', vpos);
      if (colon == std::string::npos) colon = vals.size();
      const std::string tok = vals.substr(vpos, colon - vpos);
      char* end = nullptr;
      const double x = std::strtod(tok.c_str(), &end);
      if (tok.empty() || end == tok.c_str() || *end != '\0' || !std::isfinite(x) || got >= need ||
          x < f->lo || x > f->hi || (f->kind == kInt && x != std::floor(x))) {
        badField = name;
        return false;
      }
      o.v[got++] = static_cast<float>(x);
      if (colon >= vals.size()) break;
      vpos = colon + 1;
    }
    if (got != need) { badField = name; return false; }
    out.push_back(o);
    if (comma >= spec.size()) break;
    pos = comma + 1;
  }
  return true;
}

struct Preview {
  oCWorld* world = nullptr;
  zCVob* vob = nullptr;
  zCParticleFX* fx = nullptr;
  zCParticleEmitter* preset = nullptr;
  std::string name;
  std::vector<std::pair<void*, std::vector<unsigned char>>> saved; // poprzednie bajty pol presetu
};
Preview g_preview;

void restoreSaved(Preview& p) {
  for (auto it = p.saved.rbegin(); it != p.saved.rend(); ++it) {
    std::memcpy(it->first, it->second.data(), it->second.size());
  }
  p.saved.clear();
}

// Zatrzymuje podglad. Gdy swiat sie zmienil (albo nie ma swiata), wskazniki na VOb i efekt sa nieaktualne
// i nie sa dotykane; same bajty presetu zostaja przywrocone.
void stopPreview(oCWorld* current) {
  Preview& p = g_preview;
  if (p.fx && current && p.world == current) {
    p.fx->StopEmitterOutput();
    if (p.vob && p.vob->GetHomeWorld()) p.vob->RemoveVobFromWorld();
  }
  restoreSaved(p);
  p = Preview();
}

std::string fieldJson(const Field& f, zCParticleEmitter* e) {
  void* p = f.addr(e);
  char buf[96];
  if (f.kind == kInt) {
    std::snprintf(buf, sizeof(buf), "%d", *static_cast<int*>(p));
  } else if (f.kind == kFloat) {
    std::snprintf(buf, sizeof(buf), "%.4f", *static_cast<float*>(p));
  } else {
    const float* v = static_cast<const float*>(p);
    if (f.kind == kVec2) std::snprintf(buf, sizeof(buf), "[%.4f,%.4f]", v[0], v[1]);
    else std::snprintf(buf, sizeof(buf), "[%.4f,%.4f,%.4f]", v[0], v[1], v[2]);
  }
  return buf;
}
} // namespace pfx_preview

int g_checkInsertNpcsCalls = 0;
// Przelacznik mgly podgladu (menu Fogging Spacera II). Niebo i strefy wlaczaja mgle co klatke, wiec dziala hak na zCRnd_D3D::SetFog.
bool g_fogOff = false;
int g_fogSaved = 0;          // stan sprzed wylaczenia. Silnik przed rysowaniem czyta GetFog i potem go odtwarza, wiec sam do niego nie wroci
void ApplyFogSwitch();
std::size_t g_fogCalls = 0;  // wywolania SetFog od zmiany przelacznika: dowod, ze silnik w ogole rysuje przez ten hak
// VOby, ktorym ukrylismy wizualizacje poleceniem visual_visibility; przywracamy tylko te.
std::set<zCVob*> g_hiddenVisuals;
float g_savedInsertRange = -1.0f;  // zasieg przed npc_spawn (do przywrocenia)
float g_savedRemoveRange = -1.0f;
// Wlasny VOb kamery (uspiony, bez AI) i swiat, w ktorym zostal dodany. Wzor: AST-World-Editor CEditCamera.
zCVob* g_ownCamVob = nullptr;
// Wtyczka trzyma odwolanie do swojego VOba kamery takze po podmianie swiata: podczas LoadGame kamera gry jeszcze na niego wskazuje.
// Zwalniamy je dopiero, gdy silnik zalozyl nowa kamere (CamInit); wczesniej kazde otwarcie swiata zostawialo jeden VOb w pamieci.
std::vector<zCVob*> g_retiredCamVobs;
void RetireOwnCamera() {
  if (g_ownCamVob) g_retiredCamVobs.push_back(g_ownCamVob);
  g_ownCamVob = nullptr;
}
void ReleaseRetiredCameras() {
  zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
  std::vector<zCVob*> keep;
  for (zCVob* v : g_retiredCamVobs) {
    if (!cam || cam->connectedVob == v || (zCCamera::activeCam && zCCamera::activeCam->connectedVob == v)) keep.push_back(v);
    else v->Release();
  }
  g_retiredCamVobs.swap(keep);
}
oCWorld* g_ownCamWorld = nullptr;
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
// Pierwszy VOb o podanej nazwie silnika (przeszukiwanie drzewa globalVobTree jak w vob_info).
zCVob* FindVobByName(oCWorld* world, const std::string& want) {
  std::vector<zCTree<zCVob>*> stack;
  if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
  while (!stack.empty()) {
    zCTree<zCVob>* node = stack.back();
    stack.pop_back();
    for (zCTree<zCVob>* n = node; n; n = n->next) {
      if (n->data) {
        const char* nm = n->data->GetObjectName().ToChar();
        if (nm && want == nm) return n->data;
      }
      if (n->firstChild) stack.push_back(n->firstChild);
    }
  }
  return nullptr;
}

// Najblizszy obiekt klasy T w promieniu range od punktu.
template <class T>
T* NearestVob(oCWorld* world, float x, float y, float z, float range) {
  T* best = nullptr;
  float limit = range * range;
  std::vector<zCTree<zCVob>*> stack;
  if (world && world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
  while (!stack.empty()) {
    zCTree<zCVob>* node = stack.back();
    stack.pop_back();
    for (zCTree<zCVob>* n = node; n; n = n->next) {
      if (n->firstChild) stack.push_back(n->firstChild);
      T* vob = n->data ? dynamic_cast<T*>(n->data) : nullptr;
      if (!vob) continue;
      float px = 0, py = 0, pz = 0;
      vob->GetPositionWorld(px, py, pz);
      const float d = (px - x) * (px - x) + (py - y) * (py - y) + (pz - z) * (pz - z);
      if (d < limit) { limit = d; best = vob; }
    }
  }
  return best;
}

void AppendItem(std::string& list, oCItem* item) {
  if (!item || list.size() > 2800) return;
  char row[120];
  std::snprintf(row, sizeof(row), "%s{\"instance\":\"%s\",\"amount\":%d}", list.empty() ? "" : ",", item->GetInstanceName().ToChar(), item->amount);
  list += row;
}

std::string MobJson(oCMobInter* mob) {
  if (!mob) return "null";
  float x = 0, y = 0, z = 0;
  mob->GetPositionWorld(x, y, z);
  std::string contents;
  auto* box = dynamic_cast<oCMobContainer*>(mob);
  if (box) for (zCListSort<oCItem>* n = box->containList.next; n; n = n->next) AppendItem(contents, n->data);
  auto* lock = dynamic_cast<oCMobLockable*>(mob);
  char head[420];
  std::snprintf(head, sizeof(head), "{\"name\":\"%s\",\"class\":\"%s\",\"scheme\":\"%s\",\"pos\":[%.2f,%.2f,%.2f],\"state\":%d,\"state_num\":%d,\"users\":%d,\"locked\":%s",
                mob->GetObjectName().ToChar(), mob->_GetClassDef()->className.ToChar(), mob->GetScemeName().ToChar(), x, y, z, mob->state, mob->state_num,
                static_cast<int>(mob->npcsCurrent), lock ? (lock->locked ? "true" : "false") : "null");
  return std::string(head) + (box ? ",\"contents\":[" + contents + "]}" : "}");
}

std::string ChoiceJson();

// Postac uzywa swiata tak jak w skryptach gry (AI_UseMob, AI_TakeItem): komunikat w kolejce NPC, a silnik sam podchodzi, gra animacje i zmienia stany.
//   hero_use x y z state   obiekt interaktywny najblizszy punktu (150); state -1 = odejdz od niego
//   hero_take x y z        przedmiot najblizszy punktu (150)
//   mob_spots x y z        tylko odczyt: miejsca ZS_POS, z ktorych mozna uzyc obiektu
//   hero_state             pozycja, zycie, uzywany obiekt, liczba polecen w kolejce, ekwipunek
std::string HeroAction(const std::string& cmd) {
  const std::string name = cmd.substr(0, cmd.find(' '));
  const auto fail = [&](const char* code) { return "{\"ok\":false,\"command\":\"" + name + "\",\"error\":\"" + code + "\"}"; };
  oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
  oCNpc* hero = oCNpc::player;
  if (!world || !hero) return fail("no_world_or_hero");
  if (name == "hero_state") {
    float x = 0, y = 0, z = 0;
    hero->GetPositionWorld(x, y, z);
    std::string items;
    for (zCListSort<oCItem>* n = hero->inventory2.inventory.next; n; n = n->next) AppendItem(items, n->data);
    char head[200];
    std::snprintf(head, sizeof(head), "{\"ok\":true,\"command\":\"hero_state\",\"pos\":[%.2f,%.2f,%.2f],\"health\":%d,\"health_max\":%d,\"queue\":%d,\"body_state\":%d,\"mob\":", x, y, z,
                  hero->GetAttribute(0), hero->GetAttribute(1), hero->GetEM(FALSE)->GetNumMessages(), hero->GetBodyState());
    return head + MobJson(hero->GetInteractMob()) + ",\"menu\":" + ChoiceJson() + ",\"inventory\":[" + items + "]}";
  }
  float x = 0, y = 0, z = 0;
  int state = 1;
  const int parsed = std::sscanf(cmd.c_str() + name.size(), "%f %f %f %d", &x, &y, &z, &state);
  if (parsed < 3) return fail("bad_args");
  if (name != "mob_spots") {
    oCNpc::SetNpcAIDisabled(FALSE);
    hero->SetSleeping(FALSE);
  }
  if (name == "hero_take") {
    oCItem* item = NearestVob<oCItem>(world, x, y, z, 150.0f);
    if (!item) return fail("no_item_nearby");
    std::string found;
    AppendItem(found, item);
    hero->GetEM(FALSE)->OnMessage(new oCMsgManipulate(oCMsgManipulate::EV_TAKEVOB, item), hero);
    return "{\"ok\":true,\"command\":\"hero_take\",\"item\":" + found + "}";
  }
  oCMobInter* mob = NearestVob<oCMobInter>(world, x, y, z, 150.0f);
  if (!mob) return fail("no_mob_nearby");
  if (name == "mob_spots") {
    mob->ScanIdealPositions();
    std::string list;
    for (zCList<TMobOptPos>* n = mob->optimalPosList.next; n && list.size() < 2600; n = n->next) {
      if (!n->data) continue;
      const float* m = reinterpret_cast<const float*>(&n->data->trafo);
      char row[160];
      std::snprintf(row, sizeof(row), "%s{\"name\":\"%s\",\"pos\":[%.2f,%.2f,%.2f],\"free\":%s}", list.empty() ? "" : ",", n->data->nodeName.ToChar(), m[3], m[7], m[11], n->data->npc ? "false" : "true");
      list += row;
    }
    return std::string("{\"ok\":true,\"command\":\"mob_spots\",\"usable_from_here\":") + (mob->SearchFreePosition(hero, 150.0f) ? "true" : "false") + ",\"mob\":" + MobJson(mob) + ",\"spots\":[" + list + "]}";
  }
  // Silnik pozwala graczowi uzyc obiektu tylko z odleglosci do 150 od wolnego punktu ZS_POS, do ktorego nic nie zaslania drogi (0x71DF50).
  // Dlatego postac najpierw dochodzi do najblizszego wolnego punktu, a potem dostaje rozkaz z tym wlasnie obiektem.
  if (state < 0) {  // otwarta skrzynia trzyma okno ekwipunku, a z nim postac nie uzyje juz niczego innego (E33); gracz zamyka je klawiszem
    auto* box = dynamic_cast<oCMobContainer*>(hero->GetInteractMob());
    if (box && box->items && box->items->IsOpen()) hero->CloseInventory();
  }
  // Przy dzwigni i plytce silnik czeka, az gracz wcisnie "do przodu" (Interact, 0x71F396). Drugi hero_use na uzywanym juz obiekcie robi to samo,
  // co silnik po nacisnieciu klawisza: sprawdza, czy stan mozna zmienic, i zleca przejscie o jeden stan.
  if (state >= 0 && hero->GetInteractMob() == mob && mob->state != state) {
    const int next = mob->state + (state > mob->state ? 1 : -1);
    if (!mob->CanChangeState(hero, mob->state, next)) return fail("state_change_refused");
    mob->SendStateChange(mob->state, next);
    mob->SetDirection(state > next - 1 ? oCMobInter::MOBINTER_DIRECTION_UP : oCMobInter::MOBINTER_DIRECTION_DOWN);
    return "{\"ok\":true,\"command\":\"hero_use\",\"target_state\":" + std::to_string(state) + ",\"next_state\":" + std::to_string(next) + ",\"mob\":" + MobJson(mob) + "}";
  }
  const bool enter = state >= 0 && hero->GetInteractMob() != mob;
  zVEC3 stand(0, 0, 0);
  int spots = 0;
  if (enter) {
    mob->ScanIdealPositions();
    float hx = 0, hy = 0, hz = 0, nearest = 1e30f;
    hero->GetPositionWorld(hx, hy, hz);
    for (zCList<TMobOptPos>* n = mob->optimalPosList.next; n; n = n->next) {
      const TMobOptPos* spot = n->data;
      if (!spot || (spot->npc && spot->npc != hero)) continue;
      ++spots;
      const float* m = reinterpret_cast<const float*>(&spot->trafo);
      const float d = (m[3] - hx) * (m[3] - hx) + (m[11] - hz) * (m[11] - hz);
      if (d < nearest) { nearest = d; stand = zVEC3(m[3], m[7], m[11]); }
    }
    if (!spots) return fail("no_free_position");
    if (nearest > 25.0f * 25.0f) hero->GetEM(FALSE)->OnMessage(new oCMsgMovement(oCMsgMovement::EV_GOTOPOS, stand), hero);
  }
  hero->GetEM(FALSE)->OnMessage(new oCMsgManipulate(oCMsgManipulate::EV_USEMOB, mob, state), hero);
  char place[120];
  std::snprintf(place, sizeof(place), ",\"stand\":[%.2f,%.2f,%.2f],\"free_spots\":%d", stand[0], stand[1], stand[2], spots);
  return "{\"ok\":true,\"command\":\"hero_use\",\"target_state\":" + std::to_string(state) + (enter ? place : "") + ",\"mob\":" + MobJson(mob) + "}";
}

// Otwarte menu wyboru (rozmowa, warzenie mikstur, kucie) albo nullptr. Dopoki jest otwarte, postac nie wykonuje zadnych polecen.
zCViewDialogChoice* OpenChoice() {
  zCViewDialogChoice* choice = oCInformationManager::GetInformationManager().DlgChoice;
  return choice && choice->IsActivated && choice->Choices > 0 ? choice : nullptr;
}

std::string ChoiceJson() {
  const zCViewDialogChoice* choice = OpenChoice();
  return choice ? "{\"choices\":" + std::to_string(choice->Choices) + ",\"selected\":" + std::to_string(choice->ChoiceSelected) + "}" : "null";
}

// Klawisz gracza przy uzywanym obiekcie: hero_press left|right|up|down|action. Ustawia stan logicznego klawisza tak jak zCInput::SetState (bez warunku
// aktywnego okna) i oddaje sterowanie kodowi gry: zamek czyta lewo/prawo w oCMobLockable::Interact (0x723CF0), a okno skrzyni klawisze w HandleEvent (0x70A640).
// Z drugim argumentem (hero_press up 3000) klawisz jest trzymany tyle milisekund: silnik sam czyta go w kazdej klatce przez zCInput::GetState (0x4D4D30),
// wiec postac wspina sie po drabinie i chodzi tak jak u gracza. Pojedyncze nacisniecie na drabinie to za malo: na kazdym szczeblu postac sie osuwa (E38).
zSKeyMapping* g_heldKey = nullptr;
DWORD g_heldUntil = 0;
void ApplyHeldKey() {
  if (!g_heldKey) return;
  const bool held = static_cast<int>(g_heldUntil - GetTickCount()) > 0;
  g_heldKey->set = held ? 1 : 0;
  if (!held) g_heldKey = nullptr;
}

std::string HeroPress(const std::string& request) {
  const size_t space = request.find(' ');
  const std::string key = request.substr(0, space);
  const int hold = space == std::string::npos ? 0 : std::atoi(request.c_str() + space + 1);
  const auto fail = [&](const char* code) { return std::string("{\"ok\":false,\"command\":\"hero_press\",\"error\":\"") + code + "\"}"; };
  const std::map<std::string, int> known = {{"left", GAME_LEFT}, {"right", GAME_RIGHT}, {"up", GAME_UP}, {"down", GAME_DOWN}, {"action", GAME_ACTION}};
  const auto wanted = known.find(key);
  if (wanted == known.end()) return fail("bad_args");
  oCNpc* hero = ogame && ogame->GetGameWorld() ? oCNpc::player : nullptr;
  if (!hero || !zinput) return fail("no_world_or_hero");
  zSKeyMapping* mapping = nullptr;
  for (int i = 0; i < zinput->mapList.GetNum(); ++i)
    if (zinput->mapList[i] && zinput->mapList[i]->logicalID == wanted->second) mapping = zinput->mapList[i];
  if (!mapping || !mapping->controlValues.GetNum()) return fail("key_not_bound");
  if (hold > 0) {
    if (OpenChoice()) return fail("menu_open");
    if (!*reinterpret_cast<int*>(0x008D1D64)) return fail("input_disabled");  // wtedy GetState zawsze zwraca 0
    if (g_heldKey && g_heldKey != mapping) g_heldKey->set = 0;
    g_heldKey = mapping;
    g_heldUntil = GetTickCount() + static_cast<DWORD>(hold);
    ApplyHeldKey();
    return "{\"ok\":true,\"command\":\"hero_press\",\"key\":\"" + key + "\",\"held_ms\":" + std::to_string(hold) + ",\"mob\":" + MobJson(hero->GetInteractMob()) + "}";
  }
  if (zCViewDialogChoice* choice = OpenChoice()) {  // up/down zmienia pozycje menu, action ja zatwierdza (0x68EBA0)
    choice->HandleEvent(mapping->controlValues[0]);
    return "{\"ok\":true,\"command\":\"hero_press\",\"key\":\"" + key + "\",\"menu\":" + ChoiceJson() + "}";
  }
  oCMobInter* mob = hero->GetInteractMob();
  if (!mob) return fail("no_mob_in_use");
  auto* lock = dynamic_cast<oCMobLockable*>(mob);
  auto* box = dynamic_cast<oCMobContainer*>(mob);
  const int before = lock ? lock->pickLockNr : 0, set = mapping->set;
  const bool window = box && box->items && box->items->IsOpen();
  mapping->set = 1;
  if (window) {
    box->items->HandleEvent(mapping->controlValues[0]);
  } else {
    mob->Interact(hero, key == "action", key == "up", key == "down", key == "left", key == "right");
  }
  mapping->set = set;
  mob = hero->GetInteractMob();
  lock = dynamic_cast<oCMobLockable*>(mob);
  char tail[160];
  std::snprintf(tail, sizeof(tail), ",\"window\":%s,\"lock_step_before\":%d,\"lock_step\":%d,\"mob\":", window ? "true" : "false", before, lock ? static_cast<int>(lock->pickLockNr) : 0);
  return "{\"ok\":true,\"command\":\"hero_press\",\"key\":\"" + key + "\"" + tail + MobJson(mob) + "}";
}

// Wypina VOby z lisci BSP przed DisposeStaticWorld. Swiat z pliku 3DS ma jeden tymczasowy lisc, a w nim zCVobLevelCompo. Silnik niszczy
// ten lisc, zanim przepnie VOba do nowego, i zglasza Fault "BSP leaf destroyed, but had still vob(s)"; z dziennikiem -zlog:5 zatrzymuje to gre
// oknem bledu. CompileWorld wpina VOby do gotowego drzewa od nowa.
void DetachVobsFromBsp(zCWorld* world) {
  std::vector<zCTree<zCVob>*> pending;
  if (world->globalVobTree.firstChild) pending.push_back(world->globalVobTree.firstChild);
  while (!pending.empty()) {
    zCTree<zCVob>* node = pending.back();
    pending.pop_back();
    for (zCTree<zCVob>* n = node; n; n = n->next) {
      if (n->data) n->data->RemoveVobFromBspTree();
      if (n->firstChild) pending.push_back(n->firstChild);
    }
  }
}

// Diagnostics for compile_world: walks globalVobTree like FindVobByName and counts zCVobLevelCompo vobs by the class
// name the engine reports (className of _GetClassDef()), plus class names containing "Compo" as a sample.
struct LevelCompoScan { int vobs = 0; int levelCompos = 0; std::string sample; std::map<std::string, int> classes; std::vector<std::string> visualRows; };
void ScanLevelCompos(zCWorld* world, LevelCompoScan& out) {
  std::vector<zCTree<zCVob>*> stack;
  if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
  while (!stack.empty()) {
    zCTree<zCVob>* node = stack.back();
    stack.pop_back();
    for (zCTree<zCVob>* n = node; n; n = n->next) {
      if (n->data) {
        ++out.vobs;
        zCClassDef* cd = n->data->_GetClassDef();
        const char* cn = cd ? cd->className.ToChar() : nullptr;
        if (cn && std::strcmp(cn, "zCVobLevelCompo") == 0) {
          ++out.levelCompos;
          // Visual of the level compo: its class and, for a zCMesh, the polygon count the BSP build would use.
          zCVisual* vis = n->data->GetVisual();
          const char* vcn = (vis && vis->_GetClassDef()) ? vis->_GetClassDef()->className.ToChar() : nullptr;
          std::string row = std::string("zenbridge-native: levelcompo visual=") + (vis ? "yes" : "no") +
                            " class=" + (vcn ? vcn : "?");
          if (vis && vcn && std::strcmp(vcn, "zCMesh") == 0) {
            row += " numPoly=" + std::to_string(static_cast<zCMesh*>(vis)->numPoly) +
                   " numVert=" + std::to_string(static_cast<zCMesh*>(vis)->numVert) +
                   " name=" + std::string(vis->GetObjectName().ToChar() ? vis->GetObjectName().ToChar() : "");
            {
              const auto& bb = static_cast<zCMesh*>(vis)->bbox3D;
              char bbuf[200];
              std::snprintf(bbuf, sizeof bbuf, " bbox=%.1f %.1f %.1f / %.1f %.1f %.1f",
                            bb.mins[0], bb.mins[1], bb.mins[2], bb.maxs[0], bb.maxs[1], bb.maxs[2]);
              row += bbuf;
            }
          }
          out.visualRows.push_back(row);
        }
        if (cn) out.classes[cn]++;
        if (cn && std::strstr(cn, "Compo") && out.sample.size() < 400) { out.sample += cn; out.sample += ' '; }
      }
      if (n->firstChild) stack.push_back(n->firstChild);
    }
  }
}

// Pozycja kamery wokol VOba: azymut/elewacja (stopnie) i odleglosc od srodka bounding boxa.
// Kolizja: promien zaczyna sie poza bryla obiektu (promien srodka obiektu trafialby w jego wlasna bryle)
// i idzie do kamery; trafienie statycznej geometrii (flaga 164) przed kamera oznacza "blocked".
struct CamPoseInfo {
  float cx, cy, cz;      // srodek bounding boxa (cel celowania)
  float radius;          // promien opisujacy bryle
  float camX, camY, camZ;
  float freeDist;        // odleglosc od poczatku promienia do pierwszego trafienia (albo do kamery)
  bool blocked;
};

static bool ComputeCamPose(oCWorld* world, zCVob* target, float az, float el, float dist, CamPoseInfo& out) {
  float px = 0, py = 0, pz = 0;
  target->GetPositionWorld(px, py, pz);
  zTBBox3D bb = target->GetBBox3DLocal();
  // Srodek lokalnego boxa przeliczony przez orientacje VOba (osie prawa/gora/przod), a nie sama pozycja + przesuniecie.
  const float lcx = (bb.mins[0] + bb.maxs[0]) * 0.5f, lcy = (bb.mins[1] + bb.maxs[1]) * 0.5f, lcz = (bb.mins[2] + bb.maxs[2]) * 0.5f;
  zVEC3 rx = target->GetRightVectorWorld(), ry = target->GetUpVectorWorld(), rz = target->GetAtVectorWorld();
  out.cx = px + rx[0] * lcx + ry[0] * lcy + rz[0] * lcz;
  out.cy = py + rx[1] * lcx + ry[1] * lcy + rz[1] * lcz;
  out.cz = pz + rx[2] * lcx + ry[2] * lcy + rz[2] * lcz;
  const float hx = (bb.maxs[0] - bb.mins[0]) * 0.5f, hy = (bb.maxs[1] - bb.mins[1]) * 0.5f, hz = (bb.maxs[2] - bb.mins[2]) * 0.5f;
  out.radius = std::sqrt(hx * hx + hy * hy + hz * hz);
  const float rad = az * 3.14159265f / 180.0f, erad = el * 3.14159265f / 180.0f;
  const float ux = std::cos(erad) * std::cos(rad), uy = std::sin(erad), uz = std::cos(erad) * std::sin(rad);
  out.camX = out.cx + dist * ux;
  out.camY = out.cy + dist * uy;
  out.camZ = out.cz + dist * uz;
  const float sx = out.cx + ux * (out.radius + 5.0f), sy = out.cy + uy * (out.radius + 5.0f), sz = out.cz + uz * (out.radius + 5.0f);
  const float tx = out.camX - sx, ty = out.camY - sy, tz = out.camZ - sz;
  const float flen = std::sqrt(tx * tx + ty * ty + tz * tz);
  out.freeDist = flen;
  out.blocked = false;
  if (flen < 1e-3f) { out.blocked = true; return true; }
  world->TraceRayNearestHit(zVEC3(sx, sy, sz), zVEC3(tx, ty, tz), static_cast<zCArray<zCVob*> const*>(nullptr), 164);
  const zTTraceRayReport& rep = world->traceRayReport;
  if (rep.foundHit) {
    const float hx2 = rep.foundIntersection[0] - sx, hy2 = rep.foundIntersection[1] - sy, hz2 = rep.foundIntersection[2] - sz;
    const float hd = std::sqrt(hx2 * hx2 + hy2 * hy2 + hz2 * hz2);
    if (hd < flen) { out.blocked = true; out.freeDist = hd; }
  }
  return true;
}

// Raport trafienia zCWorld (traceRayReport) jako fragment JSON: trafienie, VOb, punkt, normalna, odleglosc.
std::string HitReportJson(oCWorld* world, const zVEC3& origin) {
  const zTTraceRayReport& rep = world->traceRayReport;
  std::string vobName, vobClass;
  float vx = 0, vy = 0, vz = 0;
  if (rep.foundVob) {
    const char* nm = rep.foundVob->GetObjectName().ToChar();
    if (nm) vobName = nm;
    zCClassDef* def = rep.foundVob->_GetClassDef();
    if (def && def->className.ToChar()) vobClass = def->className.ToChar();
    rep.foundVob->GetPositionWorld(vx, vy, vz);
  }
  const zVEC3& hp = rep.foundIntersection;
  const zVEC3& hn = rep.foundPolyNormal;
  const float dx = hp[0] - origin[0], dy = hp[1] - origin[1], dz = hp[2] - origin[2];
  char buf[768];
  std::snprintf(buf, sizeof(buf),
                "\"hit\":%s,\"vob\":\"%s\",\"vob_class\":\"%s\",\"vob_pos\":[%.3f,%.3f,%.3f],"
                "\"point\":[%.4f,%.4f,%.4f],\"normal\":[%.4f,%.4f,%.4f],\"distance\":%.4f",
                rep.foundHit ? "true" : "false", vobName.c_str(), vobClass.c_str(), vx, vy, vz,
                hp[0], hp[1], hp[2], hn[0], hn[1], hn[2], std::sqrt(dx * dx + dy * dy + dz * dz));
  return buf;
}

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

// ZB-17: silnik nie zgłasza błędu zapisu świata, więc o wyniku decyduje plik na dysku.
// Ścieżka katalogu świata z końcowym separatorem. DIR_WORLD z silnika jest względny do katalogu gry
// ("\_WORK\DATA\WORLDS\"), a katalog gry to rodzic System\ z plikiem exe. Bez tego WinAPI szukałoby od korzenia dysku.
static std::string world_dir_path() {
  std::string dir = zoptions->GetDirString(DIR_WORLD).ToChar();
  if (!dir.empty() && dir.back() != '\\' && dir.back() != '/') dir += '\\';
  if (dir.size() >= 2 && dir[1] == ':') return dir;
  char exe[MAX_PATH] = {};
  const DWORD n = GetModuleFileNameA(nullptr, exe, MAX_PATH);
  if (n == 0 || n >= MAX_PATH) return std::string();
  std::string root(exe, n);
  for (int i = 0; i < 2; ++i) {
    const size_t cut = root.find_last_of("\\/");
    if (cut == std::string::npos) return std::string();
    root.erase(cut);
  }
  if (dir.empty() || (dir.front() != '\\' && dir.front() != '/')) dir.insert(dir.begin(), '\\');
  return root + dir;
}
static bool world_dir_exists() {
  const std::string dir = world_dir_path();
  if (dir.empty()) return false;
  const DWORD attrs = GetFileAttributesA(dir.c_str());
  return attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY) != 0;
}
// Rozmiar pliku w bajtach albo -1, gdy go nie ma.
static long long file_size_path(const std::string& path) {
  WIN32_FILE_ATTRIBUTE_DATA data {};
  if (!GetFileAttributesExA(path.c_str(), GetFileExInfoStandard, &data)) return -1;
  return (static_cast<long long>(data.nFileSizeHigh) << 32) | static_cast<long long>(data.nFileSizeLow);
}
static bool file_exists_path(const std::string& path) { return file_size_path(path) >= 0; }

// ---------------------------------------------------------------------------
// vob_sync: zmiany VObow w wczytanym swiecie bez jego przeladowania.
// Wejscie: System\zenbridge-patch.tsv, jeden wiersz na operacje, pola rozdzielone tabulatorem:
//   M klasa nazwa x y z  r00 r01 r02 r10 r11 r12 r20 r21 r22  nx ny nz   przesuniecie i obrot (macierz wierszami)
//   D klasa nazwa x y z                                                  usuniecie
//   A nazwa wizualizacja  r00 ... r22  x y z                             nowy zCVob z wizualizacja
//   V klasa nazwa x y z  0|1                                             ukrycie albo pokazanie wizualizacji
//   Q klasa nazwa x y z                                                  sam odczyt
// Cel operacji M, D, V, Q jest wskazywany klasa, nazwa i pozycja. Najpierw rozwiazywane sa wszystkie cele; jezeli
// ktoregokolwiek nie da sie wskazac jednoznacznie, nie jest stosowana zadna operacja.
// Wyjscie: System\zenbridge-patch-result.tsv, jeden wiersz na operacje: pozycja, right, up, at, lokalny bbox (min, max),
// odczytane z silnika po zastosowaniu (dla D: stan sprzed usuniecia).
// ---------------------------------------------------------------------------
std::vector<std::string> SplitTabs(const std::string& line) {
  std::vector<std::string> out;
  size_t start = 0;
  for (;;) {
    const size_t tab = line.find('\t', start);
    if (tab == std::string::npos) {
      out.push_back(line.substr(start));
      return out;
    }
    out.push_back(line.substr(start, tab - start));
    start = tab + 1;
  }
}

struct SyncOp {
  char kind = 0;
  std::vector<std::string> f;
  zCVob* target = nullptr;
};

float SyncFloat(const std::string& s) { return static_cast<float>(std::atof(s.c_str())); }

zMAT4 SyncMatrix(const std::vector<std::string>& f, size_t rot, size_t pos) {
  float r[9];
  for (int i = 0; i < 9; ++i) r[i] = SyncFloat(f[rot + i]);
  zMAT4 m;
  m.MakeIdentity();
  m.SetRightVector(zVEC3(r[0], r[3], r[6]));
  m.SetUpVector(zVEC3(r[1], r[4], r[7]));
  m.SetAtVector(zVEC3(r[2], r[5], r[8]));
  m.SetTranslation(zVEC3(SyncFloat(f[pos]), SyncFloat(f[pos + 1]), SyncFloat(f[pos + 2])));
  return m;
}

// G-10: odczyt i zapis danych tekstury (mapa świateł). Zwraca false, gdy bufora nie da się odczytać.
// G-10 (2026-12-20): trzeci argument GetTextureBuffer to PITCH (bajty jednego wiersza), nie rozmiar bufora. Wczesniej
// czytano tylko pierwszy wiersz tekstury (256 B dla 128 px po 2 B), wiec kazde porownanie "zawartosci mapy" bylo slepe.
// Mapy swiatla jednego przeliczenia dziela jedna teksture-atlas, a kazda mapa to jej podprostokat (origin/up/right).
// Czytamy cala powierzchnie poziomu 0: pitch * wysokosc.
static bool read_texture_surface(zCTexture* tex, std::vector<unsigned char>& out, int& width, int& height, int& pitch) {
  out.clear();
  width = height = pitch = 0;
  if (!tex) return false;
  tex->GetPixelSize(width, height);
  tex->Lock(zTEX_LOCK_READ);
  void* buf = nullptr;
  int rowBytes = 0;
  const bool ok = tex->GetTextureBuffer(0, buf, rowBytes) && buf && rowBytes > 0 && height > 0;
  if (ok) {
    pitch = rowBytes;
    out.assign(static_cast<const unsigned char*>(buf), static_cast<const unsigned char*>(buf) + static_cast<std::size_t>(rowBytes) * height);
  }
  tex->Unlock();
  return ok;
}

static bool read_texels(zCTexture* tex, std::vector<unsigned char>& out) {
  int w = 0, h = 0, pitch = 0;
  return read_texture_surface(tex, out, w, h, pitch);
}

static bool write_texels(zCTexture* tex, const std::vector<unsigned char>& in) {
  if (!tex || in.empty()) return false;
  tex->Lock(zTEX_LOCK_WRITE);
  void* buf = nullptr;
  int size = 0;
  bool ok = tex->GetTextureBuffer(0, buf, size) && buf && size == static_cast<int>(in.size());
  if (ok) std::memcpy(buf, in.data(), in.size());
  tex->Unlock();
  return ok;
}

static unsigned long long texels_hash(const std::vector<unsigned char>& bytes) {
  unsigned long long h = 1469598103934665603ULL;
  for (unsigned char byte : bytes) { h ^= byte; h *= 1099511628211ULL; }
  return h;
}

// A-04: pas przejściowy oświetlenia regionalnego. Pudło przeliczenia jest większe od regionu o szerokość pasa. W regionie zostaje
// światło nowe, a w pasie przechodzi płynnie w stare; na ścianie pudła i poza nią jest dokładnie stare, więc nie ma gdzie powstać szew.
// Dotyczy rogów (lightStat) i tekseli map świateł. Stan sprzed przeliczenia jest kopiowany, żaden wskaźnik mapy nie jest przechowywany do użycia.
// Bajtow na piksel z formatu tekstury. Dzielenie wiersza przez szerokosc zawodzi dla malych tekstur: karta wyrownuje wiersz do 8 bajtow.
static int texture_pixel_bytes(zCTexture* tex) {
  switch (tex->GetTextureInfo().texFormat) {
    case zRND_TEX_FORMAT_RGB_565: return 2;
    case zRND_TEX_FORMAT_RGB_888: case zRND_TEX_FORMAT_BGR_888: return 3;
    case zRND_TEX_FORMAT_ARGB_8888: case zRND_TEX_FORMAT_BGRA_8888: return 4;
    default: return 0;
  }
}

struct LightFeather {
  struct OldMap {
    zVEC3 origin, up, right;
    int w = 0, h = 0, pitch = 0, bytes = 0;
    const std::vector<unsigned char>* texels = nullptr;
    float u0 = 1e30f, v0 = 1e30f, u1 = -1e30f, v1 = -1e30f;  // zakres wielokata na starej mapie: dalej sa teksele cudzych map
  };
  float lo[3] = {0, 0, 0}, hi[3] = {0, 0, 0}, width = 0;
  std::map<zCTexture*, std::vector<unsigned char>> atlases;
  std::map<zCTexture*, OldMap> atlasInfo;
  std::map<zCPolygon*, OldMap> maps;
  std::map<zCPolygon*, std::vector<zCOLOR>> corners;
  std::set<zCPolygon*> unreadableOld;
  std::map<zCPolygon*, zCLightMap*> oldMaps;                      // wskaznik wazny dzieki referencji w `held`
  std::vector<zCLightMap*> held;
  std::map<zCTexture*, std::vector<unsigned char>> newAtlases;    // kopie: nowe tekstury znikaja razem z podmienionymi mapami
  std::map<zCPolygon*, OldMap> newMaps;
  std::map<zCPolygon*, std::vector<zCOLOR>> newCorners;
  std::size_t blendedCorners = 0, blendedTexels = 0, blendedMaps = 0, fromCorners = 0, lostMaps = 0, oldUnreadable = 0, newUnreadable = 0, notWritten = 0;

  float Weight(const zVEC3& p) const {
    float d = 1e30f;
    for (int a = 0; a < 3; ++a) d = (std::min)(d, (std::min)(p.n[a] - lo[a], hi[a] - p.n[a]));
    const float t = d <= 0 ? 0.0f : d >= width ? 1.0f : d / width;
    return t * t * (3 - 2 * t);
  }
  static float Dot(const zVEC3& a, const zVEC3& b) { return a.n[0] * b.n[0] + a.n[1] * b.n[1] + a.n[2] * b.n[2]; }
  static zVEC3 Sub(const zVEC3& a, const zVEC3& b) { return zVEC3(a.n[0] - b.n[0], a.n[1] - b.n[1], a.n[2] - b.n[2]); }

  static void Decode(const unsigned char* p, int bytes, float out[3]) {
    if (bytes == 2) {
      const unsigned v = p[0] | p[1] << 8;
      out[0] = (v >> 11 & 31) * 255.0f / 31; out[1] = (v >> 5 & 63) * 255.0f / 63; out[2] = (v & 31) * 255.0f / 31;
    } else { out[0] = p[2]; out[1] = p[1]; out[2] = p[0]; }
  }
  static void Encode(unsigned char* p, int bytes, const float c[3]) {
    if (bytes == 2) {
      const unsigned v = static_cast<unsigned>(c[0] * 31 / 255 + 0.5f) << 11 | static_cast<unsigned>(c[1] * 63 / 255 + 0.5f) << 5 | static_cast<unsigned>(c[2] * 31 / 255 + 0.5f);
      p[0] = static_cast<unsigned char>(v); p[1] = static_cast<unsigned char>(v >> 8);
    } else { p[2] = static_cast<unsigned char>(c[0] + 0.5f); p[1] = static_cast<unsigned char>(c[1] + 0.5f); p[0] = static_cast<unsigned char>(c[2] + 0.5f); }
  }
  // Kolor starej mapy w punkcie UV, z tą samą interpolacją dwuliniową, z jaką rysuje ją karta.
  static void SampleUv(const OldMap& m, float u, float v, float out[3]) {
    const float x = u * m.w - 0.5f, y = v * m.h - 0.5f;
    const int x0 = static_cast<int>(std::floor(x)), y0 = static_cast<int>(std::floor(y)), bytes = m.bytes;
    const float fx = x - x0, fy = y - y0;
    out[0] = out[1] = out[2] = 0;
    for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
      const int xx = (std::min)((std::max)(x0 + i, 0), m.w - 1), yy = (std::min)((std::max)(y0 + j, 0), m.h - 1);
      float c[3];
      Decode(m.texels->data() + yy * m.pitch + xx * bytes, bytes, c);
      const float k = (i ? fx : 1 - fx) * (j ? fy : 1 - fy);
      for (int a = 0; a < 3; ++a) out[a] += c[a] * k;
    }
  }

  // Teksel marginesu lezy poza wielokatem, a na starej mapie sa tam teksele sasiada. Jego wartosc jest odbiciem wartosci zza krawedzi,
  // wiec interpolacja na samej krawedzi daje dokladnie stary kolor krawedzi.
  static void Sample(const OldMap& m, const zVEC3& p, float out[3]) {
    const zVEC3 d = Sub(p, m.origin);
    const float u = Dot(d, m.right), v = Dot(d, m.up);
    const float eu = (std::min)((std::max)(u, m.u0), m.u1), ev = (std::min)((std::max)(v, m.v0), m.v1);
    SampleUv(m, eu, ev, out);
    if (eu == u && ev == v) return;
    float inner[3];
    SampleUv(m, (std::min)((std::max)(2 * eu - u, m.u0), m.u1), (std::min)((std::max)(2 * ev - v, m.v0), m.v1), inner);
    for (int a = 0; a < 3; ++a) out[a] = (std::min)((std::max)(2 * out[a] - inner[a], 0.0f), 255.0f);
  }

  // Wielokat, ktory dotad nie mial mapy: jego stare swiatlo to kolory rogow, interpolowane jak na karcie (wachlarz trojkatow).
  static void FromCorners(const zCPolygon* poly, const std::vector<zCOLOR>& colors, const zVEC3& p, float out[3]) {
    float best = -1e30f;
    const std::size_t n = (std::min)(static_cast<std::size_t>(poly->polyNumVert), colors.size());
    for (std::size_t i = 1; i + 1 < n; ++i) {
      const std::size_t id[3] = {0, i, i + 1};
      const zVEC3 a = poly->vertex[0]->position, e1 = Sub(poly->vertex[id[1]]->position, a), e2 = Sub(poly->vertex[id[2]]->position, a), q = Sub(p, a);
      const float d11 = Dot(e1, e1), d12 = Dot(e1, e2), d22 = Dot(e2, e2), q1 = Dot(q, e1), q2 = Dot(q, e2), det = d11 * d22 - d12 * d12;
      if (det <= 1e-6f) continue;
      float k[3];
      k[1] = (d22 * q1 - d12 * q2) / det;
      k[2] = (d11 * q2 - d12 * q1) / det;
      k[0] = 1 - k[1] - k[2];
      const float inside = (std::min)(k[0], (std::min)(k[1], k[2]));
      if (inside <= best) continue;
      best = inside;
      for (int c = 0; c < 3; ++c) {
        float v = 0;
        for (int j = 0; j < 3; ++j) v += k[j] * (colors[id[j]].dword >> (16 - 8 * c) & 255);
        out[c] = (std::min)((std::max)(v, 0.0f), 255.0f);
      }
    }
    if (best <= -1e30f) for (int c = 0; c < 3; ++c) out[c] = static_cast<float>(colors.empty() ? 0 : colors[0].dword >> (16 - 8 * c) & 255);
  }

  void Remember(const std::vector<zCPolygon*>& polys) {
    for (zCPolygon* poly : std::set<zCPolygon*>(polys.begin(), polys.end())) {
      if (!poly || !poly->vertex || !poly->feature) continue;
      std::vector<zCOLOR>& colors = corners[poly];
      for (int c = 0; c < poly->polyNumVert; ++c) colors.push_back(poly->feature[c] ? poly->feature[c]->lightStat : zCOLOR());
      zCLightMap* lm = poly->lightmap;
      if (!lm || !lm->tex) continue;
      OldMap m;
      if (!View(poly, atlases, atlasInfo, m)) { ++oldUnreadable; unreadableOld.insert(poly); continue; }
      maps[poly] = m;
      oldMaps[poly] = lm;
      if (std::find(held.begin(), held.end(), lm) == held.end()) { lm->AddRef(); held.push_back(lm); }
    }
  }

  // Mapa wielokata razem z kopia jej tekstury i zakresem wielokata na niej.
  static bool View(zCPolygon* poly, std::map<zCTexture*, std::vector<unsigned char>>& copies, std::map<zCTexture*, OldMap>& infos, OldMap& m) {
      zCLightMap* lm = poly->lightmap;
      auto info = infos.find(lm->tex);
      if (info == infos.end()) {
        OldMap a;
        std::vector<unsigned char>& bytes = copies[lm->tex];
        if (read_texture_surface(lm->tex, bytes, a.w, a.h, a.pitch) && a.w > 0 && (a.bytes = texture_pixel_bytes(lm->tex)) > 0 && a.w * a.bytes <= a.pitch) a.texels = &bytes;
        else Unreadable(lm->tex, a.w, a.h, a.pitch);
        info = infos.emplace(lm->tex, a).first;
      }
      if (!info->second.texels) return false;
      m = info->second;
      m.origin = lm->lightmapOrigin; m.up = lm->lightmapUVUp; m.right = lm->lightmapUVRight;
      for (int c = 0; c < poly->polyNumVert; ++c) {
        const zVEC3 d = Sub(poly->vertex[c]->position, m.origin);
        const float u = Dot(d, m.right), v = Dot(d, m.up);
        m.u0 = (std::min)(m.u0, u); m.u1 = (std::max)(m.u1, u); m.v0 = (std::min)(m.v0, v); m.v1 = (std::max)(m.v1, v);
      }
      return true;
  }

  static void Unreadable(zCTexture* tex, int w, int h, int pitch) {
    char line[160];
    std::snprintf(line, sizeof(line), "zenbridge-native: light_feather unreadable texture format=%d size=%dx%d pitch=%d", static_cast<int>(tex->GetTextureInfo().texFormat), w, h, pitch);
    AppendLog(line);
  }

  bool InBand(const zCPolygon* poly) const {
    for (int c = 0; c < poly->polyNumVert; ++c) if (Weight(poly->vertex[c]->position) < 1) return true;
    return false;
  }

  // Wielokat w pasie wraca do swojej STAREJ mapy, a nowe swiatlo jest dopisywane do jej tekseli. Stara i nowa mapa maja inna siatke tekseli
  // (inna jakosc, inne pakowanie), wiec stare swiatlo przepisane na nowa siatke roznilo sie od sasiada za granica nawet przy wadze 0.
  void RestoreOldMaps() {
    std::map<zCTexture*, OldMap> infos;
    for (auto& entry : corners) {
      zCPolygon* poly = entry.first;
      if (!InBand(poly)) continue;
      std::vector<zCOLOR>& colors = newCorners[poly];
      for (int c = 0; c < poly->polyNumVert; ++c) colors.push_back(poly->feature[c] ? poly->feature[c]->lightStat : zCOLOR());
      auto old = oldMaps.find(poly);
      if (old == oldMaps.end() || old->second == poly->lightmap) continue;
      if (poly->lightmap) {
        OldMap m;
        if (!poly->lightmap->tex || !View(poly, newAtlases, infos, m)) { ++newUnreadable; continue; }
        newMaps[poly] = m;
      } else ++lostMaps;
      poly->lightmap = old->second;
      old->second->AddRef();
    }
    for (zCLightMap* m : held) m->Release();
    held.clear();
  }

  void BlendCorners() {
    std::set<zCVertFeature*> done;
    for (auto& entry : corners) {
      zCPolygon* poly = entry.first;
      for (int c = 0; c < poly->polyNumVert && c < static_cast<int>(entry.second.size()); ++c) {
        zCVertFeature* f = poly->feature[c];
        if (!f || !done.insert(f).second) continue;
        const float w = Weight(poly->vertex[c]->position);
        if (w >= 1) continue;
        const DWORD before = entry.second[c].dword, now = f->lightStat.dword;
        DWORD mixed = now & 0xFF000000;
        for (int s = 0; s < 24; s += 8) mixed |= static_cast<DWORD>((before >> s & 255) * (1 - w) + (now >> s & 255) * w + 0.5f) << s;
        f->lightStat.dword = mixed;
        ++blendedCorners;
      }
    }
  }

  void BlendMaps(const std::vector<zCPolygon*>& world) {
    struct Face { zCPolygon* poly; std::vector<std::pair<float, float>> uv; };
    struct Target { std::vector<Face> faces; float u0 = 1e30f, v0 = 1e30f, u1 = -1e30f, v1 = -1e30f; };
    std::map<zCTexture*, std::map<zCLightMap*, Target>> byTexture, used;  // used: wszystkie mapy na zmienianych teksturach
    auto add = [](Target& t, zCPolygon* poly, bool face) {
      Face f{poly, {}};
      for (int c = 0; c < poly->polyNumVert; ++c) {
        const zVEC3 d = Sub(poly->vertex[c]->position, poly->lightmap->lightmapOrigin);
        const float u = Dot(d, poly->lightmap->lightmapUVRight), v = Dot(d, poly->lightmap->lightmapUVUp);
        f.uv.push_back({u, v});
        t.u0 = (std::min)(t.u0, u); t.u1 = (std::max)(t.u1, u); t.v0 = (std::min)(t.v0, v); t.v1 = (std::max)(t.v1, v);
      }
      if (face) t.faces.push_back(f);
    };
    for (auto& entry : corners) {
      zCPolygon* poly = entry.first;
      if (poly->lightmap && poly->lightmap->tex && InBand(poly) && !unreadableOld.count(poly)) add(byTexture[poly->lightmap->tex][poly->lightmap], poly, true);
    }
    for (zCPolygon* poly : world) {
      if (poly && poly->vertex && poly->lightmap && byTexture.count(poly->lightmap->tex)) add(used[poly->lightmap->tex][poly->lightmap], poly, false);
    }
    for (auto& tex : byTexture) {
      std::vector<unsigned char> pixels;
      int w = 0, h = 0, pitch = 0, bytes = 0;
      if (!read_texture_surface(tex.first, pixels, w, h, pitch) || w <= 0 || (bytes = texture_pixel_bytes(tex.first)) == 0 || w * bytes > pitch) { newUnreadable += tex.second.size(); Unreadable(tex.first, w, h, pitch); continue; }
      // Teksel należy do mapy, w której ścianach leży; margines (potrzebny interpolacji) zmieniamy tylko tam, gdzie nie ma cudzych tekseli.
      std::vector<zCLightMap*> owner(static_cast<std::size_t>(w) * h, nullptr);
      auto range = [&](const Target& t, int margin, int& x0, int& y0, int& x1, int& y1) {
        x0 = (std::max)(static_cast<int>(std::floor(t.u0 * w)) - margin, 0); x1 = (std::min)(static_cast<int>(std::ceil(t.u1 * w)) - 1 + margin, w - 1);
        y0 = (std::max)(static_cast<int>(std::floor(t.v0 * h)) - margin, 0); y1 = (std::min)(static_cast<int>(std::ceil(t.v1 * h)) - 1 + margin, h - 1);
      };
      int x0, y0, x1, y1;
      for (auto& m : used[tex.first]) {
        range(m.second, 0, x0, y0, x1, y1);
        for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x) owner[y * w + x] = m.first;
      }
      bool dirty = false;
      for (auto& m : tex.second) {
        const zVEC3 right = m.first->lightmapUVRight, up = m.first->lightmapUVUp;
        const float rr = Dot(right, right), uu = Dot(up, up);
        if (rr <= 0 || uu <= 0) continue;
        bool touched = false, corner = false;
        range(m.second, 1, x0, y0, x1, y1);
        for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x) {
          zCLightMap*& mine = owner[y * w + x];
          if (mine && mine != m.first) continue;
          const float u = (x + 0.5f) / w, v = (y + 0.5f) / h;
          const Face* face = nullptr;
          float best = 1e30f;
          for (const Face& f : m.second.faces) {  // ściana, w której leży teksel, a dla marginesu najbliższa
            bool inside = false;
            float nearest = 1e30f;
            for (std::size_t i = 0, j = f.uv.size() - 1; i < f.uv.size(); j = i++) {
              const float ax = f.uv[j].first, ay = f.uv[j].second, ex = f.uv[i].first - ax, ey = f.uv[i].second - ay;
              if ((f.uv[i].second > v) != (ay > v) && u < ex * (v - ay) / ey + ax) inside = !inside;
              const float len = ex * ex + ey * ey;
              float k = len > 0 ? ((u - ax) * ex + (v - ay) * ey) / len : 0;
              k = (std::min)((std::max)(k, 0.0f), 1.0f);
              const float qx = u - ax - k * ex, qy = v - ay - k * ey;
              nearest = (std::min)(nearest, qx * qx + qy * qy);
            }
            if (inside) nearest = 0;
            if (nearest < best) { best = nearest; face = &f; }
          }
          if (!face) continue;
          zVEC3 p;
          for (int a = 0; a < 3; ++a) p.n[a] = m.first->lightmapOrigin.n[a] + right.n[a] * (u / rr) + up.n[a] * (v / uu);
          const zVEC3 normal = face->poly->polyPlane.normal;  // początek mapy nie musi leżeć na ścianie
          const float off = Dot(Sub(face->poly->vertex[0]->position, p), normal);
          for (int a = 0; a < 3; ++a) p.n[a] += normal.n[a] * off;
          const float k = Weight(p);
          unsigned char* at = pixels.data() + y * pitch + x * bytes;
          float before[3] = {0, 0, 0}, now[3] = {0, 0, 0};
          if (maps.count(face->poly)) {  // na tej teksturze jest stare swiatlo: dokladamy nowe
            if (k <= 0) continue;
            Decode(at, bytes, before);
            auto fresh = newMaps.find(face->poly);
            if (fresh != newMaps.end()) Sample(fresh->second, p, now);
            else FromCorners(face->poly, newCorners[face->poly], p, now);
          } else {  // wielokat dostal mape dopiero teraz: na nowej teksturze dokladamy stare swiatlo z rogow
            if (k >= 1) continue;
            Decode(at, bytes, now);
            FromCorners(face->poly, corners[face->poly], p, before);
            corner = true;
          }
          for (int a = 0; a < 3; ++a) now[a] = before[a] * (1 - k) + now[a] * k;
          Encode(at, bytes, now);
          mine = m.first;
          touched = true;
          ++blendedTexels;
        }
        if (touched) { ++blendedMaps; dirty = true; }
        if (corner) ++fromCorners;
      }
      if (!dirty) continue;
      tex.first->Lock(zTEX_LOCK_WRITE);
      void* buf = nullptr;
      int row = 0;
      if (tex.first->GetTextureBuffer(0, buf, row) && buf && row == pitch) std::memcpy(buf, pixels.data(), pixels.size());
      else ++notWritten;
      tex.first->Unlock();
    }
  }
};

// G-10: kopia mapy świateł poza pudłem (wskaźniki i dane pikseli) na czas przeliczenia.
struct LightmapSnapshot {
  zCPolygon* poly = nullptr;
  zCLightMap* lightmap = nullptr;
  zCTexture* tex = nullptr;
  std::vector<unsigned char> texels;
  unsigned long long hash = 0;
  bool readable = false;
};

void SyncDescribe(std::FILE* out, char kind, zCVob* vob) {
  float px = 0, py = 0, pz = 0;
  vob->GetPositionWorld(px, py, pz);
  zVEC3 r = vob->GetRightVectorWorld(), u = vob->GetUpVectorWorld(), a = vob->GetAtVectorWorld();
  zTBBox3D bb = vob->GetBBox3DLocal();
  std::fprintf(out, "%c\t%.3f\t%.3f\t%.3f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\t%.3f\t%.3f\t%.3f\t%.3f\t%.3f\t%.3f\n",
               kind, px, py, pz, r[0], r[1], r[2], u[0], u[1], u[2], a[0], a[1], a[2],
               bb.mins[0], bb.mins[1], bb.mins[2], bb.maxs[0], bb.maxs[1], bb.maxs[2]);
}

std::string RunVobSync(oCWorld* world) {
  auto fail = [](const char* code, int line) {
    char buf[192];
    std::snprintf(buf, sizeof(buf), "{\"ok\":false,\"command\":\"vob_sync\",\"error\":\"%s\",\"line\":%d,\"applied\":0}", code, line);
    return std::string(buf);
  };
  if (!world) return fail("no_world", 0);
  std::vector<SyncOp> ops;
  {
    std::FILE* in = std::fopen(PluginFolderFile("zenbridge-patch.tsv").c_str(), "rb");
    if (!in) return fail("no_patch_file", 0);
    std::string text;
    char chunk[4096];
    for (size_t n; (n = std::fread(chunk, 1, sizeof(chunk), in)) > 0;) text.append(chunk, n);
    std::fclose(in);
    size_t start = 0;
    while (start < text.size()) {
      size_t end = text.find('\n', start);
      if (end == std::string::npos) end = text.size();
      std::string line = text.substr(start, end - start);
      start = end + 1;
      if (!line.empty() && line.back() == '\r') line.pop_back();
      if (line.empty()) continue;
      SyncOp op;
      op.f = SplitTabs(line);
      op.kind = op.f[0].empty() ? 0 : op.f[0][0];
      const size_t want = op.kind == 'M' ? 18 : op.kind == 'D' || op.kind == 'Q' ? 6 : op.kind == 'V' ? 7 : op.kind == 'A' ? 15 : 0;
      if (want == 0 || op.f.size() != want) return fail("bad_line", static_cast<int>(ops.size()) + 1);
      ops.push_back(op);
    }
  }
  if (ops.empty()) return fail("empty_patch", 0);

  // Faza 1: rozwiazanie celow jednym przejsciem po drzewie.
  std::vector<int> hits(ops.size(), 0);
  std::vector<zCTree<zCVob>*> stack;
  if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
  while (!stack.empty()) {
    zCTree<zCVob>* node = stack.back();
    stack.pop_back();
    for (zCTree<zCVob>* n = node; n; n = n->next) {
      if (n->firstChild) stack.push_back(n->firstChild);
      zCVob* vob = n->data;
      if (!vob) continue;
      float px = 0, py = 0, pz = 0;
      bool havePos = false;
      for (size_t i = 0; i < ops.size(); ++i) {
        SyncOp& op = ops[i];
        if (op.kind == 'A') continue;
        if (!havePos) {
          vob->GetPositionWorld(px, py, pz);
          havePos = true;
        }
        const float dx = px - SyncFloat(op.f[3]), dy = py - SyncFloat(op.f[4]), dz = pz - SyncFloat(op.f[5]);
        if (dx * dx + dy * dy + dz * dz > 1.0f) continue;
        zCClassDef* def = vob->_GetClassDef();
        const char* cls = def ? def->className.ToChar() : nullptr;
        if (!cls || op.f[1] != cls) continue;
        const char* nm = vob->GetObjectName().ToChar();
        if (op.f[2] != (nm ? nm : "")) continue;
        op.target = vob;
        ++hits[i];
      }
    }
  }
  for (size_t i = 0; i < ops.size(); ++i) {
    if (ops[i].kind == 'A') continue;
    if (hits[i] == 0) return fail("target_not_found", static_cast<int>(i) + 1);
    if (hits[i] > 1) return fail("target_ambiguous", static_cast<int>(i) + 1);
    for (size_t k = 0; k < i; ++k)
      if (ops[k].target == ops[i].target && ops[k].target) return fail("target_repeated", static_cast<int>(i) + 1);
  }

  std::FILE* out = std::fopen(PluginFolderFile("zenbridge-patch-result.tsv").c_str(), "wb");
  if (!out) return fail("result_file_failed", 0);
  int applied = 0;
  for (SyncOp& op : ops) {
    switch (op.kind) {
      case 'M': {
        op.target->SetPhysicsEnabled(FALSE);
        op.target->SetTrafoObjToWorld(SyncMatrix(op.f, 6, 15));
        SyncDescribe(out, 'M', op.target);
        break;
      }
      case 'D': {
        SyncDescribe(out, 'D', op.target);
        if (op.target == g_addedVob) g_addedVob = nullptr;
        op.target->RemoveVobFromWorld();
        break;
      }
      case 'V': {
        op.target->showVisual = op.f[6] == "1";
        SyncDescribe(out, 'V', op.target);
        break;
      }
      case 'Q': {
        SyncDescribe(out, 'Q', op.target);
        break;
      }
      case 'A': {
        zCVob* vob = dynamic_cast<zCVob*>(zCVob::_CreateNewInstance());
        if (!vob) {
          std::fclose(out);
          return fail("create_failed", applied + 1);
        }
        vob->SetVobName(zSTRING(op.f[1].c_str()));
        world->AddVob(vob);
        vob->SetPhysicsEnabled(FALSE);
        if (!op.f[2].empty()) {
          vob->SetVisual(zSTRING(op.f[2].c_str()));
          vob->showVisual = TRUE;
        }
        vob->SetTrafoObjToWorld(SyncMatrix(op.f, 3, 12));
        SyncDescribe(out, 'A', vob);
        break;
      }
    }
    ++applied;
  }
  std::fclose(out);
  char buf[160];
  std::snprintf(buf, sizeof(buf), "{\"ok\":true,\"command\":\"vob_sync\",\"applied\":%d,\"file\":\"System\\\\zenbridge-patch-result.tsv\"}", applied);
  return buf;
}

// scan: siatka promieni z kamery (PickScene, jak pick) do System\zenbridge-scan.tsv. Wiersz na probke:
// px py trafienie klasa nazwa x y z (pozycja VOba) punkt(3) normalna(3) odleglosc. Pusta klasa = geometria swiata.
std::string RunScan(oCWorld* world, zCCamera* cam, int cols, int rows) {
  std::FILE* out = std::fopen(PluginFolderFile("zenbridge-scan.tsv").c_str(), "wb");
  if (!out) return "{\"ok\":false,\"command\":\"scan\",\"error\":\"file_open_failed\"}";
  cam->Activate();
  zVEC3 cp;
  cam->GetCamPos(cp);
  int hitsVob = 0, hitsWorld = 0;
  for (int r = 0; r < rows; ++r) {
    for (int c = 0; c < cols; ++c) {
      const int px = cam->vpData.xmin + (2 * c + 1) * cam->vpData.xdim / (2 * cols);
      const int py = cam->vpData.ymin + (2 * r + 1) * cam->vpData.ydim / (2 * rows);
      world->PickScene(*cam, px, py, 1000000.0f);
      const zTTraceRayReport& rep = world->traceRayReport;
      if (!rep.foundHit) {
        std::fprintf(out, "%d\t%d\t0\n", px, py);
        continue;
      }
      std::string cls, name;
      float vx = 0, vy = 0, vz = 0;
      if (rep.foundVob) {
        ++hitsVob;
        zCClassDef* def = rep.foundVob->_GetClassDef();
        if (def && def->className.ToChar()) cls = def->className.ToChar();
        const char* nm = rep.foundVob->GetObjectName().ToChar();
        if (nm) name = nm;
        for (char& ch : name) if (static_cast<unsigned char>(ch) < 0x20) ch = ' ';
        rep.foundVob->GetPositionWorld(vx, vy, vz);
      } else {
        ++hitsWorld;
      }
      const zVEC3& hp = rep.foundIntersection;
      const zVEC3& hn = rep.foundPolyNormal;
      const float dx = hp[0] - cp[0], dy = hp[1] - cp[1], dz = hp[2] - cp[2];
      std::fprintf(out, "%d\t%d\t1\t%s\t%s\t%.3f\t%.3f\t%.3f\t%.2f\t%.2f\t%.2f\t%.4f\t%.4f\t%.4f\t%.2f\n",
                   px, py, cls.c_str(), name.c_str(), vx, vy, vz, hp[0], hp[1], hp[2], hn[0], hn[1], hn[2],
                   std::sqrt(dx * dx + dy * dy + dz * dz));
    }
  }
  std::fclose(out);
  char buf[192];
  std::snprintf(buf, sizeof(buf), "{\"ok\":true,\"command\":\"scan\",\"samples\":%d,\"vob_hits\":%d,\"world_hits\":%d,\"file\":\"System\\\\zenbridge-scan.tsv\"}",
                cols * rows, hitsVob, hitsWorld);
  return buf;
}

constexpr float kTicksPerHour = 250000.0f;  // jednostki oCWorldTimer na godzine doby

// Stan gry do porownania przed zapisem i po wczytaniu: swiat, gracz, liczba VObow i NPC, siatka, godzina.
std::string GameDigest() {
  oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
  int vobs = 0, temporary = 0, npcs = 0;
  float full = 0;
  float x = 0, y = 0, z = 0;
  if (world) {
    std::vector<zCTree<zCVob>*> stack;
    if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
    while (!stack.empty()) {
      zCTree<zCVob>* node = stack.back();
      stack.pop_back();
      for (zCTree<zCVob>* n = node; n; n = n->next) {
        // obiekty tymczasowe (kamera wtyczki, efekty) silnik z zalozenia pomija w zapisie gry
        if (n->data && n->data->dontWriteIntoArchive) ++temporary; else ++vobs;
        if (n->firstChild) stack.push_back(n->firstChild);
      }
    }
    for (zCListSort<oCNpc>* n = world->voblist_npcs; n; n = n->next) npcs += n->data ? 1 : 0;
  }
  if (oCNpc::player) oCNpc::player->GetPositionWorld(x, y, z);
  if (ogame && ogame->GetWorldTimer()) full = ogame->GetWorldTimer()->GetFullTime() / kTicksPerHour;
  std::string name;
  for (char ch : CurrentWorldName()) { if (ch == '\\' || ch == '"') name += '\\'; name += ch; }
  char out[512];
  std::snprintf(out, sizeof(out), "\"world\":\"%.200s\",\"hero\":[%.1f,%.1f,%.1f],\"vobs\":%d,\"temporary_vobs\":%d,\"npcs\":%d,\"polygons\":%d,\"hours\":%.3f", name.c_str(), x, y, z, vobs, temporary, npcs,
                world && world->bspTree.mesh ? world->bspTree.mesh->numPoly : 0, full);
  return out;
}

// Czy w swiecie gry jest punkt WayNet o tej nazwie (sprawdzane przed SpawnNpc, zob. npc_spawn).
static bool NpcWaypointExists(oCGame* game, const char* name) {
  oCWorld* world = game ? dynamic_cast<oCWorld*>(game->GetGameWorld()) : nullptr;
  zCWayNet* wn = world ? world->wayNet : nullptr;
  return wn && wn->GetWaypoint(zSTRING(name)) != nullptr;
}

// G-14: pośrednia intensywność deszczu (rain_hold). Silnik sam ustawia wagę deszczu na 0 albo 1 (włączenie
// i wyłączenie z narastaniem), więc żądaną wagę trzymamy tutaj: przed i po własnym RenderBlit ustawiamy wagę
// efektu cząsteczek (zCOutdoorRainFX::SetEffectWeight). Tylko kopia testowa; scenariusz: scripts/app/scenario_rain_hold.py.
float g_rainHold = -1.0f;  // < 0: wyłączone, silnik działa sam
void ApplyRainHold() {
  if (g_rainHold < 0.0f || !ogame) return;
  oCWorld* world = dynamic_cast<oCWorld*>(ogame->GetGameWorld());
  zCSkyControler_Outdoor* sky = world ? dynamic_cast<zCSkyControler_Outdoor*>(world->skyControlerOutdoor) : nullptr;
  if (!sky || !sky->rainFX.outdoorRainFX) return;
  sky->rainFX.outdoorRainFX->SetEffectWeight(g_rainHold, 0.0f);
  sky->rainFX.outdoorRainFXWeight = g_rainHold;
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
  } else if (cmd.rfind("material_dump ", 0) == 0) {
    int materials = 0, stale = 0, dangling = 0;
    if (DumpMaterials(cmd.substr(14), materials, stale, dangling))
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"material_dump\",\"materials\":%d,\"stale\":%d,\"dangling\":%d}", materials, stale, dangling);
    else
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"material_dump\",\"error\":\"cannot_write_file\"}");
  } else if (cmd.rfind("open ", 0) == 0 || cmd.rfind("open_keep_materials ", 0) == 0) {
    // open_keep_materials: tylko kontrola negatywna testow. Odtwarza stan sprzed poprawki: materialy poziomu zyja
    // dalej (dawniej przez odwolanie z Load3DS) i zachowuja nazwy.
    // Same sequence as SpacerNET_Union SpacerApp::LoadWorld: ChangeDir(DIR_WORLD), then
    // ogame->LoadGame(-2, name). Runs on the engine thread from a hook.
    const std::string name = cmd.substr(cmd.find(' ') + 1);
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
      // LoadGame zwalnia VObe poprzedniego swiata, a nowy swiat moze dostac ten sam adres. Wskazniki na stare VObe
      // musza zniknac przed wczytaniem, inaczej cam_own podpina zwolniony obiekt (c0000005 przy drugim open).
      RetireOwnCamera();
      g_ownCamWorld = nullptr;
      g_addedVob = nullptr;
      g_hiddenVisuals.clear();
      zoptions->ChangeDir(DIR_WORLD);
      AppendLog("zenbridge-native: open ChangeDir(DIR_WORLD) returned");
      zSTRING worldFile(name.c_str());
      const bool keep = cmd.rfind("open ", 0) != 0;
      std::set<zCMaterial*> held;
      zCMesh* heldMesh = keep && ogame->GetWorld() ? ogame->GetWorld()->bspTree.mesh : nullptr;
      for (int i = 0; heldMesh && i < heldMesh->numPoly; ++i) {
        zCPolygon* poly = MeshPolygon(heldMesh, i);
        if (poly && poly->material && held.insert(poly->material).second) poly->material->AddRef();
      }
      const std::size_t forgotten = keep ? 0 : ForgetMaterials();
      oCInfoManager* const infomanBefore = ogame->infoman;
      const std::vector<oCInfo*> infosBefore = CollectInfos();
      AppendLog("zenbridge-native: open LoadGame enter");
      ogame->LoadGame(-2, worldFile);
      AppendLog("zenbridge-native: open LoadGame exit");
      for (zCMaterial* m : held) m->Release();
      ReleaseRetiredCameras();
      const std::size_t infosFreed = ReclaimAfterWorldChange(infomanBefore, infosBefore);
      std::snprintf(logBuf, sizeof(logBuf), "zenbridge-native: open materials forgotten=%zu still_alive=%zu infos_freed=%zu surfaces_released=%zu", forgotten, NamedMaterials(true).size(), infosFreed, g_surfacesReleased);
      AppendLog(logBuf);
      g_inCommand = false;
      const std::string loaded = CurrentWorldName();
      std::string requested;  // nazwa swiata z podkatalogu ma ukosnik wsteczny, ktory w JSON trzeba zabezpieczyc
      for (char ch : name) { if (ch == '\\' || ch == '"') requested += '\\'; requested += ch; }
      wsprintfA(resp, "{\"ok\":true,\"command\":\"open\",\"requested\":\"%s\",\"loaded_world\":\"%s\"}",
                requested.c_str(), loaded.c_str());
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
  } else if (cmd.rfind("vob_add_named ", 0) == 0) {
    // vob_add_named <x> <y> <z> <zrodlo> <nowa_nazwa> : nowy VOb (dodany do swiata, czyli zarejestrowany w biezacym
    // sektorze, jak vob_add_visual) z wizualizacja VOba o nazwie <zrodlo>. Bez fizyki, pozycja w swiecie.
    float x = 0, y = 0, z = 0;
    char srcBuf[256] = {};
    char newBuf[256] = {};
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 14, "%f %f %f %255s %255s", &x, &y, &z, srcBuf, newBuf) != 5) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add_named\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      zCVob* src = FindVobByName(world, srcBuf);
      zCVob* vob = dynamic_cast<zCVob*>(zCVob::_CreateNewInstance());
      if (!src || !vob) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_add_named\",\"error\":\"source_or_create_failed\"}");
      } else {
        vob->SetVobName(newBuf);
        world->AddVob(vob);
        vob->SetPositionWorld(zVEC3(x, y, z));
        zCVisual* visual = src->GetVisual();
        if (visual) vob->SetVisual(visual);
        vob->SetPhysicsEnabled(FALSE);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_add_named\",\"name\":\"%s\",\"visual_set\":%s}",
                      newBuf, (visual && vob->GetVisual() == visual) ? "true" : "false");
      }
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
    } else if (!world_dir_exists()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world_nohero\",\"error\":\"world_dir_unresolved\"}");
    } else if (file_exists_path(world_dir_path() + name)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"save_world_nohero\",\"error\":\"file_exists\",\"file\":\"%s\"}", name.c_str());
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
      SaveWorldChecked(target, zCWorld::zWLD_SAVE_EDITOR_UNCOMPILED, 0, 0);
      if (removedHero) ogame->GetWorld()->AddVob(hero);
      if (removedCam) ogame->GetWorld()->AddVob(camVob);
      if (file_size_path(world_dir_path() + name) <= 0) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"save_world_nohero\",\"error\":\"save_not_written\",\"file\":\"%s\"}", name.c_str());
      } else {
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"save_world_nohero\",\"file\":\"%s\",\"camera_removed\":%s,\"hero_removed\":%s}",
                      name.c_str(), removedCam ? "true" : "false", removedHero ? "true" : "false");
      }
    }
  } else if (cmd.rfind("mesh_compile ", 0) == 0) {
    // mesh_compile <siatka.3DS> <indoor|outdoor> <none|vertex|low|mid|hi> <wynik.ZEN> [swiatla.ZEN]
    // Kolejnosc jak w SpacerNET_Union: LoadMesh (LoadWorld pliku 3DS w trybie EDITOR_UNCOMPILED z DIR_MESHES tworzy
    // zCVobLevelCompo ze zrodlowa geometria poziomu), DoCompileWorld (DisposeStaticWorld + CompileWorld), MergeZen
    // (VOby ze swiatla.ZEN: bez nich nie ma czym oswietlic lightmap), DoCompileLight, SaveWorld
    // EDITOR_COMPILED. Wszystko w jednym poleceniu: miedzy krokami gra nie rysuje swiata bez BSP albo bez oswietlenia.
    char meshBuf[64] = {}, modeBuf[16] = {}, lightBuf[16] = {}, outBuf[64] = {}, vobsBuf[64] = {};
    const int fields = sscanf(cmd.c_str() + 13, "%63s %15s %15s %63s %63s", meshBuf, modeBuf, lightBuf, outBuf, vobsBuf);
    const std::string mesh = meshBuf, mode = modeBuf, light = lightBuf, out = outBuf, vobs = vobsBuf;
    auto badName = [](const std::string& n) {
      return n.empty() || n.find_first_of("\\/:") != std::string::npos || n.find("..") != std::string::npos;
    };
    zCWorld* world = ogame ? ogame->GetWorld() : nullptr;
    const bool modeOk = mode == "indoor" || mode == "outdoor";
    const bool lightOk = light == "none" || light == "vertex" || light == "low" || light == "mid" || light == "hi";
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"mesh_compile\",\"error\":\"no_world\"}");
    } else if (fields < 4 || badName(mesh) || badName(out) || (fields == 5 && badName(vobs)) || !modeOk || !lightOk) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"mesh_compile\",\"error\":\"bad_args\"}");
    } else if (!world_dir_exists()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"mesh_compile\",\"error\":\"world_dir_unresolved\"}");
    } else if (file_exists_path(world_dir_path() + out)) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"mesh_compile\",\"error\":\"file_exists\"}");
    } else {
      g_inCommand = true;
      const DWORD t0 = GetTickCount();
      RetireOwnCamera();
      g_ownCamWorld = nullptr;
      g_addedVob = nullptr;
      oCNpc::SetNpcAIDisabled(TRUE);
      if (oCSpawnManager* sm = ogame->GetSpawnManager()) sm->SetSpawningEnabled(FALSE);
      // Bohater i kamera przezywaja wymiane swiata poza drzewem VObow: oba trzymaja wskazniki na liscie BSP.
      zCVob* hero = oCNpc::player;
      if (hero && hero->GetHomeWorld()) {
        hero->AddRef();
        hero->GetHomeWorld()->RemoveVob(hero);
      } else {
        hero = nullptr;
      }
      zCVob* camVob = ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
      if (camVob && camVob->GetHomeWorld()) {
        camVob->AddRef();
        camVob->GetHomeWorld()->RemoveVob(camVob);
      } else {
        camVob = nullptr;
      }
      // Plik 3DS niesie tylko nazwe materialu i teksture. Wlasciwosci (grupa, kolizja, lightmapy, animacja) bierzemy
      // z materialow o tej samej nazwie w swiecie wczytanym przed kompilacja.
      auto baseName = [](zCMaterial* m) {
        std::string n = m->GetName().ToChar();
        while (n.rfind("S:", 0) == 0 && n.find('_') != std::string::npos) n.erase(0, n.find('_') + 1);
        return n;
      };
      auto polyOf = [](zCMesh* m, int i) { return m->polyList ? m->polyList[i] : m->polyArray + i; };
      std::map<std::string, zCMaterial*> hostMaterials;
      if (world->compiled && world->bspTree.mesh) {
        zCMesh* hostMesh = world->bspTree.mesh;
        std::set<zCMaterial*> seen;
        for (int i = 0; i < hostMesh->numPoly; ++i) {
          zCMaterial* m = polyOf(hostMesh, i)->material;
          if (!m || !seen.insert(m).second) continue;
          if (hostMaterials.emplace(baseName(m), m).second) m->AddRef();
        }
      }
      int materialsKept = 0;
      AppendLog("zenbridge-native: mesh_compile dispose world");
      world->DisposeWorld();
      const std::set<zCMaterial*> materialsBefore = LivingMaterials();
      AppendLog("zenbridge-native: mesh_compile load mesh enter");
      zoptions->ChangeDir(DIR_MESHES);
      zSTRING meshFile(mesh.c_str());
      world->LoadWorld(meshFile, zCWorld::zWLD_LOAD_EDITOR_UNCOMPILED);
      AppendLog("zenbridge-native: mesh_compile load mesh exit");
      if (!hostMaterials.empty() && world->globalVobTree.firstChild) {
        std::set<zCMaterial*> seen;
        for (zCTree<zCVob>* n = world->globalVobTree.firstChild; n; n = n->next) {
          zCVisual* vis = n->data ? n->data->GetVisual() : nullptr;
          zCClassDef* cd = vis ? vis->_GetClassDef() : nullptr;
          const char* cn = cd ? cd->className.ToChar() : nullptr;
          if (!cn || std::strcmp(cn, "zCMesh") != 0) continue;
          zCMesh* sourceMesh = static_cast<zCMesh*>(vis);
          for (int i = 0; i < sourceMesh->numPoly; ++i) {
            zCMaterial* m = polyOf(sourceMesh, i)->material;
            if (!m || !seen.insert(m).second) continue;
            auto found = hostMaterials.find(baseName(m));
            if (found == hostMaterials.end() || found->second == m) continue;
            zSTRING name(m->GetName());
            m->InitThisByMaterial(*found->second);
            m->SetObjectName(name);
            ++materialsKept;
          }
        }
      }
      for (auto& kv : hostMaterials) kv.second->Release();
      // Wlasciwosci podane jawnie (geometry_set_material properties) maja pierwszenstwo przed skopiowanymi.
      int materialsOverridden = 0;
      if (world->globalVobTree.firstChild) {
        std::map<std::string, std::vector<std::string>> overrides;
        std::ifstream file(world_dir_path() + "ZENBRIDGE_MATERIALS.TXT");
        for (std::string line; std::getline(file, line);) {
          const size_t tab = line.find('\t');  // nazwa materialu moze zawierac spacje
          if (tab != std::string::npos) overrides[line.substr(0, tab)].push_back(line.substr(tab + 1));
        }
        std::set<zCMaterial*> seen;
        for (zCTree<zCVob>* node = world->globalVobTree.firstChild; node && !overrides.empty(); node = node->next) {
          zCVisual* vis = node->data ? node->data->GetVisual() : nullptr;
          zCClassDef* cd = vis ? vis->_GetClassDef() : nullptr;
          const char* cn = cd ? cd->className.ToChar() : nullptr;
          if (!cn || std::strcmp(cn, "zCMesh") != 0) continue;
          zCMesh* sourceMesh = static_cast<zCMesh*>(vis);
          for (int i = 0; i < sourceMesh->numPoly; ++i) {
            zCMaterial* m = polyOf(sourceMesh, i)->material;
            if (!m || !seen.insert(m).second) continue;
            auto found = overrides.find(baseName(m));
            if (found == overrides.end()) continue;
            for (const std::string& row : found->second) {
              char field[48] = {};
              float value = 0.0f, second = 0.0f;
              const size_t space = row.find(' ');
              if (space == std::string::npos) continue;
              if (row.compare(0, space, "detail_object") == 0) {  // tekst; pusty usuwa obiekt szczegolow
                m->SetDetailObjectVisual(zSTRING(row.c_str() + space + 1));
                ++materialsOverridden;
                continue;
              }
              const int numbers = sscanf(row.c_str(), "%47s %f %f", field, &value, &second);
              if (numbers < 2) continue;
              const std::string f = field;
              const bool two = numbers == 3;
              const bool on = value != 0.0f;
              if (f == "disable_collision") m->noCollDet = on;
              else if (f == "disable_lightmap") m->dontUseLightmaps = on;
              else if (f == "dont_collapse") m->lodDontCollapse = on;
              else if (f == "force_occluder") m->forceOccluder = on;
              else if (f == "ignore_sun") m->m_bIgnoreSun = on;
              else if (f == "smooth_angle") m->smoothAngle = value;
              else if (f == "remove_texture") { if (on && m->texture) m->RemoveTexture(); }
              else if (f == "texture_anim_fps") m->texAniCtrl.aniFPS = value / 1000.0f;
              else if (f == "group") m->matGroup = static_cast<zTMat_Group>(static_cast<int>(value));
              else if (f == "alpha_func") m->rndAlphaBlendFunc = static_cast<zTRnd_AlphaBlendFunc>(static_cast<int>(value));
              else if (f == "texture_scale" && two) m->SetTexScale(zVEC2(value, second));
              else if (f == "default_mapping" && two) m->default_mapping = zVEC2(value, second);
              else if (f == "texture_anim_map_mode") m->texAniMap = on;
              else if (f == "texture_anim_map_dir" && two) m->SetTexAniMappingDir(zVEC2(value, second));
              else if (f == "environment_mapping") m->m_bEnvironmentalMapping = on;
              else if (f == "environment_mapping_strength") m->m_bEnvironmentalMappingStrength = value;
              else if (f == "detail_object_scale") m->detailTextureScale = value;
              else if (f == "wave_mode") m->m_enuWaveMode = static_cast<zTWaveAniMode>(static_cast<int>(value));
              else if (f == "wave_speed") m->m_enuWaveSpeed = static_cast<zTFFT>(static_cast<int>(value));
              else if (f == "wave_max_amplitude") m->m_fWaveMaxAmplitude = value;
              else if (f == "wave_grid_size") m->m_fWaveGridSize = value;
              else continue;
              ++materialsOverridden;
            }
          }
        }
      }
      LevelCompoScan scan;
      ScanLevelCompos(world, scan);
      for (const auto& row : scan.visualRows) AppendLog(row.c_str());
      if (scan.levelCompos == 0) {
        g_inCommand = false;
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"mesh_compile\",\"error\":\"no_level_geometry\",\"vobs\":%d}", scan.vobs);
      } else {
        const DWORD t1 = GetTickCount();
        AppendLog("zenbridge-native: mesh_compile bsp enter");
        DetachVobsFromBsp(world);
        world->DisposeStaticWorld();
        world->CompileWorld(mode == "outdoor" ? zBSP_MODE_OUTDOOR : zBSP_MODE_INDOOR, 1.0f, FALSE, 0, nullptr);
        AppendLog("zenbridge-native: mesh_compile bsp exit");
        int materialsReleased = 0, materialsUnclear = 0;
        ReleaseCreatorReferences(world, materialsBefore, materialsReleased, materialsUnclear);
        const DWORD t2 = GetTickCount();
        const int nodes = world->bspTree.numNodes, leafs = world->bspTree.numLeafs;
        const int sectors = world->bspTree.sectorList.GetNumInList();
        const int polys = world->bspTree.mesh ? world->bspTree.mesh->numPoly : 0;
        // Swiatla wchodza do swiata dopiero tutaj: AddVob wpisuje je do lisci gotowego BSP, a tam szuka ich kalkulator lightmap.
        if (!vobs.empty()) {
          AppendLog("zenbridge-native: mesh_compile merge vobs enter");
          zoptions->ChangeDir(DIR_WORLD);
          zSTRING vobsFile(vobs.c_str());
          world->MergeVobSubtree(vobsFile, nullptr, zCWorld::zWLD_LOAD_MERGE_ADD);
          AppendLog("zenbridge-native: mesh_compile merge vobs exit");
        }
        if (light != "none") {
          AppendLog("zenbridge-native: mesh_compile light enter");
          if (light != "vertex") world->worldRenderMode = zWLD_RENDER_MODE_LIGHTMAPS;
          zCWorld::zTStaticWorldLightMode lightMode =
              light == "vertex" ? zCWorld::zWLD_LIGHT_VERTLIGHT_ONLY
              : light == "hi" ? zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_HI_QUAL
              : light == "mid" ? zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_MID_QUAL
              : zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_LOW_QUAL;
          world->GenerateStaticWorldLighting(lightMode, nullptr);
          AppendLog("zenbridge-native: mesh_compile light exit");
        }
        const DWORD t3 = GetTickCount();
        // Jak SpacerNET RemoveBadLevelCompoVisual: zapisany swiat nie moze wskazywac pliku 3DS, ktorego gra nie ma.
        {
          std::vector<zCTree<zCVob>*> pending;
          if (world->globalVobTree.firstChild) pending.push_back(world->globalVobTree.firstChild);
          while (!pending.empty()) {
            zCTree<zCVob>* node = pending.back();
            pending.pop_back();
            for (zCTree<zCVob>* n = node; n; n = n->next) {
              if (n->firstChild) pending.push_back(n->firstChild);
              zCClassDef* cd = n->data ? n->data->_GetClassDef() : nullptr;
              const char* cn = cd ? cd->className.ToChar() : nullptr;
              if (cn && std::strcmp(cn, "zCVobLevelCompo") == 0) n->data->SetVisual(static_cast<zCVisual*>(nullptr));
            }
          }
        }
        // Swiat z samej siatki nie ma WayNetu, a LoadGame wywoluje na nim zCWayNet::CorrectHeight.
        if (!world->wayNet) world->wayNet = new zCWayNet(world);
        AppendLog("zenbridge-native: mesh_compile save enter");
        zoptions->ChangeDir(DIR_WORLD);
        zSTRING outFile(out.c_str());
        SaveWorldChecked(outFile, zCWorld::zWLD_SAVE_EDITOR_COMPILED, 0, 1);
        AppendLog("zenbridge-native: mesh_compile save exit");
        // Swiat ma teraz wlasne odwolania; nasze z poczatku polecenia trzeba oddac, inaczej bohater z modelem zostaje po kazdej kompilacji.
        if (hero) { ogame->GetWorld()->AddVob(hero); if (hero->refCtr > 1) hero->Release(); }
        if (camVob) { ogame->GetWorld()->AddVob(camVob); if (camVob->refCtr > 1) camVob->Release(); }
        ogame->CamInit();
        if (ogame->GetCamera() && ogame->GetCamera()->connectedVob) ogame->GetCamera()->connectedVob->SetAI(0);
        g_inCommand = false;
        const long long written = file_size_path(world_dir_path() + out);
        if (written <= 0) {
          wsprintfA(resp, "{\"ok\":false,\"command\":\"mesh_compile\",\"error\":\"save_not_written\"}");
        } else {
          std::snprintf(resp, sizeof(resp),
                        "{\"ok\":true,\"command\":\"mesh_compile\",\"file\":\"%s\",\"bytes\":%lld,\"mode\":\"%s\",\"light\":\"%s\","
                        "\"polygons\":%d,\"bsp_nodes\":%d,\"bsp_leafs\":%d,\"bsp_sectors\":%d,\"materials_kept\":%d,\"materials_overridden\":%d,\"materials_released\":%d,\"materials_unclear\":%d,"
                        "\"seconds_load\":%.1f,\"seconds_bsp\":%.1f,\"seconds_light\":%.1f}",
                        out.c_str(), written, mode.c_str(), light.c_str(), polys, nodes, leafs, sectors, materialsKept, materialsOverridden, materialsReleased, materialsUnclear,
                        (t1 - t0) / 1000.0, (t2 - t1) / 1000.0, (t3 - t2) / 1000.0);
        }
      }
    }
  } else if (cmd.rfind("compile_world", 0) == 0) {
    // compile_world [indoor|outdoor] : zCWorld::CompileWorld with the engine's BSP build, as SpacerNET_Union
    // DoCompileWorld (World.cpp): the static world is disposed first, then the BSP tree and sectors are built
    // from the loaded polygons. Radius and build options as in SpacerNET (value 1.0, no polygon list).
    zCWorld* world = ogame ? ogame->GetWorld() : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"compile_world\",\"error\":\"no_world\"}");
    } else {
      const bool outdoor = cmd.find("outdoor") != std::string::npos;
      int levelCompoCount = 0;
      // As SpacerNET WorldAfterLoad: NPC AI and spawning are off while the static world is rebuilt.
      AppendLog("zenbridge-native: compile_world npc ai off");
      oCNpc::SetNpcAIDisabled(TRUE);
      if (oCSpawnManager* sm = ogame->GetSpawnManager()) sm->SetSpawningEnabled(FALSE);
      // "nohero": the player NPC is taken out of the world during the rebuild (its floor test, zCAIPlayer::CheckFloorSliding,
      // reads BSP leaves that DisposeStaticWorld frees) and put back afterwards, as save_world_nohero does.
      const bool noHero = cmd.find("nohero") != std::string::npos;
      zCVob* heroVob = noHero ? oCNpc::player : nullptr;
      zCWorld* heroHome = heroVob ? heroVob->GetHomeWorld() : nullptr;
      const bool removedHero = (heroVob && heroHome);
      if (removedHero) heroHome->RemoveVob(heroVob);
      // The editor camera (zCAICamera) caches BSP leaves too (CheckUnderWaterFX): it is taken out during the rebuild,
      // as SpacerNET HandleWorldBeforeSave does before a save.
      zCVob* camVobC = ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
      zCWorld* camHomeC = camVobC ? camVobC->GetHomeWorld() : nullptr;
      const bool removedCamC = (camVobC && camHomeC);
      if (removedCamC) camHomeC->RemoveVob(camVobC);
      // Diagnostics: how many level compo vobs (zCVobLevelCompo, the editor source of static geometry) the world sees.
      LevelCompoScan scan;
      ScanLevelCompos(world, scan);
      levelCompoCount = scan.levelCompos;
      std::string levelLog = "zenbridge-native: compile_world vobs=" + std::to_string(scan.vobs) + " levelcompo_count=" + std::to_string(scan.levelCompos) + " compo_classes=" + scan.sample;
      AppendLog(levelLog.c_str());
      for (const auto& row : scan.visualRows) AppendLog(row.c_str());
      for (const auto& kv : scan.classes) {
        std::string row = "zenbridge-native: class " + kv.first + " x" + std::to_string(kv.second);
        AppendLog(row.c_str());
      }
      AppendLog("zenbridge-native: compile_world dispose");
      world->DisposeStaticWorld();
      AppendLog("zenbridge-native: compile_world compile enter");
      world->CompileWorld(outdoor ? zBSP_MODE_OUTDOOR : zBSP_MODE_INDOOR, 1.0f, FALSE, 0, nullptr);
      AppendLog("zenbridge-native: compile_world compile exit");
      // SpacerNET DoCompileWorld is followed by DoCompileLight in the same step, before any frame renders the
      // static world. Rendering a compiled world without the lighting pass crashes the engine, so the light pass
      // runs here too: lightmaps (default), vertex, or none.
      const bool lightNone = cmd.find("none") != std::string::npos;
      const bool lightVertex = !lightNone && cmd.find("vertex") != std::string::npos;
      if (!lightNone) {
        if (!lightVertex) world->worldRenderMode = zWLD_RENDER_MODE_LIGHTMAPS;
        AppendLog("zenbridge-native: compile_world light enter");
        world->GenerateStaticWorldLighting(lightVertex ? zCWorld::zWLD_LIGHT_VERTLIGHT_ONLY : zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_LOW_QUAL, nullptr);
        AppendLog("zenbridge-native: compile_world light exit");
      }
      // "relink": zCWorld::UpdateVobTreeBspDependencies (protected in the header, address 0x00625FE0 in the
      // Addon executable) re-attaches the VOBs of the global tree to the new BSP sectors. Called as a member function.
      const bool relink = cmd.find("relink") != std::string::npos;
      if (relink) {
        AppendLog("zenbridge-native: compile_world relink enter");
        using RelinkFn = void(__thiscall*)(zCWorld*, zCTree<zCVob>*);
        reinterpret_cast<RelinkFn>(0x00625FE0)(world, &world->globalVobTree);
        AppendLog("zenbridge-native: compile_world relink exit");
      }
      // SpacerNET WorldAfterLoad re-initialises the editor camera; the camera caches sector data of the
      // static world that DisposeStaticWorld invalidated.
      if (removedHero) ogame->GetWorld()->AddVob(heroVob);
      if (removedCamC) ogame->GetWorld()->AddVob(camVobC);
      AppendLog("zenbridge-native: compile_world cam init enter");
      ogame->CamInit();
      // As SpacerNET WorldAfterLoad: the editor camera has no AI (zCAICamera), so it does not run CheckUnderWaterFX.
      if (ogame->GetCamera() && ogame->GetCamera()->connectedVob) ogame->GetCamera()->connectedVob->SetAI(0);
      AppendLog("zenbridge-native: compile_world cam init exit");
      // Diagnostics for the empty MeshAndBsp in the compiled save: the BSP tree holds the static mesh (bspTree.mesh).
      const bool bspHasMesh = world->bspTree.mesh != nullptr;
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"compile_world\",\"levelcompo_count\":%d,\"mode\":\"%s\",\"light\":\"%s\",\"relink\":%s,\"hero_removed\":%s,\"camera_removed\":%s,\"compiled\":%d,\"bsp_mesh\":%s,\"bsp_nodes\":%d,\"bsp_leafs\":%d,\"bsp_sectors\":%d}",
                    levelCompoCount, outdoor ? "outdoor" : "indoor", lightNone ? "none" : (lightVertex ? "vertex" : "lightmaps"), relink ? "true" : "false", removedHero ? "true" : "false", removedCamC ? "true" : "false", world->compiled,
                    bspHasMesh ? "true" : "false", world->bspTree.numNodes, world->bspTree.numLeafs, world->bspTree.sectorList.GetNumInList());
    }
  } else if (cmd == "compile_light" || cmd.rfind("compile_light ", 0) == 0) {
    // Tylko "compile_light" i "compile_light <tryb>"; "compile_light_region" ma własną gałąź niżej (G-10: wcześniej
    // prefiks łapał też region i pudło było ignorowane).
    // compile_light : engine static lighting over the whole compiled world (lightmaps, low quality), as
    // SpacerNET_Union DoCompileLight with no light bbox. Needs a compiled world (compile_world first).
    // compile_light [vertex] : "vertex" builds vertex lighting only (no lightmap textures).
    zCWorld* world = ogame ? ogame->GetWorld() : nullptr;
    if (!world || !world->compiled) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"compile_light\",\"error\":\"world_not_compiled\"}");
    } else {
      const bool vertexOnly = cmd.find("vertex") != std::string::npos;
      AppendLog(vertexOnly ? "zenbridge-native: compile_light vertex enter" : "zenbridge-native: compile_light lightmaps enter");
      if (!vertexOnly) world->worldRenderMode = zWLD_RENDER_MODE_LIGHTMAPS;
      AppendLog("zenbridge-native: compile_light before GenerateStaticWorldLighting");
      // Quality of the lightmap pass: "hi" or "mid" (as in the engine's zTStaticWorldLightMode), default low.
      const bool qualHi = cmd.find(" hi") != std::string::npos;
      const bool qualMid = !qualHi && cmd.find(" mid") != std::string::npos;
      zCWorld::zTStaticWorldLightMode lightMode = vertexOnly ? zCWorld::zWLD_LIGHT_VERTLIGHT_ONLY
          : qualHi ? zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_HI_QUAL
          : qualMid ? zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_MID_QUAL
          : zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_LOW_QUAL;
      world->GenerateStaticWorldLighting(lightMode, nullptr);
      AppendLog("zenbridge-native: compile_light after GenerateStaticWorldLighting");
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"compile_light\",\"compiled\":%d,\"vertex_only\":%s}", world->compiled, vertexOnly ? "true" : "false");
    }
  } else if (cmd.rfind("compile_light_region ", 0) == 0) {
    // compile_light_region x0 y0 z0 x1 y1 z1 [hi|mid|low|vertex] : nowe oswietlenie statyczne tylko w pudle.
    // Silnik liczy caly swiat, a poza pudlem wraca poprzedni stan (kolory rogow i mapy swiatel).
    float b[6] = {0, 0, 0, 0, 0, 0};
    zCWorld* regionWorld = ogame ? ogame->GetWorld() : nullptr;
    std::vector<float> numbers;
    {
      std::istringstream tokens(cmd.substr(20));
      std::string tok;
      while (tokens >> tok) {
        char* end = nullptr;
        const float value = std::strtof(tok.c_str(), &end);
        if (end != tok.c_str() && *end == '\0') numbers.push_back(value);
      }
    }
    if (numbers.size() != 6 ||
        !(numbers[0] <= numbers[3] && numbers[1] <= numbers[4] && numbers[2] <= numbers[5])) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"compile_light_region\",\"error\":\"invalid_region\"}");
    } else if (!regionWorld || !regionWorld->compiled) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"compile_light_region\",\"error\":\"world_not_compiled\"}");
    } else {
      for (int i = 0; i < 6; ++i) b[i] = numbers[i];
      const bool vertexOnly = cmd.find("vertex") != std::string::npos;
      LightFeather feather;  // "feather=<szerokość>": pas przejściowy wewnątrz pudła, 0 = ostra granica
      if (const std::size_t at = cmd.find("feather="); at != std::string::npos) feather.width = (std::max)(0.0f, std::strtof(cmd.c_str() + at + 8, nullptr));
      for (int a = 0; a < 3; ++a) { feather.lo[a] = b[a]; feather.hi[a] = b[a + 3]; }
      // Kontrola negatywna diagnostyki G-10: "norestore" pomija przywracanie kolorow, map i rozdzielanie cech, zeby wykazac,
      // ze diagnostyka wykrywa zmiany silnika poza pudlem. Zostawia swiat w stanie uszkodzonym: tylko do odczytu light_dump.
      const bool noRestore = cmd.find("norestore") != std::string::npos;
      if (!vertexOnly) regionWorld->worldRenderMode = zWLD_RENDER_MODE_LIGHTMAPS;
      const bool qualHi = cmd.find(" hi") != std::string::npos;
      const bool qualMid = !qualHi && cmd.find(" mid") != std::string::npos;
      zCWorld::zTStaticWorldLightMode regionMode = vertexOnly ? zCWorld::zWLD_LIGHT_VERTLIGHT_ONLY
          : qualHi ? zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_HI_QUAL
          : qualMid ? zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_MID_QUAL
          : zCWorld::zWLD_LIGHT_VERTLIGHT_LIGHTMAPS_LOW_QUAL;
      // G-10: tryby VERTLIGHT przeliczają oświetlenie wierzchołków całego świata, a pudło nie ogranicza tej części.
      // Dlatego zapamiętujemy kolor wierzchołków (lightStat) wielokątów poza WSKAZANYM pudłem i przywracamy go po
      // przeliczeniu. Cecha wspólna z wielokątem w pudle zostaje przeliczona. Mapy świateł poza pudłem silnik
      // przelicza sam (pudło ogranicza je tylko do świateł o zasięgu w pudle); ich przywracanie wymaga kopii danych tekstur.
      struct KeptCorner { zCPolygon* poly; int corner; zCOLOR color; bool follow = false; };
      // G-10 (2026-12-18): silnik przelicza światło przez całą geometrię i podmienia obiekty map wielokątów poza pudłem.
      // Przed przeliczeniem zapisujemy piksele i wektory UV map poza pudłem (bez zmiany liczników referencji, bo
      // referencja zmienia zachowanie silnika w pudle). Po przeliczeniu zapisujemy je z powrotem do obiektu, który wielokąt
      // aktualnie wskazuje (zawsze żywy). Mapy i tekstury współdzielone z wnętrzem pudła są pomijane.
      struct MapRef { zCPolygon* poly; zCLightMap* original; };
      struct MapData {
        zCLightMap* original = nullptr;
        zCTexture* tex = nullptr;
        bool readable = false;
        const std::vector<unsigned char>* texels = nullptr;  // powierzchnia atlasu z pamieci podrecznej (wspolna dla map)
        zVEC3 origin, up, right;
      };
      // Mapy jednego przeliczenia dziela teksture-atlas (zob. read_texture_surface): kazdy atlas czytamy raz.
      std::map<zCTexture*, std::vector<unsigned char>> atlas_before, atlas_after;
      std::map<zCTexture*, bool> atlas_before_ok, atlas_after_ok;
      auto snapshot = [](std::map<zCTexture*, std::vector<unsigned char>>& cache, std::map<zCTexture*, bool>& ok, zCTexture* tex)
          -> const std::vector<unsigned char>* {
        auto it = cache.find(tex);
        if (it == cache.end()) {
          it = cache.emplace(tex, std::vector<unsigned char>()).first;
          ok[tex] = read_texels(tex, it->second);
        }
        return ok[tex] ? &it->second : nullptr;
      };
      std::vector<KeptCorner> kept;
      std::vector<MapRef> refs;
      std::vector<MapData> data;
      std::map<zCLightMap*, std::size_t> data_index;
      std::size_t candidate_count = 0;
      std::size_t shared_before = 0;
      zCBspTree& tree = regionWorld->bspTree;
      const int total_polys = tree.treePolyList ? tree.numPolys : 0;
      std::vector<zCPolygon*> saved_order;
      if (tree.treePolyList && total_polys > 0) saved_order.assign(tree.treePolyList, tree.treePolyList + total_polys);
      std::vector<zCPolygon*> inside_list, outside_list;
      {
        std::set<zCLightMap*> inside_maps;
        std::vector<KeptCorner> outside;
        for (zCPolygon* poly : saved_order) {
          if (!poly || !poly->vertex || !poly->feature || poly->polyNumVert <= 0) { outside_list.push_back(poly); continue; }
          zVEC3 lo, hi;
          for (int a = 0; a < 3; ++a) { lo.n[a] = 1e30f; hi.n[a] = -1e30f; }
          for (int c = 0; c < poly->polyNumVert; ++c) {
            const zVEC3 v = poly->vertex[c]->position;
            for (int a = 0; a < 3; ++a) {
              if (v.n[a] < lo.n[a]) lo.n[a] = v.n[a];
              if (v.n[a] > hi.n[a]) hi.n[a] = v.n[a];
            }
          }
          const bool in_box = !(hi.n[0] < b[0] || lo.n[0] > b[3] || hi.n[1] < b[1] || lo.n[1] > b[4] || hi.n[2] < b[2] || lo.n[2] > b[5]);
          if (in_box) {
            inside_list.push_back(poly);
            if (poly->lightmap) inside_maps.insert(poly->lightmap);
          } else {
            outside_list.push_back(poly);
            for (int c = 0; c < poly->polyNumVert; ++c) {
              zCVertFeature* feat = poly->feature[c];
              if (feat) outside.push_back({poly, c, feat->lightStat, false});
            }
            if (poly->lightmap) refs.push_back({poly, poly->lightmap});
          }
        }
        candidate_count = outside.size();
        for (const auto& r : refs) {
          if (inside_maps.count(r.original)) { ++shared_before; continue; }
          if (data_index.count(r.original)) continue;
          MapData d;
          d.original = r.original;
          d.tex = r.original->tex;
          d.texels = d.tex ? snapshot(atlas_before, atlas_before_ok, d.tex) : nullptr;
          d.readable = d.texels != nullptr;
          d.origin = r.original->lightmapOrigin;
          d.up = r.original->lightmapUVUp;
          d.right = r.original->lightmapUVRight;
          data_index[r.original] = data.size();
          data.push_back(std::move(d));
        }
        // Rogi poza pudlem: stary kolor zapamietany przed przeliczeniem; rozdzielanie wspolnych cech dzieje sie PO nim
        // (silnik liczy wtedy cechy wspolne dokladnie jak przy pelnym przeliczeniu, wiec wnetrze regionu jest rowne pelnemu).
        for (auto& k : outside) kept.push_back(k);
      }
      // G-10 eksperyment (2026-12-20): silnik przelicza caly swiat jak przy pelnym przeliczeniu (bez przestawiania listy
      // wielokatow); poza pudlem stan przywracany po przeliczeniu (kolory i mapy), wiec wynik poza pudlem nie zmienia sie.
      if (noRestore) feather.width = 0;
      if (feather.width > 0) feather.Remember(inside_list);
      // G-10 diagnostyka (2026-12-19): liczniki referencji map poza pudlem przed i po przeliczeniu. Kazda mapa dostaje
      // dodatkowa referencje, zeby silnik jej nie zwolnil w trakcie; po odczycie jej NIE zwalniamy (pomiar; wyciek celowy do usuniecia).
      std::set<zCLightMap*> diag_maps;
      for (const auto& r : refs) if (r.original) diag_maps.insert(r.original);
      std::vector<std::pair<zCLightMap*, int>> diag_before;
      for (zCLightMap* m : diag_maps) { diag_before.push_back({m, m->refCtr}); m->AddRef(); }
      int lm_objects_before = 0, lm_bytes_before = 0;
      zCObject::GetMemStats(lm_objects_before, lm_bytes_before, zCLightMap::classDef);
      // Ślad w logu: diagnostyka G-10 (P2) dowodzi nim, że między pomiarem regionalnym a ponownym otwarciem nie było pełnej
      // kompilacji (pełne ścieżki logują "compile_light ... enter", "compile_world light enter" albo "mesh_compile light enter").
      AppendLog("zenbridge-native: compile_light_region enter");
      // Bez pudła, dokładnie jak przy pełnym przeliczeniu. Z pudłem silnik zostawiał w regionie część map ze starym albo zastępczym światłem
      // (2026-12-26, OLDWORLD: 10 z 347 map, do 60 poziomów różnicy, przy różnicy 0 między dwoma pełnymi przeliczeniami).
      regionWorld->GenerateStaticWorldLighting(regionMode, nullptr);
      AppendLog("zenbridge-native: compile_light_region exit");
      // G-10 (2026-12-21): rogi na granicy regionu. Silnik laczy cechy tego samego wierzcholka, gdy normalne maja iloczyn
      // skalarny > 0,7 a UV roznia sie najwyzej o 0,03 (S_FeaturesAreEqual, 0x00571B20; kolor nie jest porownywany), i to przy
      // KAZDYM zapisie swiata (ShareFeatures). Cecha ma jeden kolor, wiec rog poza pudlem, rownowazny rogowi w pudle, nie moze
      // zachowac starego koloru niezaleznie od wnetrza: zapis i tak scalilby oba rogi, a zwyciezca bylby przypadkowy (wnetrze
      // dostawalo wtedy stary kolor). Taki rog dostaje wiec kolor wnetrza (wartosc silnika) i nie jest przywracany; wszystkie
      // pozostale rogi poza pudlem wracaja do starego koloru. Wczesniejsze proby (kopie cech z `new`, UnshareFeatures z
      // ShareFeatures, prywatne bloki) albo psuly pamiec silnika przy zapisie, albo byly cofane przez to scalanie.
      std::size_t boundary_followed = 0;
      if (!noRestore) {
        typedef int(__cdecl * FeaturesEqualFn)(const zCVertFeature&, const zCVertFeature&);
        const FeaturesEqualFn featuresEqual = reinterpret_cast<FeaturesEqualFn>(0x00571B20);
        std::map<zCVertex*, std::vector<zCVertFeature*>> inside_at_vertex;
        for (zCPolygon* poly : inside_list) {
          if (!poly || !poly->feature || !poly->vertex) continue;
          for (int c = 0; c < poly->polyNumVert; ++c) if (poly->feature[c] && poly->vertex[c]) inside_at_vertex[poly->vertex[c]].push_back(poly->feature[c]);
        }
        for (auto& k : kept) {
          zCVertFeature* f = k.poly->feature ? k.poly->feature[k.corner] : nullptr;
          zCVertex* v = k.poly->vertex ? k.poly->vertex[k.corner] : nullptr;
          if (!f || !v) continue;
          if (feather.width > 0) break;  // z pasem przejściowym rogi na granicy i tak mają stary kolor po obu stronach
          auto it = inside_at_vertex.find(v);
          if (it == inside_at_vertex.end()) continue;
          for (zCVertFeature* g : it->second) {
            if (g == f || featuresEqual(*f, *g)) {
              f->lightStat = g->lightStat;
              k.follow = true;
              ++boundary_followed;
              break;
            }
          }
        }
        char split[200];
        std::snprintf(split, sizeof(split), "zenbridge-native: boundary_followed corners=%zu", boundary_followed);
        AppendLog(split);
      }
      // G-10 (2026-12-20): mapy utworzone przez silnik w tej operacji (bez oryginalnych map z diag_maps).
      std::set<zCLightMap*> engine_maps;
      for (zCPolygon* poly : saved_order) if (poly && poly->lightmap && !diag_maps.count(poly->lightmap)) engine_maps.insert(poly->lightmap);
      int lm_objects_engine = 0, lm_bytes_engine = 0;
      zCObject::GetMemStats(lm_objects_engine, lm_bytes_engine, zCLightMap::classDef);
      std::size_t diag_engine_released = 0, diag_kept = 0, diag_added = 0;
      for (const auto& pr : diag_before) {
        const int now = pr.first->refCtr;
        if (now == pr.second + 1) ++diag_kept;
        else if (now < pr.second + 1) ++diag_engine_released;
        else ++diag_added;
      }
      std::size_t diag_pointers_changed = 0;
      for (const auto& r : refs) if (r.poly->lightmap != r.original) ++diag_pointers_changed;
      {
        char diag[256];
        std::snprintf(diag, sizeof(diag), "zenbridge-native: lightmap_refs maps=%zu kept=%zu engine_released=%zu added=%zu pointers_changed=%zu",
                      diag_before.size(), diag_kept, diag_engine_released, diag_added, diag_pointers_changed);
        AppendLog(diag);
      }
      if (!saved_order.empty()) {
        tree.numPolys = total_polys;
        std::memcpy(tree.treePolyList, saved_order.data(), sizeof(zCPolygon*) * saved_order.size());
      }
      // Obiekty map i tekstur używane przez wnętrze pudła po przeliczeniu (tych nie wolno nadpisać).
      std::set<zCLightMap*> inside_maps_after;
      std::set<zCTexture*> inside_tex;
      for (zCPolygon* poly : inside_list) {
        if (!poly->lightmap) continue;
        inside_maps_after.insert(poly->lightmap);
        if (poly->lightmap->tex) inside_tex.insert(poly->lightmap->tex);
      }
      // Pomiar i przywrócenie danych map poza pudłem.
      std::size_t changed_corners = 0;
      for (const auto& k : kept) {
        if (k.poly->feature && k.poly->feature[k.corner] && k.poly->feature[k.corner]->lightStat.dword != k.color.dword) ++changed_corners;
      }
      auto same_vec = [](const zVEC3& a, const zVEC3& b2) { return a.n[0] == b2.n[0] && a.n[1] == b2.n[1] && a.n[2] == b2.n[2]; };
      // G-10: przywrocenie oryginalnych map poza pudlem przez wskazniki i liczniki referencji.
      // Pomiar 2026-12-19 (GenerateLightmaps zwalnia mape kazdego wielokata i podmienia ja): 17 z 17 oryginalnych map
      // stracilo referencje, zadna nie zostala dodana. Dla kazdego wielokata, ktorego mapa zostala podmieniona, oddajemy
      // nowa mape (Release) i wracamy do oryginalu z AddRef na ten wielokat. Na koncu zwalniamy wlasna referencje z
      // poczatku przeliczenia. Oryginaly nie zostaja usuniete, bo cala operacja odbywa sie przy ich dodatkowej referencji.
      std::size_t pointer_changes = 0, changed_refs = 0, restored_refs = 0, skipped_shared = 0, unrestorable = 0;
      std::size_t reason_unreadable = 0, reason_no_texture = 0, reason_target_unreadable = 0, reason_size_mismatch = 0;
      std::size_t sample_sizes = 0;
      // G-10 diagnostyka: zgodnosc licznika referencji nowych map z liczba wielokatow, ktore je wskazuja (przed przywroceniem).
      std::map<zCLightMap*, int> diag_targets;
      for (zCPolygon* poly : inside_list) if (poly && poly->lightmap) diag_targets[poly->lightmap]++;
      for (zCPolygon* poly : outside_list) if (poly && poly->lightmap) diag_targets[poly->lightmap]++;
      std::size_t diag_inside_on_original = 0, diag_inside_on_new = 0, diag_inside_null = 0;
      for (zCPolygon* poly : inside_list) {
        if (!poly->lightmap) ++diag_inside_null;
        else if (diag_maps.count(poly->lightmap)) ++diag_inside_on_original;
        else ++diag_inside_on_new;
      }
      {
        char inside_log[200];
        std::snprintf(inside_log, sizeof(inside_log), "zenbridge-native: lightmap_inside on_original=%zu on_new=%zu null=%zu polys=%zu",
                      diag_inside_on_original, diag_inside_on_new, diag_inside_null, inside_list.size());
        AppendLog(inside_log);
      }
      std::size_t diag_match = 0, diag_low = 0, diag_high = 0;
      for (const auto& t : diag_targets) {
        if (t.first->refCtr == t.second) ++diag_match; else if (t.first->refCtr < t.second) ++diag_low; else ++diag_high;
      }
      {
        char diag[256];
        std::snprintf(diag, sizeof(diag), "zenbridge-native: lightmap_targets maps=%zu refs_match=%zu refs_low=%zu refs_high=%zu",
                      diag_targets.size(), diag_match, diag_low, diag_high);
        AppendLog(diag);
      }
      for (const auto& r : refs) {
        if (noRestore) break;
        zCLightMap* target = r.poly->lightmap;
        if (target == r.original) continue;
        if (target) ++pointer_changes;
        r.poly->lightmap = r.original;
        r.original->AddRef();
        ++restored_refs;
      }
      if (feather.width > 0) feather.RestoreOldMaps();
      for (const auto& pr : diag_before) pr.first->Release();
      // G-10 (2026-12-20): zwalnianie map osieroconych. Liczymy prawdziwe wskazania: ile ROZNYCH wielokatow calego swiata
      // wskazuje na mape po przywroceniu (2026-12-24: ten sam wielokat bywa na liscie drzewa kilka razy; silnik zwalnia mape raz
      // na wielokat, wiec licznik liczony z wpisow zostawial 2-3 mapy w pamieci po podmianie swiata). Mapa bez wskazan jest osierocona i zwalniana (licznik 1 -> Release).
      // Pozostale nowe mapy dostaja licznik rowny liczbie wskazan. Oryginalne mapy (diag_maps) nie sa ruszane.
      std::map<zCLightMap*, int> census;
      for (zCPolygon* poly : std::set<zCPolygon*>(saved_order.begin(), saved_order.end())) if (poly && poly->lightmap) census[poly->lightmap]++;
      std::size_t orphan_released = 0, census_fixed = 0;
      for (zCLightMap* m : engine_maps) {
        auto it = census.find(m);
        const int refs = it == census.end() ? 0 : it->second;
        if (refs == 0) { m->refCtr = 1; m->Release(); ++orphan_released; }
        else if (m->refCtr != refs) { m->refCtr = refs; ++census_fixed; }
      }
      // G-10: mapy, ktore nie wchodza do engine_maps, a straciily wszystkie wskazania (np. oryginaly uzywane tylko przez
      // wnetrze regionu, zastapione nowymi). Rejestr zywych map zna kazda; mapa bez wskazan w calym swiecie jest
      // nieosiagalna, wiec zwolnienie jej nie moze zepsuc wielokata. Bez tego kolejne przeliczenia regionu w jednej
      // sesji gubily po 3 mapy (diag_region_memory, 2026-12-20).
      std::size_t stray_released = 0;
      {
        std::vector<zCLightMap*> stray;
        for (zCLightMap* m : g_liveLightmaps) if (census.find(m) == census.end()) stray.push_back(m);
        for (zCLightMap* m : stray) { m->refCtr = 1; m->Release(); ++stray_released; }
      }
      if (stray_released) {
        char stray_log[120];
        std::snprintf(stray_log, sizeof(stray_log), "zenbridge-native: lightmap_stray_released=%zu", stray_released);
        AppendLog(stray_log);
      }
      int lm_objects_after = 0, lm_bytes_after = 0;
      zCObject::GetMemStats(lm_objects_after, lm_bytes_after, zCLightMap::classDef);
      {
        char lmlog[240];
        std::snprintf(lmlog, sizeof(lmlog), "zenbridge-native: lightmap_objects before=%d after_engine=%d after_cleanup=%d engine_maps=%zu orphan_released=%zu census_fixed=%zu",
                      lm_objects_before, lm_objects_engine, lm_objects_after, engine_maps.size(), orphan_released, census_fixed);
        AppendLog(lmlog);
      }
      // Nowe mapy bez wielokata (po przywroceniu) nie sa zwalniane: liczniki referencji silnika bywaja zanizone
      // (pomiar 2026-12-19), wiec zwolnienie moglo by usunac mape nadal uzywana. Pozostaje to znany wyciek do wyjasnienia.
      std::size_t remaining_refs = 0;
      for (const auto& r : refs) {
        auto it = data_index.find(r.original);
        if (it == data_index.end()) continue;
        const MapData& d = data[it->second];
        zCLightMap* target = r.poly->lightmap;
        if (!d.readable || !target || !target->tex || inside_maps_after.count(target) || inside_tex.count(target->tex)) continue;
        const std::vector<unsigned char>* now = snapshot(atlas_after, atlas_after_ok, target->tex);
        const bool same = now && *now == *d.texels && same_vec(target->lightmapOrigin, d.origin) &&
                          same_vec(target->lightmapUVUp, d.up) && same_vec(target->lightmapUVRight, d.right);
        if (!same) ++remaining_refs;
      }
      std::size_t restored = 0;
      for (const auto& k : kept) {
        if (noRestore) break;
        if (k.follow) continue;
        if (k.poly->feature && k.poly->feature[k.corner]) {
          k.poly->feature[k.corner]->lightStat = k.color;
          ++restored;
        }
      }
      if (feather.width > 0 && !noRestore) {
        feather.BlendCorners();
        feather.BlendMaps(saved_order);
        char featherLog[320];
        std::snprintf(featherLog, sizeof(featherLog), "zenbridge-native: light_feather width=%.1f corners=%zu texels=%zu maps=%zu from_corners=%zu lost_maps=%zu old_unreadable=%zu new_unreadable=%zu not_written=%zu",
                      feather.width, feather.blendedCorners, feather.blendedTexels, feather.blendedMaps, feather.fromCorners, feather.lostMaps, feather.oldUnreadable, feather.newUnreadable, feather.notWritten);
        AppendLog(featherLog);
      }
      std::size_t remaining_corners = 0;
      for (const auto& k : kept) {
        if (k.follow) continue;
        if (k.poly->feature && k.poly->feature[k.corner] && k.poly->feature[k.corner]->lightStat.dword != k.color.dword) ++remaining_corners;
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"compile_light_region\",\"compiled\":%d,\"vertex_only\":%s,\"kept_corners\":%zu,\"restored_corners\":%zu,\"remaining_changed_corners\":%zu,\"outside_candidates\":%zu,\"changed_outside_corners\":%zu,\"outside_map_refs\":%zu,\"outside_lightmaps\":%zu,\"changed_outside_lightmaps\":%zu,\"restored_lightmaps\":%zu,\"remaining_changed_lightmaps\":%zu,\"lightmap_pointer_changes\":%zu,\"skipped_shared_refs\":%zu,\"unrestorable_refs\":%zu,\"shared_outside_inside_before\":%zu,\"inside_maps_after\":%zu,\"reason_unreadable\":%zu,\"reason_no_texture\":%zu,\"reason_target_unreadable\":%zu,\"reason_size_mismatch\":%zu,\"sample_target_bytes\":%zu,\"sample_original_bytes\":%zu,\"boundary_followed_corners\":%zu,\"feather\":{\"width\":%.1f,\"corners\":%zu,\"texels\":%zu,\"maps\":%zu,\"from_corners\":%zu,\"lost_maps\":%zu,\"unreadable\":%zu}}",
                    regionWorld->compiled, vertexOnly ? "true" : "false", kept.size(), restored, remaining_corners, candidate_count, changed_corners,
                    refs.size(), data.size(), changed_refs, restored_refs, remaining_refs, pointer_changes, skipped_shared, unrestorable, shared_before, inside_maps_after.size(),
                    reason_unreadable, reason_no_texture, reason_target_unreadable, reason_size_mismatch, sample_sizes >> 20, sample_sizes & 0xFFFFF, boundary_followed, feather.width, feather.blendedCorners, feather.blendedTexels,
                    feather.blendedMaps, feather.fromCorners, feather.lostMaps, feather.oldUnreadable + feather.newUnreadable + feather.notWritten);
    }
  } else if (cmd.rfind("export_bsp_3ds ", 0) == 0) {
    // export_bsp_3ds <name.3DS> : zCWorld::SaveBspTreeMesh3DS writes the static world mesh of the BSP tree as a 3DS file
    // (the reverse of the level compo source that CompileWorld uses). The file goes to the world directory.
    const std::string name = cmd.substr(15);
    zCWorld* world = ogame ? ogame->GetWorld() : nullptr;
    if (!world || name.empty() || name.find_first_of("\\/:") != std::string::npos || name.find("..") != std::string::npos) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"export_bsp_3ds\",\"error\":\"no_world_or_bad_name\"}");
    } else {
      zoptions->ChangeDir(DIR_WORLD);
      // Diagnostics before the call: the exporter walks the compiled BSP mesh (bspTree.mesh) and the cbspTree.
      char diag[256];
      std::snprintf(diag, sizeof diag, "zenbridge-native: export_bsp_3ds state cbsp=%p bspmesh=%p compiled=%d",
                    static_cast<void*>(world->cbspTree), static_cast<void*>(world->bspTree.mesh), world->compiled);
      AppendLog(diag);
      if (world->cbspTree == nullptr) {
        // The engine exporter walks cbspTree, which is empty for a world loaded from a compiled save: calling it crashes.
        AppendLog("zenbridge-native: export_bsp_3ds refused: cbspTree is null");
        wsprintfA(resp, "{\"ok\":false,\"command\":\"export_bsp_3ds\",\"error\":\"cbsp_tree_empty\",\"detail\":\"world loaded from compiled save has no cbspTree; use export_mesh_obj\"}");
      } else {
        AppendLog("zenbridge-native: export_bsp_3ds enter");
        world->SaveBspTreeMesh3DS(zSTRING(name.c_str()));
        AppendLog("zenbridge-native: export_bsp_3ds exit");
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"export_bsp_3ds\",\"file\":\"%s\"}", name.c_str());
      }
    }
  } else if (cmd.rfind("save_world_compiled ", 0) == 0) {
    // save_world_compiled <name.ZEN> : saves the loaded world with compiled BSP and lighting (zWLD_SAVE_EDITOR_COMPILED),
    // the same way as save_world but compiled. The name must be new; the caller checks the result.
    // Form: save_world_compiled <name.ZEN> [a b]; a and b are the two int flags of oCGame::SaveWorld (default 0 1).
    std::string rest = cmd.substr(20);
    int flagA = 0, flagB = 1;
    std::string name = rest;
    const size_t sp = rest.find(' ');
    if (sp != std::string::npos) {
      name = rest.substr(0, sp);
      sscanf(rest.c_str() + sp + 1, "%d %d", &flagA, &flagB);
    }
    if (!ogame || name.empty() || name.find_first_of("\\/:") != std::string::npos || name.find("..") != std::string::npos) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world_compiled\",\"error\":\"bad_name\"}");
    } else if (!world_dir_exists()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world_compiled\",\"error\":\"world_dir_unresolved\"}");
    } else if (file_exists_path(world_dir_path() + name)) {
      // ZB-17: silnik nadpisałby istniejący plik bez ostrzeżenia; odmowa przed jakąkolwiek zmianą świata.
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"save_world_compiled\",\"error\":\"file_exists\",\"file\":\"%s\"}", name.c_str());
    } else {
      zCVob* camVob = ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
      zCWorld* home = camVob ? camVob->GetHomeWorld() : nullptr;
      const bool removedCam = (camVob && home);
      if (removedCam) home->RemoveVob(camVob);
      zoptions->ChangeDir(DIR_WORLD);
      zSTRING target(name.c_str());
      // Arguments as SpacerNET World.cpp (noMesh, binary): 0, 1 writes the binary archive, not ASCII.
      SaveWorldChecked(target, zCWorld::zWLD_SAVE_EDITOR_COMPILED, flagA, flagB);
      if (removedCam) ogame->GetWorld()->AddVob(camVob);
      // ZB-17: "ok" tylko gdy plik istnieje po zapisie i ma bajty.
      const long long written = file_size_path(world_dir_path() + name);
      if (written <= 0) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"save_world_compiled\",\"error\":\"save_not_written\",\"file\":\"%s\"}", name.c_str());
      } else {
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"save_world_compiled\",\"file\":\"%s\",\"bytes\":%lld,\"camera_vob_removed\":%s}",
                      name.c_str(), written, removedCam ? "true" : "false");
      }
    }
  } else if (cmd.rfind("save_world ", 0) == 0) {
    // save_world <name.ZEN> : saves the loaded world as an uncompiled ZEN into the world directory
    // with the engine's oCGame::SaveWorld (zWLD_SAVE_EDITOR_UNCOMPILED), as SpacerNET_Union does
    // (Macros.cpp / World.cpp). The name must be a new file; the caller checks the result.
    const std::string name = cmd.substr(11);
    if (!ogame || name.empty() || name.find_first_of("\\/:") != std::string::npos || name.find("..") != std::string::npos) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world\",\"error\":\"bad_name\"}");
    } else if (!world_dir_exists()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"save_world\",\"error\":\"world_dir_unresolved\"}");
    } else if (file_exists_path(world_dir_path() + name)) {
      // ZB-17: silnik nadpisałby istniejący plik bez ostrzeżenia; odmowa przed jakąkolwiek zmianą świata.
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"save_world\",\"error\":\"file_exists\",\"file\":\"%s\"}", name.c_str());
    } else {
      // As SpacerNET_Union HandleWorldBeforeSave / HandleWorldAfterSave: the camera's connected vob
      // is taken out of the world before saving and put back afterwards.
      zCVob* camVob = ogame->GetCamera() ? ogame->GetCamera()->connectedVob : nullptr;
      zCWorld* home = camVob ? camVob->GetHomeWorld() : nullptr;
      const bool removedCam = (camVob && home);
      if (removedCam) home->RemoveVob(camVob);
      zoptions->ChangeDir(DIR_WORLD);
      zSTRING target(name.c_str());
      SaveWorldChecked(target, zCWorld::zWLD_SAVE_EDITOR_UNCOMPILED, 0, 0);
      if (removedCam) {
        ogame->GetWorld()->AddVob(camVob);
      }
      // ZB-17: "ok" tylko gdy plik istnieje po zapisie i ma bajty.
      const long long written = file_size_path(world_dir_path() + name);
      if (written <= 0) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"save_world\",\"error\":\"save_not_written\",\"file\":\"%s\"}", name.c_str());
      } else {
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"save_world\",\"file\":\"%s\",\"bytes\":%lld,\"camera_vob_removed\":%s}",
                      name.c_str(), written, removedCam ? "true" : "false");
      }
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
  } else if (cmd == "cam_info") {
    // Stan kamery gry: pozycja kamery, wektor patrzenia obiektu kamery, FOV i viewport (zCCamera, bez zmian).
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!cam) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_info\",\"error\":\"no_camera\"}");
    } else {
      zVEC3 cp;
      cam->GetCamPos(cp);
      float fx = 0, fy = 0;
      cam->GetFOV(fx, fy);
      zVEC3 at(0, 0, 1);
      if (cam->connectedVob) at = cam->connectedVob->GetAtVectorWorld();
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"cam_info\",\"pos\":[%.4f,%.4f,%.4f],\"at\":[%.5f,%.5f,%.5f],"
                    "\"fov_x\":%.4f,\"fov_y\":%.4f,\"vp\":{\"xmin\":%d,\"ymin\":%d,\"xdim\":%d,\"ydim\":%d}}",
                    cp[0], cp[1], cp[2], at[0], at[1], at[2], fx, fy,
                    cam->vpData.xmin, cam->vpData.ymin, cam->vpData.xdim, cam->vpData.ydim);
    }
  } else if (cmd == "cam_own") {
    // Tworzy wlasny VOb kamery (uspiony, bez AI, dodany do swiata) i podpina go pod kamere gry.
    // Stary connectedVob gry nie jest usuwany. Bez tego gra nadpisuje pozycje kamery miedzy poleceniami.
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!cam || !world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_own\",\"error\":\"no_camera_or_world\"}");
    } else {
      if (!g_ownCamVob || g_ownCamWorld != world) {
        RetireOwnCamera();
        zCVob* vob = new zCVob;  // odwolanie z new zostaje przy wtyczce (RetireOwnCamera)
        vob->SetVobName("ZB_CAMERA_VOB");
        vob->SetSleeping(TRUE);
        vob->SetAI(nullptr);
        world->AddVob(vob);
        g_ownCamVob = vob;
        g_ownCamWorld = world;
      }
      cam->connectedVob = g_ownCamVob;
      cam->Activate();
      float px = 0, py = 0, pz = 0;
      g_ownCamVob->GetPositionWorld(px, py, pz);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cam_own\",\"pos\":[%.4f,%.4f,%.4f],\"active_is_game\":%s}",
                    px, py, pz, (zCCamera::activeCam == cam) ? "true" : "false");
    }
  } else if (cmd.rfind("cam_pose ", 0) == 0) {
    // cam_pose <nazwa> <azymut> <elewacja> <odleglosc>: kamera wokol srodka bounding boxa VOba, patrzy na srodek.
    // Odpowiedz: blocked (trafienie geometrii przed kamera), free_dist, radius, aim, cam_pos.
    char nameBuf[256] = {0};
    float az = 0, el = 0, dist = 0;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    const int got = (cam && world) ? sscanf(cmd.c_str() + 9, "%255s %f %f %f", nameBuf, &az, &el, &dist) : 0;
    if (!cam || !cam->connectedVob || !world || got < 4 || dist <= 0.0f) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_pose\",\"error\":\"no_camera_world_or_bad_args\"}");
    } else {
      zCVob* target = FindVobByName(world, nameBuf);
      if (!target) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_pose\",\"error\":\"vob_not_found\",\"name\":\"%s\"}", nameBuf);
      } else {
        CamPoseInfo ci;
        ComputeCamPose(world, target, az, el, dist, ci);
        zCVob* cv = cam->connectedVob;
        cv->SetPositionWorld(zVEC3(ci.camX, ci.camY, ci.camZ));
        float dx = ci.cx - ci.camX, dy = ci.cy - ci.camY, dz = ci.cz - ci.camZ;
        const float len = std::sqrt(dx * dx + dy * dy + dz * dz);
        cv->SetHeadingAtWorld(zVEC3(dx / len, dy / len, dz / len));
        cam->Activate();
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cam_pose\",\"name\":\"%s\",\"aim\":[%.3f,%.3f,%.3f],\"radius\":%.1f,\"cam_pos\":[%.3f,%.3f,%.3f],\"distance\":%.1f,\"blocked\":%s,\"free_dist\":%.1f}",
                      nameBuf, ci.cx, ci.cy, ci.cz, ci.radius, ci.camX, ci.camY, ci.camZ, dist, ci.blocked ? "true" : "false", ci.freeDist);
      }
    }
  } else if (cmd.rfind("cam_near ", 0) == 0) {
    // cam_near <nazwa> [odleglosc]: stary wariant (azymut 45, elewacja 19) przez cam_pose.
    char nameBuf[256] = {0};
    float dist = 300.0f;
    const int got = sscanf(cmd.c_str() + 9, "%255s %f", nameBuf, &dist);
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCVob* target = (cam && world && got >= 1) ? FindVobByName(world, nameBuf) : nullptr;
    if (!target || !cam->connectedVob || dist <= 0.0f) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_near\",\"error\":\"vob_not_found_or_bad_args\"}");
    } else {
      CamPoseInfo ci;
      ComputeCamPose(world, target, 45.0f, 19.0f, dist, ci);
      zCVob* cv = cam->connectedVob;
      cv->SetPositionWorld(zVEC3(ci.camX, ci.camY, ci.camZ));
      float dx = ci.cx - ci.camX, dy = ci.cy - ci.camY, dz = ci.cz - ci.camZ;
      const float len = std::sqrt(dx * dx + dy * dy + dz * dz);
      cv->SetHeadingAtWorld(zVEC3(dx / len, dy / len, dz / len));
      cam->Activate();
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cam_near\",\"name\":\"%s\",\"blocked\":%s,\"free_dist\":%.1f,\"distance\":%.1f,\"cam_pos\":[%.3f,%.3f,%.3f]}",
                    nameBuf, ci.blocked ? "true" : "false", ci.freeDist, dist, ci.camX, ci.camY, ci.camZ);
    }
  } else if (cmd.rfind("cam_look ", 0) == 0) {
    // cam_look px py pz tx ty tz: ustawia obiekt kamery w punkcie (p) i kieruje wektor patrzenia na cel (t).
    float px = 0, py = 0, pz = 0, tx = 0, ty = 0, tz = 0;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!cam || !cam->connectedVob || sscanf(cmd.c_str() + 9, "%f %f %f %f %f %f", &px, &py, &pz, &tx, &ty, &tz) != 6) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_look\",\"error\":\"no_camera_vob_or_bad_args\"}");
    } else {
      float dx = tx - px, dy = ty - py, dz = tz - pz;
      const float len = std::sqrt(dx * dx + dy * dy + dz * dz);
      if (len < 1e-6f) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"cam_look\",\"error\":\"target_equals_position\"}");
      } else {
        zCVob* cv = cam->connectedVob;
        cv->SetPositionWorld(zVEC3(px, py, pz));
        cv->SetHeadingAtWorld(zVEC3(dx / len, dy / len, dz / len));
        cam->Activate();
        zVEC3 at = cv->GetAtVectorWorld();
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cam_look\",\"at\":[%.5f,%.5f,%.5f]}", at[0], at[1], at[2]);
      }
    }
  } else if (cmd.rfind("project ", 0) == 0) {
    // project x y z [vob]: rzut punktu swiata na ekran (zCCamera::Project) i glebokosc wzgledem kierunku kamery.
    // Opcjonalna nazwa VOba: trafienie w ten VOb nie liczy sie jako zaslanianie (punkt lezy na jego powierzchni).
    float x = 0, y = 0, z = 0;
    char ignoreBuf[256] = {0};
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    const int projN = cam ? sscanf(cmd.c_str() + 8, "%f %f %f %255s", &x, &y, &z, ignoreBuf) : 0;
    const std::string ignoreName = (projN == 4) ? std::string(ignoreBuf) : std::string();
    if (!cam || projN < 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"project\",\"error\":\"no_camera_or_bad_args\"}");
    } else {
      // Jak helper GetProjection z z3d.h: punkt swiata -> przestrzen kamery (camMatrix), dopiero potem Project.
      // Project przyjmuje punkt w przestrzeni kamery, a nie w swiecie.
      cam->Activate();
      zVEC3 p(x, y, z);
      zVEC3 vec = cam->camMatrix * p;
      float sx = 0, sy = 0;
      if (vec[2] > 0) cam->Project(&vec, sx, sy);
      const float depth = vec[2];
      const bool inView = depth > 0 && sx >= cam->vpData.xmin && sx < cam->vpData.xmin + cam->vpData.xdim &&
                          sy >= cam->vpData.ymin && sy < cam->vpData.ymin + cam->vpData.ydim;
      // A3: zasloniecie punktu = promien kamera -> punkt (z zapasem 10%) trafia geometrie lub VOb blizej niz punkt.
      // visible: true / false / null (punkt poza przodem kamery). occluder: nazwa zaslaniajacego VOba lub "geometry".
      const char* visText = "null";
      std::string occluder;
      char hitText[96] = "null";
      oCWorld* pworld = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
      if (depth > 0 && pworld) {
        zVEC3 camPos;
        cam->GetCamPos(camPos);
        const zVEC3 toPt(x - camPos[0], y - camPos[1], z - camPos[2]);
        const float ptDist = std::sqrt(toPt[0] * toPt[0] + toPt[1] * toPt[1] + toPt[2] * toPt[2]);
        // Flaga 0 (jak w preview): tylko VOoby. Flaga 164 (statyczne poligony) trafia w geometrie kolizji, ktorej nie
        // widac na obrazie (zob. CHANGELOG 2026-12-14, A3), wiec nie jest uzywana do widocznosci.
        pworld->TraceRayNearestHit(camPos, zVEC3(toPt[0] * 1.1f, toPt[1] * 1.1f, toPt[2] * 1.1f),
                                   static_cast<zCArray<zCVob*> const*>(nullptr), 0);
        const zTTraceRayReport& prep = pworld->traceRayReport;
        visText = "true";
        const char* hitName = prep.foundVob ? prep.foundVob->GetObjectName().ToChar() : nullptr;
        const bool self = !ignoreName.empty() && hitName && ignoreName == hitName;
        if (prep.foundHit && !self) {
          const zVEC3& hp = prep.foundIntersection;
          const float hd = std::sqrt((hp[0] - camPos[0]) * (hp[0] - camPos[0]) + (hp[1] - camPos[1]) * (hp[1] - camPos[1]) +
                                     (hp[2] - camPos[2]) * (hp[2] - camPos[2]));
          if (hd < ptDist - 2.0f) {
            visText = "false";
            const char* pon = prep.foundVob ? prep.foundVob->GetObjectName().ToChar() : nullptr;
            occluder = (prep.foundVob && pon && *pon) ? pon : "geometry";
            std::snprintf(hitText, sizeof(hitText), "[%.2f,%.2f,%.2f]", hp[0], hp[1], hp[2]);
          }
        }
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"project\",\"screen\":[%.3f,%.3f],\"depth\":%.4f,\"in_view\":%s,\"visible\":%s,\"occluder\":\"%s\",\"hit\":%s}",
                    sx, sy, depth, inView ? "true" : "false", visText, occluder.c_str(), hitText);
    }
  } else if (cmd.rfind("pick ", 0) == 0) {
    // pick px py maxdist: wybor sceny pod pikselem (zCWorld::PickScene: VOby z wizualizacja i geometria).
    int px = 0, py = 0;
    float maxd = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!world || !cam || sscanf(cmd.c_str() + 5, "%d %d %f", &px, &py, &maxd) != 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"pick\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      world->PickScene(*cam, px, py, maxd);
      zVEC3 cp;
      cam->GetCamPos(cp);
      std::string body = HitReportJson(world, cp);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"pick\",\"pixel\":[%d,%d],%s}", px, py, body.c_str());
    }
  } else if (cmd.rfind("raycast ", 0) == 0) {
    // raycast ox oy oz dx dy dz flags: promien origin -> origin+dir (zCWorld::TraceRayNearestHit, bez listy ignorowanych).
    // Dlugosc wektora dir jest zasiegiem promienia, dlatego dir nie jest normalizowany.
    float ox = 0, oy = 0, oz = 0, dx = 0, dy = 0, dz = 0;
    int flags = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 8, "%f %f %f %f %f %f %d", &ox, &oy, &oz, &dx, &dy, &dz, &flags) != 7) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"raycast\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      const float len = std::sqrt(dx * dx + dy * dy + dz * dz);
      if (len < 1e-9f) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"raycast\",\"error\":\"zero_direction\"}");
      } else {
        zVEC3 origin(ox, oy, oz);
        world->TraceRayNearestHit(origin, zVEC3(dx, dy, dz), static_cast<zCArray<zCVob*> const*>(nullptr), flags);
        std::string body = HitReportJson(world, origin);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"raycast\",%s}", body.c_str());
      }
    }
  } else if (cmd.rfind("pick_grid ", 0) == 0) {
    // pick_grid cols rows maxdist: siatka pikseli po viewporcie; zlicza, ile razy trafiono kazdy VOb (identyfikacja widocznych).
    int cols = 0, rows = 0;
    float maxd = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!world || !cam || sscanf(cmd.c_str() + 10, "%d %d %f", &cols, &rows, &maxd) != 3 || cols < 1 || rows < 1 || cols * rows > 65536) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"pick_grid\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      std::map<std::string, int> counts;
      int empty = 0;
      for (int r = 0; r < rows; ++r) {
        for (int c = 0; c < cols; ++c) {
          const int px = cam->vpData.xmin + (2 * c + 1) * cam->vpData.xdim / (2 * cols);
          const int py = cam->vpData.ymin + (2 * r + 1) * cam->vpData.ydim / (2 * rows);
          world->PickScene(*cam, px, py, maxd);
          if (world->traceRayReport.foundVob) {
            const char* nm = world->traceRayReport.foundVob->GetObjectName().ToChar();
            counts[nm ? nm : ""] += 1;
          } else {
            empty += 1;
          }
        }
      }
      std::string list;
      for (auto const& kv : counts) {
        char item[256];
        std::snprintf(item, sizeof(item), "%s{\"vob\":\"%s\",\"hits\":%d}", list.empty() ? "" : ",", kv.first.c_str(), kv.second);
        list += item;
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"pick_grid\",\"samples\":%d,\"empty\":%d,\"vobs\":[%s]}",
                    cols * rows, empty, list.c_str());
    }
  } else if (cmd.rfind("vob_place ", 0) == 0) {
    // vob_place <nazwa> x y z : ustawia pozycje swiata VOba wskazanego nazwa (do testow widocznosci).
    char nameBuf[256] = {};
    float x = 0, y = 0, z = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 10, "%255s %f %f %f", nameBuf, &x, &y, &z) != 4) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_place\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      zCVob* vob = FindVobByName(world, nameBuf);
      if (!vob) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_place\",\"error\":\"vob_not_found\"}");
      } else {
        vob->SetPhysicsEnabled(FALSE);  // bez fizyki VOb nie opada w trakcie testu (grawitacja zmieniala pozycje)
        vob->SetPositionWorld(zVEC3(x, y, z));
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_place\",\"name\":\"%s\"}", nameBuf);
      }
    }
  } else if (cmd.rfind("vob_bbox ", 0) == 0) {
    // vob_bbox <name>: lokalny bounding box VOba (GetBBox3DLocal) i jego osiem naroznikow w swiecie.
    const std::string want = cmd.substr(9);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCVob* vob = world ? FindVobByName(world, want) : nullptr;
    if (!vob) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_bbox\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      zTBBox3D bb = vob->GetBBox3DLocal();
      zVEC3 origin;
      vob->GetPositionWorld(origin[0], origin[1], origin[2]);
      zVEC3 rx = vob->GetRightVectorWorld(), ry = vob->GetUpVectorWorld(), rz = vob->GetAtVectorWorld();
      std::string corners;
      for (int i = 0; i < 8; ++i) {
        const float lx = (i & 1) ? bb.maxs[0] : bb.mins[0];
        const float ly = (i & 2) ? bb.maxs[1] : bb.mins[1];
        const float lz = (i & 4) ? bb.maxs[2] : bb.mins[2];
        char item[160];
        std::snprintf(item, sizeof(item), "%s[%.4f,%.4f,%.4f]", i ? "," : "",
                      origin[0] + rx[0] * lx + ry[0] * ly + rz[0] * lz,
                      origin[1] + rx[1] * lx + ry[1] * ly + rz[1] * lz,
                      origin[2] + rx[2] * lx + ry[2] * ly + rz[2] * lz);
        corners += item;
      }
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"vob_bbox\",\"found\":true,\"name\":\"%s\",\"pos\":[%.4f,%.4f,%.4f],"
                    "\"local_mins\":[%.4f,%.4f,%.4f],\"local_maxs\":[%.4f,%.4f,%.4f],\"corners_world\":[%s]}",
                    want.c_str(), origin[0], origin[1], origin[2], bb.mins[0], bb.mins[1], bb.mins[2],
                    bb.maxs[0], bb.maxs[1], bb.maxs[2], corners.c_str());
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
  } else if (cmd.rfind("mover_state ", 0) == 0) {
    // mover_state <name>: read-only. Runtime state of a zCMover as the engine holds it (moverState, keyframes).
    const std::string want = cmd.substr(12);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCMover* mov = world ? dynamic_cast<zCMover*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"mover_state\",\"error\":\"no_world\"}");
    } else if (!mov) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"mover_state\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      // position: where the object really is. The keyframe numbers alone run on even when a collision holds the mover in place.
      const zVEC3 at = mov->GetPositionWorld();
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"mover_state\",\"found\":true,\"name\":\"%s\",\"state\":%d,"
                    "\"act_keyframe\":%d,\"next_keyframe\":%d,\"act_keyframe_f\":%.4f,\"keyframes\":%d,"
                    "\"move_speed\":%.4f,\"position\":[%.1f,%.1f,%.1f],\"locked\":%d,\"num_trigger_events\":%d}",
                    want.c_str(), static_cast<int>(mov->moverState), mov->actKeyframe, mov->nextKeyframe,
                    mov->actKeyframeF, mov->keyframeList.GetNumInList(), mov->moveSpeed, at[0], at[1], at[2],
                    mov->moverLocked ? 1 : 0, mov->numTriggerEvents);
    }
  } else if (cmd.rfind("mover_trigger ", 0) == 0) {
    // mover_trigger <name>: calls the mover's own OnTrigger (what a trigger chain does). Test copy only.
    const std::string want = cmd.substr(14);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCMover* mov = world ? dynamic_cast<zCMover*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"mover_trigger\",\"error\":\"no_world\"}");
    } else if (!mov) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"mover_trigger\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      const int before = static_cast<int>(mov->moverState);
      mov->OnTrigger(nullptr, nullptr);
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"mover_trigger\",\"found\":true,\"name\":\"%s\",\"state_before\":%d,\"state_after\":%d}",
                    want.c_str(), before, static_cast<int>(mov->moverState));
    }
  } else if (cmd.rfind("trigger_state ", 0) == 0) {
    // trigger_state <name>: read-only. zCTrigger runtime counters and its target (engine fields).
    const std::string want = cmd.substr(14);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCTrigger* trg = world ? dynamic_cast<zCTrigger*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"trigger_state\",\"error\":\"no_world\"}");
    } else if (!trg) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"trigger_state\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      const char* tg = trg->triggerTarget.ToChar();
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"trigger_state\",\"found\":true,\"name\":\"%s\",\"target\":\"%s\","
                    "\"num_can_be_activated\":%d,\"count_can_be_activated\":%d,\"next_time_triggerable\":%.4f,"
                    "\"retrigger_wait_sec\":%.4f,\"fire_delay_sec\":%.4f}",
                    want.c_str(), tg ? tg : "", static_cast<int>(trg->numCanBeActivated),
                    static_cast<int>(trg->countCanBeActivated), trg->nextTimeTriggerable,
                    trg->retriggerWaitSec, trg->fireDelaySec);
    }
  } else if (cmd.rfind("trigger_fire ", 0) == 0) {
    // trigger_fire <name>: calls the trigger's own OnTrigger (engine then fires its target). Test copy only.
    const std::string want = cmd.substr(13);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCTrigger* trg = world ? dynamic_cast<zCTrigger*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"trigger_fire\",\"error\":\"no_world\"}");
    } else if (!trg) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"trigger_fire\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      const int before = static_cast<int>(trg->countCanBeActivated);
      trg->OnTrigger(nullptr, nullptr);
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"trigger_fire\",\"found\":true,\"name\":\"%s\",\"count_before\":%d,\"count_after\":%d}",
                    want.c_str(), before, static_cast<int>(trg->countCanBeActivated));
    }
  } else if (cmd.rfind("sound_state ", 0) == 0) {
    // sound_state <name>: read-only. Runtime state of a zCVobSound as the engine holds it
    // (soundIsRunning is the engine's own flag; sound_name/radius/volume are the archived values).
    const std::string want = cmd.substr(12);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCVobSound* snd = world ? dynamic_cast<zCVobSound*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"sound_state\",\"error\":\"no_world\"}");
    } else if (!snd) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"sound_state\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"sound_state\",\"found\":true,\"name\":\"%s\",\"sound_name\":\"%s\","
                    "\"radius\":%.2f,\"volume\":%.4f,\"start_on\":%d,\"is_running\":%d,\"ambient3d\":%d,\"obstruction\":%d}",
                    want.c_str(), snd->soundName.ToChar(), snd->soundRadius, snd->soundVolume,
                    static_cast<int>(snd->soundStartOn), static_cast<int>(snd->soundIsRunning),
                    static_cast<int>(snd->soundIsAmbient3D), static_cast<int>(snd->soundHasObstruction));
    }
  } else if (cmd.rfind("vob_archive ", 0) == 0) {
    // vob_archive <name>: read-only. Writes the VOb through the engine's own archiver (zCArchiverGeneric,
    // ASCII props mode) into a buffer and saves the text to System\zenbridge-vob-archive.txt.
    // Returns the byte count; the property values come from the engine's archive, not from manual offsets.
    const std::string want = cmd.substr(12);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCVob* vob = world ? FindVobByName(world, want) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_archive\",\"error\":\"no_world\"}");
    } else if (!vob) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_archive\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      AppendLog("zenbridge-native: vob_archive step 1 (before buffer)");
      zCBuffer* buf = new zCBuffer(static_cast<unsigned long>(262144));
      AppendLog("zenbridge-native: vob_archive step 2 (buffer ok)");
      zCArchiverGeneric* arc = new zCArchiverGeneric();
      AppendLog("zenbridge-native: vob_archive step 3 (archiver ok)");
      arc->OpenWriteBuffer(buf, zARC_MODE_ASCII_PROPS, 0, 0, 0);
      AppendLog("zenbridge-native: vob_archive step 4 (open ok)");
      arc->WriteObject(vob);
      AppendLog("zenbridge-native: vob_archive step 5 (write ok)");
      arc->Close();
      AppendLog("zenbridge-native: vob_archive step 6 (close ok)");
      const unsigned long len = buf->size_byte ? buf->size_byte : buf->pos_byte;
      const unsigned char* data = buf->buffer;
      const char* outName = "zenbridge-vob-archive.txt";
      if (FILE* f = std::fopen(outName, "wb")) {
        if (data && len) std::fwrite(data, 1, len, f);
        std::fclose(f);
      }
      AppendLog("zenbridge-native: vob_archive step 7 (file written)");
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"vob_archive\",\"found\":true,\"name\":\"%s\",\"bytes\":%lu,\"file\":\"%s\"}",
                    want.c_str(), len, outName);
      // arc i buf celowo nie sa zwalniane: destruktor archiwizatora po Close() zglaszal blad w sesji testowej.
      // Wyciek kilkuset KB na wywolanie jest akceptowany wylacznie w kopii testowej.
    }
  } else if (cmd == "hero_pos" || cmd.rfind("hero_move ", 0) == 0) {
    // hero_pos: read-only. hero_move <x> <y> <z>: sets the player NPC position (test copy only).
    zCVob* hero = oCNpc::player;
    if (!hero) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"%s\",\"error\":\"no_hero\"}", cmd == "hero_pos" ? "hero_pos" : "hero_move");
    } else if (cmd == "hero_pos") {
      float px = 0, py = 0, pz = 0;
      hero->GetPositionWorld(px, py, pz);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"hero_pos\",\"pos\":[%.3f,%.3f,%.3f]}", px, py, pz);
    } else {
      float tx = 0, ty = 0, tz = 0;
      if (std::sscanf(cmd.c_str() + 10, "%f %f %f", &tx, &ty, &tz) < 3) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"hero_move\",\"error\":\"bad_args\"}");
      } else {
        hero->SetPositionWorld(zVEC3(tx, ty, tz));
        float px = 0, py = 0, pz = 0;
        hero->GetPositionWorld(px, py, pz);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"hero_move\",\"pos\":[%.3f,%.3f,%.3f]}", px, py, pz);
      }
    }
  } else if (cmd.rfind("hero_teleport ", 0) == 0) {
    // hero_teleport <x> <y> <z>: przesuniecie gracza przez oCNpc::ResetPos (teleport silnika, nie SetPositionWorld).
    oCNpc* heroNpc = oCNpc::player;
    float tx = 0, ty = 0, tz = 0;
    if (!heroNpc) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"hero_teleport\",\"error\":\"no_hero\"}");
    } else if (std::sscanf(cmd.c_str() + 14, "%f %f %f", &tx, &ty, &tz) != 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"hero_teleport\",\"error\":\"bad_args\"}");
    } else {
      zVEC3 target(tx, ty, tz);
      heroNpc->GetEM(FALSE)->Clear();  // zalegly marsz ciagnalby przeniesiona postac do starego celu
      heroNpc->ResetPos(target);
      float px = 0, py = 0, pz = 0;
      heroNpc->GetPositionWorld(px, py, pz);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"hero_teleport\",\"pos\":[%.3f,%.3f,%.3f]}", px, py, pz);
    }
  } else if (cmd.rfind("hero_walk ", 0) == 0) {
    // hero_walk <x> <y> <z>: gracz dostaje silnikowy rozkaz EV_GOTOPOS (chodzenie z kolizjami swiata). Polecenie tylko
    // go zleca; postep czyta sie przez hero_pos.
    oCNpc* heroNpc = oCNpc::player;
    float tx = 0, ty = 0, tz = 0;
    if (!heroNpc) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"hero_walk\",\"error\":\"no_hero\"}");
    } else if (std::sscanf(cmd.c_str() + 10, "%f %f %f", &tx, &ty, &tz) != 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"hero_walk\",\"error\":\"bad_args\"}");
    } else {
      oCNpc::SetNpcAIDisabled(FALSE);
      heroNpc->SetSleeping(FALSE);
      zCEventManager* em = heroNpc->GetEM(FALSE);
      em->Clear();
      // "turn" na koncu: postac od razu zwraca sie do celu. Bez tego biegnie juz podczas obrotu i zatacza luk ok. 1,5 m, wiec w
      // ciasnym pokoju wpada na sciany. Komunikaty EV_TURNTOPOS i EV_SETWALKMODE w tej kolejce zatrzymywaly postac (WorldBuilder, E5).
      if (cmd.size() > 5 && cmd.compare(cmd.size() - 5, 5, " turn") == 0) {
        heroNpc->SetHeadingYWorld(zVEC3(tx, ty, tz));
      }
      em->OnMessage(new oCMsgMovement(oCMsgMovement::EV_GOTOPOS, zVEC3(tx, ty, tz)), heroNpc);
      float px = 0, py = 0, pz = 0;
      heroNpc->GetPositionWorld(px, py, pz);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"hero_walk\",\"pos\":[%.3f,%.3f,%.3f]}", px, py, pz);
    }
  } else if (cmd.rfind("hero_press ", 0) == 0) {
    std::snprintf(resp, sizeof(resp), "%s", HeroPress(cmd.substr(11)).c_str());
  } else if (cmd.rfind("hero_talent ", 0) == 0) {
    // hero_talent <numer> <poziom>: umiejetnosc postaci w dzialajacej grze, np. 5 1 = otwieranie zamkow. Tylko do prob; swiat i zapis bez zmian.
    int number = 0, level = 0;
    if (!oCNpc::player || std::sscanf(cmd.c_str() + 12, "%d %d", &number, &level) != 2 || number < 1 || number > 21 || level < 0 || level > 3) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"hero_talent\",\"error\":\"no_hero_or_bad_args\"}");
    } else {
      oCNpc::player->SetTalentSkill(number, level);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"hero_talent\",\"talent\":%d,\"level\":%d,\"has\":%s}", number, level, oCNpc::player->HasTalent(number, 1) ? "true" : "false");
    }
  } else if (cmd == "hero_state" || cmd.rfind("mob_spots ", 0) == 0 || cmd.rfind("hero_use ", 0) == 0 || cmd.rfind("hero_take ", 0) == 0) {
    std::snprintf(resp, sizeof(resp), "%s", HeroAction(cmd).c_str());
  } else if (cmd.rfind("game_save ", 0) == 0 || cmd.rfind("game_load ", 0) == 0) {
    // game_save <slot> / game_load <slot>: zapis i wczytanie gry funkcjami silnika (oCGame::WriteSavegame, LoadSavegame), tak jak robi to menu gry.
    // Odpowiedz opisuje stan po operacji. Po wczytaniu VOby sa nowe, wiec program uznaje podglad za nieaktualny.
    const bool save = cmd.rfind("game_save ", 0) == 0;
    int slot = 0;
    if (!ogame || !ogame->GetGameWorld() || !oCNpc::player || std::sscanf(cmd.c_str() + 10, "%d", &slot) != 1 || slot < 1 || slot > 20) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"game_%s\",\"error\":\"no_game_or_bad_slot\"}", save ? "save" : "load");
    } else {
      g_inCommand = true;
      if (save) {
        AppendLog("zenbridge-native: WriteSavegame enter");
        ogame->WriteSavegame(slot, TRUE);
        AppendLog("zenbridge-native: WriteSavegame exit");
      } else {
        RetireOwnCamera();
        g_ownCamWorld = nullptr;
        g_addedVob = nullptr;
        g_hiddenVisuals.clear();
        AppendLog("zenbridge-native: LoadSavegame enter");
        ogame->LoadSavegame(slot, TRUE);
        AppendLog("zenbridge-native: LoadSavegame exit");
        ReleaseRetiredCameras();
      }
      g_inCommand = false;
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"game_%s\",\"slot\":%d,%s}", save ? "save" : "load", slot, GameDigest().c_str());
    }
  } else if (cmd == "npc_list") {
    // npc_list: tylko odczyt. Do 16 NPC (bez gracza) najblizszych graczowi: instancja, pozycja, stan AI, zycie.
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || !oCNpc::player) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"npc_list\",\"error\":\"no_world_or_hero\"}");
    } else {
      float hx = 0, hy = 0, hz = 0;
      oCNpc::player->GetPositionWorld(hx, hy, hz);
      std::vector<std::pair<float, oCNpc*>> found;
      for (zCListSort<oCNpc>* n = world->voblist_npcs; n; n = n->next) {
        if (!n->data || n->data == oCNpc::player) continue;
        float x = 0, y = 0, z = 0;
        n->data->GetPositionWorld(x, y, z);
        found.push_back({(x - hx) * (x - hx) + (y - hy) * (y - hy) + (z - hz) * (z - hz), n->data});
      }
      std::sort(found.begin(), found.end(), [](auto const& a, auto const& b) { return a.first < b.first; });
      std::string list;
      for (std::size_t i = 0; i < found.size() && i < 16; ++i) {
        oCNpc* npc = found[i].second;
        float x = 0, y = 0, z = 0;
        npc->GetPositionWorld(x, y, z);
        zSTRING instance = npc->GetInstanceName();
        const char* state = npc->state.curState.valid ? npc->state.curState.name.ToChar() : "";
        char item[256];
        std::snprintf(item, sizeof(item), "%s{\"instance\":\"%.60s\",\"pos\":[%.1f,%.1f,%.1f],\"state\":\"%.60s\",\"hp\":%d}", i ? "," : "",
                      instance.ToChar() ? instance.ToChar() : "", x, y, z, state ? state : "", npc->GetAttribute(0));
        list += item;
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"npc_list\",\"count\":%zu,\"npcs\":[%s]}", found.size(), list.c_str());
    }
  } else if (cmd.rfind("sound_state_at ", 0) == 0) {
    // sound_state_at <x> <y> <z>: read-only. Nearest zCVobSound within 5 units (position, not name:
    // names are not unique, e.g. 3 VObs named OW_CROW in NEWWORLD). Same fields as sound_state.
    float tx = 0, ty = 0, tz = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"sound_state_at\",\"error\":\"no_world\"}");
    } else if (std::sscanf(cmd.c_str() + 15, "%f %f %f", &tx, &ty, &tz) < 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"sound_state_at\",\"error\":\"bad_args\"}");
    } else {
      zCVobSound* best = nullptr; float bestD = 5.0f * 5.0f;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) {
            if (auto* snd = dynamic_cast<zCVobSound*>(n->data)) {
              float px = 0, py = 0, pz = 0;
              snd->GetPositionWorld(px, py, pz);
              const float d = (px - tx) * (px - tx) + (py - ty) * (py - ty) + (pz - tz) * (pz - tz);
              if (d < bestD) { bestD = d; best = snd; }
            }
          }
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (!best) {
        wsprintfA(resp, "{\"ok\":true,\"command\":\"sound_state_at\",\"found\":false}");
      } else {
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"sound_state_at\",\"found\":true,\"name\":\"%s\",\"dist\":%.3f,"
                      "\"sound_name\":\"%s\",\"radius\":%.2f,\"volume\":%.4f,\"start_on\":%d,\"is_running\":%d,"
                      "\"ambient3d\":%d,\"obstruction\":%d}",
                      best->GetObjectName().ToChar(), std::sqrt(bestD), best->soundName.ToChar(), best->soundRadius,
                      best->soundVolume, static_cast<int>(best->soundStartOn), static_cast<int>(best->soundIsRunning),
                      static_cast<int>(best->soundIsAmbient3D), static_cast<int>(best->soundHasObstruction));
      }
    }
  } else if (cmd == "class_list" || cmd.rfind("class_template ", 0) == 0) {
    // class_list: every class of the engine derived from zCVob: full chain, archive version, whether the engine can create it.
    // class_template <class>: a freshly created object of that class archived by the engine itself (ASCII: field names, types, defaults).
    // Read-only diagnostics: the object is not inserted into the world. Source of the table in src/offline/engine_classes.cc.
    const bool list = cmd == "class_list";
    const std::string want = list ? "" : cmd.substr(15);
    const char* outName = "zenbridge-class.txt";
    FILE* f = std::fopen(PluginFolderFile(outName).c_str(), "wb");
    int count = 0;
    const char* error = f ? (list ? "" : "class_not_found") : "write_failed";
    for (int i = 0; f && i < zCClassDef::classDefList->GetNum(); ++i) {
      zCClassDef* def = zCClassDef::classDefList->GetSafe(i);
      std::string chain;
      bool vob = false;
      for (zCClassDef* d = def; d && !vob; d = d->baseClassDef) {
        if (!chain.empty()) chain += ":";
        chain += d->className.ToChar();
        vob = !std::strcmp(d->className.ToChar(), "zCVob");
      }
      if (!vob) continue;
      if (list) {
        std::fprintf(f, "%s\t%u\t%lu\t%d\r\n", chain.c_str(), static_cast<unsigned>(def->archiveVersionSum), def->classFlags, def->createNewInstance ? 1 : 0);
        ++count;
      } else if (want == def->className.ToChar()) {
        error = "abstract_class";
        zCObject* object = def->createNewInstance ? def->createNewInstance() : nullptr;
        if (!object) break;
        zCBuffer* buf = new zCBuffer(static_cast<unsigned long>(262144));
        zCArchiverGeneric* arc = new zCArchiverGeneric();
        arc->OpenWriteBuffer(buf, zARC_MODE_ASCII, 0, 0, 0);
        arc->WriteObject(object);
        arc->Close();
        const unsigned long len = buf->size_byte ? buf->size_byte : buf->pos_byte;
        if (buf->buffer && len) std::fwrite(buf->buffer, 1, len, f);
        error = "";
        ++count;
        break;  // object, arc and buf are deliberately not released (see vob_archive)
      }
    }
    if (f) std::fclose(f);
    std::snprintf(resp, sizeof(resp), "{\"ok\":%s,\"command\":\"%s\",\"count\":%d,\"file\":\"%s\",\"error\":\"%s\"}", *error ? "false" : "true",
                  list ? "class_list" : "class_template", count, outName, error);
  } else if (cmd.rfind("vob_archive_at ", 0) == 0) {
    // vob_archive_at <x> <y> <z>: as vob_archive, but picks the nearest VOb (any class) within 5 units.
    // Use it when names are not unique (e.g. 172 VObs named MYLIGHT in NEWWORLD).
    float tx = 0, ty = 0, tz = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_archive_at\",\"error\":\"no_world\"}");
    } else if (std::sscanf(cmd.c_str() + 14, "%f %f %f", &tx, &ty, &tz) < 3) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_archive_at\",\"error\":\"bad_args\"}");
    } else {
      zCVob* best = nullptr; float bestD = 5.0f * 5.0f;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) {
            float px = 0, py = 0, pz = 0;
            n->data->GetPositionWorld(px, py, pz);
            const float d = (px - tx) * (px - tx) + (py - ty) * (py - ty) + (pz - tz) * (pz - tz);
            if (d < bestD) { bestD = d; best = n->data; }
          }
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (!best) {
        wsprintfA(resp, "{\"ok\":true,\"command\":\"vob_archive_at\",\"found\":false}");
      } else {
        zCBuffer* buf = new zCBuffer(static_cast<unsigned long>(262144));
        zCArchiverGeneric* arc = new zCArchiverGeneric();
        arc->OpenWriteBuffer(buf, zARC_MODE_ASCII_PROPS, 0, 0, 0);
        arc->WriteObject(best);
        arc->Close();
        const unsigned long len = buf->size_byte ? buf->size_byte : buf->pos_byte;
        const char* outName = "zenbridge-vob-archive.txt";
        if (FILE* f = std::fopen(outName, "wb")) {
          if (buf->buffer && len) std::fwrite(buf->buffer, 1, len, f);
          std::fclose(f);
        }
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"vob_archive_at\",\"found\":true,\"name\":\"%s\",\"dist\":%.3f,\"bytes\":%lu,\"file\":\"%s\"}",
                      best->GetObjectName().ToChar(), std::sqrt(bestD), len, outName);
        // arc i buf celowo nie sa zwalniane (patrz vob_archive).
      }
    }
  } else if (cmd.rfind("pfx_state ", 0) == 0) {
    // pfx_state <name>: read-only. Particle controller (zCPFXControler) state: archived flags and the
    // live particle system instance, with the number of particles in its list (cap 100000).
    const std::string want = cmd.substr(10);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCPFXControler* pfx = world ? dynamic_cast<zCPFXControler*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"pfx_state\",\"error\":\"no_world\"}");
    } else if (!pfx) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"pfx_state\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      zCParticleFX* fx = pfx->GetPFX();
      int parts = 0;
      if (fx) {
        for (zTParticle* p = fx->firstPart; p && parts < 100000; p = p->next) ++parts;
      }
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"pfx_state\",\"found\":true,\"name\":\"%s\",\"pfx_name\":\"%s\","
                    "\"start_on\":%d,\"kill_when_done\":%d,\"instance\":%d,\"particles\":%d}",
                    want.c_str(), pfx->pfxName.ToChar(), static_cast<int>(pfx->pfxStartOn),
                    static_cast<int>(pfx->killVobWhenDone), fx ? 1 : 0, parts);
    }
  } else if (cmd.rfind("pfx_trigger ", 0) == 0) {
    // pfx_trigger <name>: calls the controller's OnTrigger (starts the effect). Test copy only.
    const std::string want = cmd.substr(12);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCPFXControler* pfx = world ? dynamic_cast<zCPFXControler*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"pfx_trigger\",\"error\":\"no_world\"}");
    } else if (!pfx) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"pfx_trigger\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      pfx->OnTrigger(nullptr, nullptr);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"pfx_trigger\",\"found\":true,\"name\":\"%s\"}", want.c_str());
    }
  } else if (cmd.rfind("pfx_preview ", 0) == 0) {
    // pfx_preview <emiter> <x> <y> <z> [nadpisania|-]: podglad presetu PFX w punkcie swiata (tylko kopia testowa).
    // Nadpisania: nazwa=v albo nazwa=x:y:z, oddzielone przecinkami (lista pol: pfx_preview::kFields).
    char nameBuf[256] = {};
    char specBuf[1024] = {};
    float px = 0.0f, py = 0.0f, pz = 0.0f;
    const int parsed = std::sscanf(cmd.c_str() + 12, "%255s %f %f %f %1023s", nameBuf, &px, &py, &pz, specBuf);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    std::vector<pfx_preview::Override> overrides;
    std::string badField;
    zCParticleEmitter* preset = nullptr;
    if (!world) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"pfx_preview\",\"error\":\"no_world\"}");
    } else if (parsed < 4 || !std::isfinite(px) || !std::isfinite(py) || !std::isfinite(pz)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"pfx_preview\",\"error\":\"bad_args\"}");
    } else if (!pfx_preview::parseOverrides(parsed == 5 ? std::string(specBuf) : std::string("-"), overrides, badField)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"pfx_preview\",\"error\":\"invalid_override\",\"field\":\"%s\"}",
                    pfx_preview::jsonSafe(badField).c_str());
    } else if (!(preset = zCParticleFX::SearchParticleEmitter(zSTRING(nameBuf)))) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"pfx_preview\",\"error\":\"pfx_not_found\",\"name\":\"%s\"}",
                    pfx_preview::jsonSafe(nameBuf).c_str());
    } else {
      pfx_preview::stopPreview(world); // poprzedni podglad przywraca swoje nadpisania przed nowymi
      std::vector<std::pair<void*, std::vector<unsigned char>>> saved;
      for (const auto& o : overrides) {
        void* addr = o.field->addr(preset);
        const int bytes = pfx_preview::byteCount(o.field->kind);
        const auto* src = static_cast<const unsigned char*>(addr);
        saved.emplace_back(addr, std::vector<unsigned char>(src, src + bytes));
        if (o.field->kind == pfx_preview::kInt) *static_cast<int*>(addr) = static_cast<int>(o.v[0]);
        else std::memcpy(addr, o.v, static_cast<size_t>(bytes));
      }
      zCParticleFX* fx = dynamic_cast<zCParticleFX*>(zCParticleFX::_CreateNewInstance());
      zCVob* vob = dynamic_cast<zCVob*>(zCVob::_CreateNewInstance());
      if (!fx || !vob) {
        for (auto it = saved.rbegin(); it != saved.rend(); ++it) std::memcpy(it->first, it->second.data(), it->second.size());
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"pfx_preview\",\"error\":\"create_failed\"}");
      } else {
        world->AddVob(vob);
        vob->SetPositionWorld(zVEC3(px, py, pz));
        vob->SetPhysicsEnabled(FALSE);
        fx->SetAndStartEmitter(preset, 0); // 0: emiter nie jest własnością efektu, preset nie zostanie usunięty
        vob->SetVisual(fx);
        pfx_preview::Preview& p = pfx_preview::g_preview;
        p.world = world;
        p.vob = vob;
        p.fx = fx;
        p.preset = preset;
        p.name = nameBuf;
        p.saved = std::move(saved);
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"pfx_preview\",\"name\":\"%s\",\"overrides\":%d,\"visual_set\":%s,\"position\":[%.2f,%.2f,%.2f]}",
                      pfx_preview::jsonSafe(nameBuf).c_str(), static_cast<int>(overrides.size()),
                      vob->GetVisual() == fx ? "true" : "false", px, py, pz);
      }
    }
  } else if (cmd == "pfx_preview_stop") {
    // Zatrzymuje podglad G-18, usuwa jego VOb i przywraca pola presetu.
    const bool had = pfx_preview::g_preview.fx != nullptr;
    pfx_preview::stopPreview(ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr);
    std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"pfx_preview_stop\",\"stopped\":%s}", had ? "true" : "false");
  } else if (cmd == "pfx_preview_state") {
    // Stan podgladu: czy aktywny, nazwa efektu, liczba zywych czastek, liczba nadpisanych pol.
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    const pfx_preview::Preview& p = pfx_preview::g_preview;
    const bool live = p.fx && world && p.world == world;
    int parts = 0;
    zTParticle* first = nullptr;
    if (live) {
      for (zTParticle* part = p.fx->firstPart; part && parts < 100000; part = part->next) {
        if (!first) first = part;
        ++parts;
      }
    }
    // Pierwsza żywa cząsteczka: pozycja w świecie, przezroczystość, czas życia, rozmiar i kolor (diagnostyka widoczności).
    char sample[320] = "null";
    if (first) {
      std::snprintf(sample, sizeof(sample),
                    "{\"position\":[%.2f,%.2f,%.2f],\"alpha\":%.3f,\"life\":%.3f,\"size\":[%.2f,%.2f],\"color\":[%.3f,%.3f,%.3f]}",
                    first->positionWS.n[0], first->positionWS.n[1], first->positionWS.n[2], first->alpha, first->lifeSpan,
                    first->size.n[0], first->size.n[1], first->color.n[0], first->color.n[1], first->color.n[2]);
    }
    std::snprintf(resp, sizeof(resp),
                  "{\"ok\":true,\"command\":\"pfx_preview_state\",\"active\":%s,\"name\":\"%s\",\"particles\":%d,\"overrides\":%d,\"sample\":%s}",
                  live ? "true" : "false", live ? pfx_preview::jsonSafe(p.name).c_str() : "", parts, live ? static_cast<int>(p.saved.size()) : 0, sample);
  } else if (cmd.rfind("pfx_emitter ", 0) == 0) {
    // pfx_emitter <emiter>: tylko odczyt pol presetu z listy pfx_preview::kFields (wartosci zapisane w silniku).
    const std::string want = cmd.substr(12);
    zCParticleEmitter* preset = zCParticleFX::SearchParticleEmitter(zSTRING(want.c_str()));
    if (!preset) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"pfx_emitter\",\"error\":\"pfx_not_found\",\"name\":\"%s\"}",
                    pfx_preview::jsonSafe(want).c_str());
    } else {
      std::string out = "{\"ok\":true,\"command\":\"pfx_emitter\",\"name\":\"" + pfx_preview::jsonSafe(want) + "\",\"fields\":{";
      bool first = true;
      for (const auto& f : pfx_preview::kFields) {
        if (!first) out += ",";
        first = false;
        out += std::string("\"") + f.name + "\":" + pfx_preview::fieldJson(f, preset);
      }
      out += "}}";
      std::snprintf(resp, sizeof(resp), "%s", out.c_str());
    }
  } else if (cmd.rfind("render_mode ", 0) == 0) {
    // render_mode <material|material_wire|flat|wire>: tryb rysowania poligonow silnika (zRenderer::SetPolyDrawMode). Tylko kopia testowa.
    const std::string want = cmd.substr(12);
    int mode = -1;
    if (want == "material") mode = zRND_DRAW_MATERIAL;
    else if (want == "material_wire") mode = zRND_DRAW_MATERIAL_WIRE;
    else if (want == "flat") mode = zRND_DRAW_FLAT;
    else if (want == "wire") mode = zRND_DRAW_WIRE;
    if (!zrenderer) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"render_mode\",\"error\":\"renderer_unavailable\"}");
    } else if (mode < 0) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"render_mode\",\"error\":\"invalid_render_mode\"}");
    } else {
      zrenderer->SetPolyDrawMode(static_cast<zTRnd_PolyDrawMode>(mode));
      const int now = static_cast<int>(zrenderer->GetPolyDrawMode());
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"render_mode\",\"mode\":\"%s\",\"engine_mode\":%d}",
                    pfx_preview::jsonSafe(want).c_str(), now);
    }
  } else if (cmd == "fog on" || cmd == "fog off" || cmd == "fog state") {
    if (cmd != "fog state" && g_fogOff != (cmd == "fog off")) {
      g_fogOff = !g_fogOff;
      g_fogCalls = 0;
      ApplyFogSwitch();
    }
    std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"fog\",\"enabled\":%s,\"renderer_fog\":%d,\"set_fog_calls\":%zu}",
                  g_fogOff ? "false" : "true", zrenderer ? zrenderer->GetFog() : -1, g_fogCalls);
  } else if (cmd.rfind("visual_visibility ", 0) == 0) {
    // visual_visibility <0|1> <procent> <plik>: plik w System ma po jednym fragmencie nazwy wizualizacji w wierszu (nazwy moga miec spacje).
    // 0 ukrywa podany procent pasujacych VObow (rownomiernie), 1 przywraca wszystkie ukryte tym poleceniem. Tylko podglad.
    int on = -1, percent = 100;
    char fileBuf[128] = {};
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    const int parsed = std::sscanf(cmd.c_str() + 18, "%d %d %127s", &on, &percent, fileBuf);
    if (!world || parsed < 1 || (on != 0 && on != 1) || (on == 0 && parsed != 3) || percent < 0 || percent > 100 || std::strpbrk(fileBuf, "\\/:")) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"visual_visibility\",\"error\":\"%s\"}", world ? "bad_args" : "no_world");
    } else {
      std::vector<std::string> patterns;
      if (on == 0) {
        std::ifstream list(PluginFolderFile(fileBuf));
        for (std::string line; std::getline(list, line);) {
          while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
          for (char& c : line) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
          if (!line.empty()) patterns.push_back(line);
        }
      }
      std::vector<zCVob*> matching;
      std::set<zCVob*> living;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->firstChild) stack.push_back(n->firstChild);
          if (!n->data) continue;
          living.insert(n->data);
          if (on != 0 || !n->data->visual || !n->data->showVisual) continue;
          std::string name = n->data->visual->GetVisualName().ToChar() ? n->data->visual->GetVisualName().ToChar() : "";
          for (char& c : name) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
          if (std::any_of(patterns.begin(), patterns.end(), [&](const std::string& p) { return name.find(p) != std::string::npos; })) matching.push_back(n->data);
        }
      }
      int changed = 0;
      if (on == 1) {
        for (zCVob* v : g_hiddenVisuals) if (living.count(v)) { v->showVisual = 1; ++changed; }  // po podmianie swiata wskazniki sa nieaktualne
        g_hiddenVisuals.clear();
      } else {
        int share = 0;
        for (zCVob* v : matching) {
          share += percent;
          if (share < 100) continue;
          share -= 100;
          v->showVisual = 0;
          g_hiddenVisuals.insert(v);
          ++changed;
        }
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"visual_visibility\",\"visible\":%s,\"matched\":%zu,\"changed\":%d,\"hidden\":%zu}",
                    on ? "true" : "false", on ? static_cast<std::size_t>(changed) : matching.size(), changed, g_hiddenVisuals.size());
    }
  } else if (cmd.rfind("mover_goto ", 0) == 0) {
    // mover_goto <nazwa> <klucz>: stawia movera na kluczu (SpacerApp::SetToKeyPos: SetToKeyframe). Tylko podglad.
    char nameBuf[256] = {};
    float key = -1.0f;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    const bool parsed = std::sscanf(cmd.c_str() + 11, "%255s %f", nameBuf, &key) == 2;
    zCMover* mov = world && parsed ? dynamic_cast<zCMover*>(FindVobByName(world, nameBuf)) : nullptr;
    const int keys = mov ? mov->keyframeList.GetNumInList() : 0;
    if (!mov) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":%s,\"command\":\"mover_goto\",%s}", parsed && world ? "true" : "false", parsed && world ? "\"found\":false" : "\"error\":\"bad_args\"");
    } else if (!(key >= 0.0f) || key > static_cast<float>(keys - 1) || key != std::floor(key)) {  // silnik zaokragla polozenie posrednie w gore
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"mover_goto\",\"error\":\"key_out_of_range\",\"keyframes\":%d}", keys);
    } else {
      mov->SetToKeyframe(key, 0.0f);
      float px = 0, py = 0, pz = 0;
      mov->GetPositionWorld(px, py, pz);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"mover_goto\",\"found\":true,\"key\":%.3f,\"act_keyframe_f\":%.4f,\"keyframes\":%d,\"position\":[%.3f,%.3f,%.3f]}",
                    key, mov->actKeyframeF, keys, px, py, pz);
    }
  } else if (cmd.rfind("class_visibility ", 0) == 0) {
    // class_visibility <Klasa,Klasa,...> <0|1>: showVisual wszystkich VObow o podanych klasach silnika (tylko podglad, kopia testowa).
    char listBuf[512] = {};
    int on = -1;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"class_visibility\",\"error\":\"no_world\"}");
    } else if (std::sscanf(cmd.c_str() + 17, "%511s %d", listBuf, &on) != 2 || (on != 0 && on != 1)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"class_visibility\",\"error\":\"bad_args\"}");
    } else {
      std::set<std::string> wanted;
      std::string item;
      for (const char* c = listBuf; ; ++c) {
        if (*c == ',' || *c == '\0') {
          if (!item.empty()) wanted.insert(item);
          item.clear();
          if (*c == '\0') break;
        } else {
          item += *c;
        }
      }
      int matched = 0;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data && n->data->_GetClassDef()) {
            const char* cn = n->data->_GetClassDef()->className.ToChar();
            if (cn && wanted.count(cn)) {
              n->data->showVisual = (on != 0);
              ++matched;
            }
          }
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"class_visibility\",\"classes\":\"%s\",\"matched\":%d,\"visible\":%s}",
                    pfx_preview::jsonSafe(listBuf).c_str(), matched, on != 0 ? "true" : "false");
    }
  } else if (cmd.rfind("mob_state_at ", 0) == 0 || cmd.rfind("mob_set_state_at ", 0) == 0) {
    // mob_state_at <x> <y> <z>: read-only. Nearest oCMobInter (within 150 units) and its runtime state fields.
    // mob_set_state_at <x> <y> <z> <n>: sets temp state to n and applies it (SetTempState/SetStateToTempState). Test copy only.
    const bool setter = cmd.rfind("mob_set_state_at ", 0) == 0;
    const char* cname = setter ? "mob_set_state_at" : "mob_state_at";
    float tx = 0, ty = 0, tz = 0; int target_n = -1;
    int parsed = setter ? std::sscanf(cmd.c_str() + 17, "%f %f %f %d", &tx, &ty, &tz, &target_n)
                        : std::sscanf(cmd.c_str() + 13, "%f %f %f", &tx, &ty, &tz);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"%s\",\"error\":\"no_world\"}", cname);
    } else if (parsed < 3 || (setter && parsed < 4)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"%s\",\"error\":\"bad_args\"}", cname);
    } else {
      oCMobInter* best = nullptr; float bestD = 150.0f * 150.0f;
      int mobs_seen = 0; float nearestAnyD = -1.0f, nearestAnyX = 0, nearestAnyY = 0, nearestAnyZ = 0;
      int wheels_seen = 0; float wheel_x = 0, wheel_y = 0, wheel_z = 0;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->data) {
            if (auto* mob = dynamic_cast<oCMobInter*>(n->data)) {
              float px = 0, py = 0, pz = 0;
              mob->GetPositionWorld(px, py, pz);
              const float d = (px - tx) * (px - tx) + (py - ty) * (py - ty) + (pz - tz) * (pz - tz);
              ++mobs_seen;
              if (dynamic_cast<oCMobWheel*>(mob)) {
                ++wheels_seen;
                if (wheels_seen == 1) { wheel_x = px; wheel_y = py; wheel_z = pz; }
              }
              if (nearestAnyD < 0.0f || d < nearestAnyD) { nearestAnyD = d; nearestAnyX = px; nearestAnyY = py; nearestAnyZ = pz; }
              if (d < bestD) { bestD = d; best = mob; }
            }
          }
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (!best) {
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"%s\",\"found\":false,\"mobs_seen\":%d,\"nearest_any_dist\":%.2f,"
                      "\"nearest_any_pos\":[%.2f,%.2f,%.2f],\"wheels_seen\":%d,\"wheel_pos\":[%.2f,%.2f,%.2f]}",
                      cname, mobs_seen, nearestAnyD < 0.0f ? -1.0 : std::sqrt(nearestAnyD),
                      nearestAnyX, nearestAnyY, nearestAnyZ, wheels_seen, wheel_x, wheel_y, wheel_z);
      } else {
        const int before_state = best->state, before_num = best->state_num;
        if (setter) {
          best->SetTempState(target_n);
          best->SetStateToTempState();
        }
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"%s\",\"found\":true,\"name\":\"%s\",\"dist\":%.2f,"
                      "\"state_before\":%d,\"state_num_before\":%d,\"state\":%d,\"state_num\":%d,\"state_target\":%d,"
                      "\"tmp_state\":%d,\"npcs_current\":%d,\"in_use\":%d,\"timer_end\":%.3f}",
                      cname, best->GetObjectName().ToChar(), std::sqrt(bestD),
                      before_state, before_num, best->state, best->state_num, best->state_target,
                      static_cast<int>(best->tmpState), static_cast<int>(best->npcsCurrent),
                      best->inUseVob ? 1 : 0, best->timerEnd);
      }
    }
  } else if (cmd == "dialog_cams") {
    // dialog_cams: tylko odczyt. Kamery dialogowe wczytane przez silnik z _work/Data/Presets/DialogCams.zen (zCAICamera::dialogCamList).
    std::string list;
    const int count = zCAICamera::dialogCamList.GetNumInList();
    for (int i = 0; i < count; ++i) {
      zCCSCamera* cam = zCAICamera::dialogCamList[i];
      if (!cam) continue;
      float kx = 0, ky = 0, kz = 0, tx = 0, ty = 0, tz = 0;
      if (cam->posKeys.GetNumInList() > 0 && cam->posKeys[0]) cam->posKeys[0]->GetPositionWorld(kx, ky, kz);
      if (cam->targetKeys.GetNumInList() > 0 && cam->targetKeys[0]) cam->targetKeys[0]->GetPositionWorld(tx, ty, tz);
      char row[360];
      std::snprintf(row, sizeof(row), "%s{\"name\":\"%s\",\"pos_keys\":%d,\"target_keys\":%d,\"total_time\":%.3f,\"first_pos\":[%.3f,%.3f,%.3f],\"first_target\":[%.3f,%.3f,%.3f]}",
                    list.empty() ? "" : ",", cam->GetObjectName().ToChar(), cam->posKeys.GetNumInList(), cam->targetKeys.GetNumInList(), cam->totalTime, kx, ky, kz, tx, ty, tz);
      if (list.size() + std::strlen(row) > 3600) break;
      list += row;
    }
    std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"dialog_cams\",\"count\":%d,\"cameras\":[%s]}", count, list.c_str());
  } else if (cmd.rfind("cscam_state ", 0) == 0) {
    // cscam_state <name>: read-only. Playback state of a zCCSCamera (cutscene camera) as the engine holds it.
    const std::string want = cmd.substr(12);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCCSCamera* cam = world ? dynamic_cast<zCCSCamera*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cscam_state\",\"error\":\"no_world\"}");
    } else if (!cam) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cscam_state\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      std::snprintf(resp, sizeof(resp),
                    "{\"ok\":true,\"command\":\"cscam_state\",\"found\":true,\"name\":\"%s\",\"started\":%d,\"paused\":%d,"
                    "\"has_been_triggered\":%d,\"cs_time\":%.4f,\"act_time_cam\":%.4f,\"total_time\":%.4f,"
                    "\"pos_keys\":%d,\"target_keys\":%d,\"loop_mode\":%d,\"trafo_cs_ws_pos\":[%.3f,%.3f,%.3f],"
                    "\"vob_pos\":[%.3f,%.3f,%.3f],\"cam_pos\":[%.3f,%.3f,%.3f]}",
                    want.c_str(), cam->started, cam->paused, cam->hasBeenTriggered, cam->csTime, cam->actTimeCam,
                    cam->totalTime, cam->posKeys.GetNumInList(), cam->targetKeys.GetNumInList(),
                    static_cast<int>(cam->loopMode),
                    reinterpret_cast<const float*>(&cam->trafoCStoWS)[12], reinterpret_cast<const float*>(&cam->trafoCStoWS)[13],
                    reinterpret_cast<const float*>(&cam->trafoCStoWS)[14],
                    [&]{ float x=0,y=0,z=0; cam->GetPositionWorld(x,y,z); return x; }(),
                    [&]{ float x=0,y=0,z=0; cam->GetPositionWorld(x,y,z); return y; }(),
                    [&]{ float x=0,y=0,z=0; cam->GetPositionWorld(x,y,z); return z; }(),
                    [&]{ zVEC3 gp(0,0,0); zCCamera* gc = ogame ? ogame->GetCamera() : nullptr; if (gc) gc->GetCamPos(gp); return gp[0]; }(),
                    [&]{ zVEC3 gp(0,0,0); zCCamera* gc = ogame ? ogame->GetCamera() : nullptr; if (gc) gc->GetCamPos(gp); return gp[1]; }(),
                    [&]{ zVEC3 gp(0,0,0); zCCamera* gc = ogame ? ogame->GetCamera() : nullptr; if (gc) gc->GetCamPos(gp); return gp[2]; }());
    }
  } else if (cmd.rfind("cscam_trigger ", 0) == 0) {
    // cscam_trigger <name>: calls the cutscene camera's own OnTrigger (starts playback). Test copy only.
    const std::string want = cmd.substr(14);
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCCSCamera* cam = world ? dynamic_cast<zCCSCamera*>(FindVobByName(world, want)) : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"cscam_trigger\",\"error\":\"no_world\"}");
    } else if (!cam) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cscam_trigger\",\"found\":false,\"name\":\"%s\"}", want.c_str());
    } else {
      cam->OnTrigger(nullptr, nullptr);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"cscam_trigger\",\"found\":true,\"name\":\"%s\"}", want.c_str());
    }
  } else if (cmd.rfind("npc_spawn ", 0) == 0) {
    // npc_spawn <instancja C_NPC> <waypoint>: wstawia NPC przez oCSpawnManager::SpawnNpc(index, waypoint, 0),
    // czyli to, co robi Wld_InsertNpc w skryptach Daedalus. Zwraca nazwe i pozycje powstalego VOba.
    char instBuf[256] = {0};
    char wpBuf[256] = {0};
    if (!ogame || sscanf(cmd.c_str() + 10, "%255s %255s", instBuf, wpBuf) != 2) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"npc_spawn\",\"error\":\"no_game_or_bad_args\"}");
    } else {
      zCParser* parser = zCParser::GetParser();
      const int idx = parser ? parser->GetIndex(zSTRING(instBuf)) : -1;
      oCSpawnManager* sm = ogame->GetSpawnManager();
      if (idx < 0 || !sm) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"npc_spawn\",\"error\":\"no_instance_or_spawn_manager\",\"index\":%d}", idx);
      } else if (!NpcWaypointExists(ogame, wpBuf)) {
        // Sprawdzamy punkt przed SpawnNpc: wcześniej odrzucony waypoint i tak tworzył NPC (N19).
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"npc_spawn\",\"error\":\"waypoint_not_found\",\"instance\":\"%s\",\"waypoint\":\"%s\"}", instBuf, wpBuf);
      } else {
        // Kompilacja geometrii w tym samym procesie wylacza spawn i AI; bez tego NPC zostawal w kolejce i nie wchodzil do swiata.
        sm->SetSpawningEnabled(TRUE);
        oCNpc::SetNpcAIDisabled(FALSE);
        oCNpc* npc = sm->SpawnNpc(idx, zSTRING(wpBuf), 0.0f);
        if (!npc) {
          std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"npc_spawn\",\"error\":\"spawn_returned_null\",\"instance\":\"%s\",\"waypoint\":\"%s\"}", instBuf, wpBuf);
        } else {
          // SpawnNpc only queues the NPC; the engine inserts queued NPCs when the player is near.
          // Insert it at the waypoint position right away (oCSpawnManager::InsertNpc).
          oCWorld* spWorld = dynamic_cast<oCWorld*>(ogame->GetGameWorld());
          zCWayNet* spWn = spWorld ? spWorld->wayNet : nullptr;
          zCWaypoint* spWp = spWn ? spWn->GetWaypoint(zSTRING(wpBuf)) : nullptr;
          int inserted = -1;
          // Wariant z pozycja: SpawnNpc(oCNpc*, zVEC3, float) - stawia istniejacy NPC na pozycji (zwraca void).
          // Eksperyment: SpawnNpc nie dodaje do listy spawnu (spawn_hook: spawn_list=0), wiec dodajemy wezel recznie.
          if (spWp) {
            oCSpawnManager::oSSpawnNode* node = new oCSpawnManager::oSSpawnNode();
            node->npc = npc;
            node->spawnPos = spWp->pos;
            node->timer = 0.0f;
                // Opcjonalnie "wide" na koncu: rozszerza zasiegi (tymczasowo, przywracane przez spawn_ranges_restore).
            // Bez "wide" zasiegi domyslne (wstawianie 4500, usuwanie 5000) - NPC wchodzi, gdy gracz jest w poblizu.
            if (cmd.size() >= 5 && cmd.compare(cmd.size() - 5, 5, " wide") == 0) {
              if (g_savedInsertRange < 0) { g_savedInsertRange = oCSpawnManager::GetInsertRange(); g_savedRemoveRange = oCSpawnManager::GetRemoveRange(); }
              oCSpawnManager::SetInsertRange(1.0e7f);
              oCSpawnManager::SetRemoveRange(1.0e7f);
            }
            sm->InsertInList(node);
            inserted = 1;  // węzeł w liście spawnu; NPC pojawia się, gdy gracz jest w zasięgu wstawiania
          }
          float px = 0, py = 0, pz = 0;
          npc->GetPositionWorld(px, py, pz);
          const char* nm = npc->GetObjectName().ToChar();
          // ok tylko gdy węzeł faktycznie trafił do listy spawnu (N19: wcześniej zawsze ok:true, także bez waypointa).
          const bool queued = inserted > 0;
          std::snprintf(resp, sizeof(resp), "{\"ok\":%s,\"command\":\"npc_spawn\",\"name\":\"%s\",\"instance\":\"%s\",\"waypoint\":\"%s\",\"inserted\":%d,\"pos\":[%.3f,%.3f,%.3f]%s}",
                        queued ? "true" : "false", nm ? nm : "", instBuf, wpBuf, inserted, px, py, pz,
                        queued ? "" : ",\"error\":\"waypoint_not_found\"");
        }
      }
    }
  } else if (cmd.rfind("vob_show ", 0) == 0) {
    // vob_show <name> <0|1>: ustawia showVisual VOba (test widocznosci pikselowej: obraz z obiektem i bez niego).
    // Zwraca poprzednia wartosc. Pierwszy VOb o podanej nazwie silnika (jak vob_info).
    char nameBuf[256] = {0};
    int on = 1;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 9, "%255s %d", nameBuf, &on) != 2) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_show\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      const std::string want = nameBuf;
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
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_show\",\"found\":false,\"name\":\"%s\"}", want.c_str());
      } else {
        const bool before = hit->showVisual != 0;
        hit->showVisual = (on != 0);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_show\",\"found\":true,\"name\":\"%s\",\"before\":%s,\"now\":%s}",
                      want.c_str(), before ? "true" : "false", (hit->showVisual != 0) ? "true" : "false");
      }
    }
  } else if (cmd.rfind("vob_show_idx ", 0) == 0) {
    // vob_show_idx <tree_index> <0|1>: jak vob_show, ale po indeksie z `preview` (ta sama kolejnosc przejscia, start -1).
    // Pozwala ukrywac VOby bez nazwy. Zwraca nazwe trafionego VOba (do sprawdzenia zgodnosci z preview).
    int want = -1, on = 1;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    if (!world || sscanf(cmd.c_str() + 13, "%d %d", &want, &on) != 2) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_show_idx\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      zCVob* hit = nullptr;
      int index = -1;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!hit && !stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n && !hit; n = n->next) {
          ++index;
          if (index == want && n->data) hit = n->data;
          if (n->firstChild) stack.push_back(n->firstChild);
        }
      }
      if (!hit) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_show_idx\",\"found\":false,\"tree_index\":%d}", want);
      } else {
        const char* nm = hit->GetObjectName().ToChar();
        const bool before = hit->showVisual != 0;
        hit->showVisual = (on != 0);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_show_idx\",\"found\":true,\"tree_index\":%d,\"name\":\"%s\",\"before\":%s,\"now\":%s}",
                      want, nm ? nm : "", before ? "true" : "false", (hit->showVisual != 0) ? "true" : "false");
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
  } else if (cmd == "vob_sync") {
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    std::snprintf(resp, sizeof(resp), "%s", RunVobSync(world).c_str());
  } else if (cmd.rfind("scan ", 0) == 0) {
    int cols = 0, rows = 0;
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCCamera* cam = ogame ? ogame->GetCamera() : nullptr;
    if (!world || !cam || sscanf(cmd.c_str() + 5, "%d %d", &cols, &rows) != 2 || cols < 1 || rows < 1 || cols * rows > 65536) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"scan\",\"error\":\"no_world_or_bad_args\"}");
    } else {
      std::snprintf(resp, sizeof(resp), "%s", RunScan(world, cam, cols, rows).c_str());
    }
  } else if (cmd == "vob_dump") {
    // vob_dump: tylko odczyt. Wszystkie VObe swiata do System\zenbridge-vobdump.tsv, po jednym w wierszu:
    // klasa, nazwa, wizualizacja, x, y, z, wektor right, wektor up. Sluzy do powiazania ID backendu offline z silnikiem.
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    std::FILE* out = world ? std::fopen(PluginFolderFile("zenbridge-vobdump.tsv").c_str(), "wb") : nullptr;
    if (!world) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_dump\",\"error\":\"no_world\"}");
    } else if (!out) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"vob_dump\",\"error\":\"file_open_failed\"}");
    } else {
      auto field = [](const char* text) {
        std::string s = text ? text : "";
        for (char& c : s) if (static_cast<unsigned char>(c) < 0x20) c = ' ';
        return s;
      };
      int total = 0;
      // Jeden wiersz na VOb (wspolny dla drzewa VObow i listy NPC). NPC moga lezec w obu miejscach: pilnujemy duplikatow.
      std::vector<zCVob*> emittedVobs;
      auto emit = [&](zCVob* vob) {
        emittedVobs.push_back(vob);
        ++total;
        float px = 0, py = 0, pz = 0;
        vob->GetPositionWorld(px, py, pz);
        zVEC3 r = vob->GetRightVectorWorld(), u = vob->GetUpVectorWorld();
        zCClassDef* def = vob->_GetClassDef();
        std::string cls = field(def ? def->className.ToChar() : "");
        std::string name = field(vob->GetObjectName().ToChar());
        std::string visual;
        if (zCVisual* vis = vob->GetVisual()) visual = field(vis->GetVisualName().ToChar());
        std::fprintf(out, "%s\t%s\t%s\t%.3f\t%.3f\t%.3f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\n",
                     cls.c_str(), name.c_str(), visual.c_str(), px, py, pz, r[0], r[1], r[2], u[0], u[1], u[2]);
      };
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->firstChild) stack.push_back(n->firstChild);
          zCVob* vob = n->data;
          if (!vob) continue;
          emit(vob);
        }
      }
      // NPC leza poza drzewem VObow (globalVobTree), wiec dopisujemy je z listy NPC swiata: inaczej nie sa widoczne dla ID i engine_find.
      for (auto* n = world->voblist_npcs; n; n = n->next) {
        if (n->data && std::find(emittedVobs.begin(), emittedVobs.end(), n->data) == emittedVobs.end()) emit(n->data);
      }
      std::fclose(out);
      wsprintfA(resp, "{\"ok\":true,\"command\":\"vob_dump\",\"total\":%d,\"file\":\"System\\\\zenbridge-vobdump.tsv\"}", total);
    }
  } else if (cmd.rfind("vob_sectors ", 0) == 0) {
    // vob_sectors <plik>: tylko odczyt. Dla kazdego VOba drzewa swiata (klasa, nazwa, pozycja, czy statyczny, nazwa sektora wg
    // silnika: zCVob::GetSectorNameVobIsIn, 0x00600AE0; pusta kolumna przy nullptr). Wyrocznia dla reguly STATIC_LIGHT_NO_PORTAL
    // (F05): to samo pytanie, ktore zadaje Spacer, zadane silnikowi. Plik, bo odpowiedz ma 4096 znakow.
    oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    const std::string path = cmd.substr(12);
    std::FILE* out = (world && !path.empty()) ? std::fopen(path.c_str(), "wb") : nullptr;
    if (!world) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"vob_sectors\",\"error\":\"no_world\"}");
    } else if (!out) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"vob_sectors\",\"error\":\"file_open_failed\"}");
    } else {
      int total = 0, inSector = 0;
      std::vector<zCTree<zCVob>*> stack;
      if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
      while (!stack.empty()) {
        zCTree<zCVob>* node = stack.back();
        stack.pop_back();
        for (zCTree<zCVob>* n = node; n; n = n->next) {
          if (n->firstChild) stack.push_back(n->firstChild);
          zCVob* vob = n->data;
          if (!vob) continue;
          float px = 0, py = 0, pz = 0;
          vob->GetPositionWorld(px, py, pz);
          zCClassDef* def = vob->_GetClassDef();
          const zSTRING* sector = vob->GetSectorNameVobIsIn();
          zCVobLight* lightVob = dynamic_cast<zCVobLight*>(vob);
          const bool isLight = lightVob != nullptr;
          const bool lightStatic = lightVob && lightVob->lightData.isStatic;
          std::string sectorName = sector ? sector->ToChar() : "";
          for (char& c : sectorName) if (static_cast<unsigned char>(c) < 0x20) c = ' ';
          std::string nameText = vob->GetObjectName().ToChar();
          for (char& c : nameText) if (static_cast<unsigned char>(c) < 0x20) c = ' ';
          // Diagnostyka F05: sektor liścia z FindLeaf(pozycja) kontra liczba liści, do których silnik podpiął VOba.
          int probeSector = -2, probeLeaf = -1, firstLeaf = -1;
          if (world->bspTree.bspRoot) {
            zVEC3 probe(px, py, pz);
            if (zCBspLeaf* leaf = world->bspTree.bspRoot->FindLeaf(probe)) {
              probeSector = leaf->sectorIndex;
              probeLeaf = static_cast<int>(leaf - world->bspTree.leafList);
            }
          }
          if (vob->vobLeafList.GetNum() > 0 && vob->vobLeafList[0]) firstLeaf = static_cast<int>(vob->vobLeafList[0] - world->bspTree.leafList);
          std::fprintf(out, "%s\t%s\t%.3f\t%.3f\t%.3f\t%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\n", def ? def->className.ToChar() : "", nameText.c_str(), px, py, pz,
                       isLight ? 1 : 0, lightStatic ? 1 : 0, sectorName.c_str(), probeSector, vob->vobLeafList.GetNum(), probeLeaf, firstLeaf, sector ? 1 : 0);
          ++total;
          if (sector) ++inSector;
        }
      }
      std::fclose(out);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"vob_sectors\",\"total\":%d,\"in_sector\":%d,\"engine_sectors\":%d,\"engine_leafs\":%d,\"engine_nodes\":%d,\"compiled\":%d}",
                    total, inSector, world->bspTree.sectorList.GetNumInList(), world->bspTree.numLeafs, world->bspTree.numNodes, world->compiled ? 1 : 0);
    }
  } else if (cmd.rfind("sector_dump ", 0) == 0) {
    // sector_dump <plik>: tylko odczyt. Sektory drzewa BSP w silniku: nazwa, liczba wezlow sektora, a dla kazdego wezla: czy lezy w
    // tablicy wezlow (nodeList) czy lisci (leafList) i jego indeks, oraz rozklad leaf->sectorIndex po wszystkich lisciach.
    // Diagnostyka F05 (2026-12-21): jak silnik rozumie node_indices sektorow swiata skompilowanego i wczytanego z pliku.
    zCWorld* sdWorld = ogame ? ogame->GetWorld() : nullptr;
    const std::string sdPath = cmd.substr(12);
    std::FILE* sdOut = (sdWorld && !sdPath.empty()) ? std::fopen(sdPath.c_str(), "wb") : nullptr;
    if (!sdWorld || !sdOut) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"sector_dump\",\"error\":\"no_world_or_file\"}");
    } else {
      zCBspTree& tree = sdWorld->bspTree;
      std::map<int, int> histogram;
      for (int i = 0; i < tree.numLeafs; ++i) ++histogram[tree.leafList[i].sectorIndex];
      std::fprintf(sdOut, "{\"kind\":\"tree\",\"nodes\":%d,\"leafs\":%d,\"sectors\":%d,\"sector_index_histogram\":{", tree.numNodes, tree.numLeafs, tree.sectorList.GetNumInList());
      bool first = true;
      for (auto const& kv : histogram) { std::fprintf(sdOut, "%s\"%d\":%d", first ? "" : ",", kv.first, kv.second); first = false; }
      std::fprintf(sdOut, "}}\n");
      const char* nodeBase = reinterpret_cast<const char*>(tree.nodeList);
      const char* leafBase = reinterpret_cast<const char*>(tree.leafList);
      for (int i = 0; i < tree.sectorList.GetNumInList(); ++i) {
        zCBspSector* sec = tree.sectorList[i];
        if (!sec) continue;
        std::fprintf(sdOut, "{\"kind\":\"sector\",\"index\":%d,\"name\":\"%s\",\"sector_index_field\":%lu,\"nodes\":[", i, sec->sectorName.ToChar(), sec->sectorIndex);
        for (int k = 0; k < sec->sectorNodes.GetNumInList(); ++k) {
          const char* ptr = reinterpret_cast<const char*>(sec->sectorNodes[k]);
          const bool isLeaf = sec->sectorNodes[k]->nodeType == zBSP_LEAF;
          long idx = -1;
          if (isLeaf && ptr >= leafBase) idx = static_cast<long>((ptr - leafBase) / static_cast<long>(sizeof(zCBspLeaf)));
          else if (!isLeaf && ptr >= nodeBase) idx = static_cast<long>((ptr - nodeBase) / static_cast<long>(sizeof(zCBspNode)));
          std::fprintf(sdOut, "%s[%d,%ld]", k ? "," : "", isLeaf ? 1 : 0, idx);
        }
        std::fprintf(sdOut, "]}\n");
      }
      std::fclose(sdOut);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"sector_dump\",\"sectors\":%d}", tree.sectorList.GetNumInList());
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
  } else if (cmd == "spawn_ranges_restore") {
    // Przywraca zasiegi zapisane przed npc_spawn (zasiegi nie sa juz rozszerzone, gdy NPC jest w swiecie).
    if (g_savedInsertRange >= 0) {
      oCSpawnManager::SetInsertRange(g_savedInsertRange);
      oCSpawnManager::SetRemoveRange(g_savedRemoveRange);
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"spawn_ranges_restore\",\"restored\":true,\"insert_range\":%.1f,\"remove_range\":%.1f}", g_savedInsertRange, g_savedRemoveRange);
      g_savedInsertRange = -1.0f;
    } else {
      wsprintfA(resp, "{\"ok\":true,\"command\":\"spawn_ranges_restore\",\"restored\":false}");
    }
  } else if (cmd == "spawn_hook") {
    // spawn_hook: ile razy silnik wywolal CheckInsertNpcs od startu, rozmiar listy spawnu, czy spawn jest wlaczony.
    oCWorld* shWorld = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    oCSpawnManager* shSm = ogame ? ogame->GetSpawnManager() : nullptr;
    const int listed = shSm ? shSm->spawnList.GetNumInList() : -1;
    // Liczba NPC na liście NPC świata (voblist_npcs): odróżnia "NPC jest w świecie" od "NPC nie został wstawiony".
    const int worldNpcs = (shWorld && shWorld->voblist_npcs) ? shWorld->voblist_npcs->GetNumInList() : -1;
    // Diagnostyka N19b: nazwa i pozycja pierwszego NPC z listy swiata (czy pasuja do engine_find).
    std::string npcList;
    int npcListed = 0;
    for (auto* nn = shWorld ? shWorld->voblist_npcs : nullptr; nn && npcListed < 8; nn = nn->next) {
      if (!nn->data) continue;
      const char* nname = nn->data->GetObjectName().ToChar();
      float nx = 0, ny = 0, nz = 0;
      nn->data->GetPositionWorld(nx, ny, nz);
      char item[160];
      std::snprintf(item, sizeof(item), "%s{\"name\":\"%s\",\"pos\":[%.1f,%.1f,%.1f]}", npcListed ? "," : "", nname ? nname : "", nx, ny, nz);
      npcList += item;
      ++npcListed;
    }
    std::string firstNpcName;
    float firstNpcX = 0, firstNpcY = 0, firstNpcZ = 0;
    if (shWorld && shWorld->voblist_npcs && shWorld->voblist_npcs->data) {
      oCNpc* fn = shWorld->voblist_npcs->data;
      const char* fname = fn->GetObjectName().ToChar();
      firstNpcName = fname ? fname : "";
      fn->GetPositionWorld(firstNpcX, firstNpcY, firstNpcZ);
    }
    std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"spawn_hook\",\"check_insert_calls\":%d,\"spawn_list\":%d,\"world_npcs\":%d,\"first_npc\":\"%s\",\"first_npc_pos\":[%.2f,%.2f,%.2f],\"npcs\":[%s],\"world\":%s,\"spawning_enabled\":%d,\"insert_range\":%.1f,\"remove_range\":%.1f}",
                  g_checkInsertNpcsCalls, listed, worldNpcs, firstNpcName.c_str(), firstNpcX, firstNpcY, firstNpcZ, npcList.c_str(), shWorld ? "true" : "false", shSm ? shSm->spawningEnabled : -1,
                  oCSpawnManager::GetInsertRange(), oCSpawnManager::GetRemoveRange());
  } else if (cmd.rfind("set_time ", 0) == 0) {
    // Godzina doby: oCWorldTimer::SetTime; odczyt przez GetTime potwierdza wynik w silniku.
    int hour = -1, minute = -1;
    if (std::sscanf(cmd.c_str() + 9, "%d %d", &hour, &minute) != 2 || hour < 0 || hour > 23 || minute < 0 || minute > 59) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"set_time\",\"error\":\"invalid_time\"}");
    } else if (!ogame || !ogame->GetWorldTimer()) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"set_time\",\"error\":\"no_world_timer\"}");
    } else {
      // Czas swiata liczy sie w jednostkach 250000 na godzine. Dawniej szla tu liczba godzin, wiec 12:00 dawalo polnoc, a odczyt w tej samej
      // blednej jednostce potwierdzal sukces (obraz z gry, WorldBuilder E22). Srodek minuty, bo GetTime obcina: 7:30 zostaje 7:30, a nie 7:29.
      ogame->GetWorldTimer()->SetFullTime((hour + (minute + 0.5f) / 60.0f) * kTicksPerHour);
      const float full = ogame->GetWorldTimer()->GetFullTime() / kTicksPerHour;
      int h = -1, m = -1;
      ogame->GetWorldTimer()->GetTime(h, m);  // niezalezny odczyt funkcja silnika
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"set_time\",\"hour\":%d,\"minute\":%d,\"full_time\":%.4f}", h, m, full);
    }
  } else if (cmd.rfind("set_rain ", 0) == 0) {
    // Deszcz na niebie zewnetrznym: zCSkyControler_Outdoor::SetRainFXWeight(waga, czas przejscia w sekundach
    // rzeczywistych). Silnik przyjmuje czas w ulamku doby gry (masterTime 0..1), wiec przeliczamy przez dobe gry.
    // Pomiar 2026-12-20 (scenario_rain_units): masterTime rosnie o 1/6000 na sekunde rzeczywista; zaniki 0,002 i 0,01
    // doby trwaly 12,0 s i 60,45 s (rozrzut ok. 1 %).
    constexpr float kGameDaySeconds = 6000.0f;
    float weight = -1.0f, smooth = -1.0f;
    if (std::sscanf(cmd.c_str() + 9, "%f %f", &weight, &smooth) != 2 || !(weight >= 0.0f && weight <= 1.0f) ||
        !(smooth >= 0.0f && smooth <= 600.0f)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"set_rain\",\"error\":\"invalid_rain\"}");
    } else {
      oCWorld* rainWorld = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
      zCSkyControler_Outdoor* sky = rainWorld ? dynamic_cast<zCSkyControler_Outdoor*>(rainWorld->skyControlerOutdoor) : nullptr;
      if (!sky) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"set_rain\",\"error\":\"no_outdoor_sky\"}");
      } else {
        if (weight <= 0.0f && smooth <= 0.0f) {
          // Natychmiastowe wylaczenie (G-14, 2026-12-19). SetRainFXWeight(0, 0) daje zdegenerowane okno zaniku
          // (timeStartRain == timeStopRain), w ktorym silnik ustawia wage 1 i deszcz nie gasnie. Okno przesuwamy
          // w przeszlosc, a wage i flage opadow zerujemy; ProcessRainFX liczy wage z okna w kazdej klatce.
          const float now = sky->masterTime;
          const float start_past = now - 0.2f, stop_past = now - 0.1f;
          sky->rainFX.timeStartRain = start_past > 0.0f ? start_past : 0.0f;
          sky->rainFX.timeStopRain = stop_past > 0.002f ? stop_past : 0.002f;
          sky->rainFX.outdoorRainFXWeight = 0.0f;
          sky->rainFX.m_bRaining = 0;
          if (sky->rainFX.outdoorRainFX) sky->rainFX.outdoorRainFX->SetEffectWeight(0.0f, 0.0f);
        } else {
          sky->SetRainFXWeight(weight, smooth / kGameDaySeconds);
        }
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"set_rain\",\"weight\":%.3f,\"smooth_seconds\":%.1f,\"weight_now\":%.3f,\"raining\":%d,\"start\":%.3f,\"stop\":%.3f,\"sound\":%.3f,\"fx\":%d}",
                      weight, smooth, sky->rainFX.outdoorRainFXWeight, sky->rainFX.m_bRaining, sky->rainFX.timeStartRain,
                      sky->rainFX.timeStopRain, sky->rainFX.soundVolume, sky->rainFX.outdoorRainFX ? 1 : 0);
      }
    }
  } else if (cmd.rfind("rain_hold ", 0) == 0) {
    // rain_hold <waga 0..1> | rain_hold off: pośrednia intensywność deszczu, stosowana w każdej klatce.
    const std::string arg = cmd.substr(10);
    float hold = -2.0f;
    if (arg == "off") {
      g_rainHold = -1.0f;
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"rain_hold\",\"hold\":\"off\"}");
    } else if (std::sscanf(arg.c_str(), "%f", &hold) != 1 || !(hold >= 0.0f && hold <= 1.0f)) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"rain_hold\",\"error\":\"invalid_rain\"}");
    } else {
      g_rainHold = hold;
      ApplyRainHold();
      oCWorld* world = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
      zCSkyControler_Outdoor* sky = world ? dynamic_cast<zCSkyControler_Outdoor*>(world->skyControlerOutdoor) : nullptr;
      if (!sky || !sky->rainFX.outdoorRainFX) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"rain_hold\",\"error\":\"no_outdoor_sky\"}");
      } else {
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"rain_hold\",\"hold\":%.3f,\"weight_now\":%.3f,\"effect_weight\":%.3f,\"raining\":%d}",
                      hold, sky->rainFX.outdoorRainFXWeight, sky->rainFX.outdoorRainFX->m_effectWeight, sky->rainFX.m_bRaining);
      }
    }
  } else if (cmd.rfind("set_rain_direct ", 0) == 0 || cmd == "rain_state") {
    // Eksperyment G-14 (2026-12-19): zapis pola outdoorRainFXWeight bez SetRainFXWeight. Wynik: silnik nadpisuje pole
    // w kolejnych klatkach (po ok. 0,1 s wraca 0), więc sama zmiana pola nie daje pośredniej intensywności.
    // Odczyt stanu: rain_state. Scenariusz: scripts/app/scenario_rain_direct.py.
    oCWorld* rainWorld = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCSkyControler_Outdoor* sky = rainWorld ? dynamic_cast<zCSkyControler_Outdoor*>(rainWorld->skyControlerOutdoor) : nullptr;
    float weight = -1.0f;
    bool write = cmd.rfind("set_rain_direct ", 0) == 0;
    if (write && (std::sscanf(cmd.c_str() + 16, "%f", &weight) != 1 || !(weight >= 0.0f && weight <= 1.0f))) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"set_rain_direct\",\"error\":\"invalid_rain\"}");
    } else if (!sky) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"rain_state\",\"error\":\"no_outdoor_sky\"}");
    } else {
      if (write) {
        sky->rainFX.outdoorRainFXWeight = weight;
        sky->rainFX.m_bRaining = weight > 0.0f ? 1 : 0;
      }
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"%s\",\"weight_now\":%.3f,\"raining\":%d,\"start\":%.3f,\"stop\":%.3f,\"sound\":%.3f,\"master_time\":%.6f}",
                    write ? "set_rain_direct" : "rain_state", sky->rainFX.outdoorRainFXWeight, sky->rainFX.m_bRaining,
                    sky->rainFX.timeStartRain, sky->rainFX.timeStopRain, sky->rainFX.soundVolume, sky->masterTime);
    }
  } else if (cmd.rfind("light_dump ", 0) == 0) {
    // Diagnostyka G-10 (2026-12-20): zapisuje do pliku (JSON lines) każdy róg każdego wielokąta drzewa BSP:
    // indeks wielokąta i rogu, pozycję wierzchołka oraz kolor rogu (feature->lightStat). Plik, a nie odpowiedź,
    // bo odpowiedź ma 4096 znaków.
    zCWorld* dumpWorld = ogame ? ogame->GetWorld() : nullptr;
    // Opcja " --no-maps" na koncu: bez rekordow map i tekstur (duze swiaty: sam kolor cech wierzcholkow, bez atlasow).
    std::string dumpPath = cmd.substr(11);
    bool dumpNoMaps = false;
    if (dumpPath.size() > 10 && dumpPath.compare(dumpPath.size() - 10, 10, " --no-maps") == 0) { dumpNoMaps = true; dumpPath.resize(dumpPath.size() - 10); }
    if (!dumpWorld || !dumpWorld->compiled || !dumpWorld->bspTree.treePolyList || dumpPath.empty()) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"light_dump\",\"error\":\"world_not_compiled_or_no_path\"}");
    } else {
      FILE* dumpFile = std::fopen(dumpPath.c_str(), "w");
      if (!dumpFile) {
        std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"light_dump\",\"error\":\"cannot_open_file\"}");
      } else {
        const int dumpPolys = dumpWorld->bspTree.numPolys;
        std::size_t dumpCorners = 0, dumpLightmaps = 0, dumpUnreadable = 0;
        // Tozsamosc cechy (zCVertFeature) i mapy w obrebie zrzutu: numer pierwszego wystapienia wskaznika. Wskazniki nie sa
        // porownywalne miedzy zrzutami, ale uklad wspoldzielenia (ktore rogi/wielokaty maja ten sam numer) jest.
        std::map<const zCVertFeature*, int> featureIds;
        std::map<const zCLightMap*, int> mapIds;
        std::map<const zCTexture*, int> texIds;
        static const char kB64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        for (int p = 0; p < dumpPolys; ++p) {
          zCPolygon* poly = dumpWorld->bspTree.treePolyList[p];
          if (!poly || !poly->vertex || !poly->feature) continue;
          zCLightMap* lm = dumpNoMaps ? nullptr : poly->lightmap;
          int lmId = -1;
          if (lm) {
            auto mit = mapIds.find(lm);
            if (mit == mapIds.end()) {
              mit = mapIds.emplace(lm, static_cast<int>(mapIds.size())).first;
              ++dumpLightmaps;
              // Tekstura (atlas) jest wspolna dla wielu map: rekord "tex" raz na obiekt, z cala powierzchnia poziomu 0.
              int texId = -1;
              if (lm->tex) {
                auto tit = texIds.find(lm->tex);
                if (tit == texIds.end()) {
                  tit = texIds.emplace(lm->tex, static_cast<int>(texIds.size())).first;
                  std::vector<unsigned char> texels;
                  int tw = 0, th = 0, pitch = 0;
                  const bool readable = read_texture_surface(lm->tex, texels, tw, th, pitch);
                  if (!readable) ++dumpUnreadable;
                  std::string b64;
                  b64.reserve(texels.size() * 4 / 3 + 4);
                  for (std::size_t i = 0; i < texels.size(); i += 3) {
                    const unsigned v = (texels[i] << 16) | (i + 1 < texels.size() ? texels[i + 1] << 8 : 0) | (i + 2 < texels.size() ? texels[i + 2] : 0);
                    b64.push_back(kB64[(v >> 18) & 63]); b64.push_back(kB64[(v >> 12) & 63]);
                    b64.push_back(i + 1 < texels.size() ? kB64[(v >> 6) & 63] : '=');
                    b64.push_back(i + 2 < texels.size() ? kB64[v & 63] : '=');
                  }
                  std::fprintf(dumpFile, "{\"kind\":\"tex\",\"tex_id\":%d,\"readable\":%d,\"w\":%d,\"h\":%d,\"pitch\":%d,\"bytes\":%d,\"ref\":%d,\"px\":\"%s\"}\n",
                               tit->second, readable ? 1 : 0, tw, th, pitch, static_cast<int>(texels.size()), lm->tex->refCtr, b64.c_str());
                }
                texId = tit->second;
              } else {
                ++dumpUnreadable;
              }
              std::fprintf(dumpFile, "{\"kind\":\"map\",\"map_id\":%d,\"tex_id\":%d,\"ref\":%d,\"origin\":[%.4f,%.4f,%.4f],\"up\":[%.6f,%.6f,%.6f],\"right\":[%.6f,%.6f,%.6f]}\n",
                           mit->second, texId, lm->refCtr,
                           lm->lightmapOrigin.n[0], lm->lightmapOrigin.n[1], lm->lightmapOrigin.n[2],
                           lm->lightmapUVUp.n[0], lm->lightmapUVUp.n[1], lm->lightmapUVUp.n[2],
                           lm->lightmapUVRight.n[0], lm->lightmapUVRight.n[1], lm->lightmapUVRight.n[2]);
            }
            lmId = mit->second;
          }
          std::fprintf(dumpFile, "{\"kind\":\"poly\",\"poly\":%d,\"nv\":%d,\"map\":%d,\"map_id\":%d}\n",
                       p, static_cast<int>(poly->polyNumVert), lm ? 1 : 0, lmId);
          for (int c = 0; c < poly->polyNumVert; ++c) {
            zCVertFeature* feat = poly->feature[c];
            const zVEC3 v = poly->vertex[c]->position;
            int fid = -1;
            if (feat) {
              auto it = featureIds.find(feat);
              if (it == featureIds.end()) it = featureIds.emplace(feat, static_cast<int>(featureIds.size())).first;
              fid = it->second;
            }
            std::fprintf(dumpFile, "{\"poly\":%d,\"corner\":%d,\"x\":%.3f,\"y\":%.3f,\"z\":%.3f,\"r\":%d,\"g\":%d,\"b\":%d,\"nv\":%d,\"fid\":%d,\"nx\":%.4f,\"ny\":%.4f,\"nz\":%.4f,\"u\":%.4f,\"v\":%.4f,\"dyn\":%u,\"fp\":\"%08x\",\"pfp\":\"%08x\"}\n",
                         p, c, v.n[0], v.n[1], v.n[2],
                         feat ? static_cast<int>(feat->lightStat.r) : -1,
                         feat ? static_cast<int>(feat->lightStat.g) : -1,
                         feat ? static_cast<int>(feat->lightStat.b) : -1,
                         static_cast<int>(poly->polyNumVert), fid,
                         feat ? feat->vertNormal.n[0] : 0.0f, feat ? feat->vertNormal.n[1] : 0.0f, feat ? feat->vertNormal.n[2] : 0.0f,
                         feat ? feat->texu : 0.0f, feat ? feat->texv : 0.0f, feat ? static_cast<unsigned>(feat->lightDyn.dword) : 0u,
                         static_cast<unsigned>(reinterpret_cast<std::uintptr_t>(feat)), static_cast<unsigned>(reinterpret_cast<std::uintptr_t>(poly->feature)));
            ++dumpCorners;
          }
        }
        std::fclose(dumpFile);
        std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"light_dump\",\"polys\":%d,\"corners\":%zu,\"lightmaps\":%zu,\"unreadable_lightmaps\":%zu,\"features\":%zu}", dumpPolys, dumpCorners, dumpLightmaps, dumpUnreadable, featureIds.size());
      }
    }
  } else if (cmd.rfind("mem_report ", 0) == 0) {
    std::string file = cmd.substr(11);
    const bool blocks = file.size() > 7 && file.compare(file.size() - 7, 7, " blocks") == 0;
    if (blocks) file.resize(file.size() - 7);
    if (MemoryReport(file, blocks)) std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"mem_report\"}");
    else std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"mem_report\",\"error\":\"cannot_write_file\"}");
  } else if (cmd.rfind("mem_sample ", 0) == 0) {
    char* rest = nullptr;
    const unsigned long size = std::strtoul(cmd.c_str() + 11, &rest, 10);
    const int blocks = rest && *rest == ' ' ? SampleBlocks(size, rest + 1) : -1;
    std::snprintf(resp, sizeof(resp), "{\"ok\":%s,\"command\":\"mem_sample\",\"blocks\":%d}", blocks >= 0 ? "true" : "false", blocks);
  } else if (cmd == "mem_reclaim on" || cmd == "mem_reclaim off") {
    g_reclaim = cmd == "mem_reclaim on";
    std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"mem_reclaim\",\"on\":%s}", g_reclaim ? "true" : "false");
  } else if (cmd.rfind("log_probe ", 0) == 0) {
    // Dowod, ze kanal dziennika dziala: znacznik idzie ta sama droga i z tym samym typem (Fault) co prawdziwe bledy silnika.
    // "D:" to znak autora, ktorego silnik oczekuje na poczatku kazdego wpisu. Bez znacznika pusty dziennik wyglada tak samo jak swiat bez bledow.
    const std::string mark = cmd.substr(10);
    const bool valid = !mark.empty() && mark.size() <= 64 && std::all_of(mark.begin(), mark.end(), [](unsigned char c) { return std::isalnum(c) != 0; });
    if (valid && zerr) {
      const zSTRING text(("D: ZB-LOG-PROBE " + mark).c_str());
      zerr->Report(zERR_TYPE_FAULT, 0, text, 0, 0, __LINE__, const_cast<char*>("zenbridge_plugin.cc"), nullptr);
    }
    std::snprintf(resp, sizeof(resp), "{\"ok\":%s,\"command\":\"log_probe\",\"target\":%d,\"filter_level\":%d,\"spy_window\":%s%s}", valid && zerr ? "true" : "false",
                  zerr ? zerr->target : 0, zerr ? zerr->filter_level : 0, zerr && zerr->spyHandle && IsWindow(zerr->spyHandle) ? "true" : "false",
                  valid && zerr ? "" : ",\"error\":\"invalid_mark\"");
  } else if (cmd == "mem_purge") {
    // Oproznia pamieci podreczne zasobow silnika (tekstury, siatki, animacje); wczyta je ponownie, gdy beda potrzebne.
    if (zresMan) zresMan->PurgeCaches(nullptr);
    std::snprintf(resp, sizeof(resp), "{\"ok\":%s,\"command\":\"mem_purge\"}", zresMan ? "true" : "false");
  } else if (cmd == "memstat") {
    // Diagnostyka G-10 (2026-12-20, tylko odczyt): pamiec prywatna (commit) i working set PROCESU OBSLUGUJACEGO polecenia.
    // Pomiar z zewnatrz wybieral proces po sciezce i trafial na inna instancje gry; tu liczy sie proces, w ktorym
    // przeliczenie faktycznie sie odbylo (pid zwracany razem z wynikiem, do sprawdzenia stalosci pid miedzy iteracjami).
    PROCESS_MEMORY_COUNTERS_EX pmc;
    std::memset(&pmc, 0, sizeof(pmc));
    pmc.cb = sizeof(pmc);
    const BOOL memOk = GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc), sizeof(pmc));
    const std::string memWorld = CurrentWorldName();
    zCWorld* memWorldPtr = ogame ? ogame->GetWorld() : nullptr;
    const LightmapAudit audit = AuditLightmaps(memWorldPtr);
    std::snprintf(resp, sizeof(resp),
                  "{\"ok\":%s,\"command\":\"memstat\",\"pid\":%lu,\"private_mb\":%.1f,\"working_set_mb\":%.1f,\"world\":\"%s\",\"lightmaps_live\":%zu,\"lightmaps_referenced\":%zu,\"lightmaps_unreferenced\":%zu,\"lightmaps_refcount_wrong\":%zu,\"lightmaps_refcount_low\":%zu,\"lightmap_polys\":%zu,\"lightmaps_shared\":%zu,\"lightmaps_dangling\":%zu,\"lightmap_ctors\":%zu,\"lightmap_dtors\":%zu,\"feature_copies\":0}",
                  memOk ? "true" : "false", static_cast<unsigned long>(GetCurrentProcessId()),
                  memOk ? pmc.PrivateUsage / 1048576.0 : -1.0, memOk ? pmc.WorkingSetSize / 1048576.0 : -1.0, memWorld.c_str(),
                  audit.live, audit.referenced, audit.unreferenced, audit.refcount_wrong, audit.refcount_low, audit.polys_with_map,
                  audit.shared_maps, audit.dangling, g_lightmapCtors, g_lightmapDtors);
  } else if (cmd == "sky_refresh") {
    // Diagnostyka G-18 (2026-12-20): przelicza zależności nieba (UpdateWorldDependencies) po zmianie pory dnia.
    oCWorld* skyWorld = ogame ? dynamic_cast<oCWorld*>(ogame->GetGameWorld()) : nullptr;
    zCSkyControler_Outdoor* sky = skyWorld ? dynamic_cast<zCSkyControler_Outdoor*>(skyWorld->skyControlerOutdoor) : nullptr;
    if (!sky) {
      std::snprintf(resp, sizeof(resp), "{\"ok\":false,\"command\":\"sky_refresh\",\"error\":\"no_outdoor_sky\"}");
    } else {
      sky->UpdateWorldDependencies();
      std::snprintf(resp, sizeof(resp), "{\"ok\":true,\"command\":\"sky_refresh\",\"master_time\":%.6f}", sky->masterTime);
    }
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
      // Dwie klatki przed kopia bufora przedniego: przy podwojnym buforowaniu pierwsza kopia moze byc poprzednia klatka.
      game->Render();
      game->RenderBlit();
      game->Render();
      game->RenderBlit();
      const std::string err = CaptureFrontBufferTga(file);
      g_inCommand = false;
      if (err.empty())
        wsprintfA(resp, "{\"ok\":true,\"command\":\"shot\",\"file\":\"zenbridge-shots\\\\%s\"}", file.c_str());
      else
        wsprintfA(resp, "{\"ok\":false,\"command\":\"shot\",\"error\":\"%s\"}", err.c_str());
    }
  } else if (cmd.rfind("preview ", 0) == 0) {
    // preview <file.tga> [max]: jedna klatka (jak shot) oraz lista VObow z rzutem ekranowym srodka
    // i prostokatem bounding boxa. Lista trafia do System\zenbridge-preview.json.
    // Uwaga: w pliku jest rzut (projekcja), a nie potwierdzona widocznosc w renderze (to zadanie A3).
    // tree_index to kolejnosc przejscia po globalVobTree - NIE jest stabilnym identyfikatorem (A2).
    std::string rest = cmd.substr(8);
    std::string file = rest;
    int maxCount = 500;
    const size_t sp = rest.find(' ');
    if (sp != std::string::npos) {
      file = rest.substr(0, sp);
      const int m = std::atoi(rest.c_str() + sp + 1);
      if (m > 0) maxCount = m;
    }
    oCGame* game = ogame;
    oCWorld* world = (game && game->GetGameWorld()) ? dynamic_cast<oCWorld*>(game->GetGameWorld()) : nullptr;
    zCCamera* cam = game ? game->GetCamera() : nullptr;
    if (!world || !cam || file.empty()) {
      wsprintfA(resp, "{\"ok\":false,\"command\":\"preview\",\"error\":\"no_world_camera_or_file\"}");
    } else {
      g_inCommand = true;
      game->Render();
      game->RenderBlit();
      game->Render();
      game->RenderBlit();
      const std::string err = CaptureFrontBufferTga(file);
      g_inCommand = false;
      if (!err.empty()) {
        wsprintfA(resp, "{\"ok\":false,\"command\":\"preview\",\"error\":\"%s\"}", err.c_str());
      } else {
        cam->Activate();
        const float vx = (float)cam->vpData.xmin, vy = (float)cam->vpData.ymin;
        const float vw = (float)cam->vpData.xdim, vh = (float)cam->vpData.ydim;
        auto esc = [](const std::string& s) {
          std::string o;
          for (char c : s) {
            if (c == '"' || c == '\\') { o += '\\'; o += c; }
            else if (static_cast<unsigned char>(c) < 0x20) o += ' ';
            else o += c;
          }
          return o;
        };
        char head[640];
        std::snprintf(head, sizeof(head),
                      "{\"ok\":true,\"command\":\"preview\",\"viewport\":[%.0f,%.0f,%.0f,%.0f],\"image\":\"zenbridge-shots\\\\%s\",\"objects\":[",
                      vx, vy, vw, vh, esc(file).c_str());
        std::string json = head;
        int count = 0, inView = 0, index = -1;
        std::vector<zCTree<zCVob>*> stack;
        if (world->globalVobTree.firstChild) stack.push_back(world->globalVobTree.firstChild);
        while (!stack.empty()) {
          zCTree<zCVob>* node = stack.back();
          stack.pop_back();
          for (zCTree<zCVob>* n = node; n; n = n->next) {
            ++index;
            zCVob* v = n->data;
            if (v) {
              zVEC3 origin;
              v->GetPositionWorld(origin[0], origin[1], origin[2]);
              zVEC3 oc = cam->camMatrix * origin;
              const bool centerFront = oc[2] > 0;
              float cx = 0, cy = 0;
              if (centerFront) cam->Project(&oc, cx, cy);
              zTBBox3D bb = v->GetBBox3DLocal();
              zVEC3 rx = v->GetRightVectorWorld(), ry = v->GetUpVectorWorld(), rz = v->GetAtVectorWorld();
              float minx = 1e9f, miny = 1e9f, maxx = -1e9f, maxy = -1e9f;
              int front = 0;
              for (int c = 0; c < 8; ++c) {
                const float lx = (c & 1) ? bb.maxs[0] : bb.mins[0];
                const float ly = (c & 2) ? bb.maxs[1] : bb.mins[1];
                const float lz = (c & 4) ? bb.maxs[2] : bb.mins[2];
                zVEC3 w(origin[0] + rx[0] * lx + ry[0] * ly + rz[0] * lz,
                        origin[1] + rx[1] * lx + ry[1] * ly + rz[1] * lz,
                        origin[2] + rx[2] * lx + ry[2] * ly + rz[2] * lz);
                zVEC3 wc = cam->camMatrix * w;
                if (wc[2] <= 0) continue;
                float px = 0, py = 0;
                cam->Project(&wc, px, py);
                ++front;
                if (px < minx) minx = px;
                if (py < miny) miny = py;
                if (px > maxx) maxx = px;
                if (py > maxy) maxy = py;
              }
              // Prostokat boxa liczymy tylko, gdy caly box jest przed kamera (inaczej rzut jest niepelny).
              const bool boxWhole = front == 8;
              const bool centerIn = centerFront && cx >= vx && cx < vx + vw && cy >= vy && cy < vy + vh;
              const bool boxIn = boxWhole && maxx >= vx && minx < vx + vw && maxy >= vy && miny < vy + vh;
              if (centerIn || boxIn) {
                ++inView;
                if (count < maxCount) {
                  const char* cls = (v->_GetClassDef() && v->_GetClassDef()->className.ToChar())
                                        ? v->_GetClassDef()->className.ToChar() : "";
                  const char* nm = v->GetObjectName().ToChar();
                  const bool hasVisual = v->GetVisual() != nullptr;
                  char bboxText[160];
                  if (boxWhole) std::snprintf(bboxText, sizeof(bboxText), "[%.2f,%.2f,%.2f,%.2f]", minx, miny, maxx, maxy);
                  else std::snprintf(bboxText, sizeof(bboxText), "null");
                  // A3: widocznosc = promien kamera -> srodek obiektu (z zapasem 10%) nie trafia geometrii ani innego VOba blizej.
                  // visible: true / false / null (srodek poza przodem kamery). occluder: nazwa zaslaniajacego VOba lub "geometry".
                  const char* visText = "null";
                  std::string occluder;
                  if (centerFront) {
                    zVEC3 camPos;
                    cam->GetCamPos(camPos);
                    const zVEC3 toObj(origin[0] - camPos[0], origin[1] - camPos[1], origin[2] - camPos[2]);
                    const float objDist = std::sqrt(toObj[0] * toObj[0] + toObj[1] * toObj[1] + toObj[2] * toObj[2]);
                    world->TraceRayNearestHit(camPos, zVEC3(toObj[0] * 1.1f, toObj[1] * 1.1f, toObj[2] * 1.1f),
                                              static_cast<zCArray<zCVob*> const*>(nullptr), 0);
                    const zTTraceRayReport& rep = world->traceRayReport;
                    visText = "true";
                    if (rep.foundHit && rep.foundVob != v) {
                      const zVEC3& hp = rep.foundIntersection;
                      const float hd = std::sqrt((hp[0] - camPos[0]) * (hp[0] - camPos[0]) + (hp[1] - camPos[1]) * (hp[1] - camPos[1]) +
                                                 (hp[2] - camPos[2]) * (hp[2] - camPos[2]));
                      if (hd < objDist - 2.0f) {
                        visText = "false";
                        const char* on = rep.foundVob ? rep.foundVob->GetObjectName().ToChar() : nullptr;
                        occluder = (rep.foundVob && on && *on) ? on : "geometry";
                      }
                    }
                  }
                  char entry[1536];
                  std::snprintf(entry, sizeof(entry),
                                "%s{\"tree_index\":%d,\"name\":\"%s\",\"class\":\"%s\",\"has_visual\":%s,\"pos\":[%.2f,%.2f,%.2f],"
                                "\"center_front\":%s,\"center\":[%.2f,%.2f],\"depth\":%.2f,\"bbox\":%s,\"bbox_front_corners\":%d,"
                                "\"visible\":%s,\"occluder\":\"%s\"}",
                                count ? "," : "", index, esc(nm ? nm : "").c_str(), esc(cls).c_str(),
                                hasVisual ? "true" : "false", origin[0], origin[1], origin[2],
                                centerFront ? "true" : "false", cx, cy, oc[2], bboxText, front, visText, esc(occluder).c_str());
                  json += entry;
                  ++count;
                }
              }
            }
            if (n->firstChild) stack.push_back(n->firstChild);
          }
        }
        json += "]}";
        if (FILE* f = std::fopen(PluginFolderFile("zenbridge-preview.json").c_str(), "wb")) {
          std::fwrite(json.data(), 1, json.size(), f);
          std::fclose(f);
        }
        std::snprintf(resp, sizeof(resp),
                      "{\"ok\":true,\"command\":\"preview\",\"file\":\"zenbridge-shots\\\\%s\",\"json\":\"zenbridge-preview.json\",\"listed\":%d,\"in_view\":%d}",
                      esc(file).c_str(), count, inView);
      }
    }
  } else {
    wsprintfA(resp, "{\"ok\":false,\"error\":\"unknown_command\",\"command\":\"%s\"}", cmd.c_str());
  }
  WriteResponse(resp);
  AppendLog(resp);
}

// G-10: rejestr zywych map swiatla (zCLightMap_OnInit 0x005F8EA0, destruktor 0x005F8F60; G2 Addon).
// Konstruktor (0x005F8EA0) zwraca this w eax, wiec hak musi zwracac wartosc oryginalu (void zostawialby w eax smieci).
zCLightMap* __fastcall ZenBridgeLightMapInit(zCLightMap* self, void* edx);
auto LightMapInitHook = Union::CreateHook(reinterpret_cast<void*>(0x005F8EA0), &ZenBridgeLightMapInit, Union::HookType::Hook_Detours);
zCLightMap* __fastcall ZenBridgeLightMapInit(zCLightMap* self, void* edx) {
  zCLightMap* result = LightMapInitHook(self, edx);
  g_liveLightmaps.insert(self);
  ++g_lightmapCtors;
  return result;
}
void __fastcall ZenBridgeLightMapDtor(zCLightMap* self, void* edx);
auto LightMapDtorHook = Union::CreateHook(reinterpret_cast<void*>(0x005F8F60), &ZenBridgeLightMapDtor, Union::HookType::Hook_Detours);
void __fastcall ZenBridgeLightMapDtor(zCLightMap* self, void* edx) {
  g_liveLightmaps.erase(self);
  ++g_lightmapDtors;
  LightMapDtorHook(self, edx);
}

// A-03: tekstura z cacheOutLock (atlas lightmap) oddaje powierzchnie DirectDraw przed zniszczeniem; silnik sam tego nie robi.
// Pola zCTex_D3D (G2 Addon): 4Ch bit 2 = cacheOutLock, 8Ch = 0xDEADFACE dla poprawnego obiektu, D4h = pierwsza powierzchnia.
void __fastcall ZenBridgeTextureDtor(void* self, void* edx);
auto TextureDtorHook = Union::CreateHook(reinterpret_cast<void*>(0x00653930), &ZenBridgeTextureDtor, Union::HookType::Hook_Detours);
void __fastcall ZenBridgeTextureDtor(void* self, void* edx) {
  const auto* bytes = static_cast<const unsigned char*>(self);
  const auto word = [&](std::size_t at) { return *reinterpret_cast<const std::uint32_t*>(bytes + at); };
  if (g_reclaim && (bytes[0x4C] & 4) && word(0x8C) == 0xDEADFACEu && word(0xD4) != 0 && zrenderer) {
    reinterpret_cast<void(__thiscall*)(void*)>(0x00653990)(self);  // zCTex_D3D::ReleaseData
    ++g_surfacesReleased;
  }
  TextureDtorHook(self, edx);
}

// Przelacznik mgly podgladu: silnik wlacza mgle w kazdej klatce, wiec zmieniamy argument, a nie stan.
void __fastcall ZenBridgeSetFog(void* self, void* edx, int on);
auto SetFogHook = Union::CreateHook(reinterpret_cast<void*>(0x00651E80), &ZenBridgeSetFog, Union::HookType::Hook_Detours);
void __fastcall ZenBridgeSetFog(void* self, void* edx, int on) {
  ++g_fogCalls;
  if (g_fogOff && on) g_fogSaved = on;
  SetFogHook(self, edx, g_fogOff ? 0 : on);
}
void ApplyFogSwitch() {
  if (!zrenderer) return;
  if (g_fogOff) g_fogSaved = zrenderer->GetFog();
  SetFogHook(zrenderer, nullptr, g_fogOff ? 0 : g_fogSaved);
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
  ApplyHeldKey();
  ApplyRainHold();
  RenderBlitHook(self, vtable);
  ApplyRainHold();  // silnik mógł ustawić wagę w tej klatce
}

// Time freeze (freeze_world on|off): skips oCWorldTimer::Timer while enabled.
void __fastcall ZenBridgeWorldTimer(oCWorldTimer* self, void* edx);
auto WorldTimerHook = Union::CreateHook(
    SIGNATURE_OF(&oCWorldTimer::Timer), &ZenBridgeWorldTimer, Union::HookType::Hook_Detours);

void __fastcall ZenBridgeWorldTimer(oCWorldTimer* self, void* edx) {
  if (g_freezeWorldTimer) return;
  WorldTimerHook(self, edx);
}

// Diagnostyka NPC (B6): liczy wywolania oCSpawnManager::CheckInsertNpcs przez petle swiata.
void __fastcall ZenBridgeCheckInsertNpcs(oCSpawnManager* self, void* edx);
auto CheckInsertNpcsHook = Union::CreateHook(
    SIGNATURE_OF(&oCSpawnManager::CheckInsertNpcs), &ZenBridgeCheckInsertNpcs, Union::HookType::Hook_Detours);
void __fastcall ZenBridgeCheckInsertNpcs(oCSpawnManager* self, void* edx) {
  ++g_checkInsertNpcsCalls;
  CheckInsertNpcsHook(self, edx);
}

}  // namespace GOTHIC_NAMESPACE

#undef GOTHIC_NAMESPACE
HOOKSPACE(Global, true);

// Diagnostic: logs the code and the offset (relative to the game executable) of the first exceptions raised
// anywhere in the process, so a crash can be matched to a function with the names of the Addon executable.
static LONG CALLBACK ZbLogFirstExceptions(EXCEPTION_POINTERS* info) {
  static int logged = 0;
  if (info && info->ExceptionRecord && logged < 20) {
    ++logged;
    const auto addr = reinterpret_cast<std::uintptr_t>(info->ExceptionRecord->ExceptionAddress);
    const auto base = reinterpret_cast<std::uintptr_t>(GetModuleHandleA(nullptr));
    char buf[256];
    std::snprintf(buf, sizeof buf, "zenbridge-native: exception code=%08lx addr=%p offset=0x%08llx",
                  static_cast<unsigned long>(info->ExceptionRecord->ExceptionCode),
                  reinterpret_cast<void*>(addr), static_cast<unsigned long long>(addr - base));
    AppendLog(buf);
  }
  return EXCEPTION_CONTINUE_SEARCH;
}

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID /*reserved*/) {
  switch (reason) {
    case DLL_PROCESS_ATTACH:
      DisableThreadLibraryCalls(module);
      AppendLog("zenbridge-native: DLL_PROCESS_ATTACH");
      AddVectoredExceptionHandler(1, ZbLogFirstExceptions);
      break;
    case DLL_PROCESS_DETACH:
      AppendLog("zenbridge-native: DLL_PROCESS_DETACH");
      break;
    default:
      break;
  }
  return TRUE;
}
