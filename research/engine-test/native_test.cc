// Prototyp badawczy ZenBridge: minimalny test natywnego wczytania i zapisu świata w Gothic II NotR 2.6 (fix).
// Uruchamiany WYŁĄCZNIE w kopii testowej sandbox/engine-test/game, po wstrzyknięciu przez inject.exe.
// Adresy pochodzą z reference/apis/gothic-api (Gothic_II_Addon). Każdy krok zapisuje wpis do logu PRZED wykonaniem,
// więc w razie awarii widać, na którym kroku silnik przestał działać.
//
// Kompilacja (x86, Visual Studio Build Tools):
//   cl /nologo /LD /O2 /MD /EHsc /W3 /I <detours>/src native_test.cc <detours.lib> /Fe:native_test.dll

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <detours.h>
#include <cstdio>

namespace {

// Adresy z reference/apis/gothic-api/ZenGin/Gothic_II_Addon (zCall).
typedef void(__thiscall* RunFn)(void* self);
typedef void(__thiscall* ZStringInitFn)(void* self, const char* text);
typedef void(__thiscall* LoadGameFn)(void* self, int slot, void* name);
typedef void(__thiscall* SaveWorldFn)(void* self, void* name, int mode, int noMesh, int binary);

RunFn oRun = reinterpret_cast<RunFn>(0x00425830);                   // CGameManager::Run (glowna petla, wywolywana w kazdej iteracji, takze w menu)
ZStringInitFn zstring_init = reinterpret_cast<ZStringInitFn>(0x004010C0); // zSTRING_OnInit(char const*)
LoadGameFn load_game = reinterpret_cast<LoadGameFn>(0x006C65A0);       // oCGame::LoadGame(int, zSTRING const&)
SaveWorldFn save_world = reinterpret_cast<SaveWorldFn>(0x006C4EF0);    // oCGame::SaveWorld(zSTRING const&, mode, int, int)
void** g_ogame = reinterpret_cast<void**>(0x00AB0884);                  // oCGame* ogame

const int kWarmupFrames = 900;          // liczba wywolan Run przed testem (menu/intro moze trwac dlugo)
const int kZWldEditorCompiled = 1;      // zWLD_SAVE_EDITOR_COMPILED
// Ścieżka względna do katalogu roboczego gry (np. game\System w kopii testowej); bez ścieżek maszyny.
const char kLogPath[] = "engine-test-log.txt";
const char kWorldIn[] = "OLDWORLD_TEST_IN.ZEN";
const char kWorldOut[] = "OLDWORLD_TEST_OUT.ZEN";

int g_frames = 0;
bool g_done = false;

void Log(const char* text) {
    FILE* f = nullptr;
    if (fopen_s(&f, kLogPath, "a") == 0 && f) {
        std::fprintf(f, "[%lu] %s\n", GetTickCount(), text);
        std::fclose(f);
    }
}

// Obiekt zSTRING ma 16 bajtów (allocater, vector, length, reserved) — patrz zString.h.
struct ZStringBuf {
    unsigned char raw[16];
};

void RunTest() {
    Log("RunTest: start");
    void* game = *g_ogame;

    ZStringBuf in {};
    zstring_init(&in, kWorldIn);
    Log("LoadGame(-2, OLDWORLD_TEST_IN.ZEN): calling");
    load_game(game, -2, &in);
    Log("LoadGame: returned");

    ZStringBuf out {};
    zstring_init(&out, kWorldOut);
    Log("SaveWorld(OLDWORLD_TEST_OUT.ZEN, EDITOR_COMPILED, false, true): calling");
    save_world(game, &out, kZWldEditorCompiled, 0, 1);
    Log("SaveWorld: returned");

    Log("RunTest: done");
}

void __fastcall HookedRun(void* self, void* /*edx*/) {
    oRun(self);
    ++g_frames;
    if (g_frames == 1) Log("first CGameManager::Run call seen");
    if (g_frames % 300 == 0) {
        char line[64];
        std::snprintf(line, sizeof(line), "frames=%d ogame=%p", g_frames, *g_ogame);
        Log(line);
    }
    if (!g_done && g_frames >= kWarmupFrames && *g_ogame != nullptr) {
        g_done = true;
        // Bez obsługi SEH: wyjątek zakończy grę, a ostatni wpis logu wskaże krok, na którym wystąpił.
        RunTest();
    }
}

DWORD WINAPI InstallHook(LPVOID) {
    DetourTransactionBegin();
    DetourUpdateThread(GetCurrentThread());
    DetourAttach(reinterpret_cast<PVOID*>(&oRun), reinterpret_cast<PVOID>(&HookedRun));
    LONG rc = DetourTransactionCommit();
    Log(rc == NO_ERROR ? "hook installed" : "hook install FAILED");
    return 0;
}

}  // namespace

BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(module);
        Log("DLL attached");
        CreateThread(nullptr, 0, InstallHook, nullptr, 0, nullptr);
    }
    return TRUE;
}
