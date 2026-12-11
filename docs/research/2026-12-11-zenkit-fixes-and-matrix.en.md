# Research: ZenKit write fixes, 180 exports, 104 UI callbacks, feature matrix — summary

[Polska wersja (obowiązująca)](2026-12-11-zenkit-fixes-and-matrix.md) · Date: 2026-12-11. The Polish report is authoritative.

- Seven write defects were fixed in an isolated research copy of ZenKit 1.3.0. The changes are in `research/zenkit-probe/zenkit-write-fixes.patch` (12 files, including the MSVC `strftime` fix). The reference copy is unchanged.
- Round-trip on all six worlds: no reader errors, and VOb count, hierarchy, WayNet, mesh, materials and BSP match the originals. Differing dump lines fell from about 15k–43k to 63–235 per world (NK) and 63–219 (G2 NEWWORLD).
- Still open: `dataRaw` records (14–49 per world), the camera keyframe `originalPose` (20–34), a B020 header length change, and the chunk C000. Boolean `0xFFFFFFFF` → `1` and colour lists written as RGB are representation changes, not data loss (hypothesis for the engine, to be tested).
- SpacerNET_Union exports 180 `Extern_*` functions (the earlier count of 181 came from a different pattern). The 104 callbacks are UI calls into the C# interface: 55 list and tree, 32 windows and dialogs, 24 camera, mover and trigger forms. ZenBridge needs none of them.
- ASCII_PROPS writes entries as `name=type:value` and is used for generic property read and write of any engine class. It is a candidate universal interface for agents, through a native backend.
- The Union runtime is **not installed**. Union API is source code and needs four GitHub submodules, each needing owner approval. The in-game tests are pending.
- Operation split and the v1 milestone plan are in the Polish report (sections 8–9).
