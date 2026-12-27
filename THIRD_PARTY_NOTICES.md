# Third-party notices / Informacje o komponentach stron trzecich

**PL:** Kod ZenBridge jest na licencji MIT ([LICENSE](LICENSE)). Komponenty z tabeli zachowują własne licencje. Ich pełne teksty są w [third_party/licenses](third_party/licenses), a paczka przenośna zawiera je w tym samym miejscu. Wszystkie te licencje pozwalają na dystrybucję razem z kodem MIT pod warunkiem dołączenia not; żaden dołączany komponent nie jest na licencji typu copyleft (GPL, LGPL).

**EN:** ZenBridge code is under the MIT licence ([LICENSE](LICENSE)). The components in the table keep their own licences. The full texts are in [third_party/licenses](third_party/licenses), and the portable package has them in the same place. All of them allow distribution together with MIT code as long as the notices are included; no bundled component is under a copyleft licence (GPL, LGPL).

| Komponent / Component | Licencja / Licence | Gdzie / Where | Tekst / Text |
|---|---|---|---|
| ZenKit, rev. `b2fb9e19` + `patches/zenkit` | MIT, © GothicKit Contributors | `bin/zenbridge-offline.exe` | `ZenKit-MIT.txt` |
| libsquish (via ZenKit) | MIT, © 2006 Simon Brown | `bin/zenbridge-offline.exe` | `libsquish-MIT.txt` |
| nlohmann/json 3.11.3 | MIT, © Niels Lohmann | `bin/zenbridge-offline.exe` | `nlohmann-json-MIT.txt` |
| Union API, rev. `167c5573` | BSD-3-Clause, © 2025 Gratt & Union Team | `bin/ZenBridgeNative.dll` | `Union-API-BSD-3-Clause.txt` |
| Gothic API, rev. `6e554b0a` | BSD-3-Clause, © 2025 Gratt & Union Team | `bin/ZenBridgeNative.dll` | `Gothic-API-BSD-3-Clause.txt` |
| Microsoft Detours (via Union API) | MIT, © Microsoft | `bin/ZenBridgeNative.dll` | `Microsoft-Detours-MIT.txt` |
| zlib (via Union API) | zlib | `bin/ZenBridgeNative.dll` | `zlib.txt` |
| libogg, libvorbis (via Union API) | BSD-3-Clause, © Xiph.Org Foundation | `bin/ZenBridgeNative.dll` | `libogg-BSD-3-Clause.txt`, `libvorbis-BSD-3-Clause.txt` |
| SpacerNET_Union, SpacerNET_Interface | MIT, © 2023 Liker | wtyczka odtwarza kolejność wywołań silnika, a program format `spawnlist_spacernet.txt`; plików nie skopiowano / the plugin follows its order of engine calls and the program its `spawnlist_spacernet.txt` format; no files were copied | `SpacerNET-MIT.txt` |
| Python 3.12 (embedded) | PSF-2.0; w pliku także / also OpenSSL, SQLite, libffi, bzip2, xz | `runtime/python` | `runtime/python/LICENSE.txt` |
| doctest | MIT, © Viktor Kirilov | tylko testy, poza paczką / tests only, not in the package | `doctest-MIT.txt` |

## Poza licencją MIT / Not covered by the MIT licence

- **Gothic II:** ZenBridge nie zawiera plików gry. Grafika widoczna na zrzutach w `docs/images/` należy do właścicieli praw i tylko ilustruje działanie narzędzia. / ZenBridge contains no game files. The art visible in the `docs/images/` screenshots belongs to its rights holders and only illustrates how the tool works.
- **Union 1.0m:** osobny program, nie jest dołączany; instalator kopiuje go z plików użytkownika. / A separate program, not bundled; the installer copies it from the user's own files.
- **Microsoft Visual C++ Runtime:** nie jest dołączany; użytkownik instaluje go od Microsoftu. / Not bundled; the user installs it from Microsoft.
- **`patches/zenkit`, `research/zenkit-probe/*.patch`:** prace pochodne ZenKit na jego licencji MIT (`patches/zenkit/LICENSE-ZenKit.md`). / Derivative works of ZenKit under its MIT licence.
- **Logo ZenKit** (`assets/logo.svg` w źródłach ZenKit) ma odrębną licencję CC BY-NC 4.0. ZenBridge go nie zawiera; nie dołączaj go do dystrybucji komercyjnych bez zgody. / **The ZenKit logo** (`assets/logo.svg` in the ZenKit sources) has a separate CC BY-NC 4.0 licence. ZenBridge does not contain it; do not include it in commercial distributions without permission.

## Przeanalizowane, bez użycia kodu / Reviewed, no code used

Phoenix Studio (MIT). AST World Editor i UnionProject nie mają licencji i nie zostały użyte. / Phoenix Studio (MIT). AST World Editor and UnionProject have no licence and were not used.
