# Offline backend handover for the local agent (summary)

> **Historical document.** It describes an earlier stage of the project and is not a current guide. Current state: [README](../README.en.md), [PROJECT_STATUS.en.md](PROJECT_STATUS.en.md), [APP.en.md](APP.en.md).

> **Historical document (2026-12-11).** Current handover: [HANDOVER_EN.md](HANDOVER_EN.md).

[Polish version (binding)](HANDOVER_OFFLINE_PL.md)

Everything in `src/offline/` was built and tested on **synthetic data only**. Nothing was verified on real Gothic worlds or in the game. World saving is experimental and disabled by default.

What to read first: [HANDOVER_OFFLINE_PL.md](HANDOVER_OFFLINE_PL.md) (build, test results, features, limitations, local test procedure, native integration, licences), [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md) (generated command list), [NATIVE_BACKEND_CONTRACT.en.md](NATIVE_BACKEND_CONTRACT.en.md), [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md), [QUEUE_PL.md](QUEUE_PL.md) (task queue with statuses).

Key facts:
- Build: `scripts/fetch-zenkit.sh`, `cmake -S . -B build -G Ninja`, `cmake --build build`, run `zenbridge_offline_tests`. CI on free GitHub runners: Linux/GCC, Linux ASan+UBSan, Windows/MSVC.
- Safety: never overwrite or modify original worlds; saves go to a new file through `<output>.zbtmp`, verified by re-reading in a child process; optional `backup_dir`; unknown object classes block saving unless `allow_class_loss=true`.
- Known ZenKit problems found: hangs on truncated files, null dereference in `WayNet::load` for corrupted waypoints, unreliable ASCII save, `Texture::as_rgba8` for P8, mover `speed` not persisted without keyframes. Details in the Polish handover and `docs/research/`.
- Needs a local Gothic install: verifying round trips on real worlds (including byte-level `dataRaw` comparison), unknown mod classes, ASCII variant, in-game behaviour of edited worlds, `oCNpc`, and the native backend itself.
