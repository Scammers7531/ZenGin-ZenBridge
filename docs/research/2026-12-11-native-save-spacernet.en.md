# Research: ZenKit save differences, native ZenGin saving and Spacer.NET — summary

[Polska wersja (obowiązująca)](2026-12-11-native-save-spacernet.md) · Date: 2026-12-11. The Polish report is authoritative and contains the full tables.

- Every ZenKit 1.3.0 round-trip difference has a located cause. Real data loss:
  - NotR polygon indices: `Mesh::save` reads the triangulated array with the original offsets.
  - packed `dataRaw` bit layout (bias/ambient/animMode) in `VirtualObject::save`/`load`.
  - `colorAniList` gets polluted because `ostringstream::clear()` does not clear its content (`Light.cc`).
  - Unknown VOb classes are skipped together with their subtree.
- Wrong key names do not affect ZenKit's positional reader. The engine most likely does lose them, because ZenGin BIN_SAFE resolves entries by name (`zCArchiverBinSafe::ResolveAndPosEntry`), but that is a hypothesis. Affected keys:
  - `Sound.cc`: all keys written as `sndVolume`;
  - the mover keys in `Trigger.cc`;
  - `numTargets`;
  - `childsN` numbering.
- Representation-only changes: zero visual object versions, B020 header length, the lightmap texture order from `unordered_map`, date and user, and bool normalisation.
- A custom lossless writer is therefore **not** a foregone conclusion. A patched ZenKit, ideally fixed upstream and verified by an independent reader, may suffice for VOb and WayNet edits.
- SpacerNET_Union (MIT, x86 Union plugin for Spacer2.exe 2.6) uses native engine calls:
  - `oCGame::LoadGame`/`SaveWorld`, `zCWorld::SaveVobSubtree`/`MergeVobSubtree`;
  - `zCArchiverFactory` with `zARC_MODE_ASCII_PROPS` for generic property editing;
  - `zCObject::CreateNewInstance`, `CompileWorld`, `GenerateStaticWorldLighting`.

  It exports 181 `Extern_*` functions and expects 104 callbacks from its interface DLL.
- Recommended for the owner's decision: a hybrid. An offline x64 core (ZenKit) handles read, analysis, validation and simple edits. An optional ZenBridge-owned Union plugin (x86) handles compile, lighting and reference saving, reusing Spacer.NET patterns under MIT without forking.
- Environment gaps, needed only for the native backend or for building Spacer.NET:
  - Union runtime;
  - the Spacer.NET binary release;
  - the .NET Framework 4.0 targeting pack;
  - the `v140_xp` toolset.
