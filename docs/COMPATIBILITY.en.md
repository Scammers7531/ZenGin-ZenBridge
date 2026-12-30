# Compatibility

[Wersja polska](COMPATIBILITY.md)

Version 1.0.0-rc.2 — scope documented in [README.en.md](../README.en.md), [APP.en.md](APP.en.md) and [limitations](KNOWN_LIMITATIONS.en.md).

| Component | Status |
|---|---|
| Gothic II: Night of the Raven 2.6 | Target; edit/save/reopen, geometry and light compilation and native preview tested on original world copies on a developer machine. Not all worlds/classes tested. |
| Union 1.0m | Required for native preview and compilation; not needed by offline backend. |
| Windows 10/11 | Package with an installer, x64 offline backend and x86 plugin. Checked on Windows 10 and on the CI server, not on a fresh Windows 11. |
| Linux | Offline backend CI (GCC, sanitizers); not native preview. |
| G2MDK / SystemPack | No separate compatibility guarantee. |
| Gothic I / Gothic II Classic / other versions | Not declared supported. |

A successful build does not prove engine compatibility. Saving remains experimental. Saving a mod world was checked on Archolos (ASCII); GO3 awaits a repeated test.
