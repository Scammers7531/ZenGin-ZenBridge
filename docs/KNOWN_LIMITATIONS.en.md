# Known limitations

[Wersja polska](KNOWN_LIMITATIONS.md)

Public Beta (revision `1f65fc1`); see [parity matrix](SPACER_PARITY_MATRIX.en.md).

## World saving
- Experimental: saves to a new file and verifies by rereading. Edit/save/reopen tested on three original worlds, not every VOb class, mod world or long session. Not byte-for-byte identical.
- Unknown ZenKit classes block saving (`unknown_classes_would_be_lost`); unreported unknown fields are not detected. Reader errors are collected but do not alone block saves; MSH read failures reject the file.
- One open world at a time; save clears undo.

## Geometry
- No level geometry editing or BSP, portal or lighting compilation. Offline writes with changed level mesh blocked by default. Missing level component .3DS sources are reported but do not block operations or prove recompilation possible.

## Native preview and perception
- Requires Windows, a separate Gothic II NoTR + Union copy and built plugin. No installer; ordinary non-minimized game window with `-zwindow`.
- Only simple moves, rotations, removal and adding simple zCVob sync live. Other changes need full reload (~22 s on Khorinis).
- 59 of 23,288 Khorinis objects have no unambiguous engine match; pick returns no id. Ray-grid sampling may miss very small/openwork objects. Animated backgrounds may cause visibility false negatives. Placement uses bounding volumes, not triangles; preview_model needs loaded preview. set_resolution restarts game.

## Data and engine
- Engine corrects waypoint height to ground + 50 on flat ground; sloped surfaces uncharacterized. Some engine state of fog/far-plane zones, particle and mover controllers unavailable in Gothic API headers. Procedural models and OBJ→MSH read via ZenKit but engine loading not systematically tested.
- NEWWORLD offline memory ~200–260 MB, save ~330–350 MB; deleted objects in committed edits remain in memory until session close.

## Project
- In-game scenarios run locally, not in CI. Native preview setup not independently tested on a clean computer. Command descriptions and error messages in Polish.
- Own project code is MIT; third-party assets and components retain their terms ([notices](../THIRD_PARTY_NOTICES.md)).
