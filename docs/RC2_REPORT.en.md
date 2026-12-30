# Report on the candidate 1.0.0-rc.2

[Polska wersja](RC2_REPORT.md)

Date: 2026-12-30. RC2 fixes the errors found when the public RC1 was tried on the GO3 mod and in the second audit. Labels: **[game]** real Gothic II NotR on a test copy, **[package]** the real offline program without the game, **[test]** automated test.

**Compatibility with GO3 is not confirmed yet.** We did not have the original world. We reproduced the errors on a world of similar size and on the Archolos mod, which had the same two differences. Steps to repeat on GO3: [RC1_GO3_REPORT.en.md](RC1_GO3_REPORT.en.md#to-repeat-on-the-original-go3).

## What changed

Full list: [CHANGELOG.en.md](../CHANGELOG.en.md). Most important for work on mods:

- worlds made in the Spacer are saved without changing `visualCamAlign` and the `oCWorld` version;
- a normal shutdown does not delete the files needed to recover the session;
- very large worlds no longer give a damaged BIN_SAFE file;
- `changeset_apply` rejects a wrong changeset as a whole, before the first change;
- pixels match the image also on a screen without the configured resolution.

The integrity check has not been weakened.

## Tests

| Test | Result |
|---|---|
| Regression in the game, 53 items (`scripts/app/regression.py`) | 45 passed at once, 7 after corrections, 1 did not belong to this list, see below |
| Offline and program tests **[test]** | 180/180 offline cases, 244 program tests |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, Windows package | green for the release commit |
| Saving mods: a GO3-like world, the source and two saves compared by the engine itself **[game]** | 23/23 |
| OLDWORLD, NEWWORLD, ADDONWORLD: unchanged save as BIN_SAFE and ASCII **[package]** | 0 differences |
| Archolos: saved as ASCII and reopened **[package]** | 0 differences; BIN_SAFE refuses (`format_limit`) |
| Package in isolation | 22/22 |
| Package: real installation, game, edit, save **[game]** | 20/20; the original game untouched |

The regression ran from 2026-12-29 19:37 to 2026-12-30 04:32 on commit `ae1583c`. The offline backend and the plug-in in the package are the same files as in the regression. Changed since then: the pixel conversion in `engine_backend.py`, test scripts and documentation; all failed items and those that use pixels were repeated.

### Items that failed the first time

| Test | Result | Cause |
|---|---|---|
| `scenario_agent.py` | 65/68 | **program error:** a screen without the 1600×900 mode, pixels computed for the wrong size; fixed |
| `scenario_view_range.py` | 8/9 | the same error |
| `scenario_geometry.py` (house, OLDWORLD, occluders) | 96/99 | the same error; then also a measurement error at the wall caused by sparse samples |
| `scenario_mesh_edits.py` | 67/71 | test error: the engine itself switches the blending of portals; the OLDWORLD part was repeated (37/37), the NEWWORLD part passed at once |
| `scenario_g20_external_3ds.py` | 14/17 | test error: the character was placed exactly on the shared edge of two triangles, where the engine lets it through ([limitations](KNOWN_LIMITATIONS.en.md)); an identical file and RC1 behave the same |
| `scenario_editing_tools.py` | 62/63 | test error: too few samples on a slow computer |
| `scenario_bsp_repair.py` | 0/1 | test error: world name taken by an earlier run; then 8/8 |
| `suite_effects.py` | did not start | does not belong to this list; it runs in `ctest` |

## Known limitations

[KNOWN_LIMITATIONS.en.md](KNOWN_LIMITATIONS.en.md). The main ones: saving worlds is experimental, so work on copies; the worlds Velaya and Golden Gate still cannot be saved (the program refuses and does not change the file); worlds above about 65 thousand objects only as ASCII; not tested on a fresh Windows 11.
