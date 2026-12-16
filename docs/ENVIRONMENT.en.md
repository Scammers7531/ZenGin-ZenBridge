# Development environment and portability

[Wersja polska](ENVIRONMENT.md) — the Polish version is authoritative.

Verified on 2026-12-11. This describes the environment; it is not a ZenBridge technology decision.

## Layout

The whole ZenBridge environment lives in one folder (except the system toolchain). "Git" says whether the folder is part of the public repository.

| Folder | Purpose | Git | State |
|---|---|---|---|
| `docs/` | Project documentation (PL and EN) | yes | ready |
| `scripts/` | Environment and build scripts | yes | `verify-toolchain.ps1` |
| `src/` | ZenBridge source code | yes | `app/` program, `offline/` backend, `native/` plugin |
| `tests/` | Automated tests | yes | `offline/`, `app/`, `native/` |
| `third_party/` | Approved bundled dependencies | yes | empty — none approved |
| `examples/` | Public examples (no game data) | yes | `agent/` |
| `config/` | Local config (`config/local.*` ignored) | partly | none |
| `tools/` | Future ZenBridge client tools | yes | empty; ignored `tools/local/` holds GothicVDFS 2.6 (research tool) |
| `research/` | Limited research prototypes (not product code) | yes | `zenkit-probe/` |
| `reference/` | Reference material, engine APIs, G2MDK installers | no | ~0.50 GB |
| `game/` | Gothic II 2.6 test copy (read-only) | no | ~3.99 GB |
| `sandbox/` | Test worlds and experiment outputs | no | `worlds/` ~0.51 GB (originals 236 MB + round-trip 270 MB) |
| `backups/` | Backups before writes | no | empty |
| `build/` | Working builds (reproducible) | no | `toolchain-check/`, `research/` (ZenKit copy and prototype build, ~0.13 GB) |
| `logs/` | Local reports and research results | no | preparation reports |

There are no official releases or archived artifacts yet; folders for them (e.g. `release/`) will be added when needed.

## Required tools (shared toolchain)

Installed system-wide and shared with DevBridge. ZenBridge keeps **no** local copies and changes nothing in them.

| Tool | Verified version | Discovery |
|---|---|---|
| Visual Studio Build Tools 2022 | 17.14.46 (Release channel) | `vswhere` |
| MSVC | 14.44.35207 (cl 19.44.35230), Hostx64/x86 and x64 | `vcvarsall.bat x64_x86` |
| Windows SDK | 10.0.22621.0 | `vcvarsall` (`WindowsSDKVersion`) |
| CMake | 3.31.9 (`C:\Program Files\CMake`, on PATH) | PATH |
| Ninja | 1.12.1 (bundled with Build Tools, VC.CMake.Project) | PATH after `vcvarsall` |
| Git | 2.56.1.windows.2 | PATH |
| PowerShell | 7.7.1 | PATH |

Not found: Python, Clang, .NET SDK, GitHub CLI, 7-Zip, GothicVDFS. None is currently required. DevBridge requires CMake ≥ 3.24 and uses C++20 with MSVC x86 — a reference point, not a ZenBridge decision.

End users of a future release should not need a compiler or SDK.

## Setup

1. Install (or confirm) Visual Studio Build Tools 2022 with "Desktop development with C++" (MSVC x86/x64, Windows SDK, CMake tools), CMake ≥ 3.24, Git and PowerShell 7.
2. Clone the repository or move the environment archive (below).
3. Run `pwsh -File scripts/verify-toolchain.ps1`. It discovers tools automatically — no machine-specific paths.
4. Provide your own Gothic II: Night of the Raven 2.6 copy in `game/` (see [test environment](TEST_ENVIRONMENT.en.md)). Never modify the original installation.
5. Put any local paths in `config/local.*` (ignored by Git).

## Build

ZenBridge has no code to build yet. Only the environment check exists:

```powershell
pwsh -File scripts/verify-toolchain.ps1 -Clean
```

It loads the x86 environment, generates a temporary C++20 program in `build/toolchain-check/`, builds it with CMake + Ninja, runs it and checks the PE machine (0x14C = x86). The result goes to `build/toolchain-check/result.json`. This tests the toolchain, not ZenBridge features. The product build will be documented after the architecture decision.

## Tests

- Automated tests (offline backend and program): `ctest --test-dir build -C Release --output-on-failure`; CI runs the same.
- Scenarios in Gothic II: [APP.en.md, Tests](APP.en.md#tests). Rules: [TEST_ENVIRONMENT.en.md](TEST_ENVIRONMENT.en.md).

## Moving to another computer

1. Install the toolchain from "Required tools".
2. Copy the whole ZenBridge folder (ZIP/7z archive or `robocopy /E /COPY:DAT`). It includes `.git`, docs, reference material, the game test copy and local reports.
3. Alternatively clone the public repository and provide the ignored folders separately: `game/` (your own game copy), `reference/` (re-fetch revisions from [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json)), `logs/`.
4. Run `scripts/verify-toolchain.ps1`. `build/` can be deleted and regenerated.
5. Check `git status` and any `config/local.*`.

The project does not depend on any AI agent's cache, memory or configuration.

## Full backup

1. Close processes using project files.
2. `git status` — note or commit changes locally (no push).
3. Copy the whole ZenBridge folder including hidden `.git`, e.g.:
   ```powershell
   robocopy <ZenBridge> <target>\ZenBridge /E /COPY:DAT /DCOPY:DAT /R:2 /W:2
   ```
   or archive it. `build/` may be skipped (reproducible).
4. Verify: file count, size, optionally SHA-256 (manifest example: `logs/game-pre-g2mdk-hashes.json`), and `git -C <copy> fsck`.
5. Never publish the backup — it contains game files.

Size on 2026-12-11 after cleanup and ZenKit research: ~5.13 GB (5,129,693,421 B, 14,500 files), including `game/` 3.99 GB, `sandbox/` 0.51 GB, `reference/` 0.50 GB, `build/` 0.13 GB. `sandbox/worlds/roundtrip/` and `build/` are reproducible.

## Toolchain preparation history

See the Polish version for the full history. Summary: local CMake 4.5.1/Ninja 1.13.2 and an offline Build Tools layout were prepared earlier when no system compiler existed; the offline install could not complete without UAC. Build Tools 17.14.46, MSVC 14.44.35207, Windows SDK 10.0.22621, CMake 3.31.9, Git 2.56.1 and PowerShell 7.7.1 were later installed system-wide (during DevBridge preparation, from the online channel). On 2026-12-11 the x86 C++20 check passed with system tools only, and the redundant local copies (1,681,146,442 B) were moved to `ZenBridge - DO USUNIĘCIA` on the Desktop with a `MANIFEST.txt`.
