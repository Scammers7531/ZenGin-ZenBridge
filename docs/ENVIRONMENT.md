# Środowisko programistyczne

Inwentaryzacja z 10.12.2026. To zapis stanu lokalnego, a nie wybór technologii ZenBridge.

| Narzędzie | Stan |
|---|---|
| Git | Dostępny; 2.56.0.windows.4. |
| PowerShell | Dostępny; 7.7.0. |
| Node.js | Dostępny w zarządzanym środowisku Codex; nie ustalono jako zależności projektu. |
| GitHub CLI (gh) | Nie znaleziono w PATH. Do publikacji służy połączenie GitHub. |
| Visual Studio / Build Tools, MSVC, MSBuild | Nie znaleziono w sprawdzonych ścieżkach ani w PATH. |
| Windows SDK | Nie znaleziono w sprawdzonych lokalizacjach. |
| CMake | Lokalnie w tools/local: wersja 4.5.1; oficjalny ZIP zweryfikowany SHA-256. |
| Ninja | Lokalnie w tools/local: wersja 1.13.2; ZIP zweryfikowany SHA-256. |
| Python, Clang, .NET SDK | Nie znaleziono w PATH ani sprawdzonych lokalizacjach. |
| 7-Zip, GothicVDFS | Nie znaleziono w PATH. |
| Union SDK / Union runtime | Nie zidentyfikowano w kopii gry. |

## DevBridge

DevBridge buduje DLL dla Windows x86 w C++20. Używa MSVC x86, CMake z Ninja oraz Windows SDK. Gothic API i Union API są przypiętymi submodułami DevBridge. To punkt odniesienia do inwentaryzacji, nie decyzja o architekturze ZenBridge. ZenBridge ma docelowo posiadać własne, niezależne zależności.

Użytkownik gotowego wydania nie powinien potrzebować kompilatora. Wymagania deweloperskie zostaną ustalone po audycie.

## Weryfikacja

CMake 4.5.1 i Ninja 1.13.2 pobrano z oficjalnych wydań i rozpakowano lokalnie. Sumy SHA-256 zgodne: CMake BFE6EADB245DC8213E0D3FEEA316B520CB2AAE92F5667FFD76059BA6B05C430C; Ninja 07FC8261B42B20E71D1720B39068C2E14FFCEE6396B76FB7A795FB460B78DC65. Konfiguracja CMake z generatorem Ninja oraz prosty cel niestandardowy przeszły. Nie skompilowano C++; MSVC, MSBuild i Windows SDK pozostają niedostępne. Podczas ostatniego sprawdzenia przed pobraniem toolchainu na dysku C: było około 8,97 GiB wolnego miejsca.
