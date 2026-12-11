// Prototyp badawczy ZenBridge: uruchamia Gothic2.exe z kopii testowej i wstrzykuje DLL przez LoadLibraryW.
// Uruchamiany tylko na kopii sandbox/engine-test/game. Nie modyfikuje plików gry.
//
// Kompilacja (x86):  cl /nologo /O2 /EHsc inject.cc /Fe:inject.exe
// Użycie:            inject.exe <ścieżka do Gothic2.exe> <ścieżka do DLL> [opóźnienie_ms]

#include <windows.h>
#include <cstdio>
#include <string>

int wmain(int argc, wchar_t** argv) {
    if (argc < 3) {
        std::fwprintf(stderr, L"usage: inject.exe <Gothic2.exe> <dll> [delay_ms]\n");
        return 2;
    }
    std::wstring exe = argv[1];
    std::wstring dll = argv[2];
    DWORD delay = argc > 3 ? static_cast<DWORD>(_wtoi(argv[3])) : 3000;

    std::wstring dir = exe.substr(0, exe.find_last_of(L"\\/"));
    STARTUPINFOW si {};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi {};
    std::wstring cmd = L"\"" + exe + L"\"";
    if (!CreateProcessW(exe.c_str(), &cmd[0], nullptr, nullptr, FALSE, 0, nullptr, dir.c_str(), &si, &pi)) {
        std::fwprintf(stderr, L"CreateProcess failed: %lu\n", GetLastError());
        return 1;
    }
    std::fwprintf(stdout, L"started pid=%lu\n", pi.dwProcessId);
    Sleep(delay);  // poczekaj, aż proces zainicjalizuje moduły

    size_t bytes = (dll.size() + 1) * sizeof(wchar_t);
    void* remote = VirtualAllocEx(pi.hProcess, nullptr, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remote || !WriteProcessMemory(pi.hProcess, remote, dll.c_str(), bytes, nullptr)) {
        std::fwprintf(stderr, L"remote write failed: %lu\n", GetLastError());
        return 1;
    }
    auto loadLib = reinterpret_cast<LPTHREAD_START_ROUTINE>(
        GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW"));
    HANDLE thread = CreateRemoteThread(pi.hProcess, nullptr, 0, loadLib, remote, 0, nullptr);
    if (!thread) {
        std::fwprintf(stderr, L"CreateRemoteThread failed: %lu\n", GetLastError());
        return 1;
    }
    WaitForSingleObject(thread, 10000);
    DWORD exitCode = 0;
    GetExitCodeThread(thread, &exitCode);
    std::fwprintf(stdout, L"LoadLibraryW returned module handle=0x%08lX\n", exitCode);
    CloseHandle(thread);
    return exitCode ? 0 : 3;
}
