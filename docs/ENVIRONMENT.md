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
| CMake, Ninja, Python, Clang, .NET SDK | Nie znaleziono w PATH ani sprawdzonych lokalizacjach. |
| 7-Zip, GothicVDFS | Nie znaleziono w PATH. |
| Union SDK / Union runtime | Nie zidentyfikowano w kopii gry. |

## DevBridge

DevBridge buduje DLL dla Windows x86 w C++20. Używa MSVC x86, CMake z Ninja oraz Windows SDK. Gothic API i Union API są przypiętymi submodułami DevBridge. To punkt odniesienia do inwentaryzacji, nie decyzja o architekturze ZenBridge. ZenBridge ma docelowo posiadać własne, niezależne zależności.

Użytkownik gotowego wydania nie powinien potrzebować kompilatora. Wymagania deweloperskie zostaną ustalone po audycie.

## Weryfikacja

Nie zainstalowano ani nie przetestowano MSVC, MSBuild, Windows SDK, CMake lub Ninja. Nie skompilowano testowego programu x86 ani projektu CMake. Podczas ostatniego sprawdzenia na dysku C: było około 8,97 GiB wolnego miejsca; sprawdź je ponownie przed instalacją toolchainu.
