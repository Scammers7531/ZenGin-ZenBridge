# Union 1.0m + Spacer.NET 1.60 test in an isolated game copy (2026-12-11)

> The screenshots named in this document were losslessly converted from TGA to PNG on 2026-12-17; the references point to the PNG files.

The Polish version (`2026-12-11-union-spacernet-test.md`) is authoritative.

Status: **confirmed** (launch and opening a world in the editor), **static test** (further conclusions), **hypothesis** (native save not yet tested).

## Summary

- Union 1.0m installer was downloaded from the GMC Google Drive folder (SHA-256 `49a65f04…`, stored in the ignored `sandbox/union-release/`). It was not run against the original installation.
- Union runtime files were copied from the DevBridge testbed (read only) into an isolated copy `sandbox/engine-test/game`. Version compatibility with Spacer.NET 1.60 is not formally confirmed.
- Gothic2.exe with Union and Spacer.NET 1.60 starts in the isolated copy. The editor opened a copy of `OLDWORLD_TEST_IN.ZEN` placed in `_WORK/DATA/Worlds/` (confirmed).
- Required extra files: `VDFS.CFG`, `msvcr100.dll`, `msvcp100.dll`.
- The save test (File > Save ZEN) was **not** confirmed. The editor stopped responding after a misdirected click; the process was stopped and no world file was written.
- Union wrote a per-executable compatibility entry (DEP prompt) for the sandbox exe; it was removed after the test.
- The rendering and camera were not verified (DirectX output is not captured by GDI).

See the Polish report for details and next steps.

## Second save attempt (2026-12-11, evening)

- The test world reopened from `_WORK/DATA/Worlds` (confirmed title `Spacer.NET (1.60) OLDWORLD_TEST_IN.ZEN`).
- File > Save ZEN selected via keyboard (confirmed by screenshot). **Negative:** no save dialog appeared, the editor stopped responding (CPU ~330 s) and wrote no file. Input world unchanged (SHA-256 `618B1F7D…`). Process stopped.
- Native save remains unconfirmed; the cause must be investigated before priorities 4–9.

## Save diagnostics (static analysis) and minimal plugin (step 1)

- Save ZEN in Spacer.NET's `MainForm.cs` shows a SaveFileDialog first, then pushes args and calls `Extern_SaveWorld` synchronously on the UI thread. A second path calls `Extern_SaveWorld(1)` without a dialog.
- Engine side (`World.cpp`, `SpacerApp::SaveWorld`): shows the loading form (`Show()`, not modal), runs `HandleWorldBeforeSave`, requires a compiled world, calls `SaveFile`, then `HandleWorldAfterSave`.
- Hypothesis (not confirmed): the keyboard flow hit a path without the dialog, or `SaveFile` ran for a long time and blocked the UI thread. Not yet measured.
- Minimal plugin `src/native/plugin/zenbridge_plugin.cc` (32-bit) loaded by Union from `System/Autorun`: log shows `DLL_PROCESS_ATTACH` (confirmed). Test process stopped; original game has no plugin.

## Step 2: CGameManager::Run hook (test, negative result)

- Plugin v2 installs a Detours hook (MIT, from the reference checkout) at `CGameManager::Run` `0x00425830` (gothic-api address, not verified for this exe build) and drains `zenbridge-cmd.txt` on the engine thread.
- Built as 32-bit. Log shows `Run hook installed`.
- **Result:** the first engine-thread call was **not** observed in about 3 minutes, although the editor responds. Either Spacer.NET bypasses this entry or the address is wrong for this build. Not assumed without verification.
- Process stopped; original game untouched.
- Next: verify the address by byte signature and the gothic-api symbol, and use the same hook mechanism as Spacer.NET (`HOOK ... AS(&CGameManager::Run, ...)`).

## Step 3: verifying the CGameManager::Run address (static test + in-process observation)

- gothic-api addresses for `CGameManager::Run` (`0x00425830`), `oGame::LoadGame` (`0x006C65A0`) and `oGame::Render` (`0x006C86A0`) point at MSVC-style function prologues. This is only static evidence, not confirmed calls.
- **Observed in process:** before our `DetourAttach`, the first 5 bytes at `0x425830` were already a JMP (`E9 …`), while the original exe file has `6A FF 68 …`. So Union/Spacer.NET hooked this entry before our `DllMain` ran; our hook was layered on top of theirs.
- After our attach the bytes changed again (new JMP), but our `HookedRun` was not called within about 3 minutes.
- Likely cause (hypothesis): Union/Spacer.NET install their hook after our `DllMain` and overwrite the entry. Next: install through Union's hook API in the proper init order, or chain onto the existing JMP target, not a raw overwrite in `DllMain`.
- Processes stopped; the original `game/System/Gothic2.exe` bytes at that address are unchanged.

## Step 4: hook mechanism analysis (DevBridge, SpacerNET_Union, Union API) and control without Spacer.NET

- DevBridge does not hook `CGameManager::Run`. It uses `Union::CreateHook(SIGNATURE_OF(&oCGame::RenderBlit), ..., Hook_Detours)` (also `zCMenu::HandleFrame`, `zCMenu::Render`, `zCCamera::Activate`). Its engine-thread command pump runs inside the frame hooks, inside `namespace GOTHIC_NAMESPACE` after `HOOKSPACE`.
- Addresses come from gothic-api signatures via `SIGNATURE_OF`, not typed by hand.
- Union's `HookProviderDetours` chains hooks on the same target (`Prev`/`Next`), so a Union hook does not overwrite another hook. SpacerNET_Union also uses Union's `HOOK ... AS(...)` macro.
- **Control (Union without Spacer.NET, Spacer components moved to `sandbox/spacer-parked/`):** before our `DllMain` the `CGameManager::Run` entry is unmodified. The earlier JMP came from Spacer.NET (confirmed). Union alone reaches the game window after about 4 minutes (confirmed).
- **Plugin v4** uses `Union::CreateHook` on `oCGame::RenderBlit`. Built as 32-bit (59 392 B). Union loads it (`DLL_PROCESS_ATTACH` confirmed). The RenderBlit hook has not fired yet: it only runs in a world, and menu navigation was not verified in this session.
- Blocker (documented): test in a loaded world (menu navigation by keyboard, with a screenshot before confirming). Processes stopped; original game and DevBridge untouched.

## Step 5: menu hooks (zCMenu::HandleFrame, zCMenu::Render), Spacer-free test (result: not confirmed)

- Plugin v5 adds `Union::CreateHook` on `zCMenu::HandleFrame` (`0x004DC1C0`) and `zCMenu::Render` (`0x004DDC20`), same mechanism as DevBridge. Built as 32-bit with no errors.
- Spacer-free test: Union loads the plugin (`DLL_PROCESS_ATTACH` confirmed) and the game window appears. **No menu hook log line appeared in about 5 minutes.**
- Possible causes (not verified): the game was still on intro or start screens that do not take this path; the hook was not applied; the call goes another way. Without a screenshot (DirectX is not captured by GDI) the game state cannot be confirmed.
- Blocker: a way to read the game state before gameplay is needed. Processes stopped; original game untouched.

## Step 6: hook activity diagnostics (result: hooks enabled, no calls observed in the menu)

- Engine version: bytes at `+0x1000` in `Gothic2.exe` match gothic-api `bytecodeForG2A`. `GetGameVersion()` returns `Engine_G2A`, so the `HOOKSPACE` condition holds (confirmed from the file).
- Union `HookSpace` is active when hooks are created: log `HookSpace active=1` (confirmed in process).
- `Union::CreateHook` enables the detour immediately; no enable error was logged, so the hooks are installed.
- The `CGameManager::InitScreen_Menu` and `zCMenu` hooks did not log a call in about 5 minutes. `RenderBlit` did not fire (expected outside a world).
- The test copy has `playLogoVideos=0`, so logos do not block startup.
- Conclusion: the hooks are active, but the game did not take these paths in the observed time. The screen the game is on is unknown. A state readout from a plugin thread (reading `ogame`/`gameMan` and logging periodically) is the next diagnostic.
- Processes stopped; original game untouched.

## Step 7: state readout thread (result: no log lines, cause unknown)

- Added `StateReadoutThread` (every 5 s logs `gameMan`, `ogame` and hook counters). Builds x86 with no errors.
- Spacer-free test: the window went from "Union Splash" to `Gothic II - 2.6 (fix)` after about 4–5 minutes, but **no state line was logged** (only `HookSpace active=1` and `DLL_PROCESS_ATTACH`). The process did not crash.
- Possible causes (not checked): the thread did not start due to the loader lock during `DllMain`; `Sleep` did not return; logging from the thread fails. Next check: create the thread after the first hook call, or log the `CreateThread` result from `DllMain`.
- Processes stopped; original game untouched.

## Step 8: readout thread start (result: thread runs, no state lines)

- `CreateThread` in `DllMain` returns a valid handle. The `err=183` value is a stale error code from earlier calls, not a creation failure.
- Confirmed in process: the thread entered its function (`state readout thread entered`), but for many seconds afterwards it wrote no `state gameMan=…` line. The game kept responding and reached the `Gothic II - 2.6 (fix)` window.
- Hypothesis to check: the thread blocks inside the C runtime (`sprintf_s`/`fopen`), for example on a CRT lock held by another thread. Next: write via WinAPI (`CreateFileA`/`WriteFile`) and avoid `sprintf_s` in the readout thread.
- Processes stopped; original game untouched.

## Step 9: WinAPI logging (result: thread runs, still no state lines)

- Log writes switched to WinAPI (`CreateFileA`/`WriteFile`), no C runtime. The `CreateThread` and `state readout thread entered` lines are written correctly.
- Confirmed in process: even with WinAPI writes, the thread wrote no `state gameMan=…` line for tens of seconds. The CRT-lock hypothesis is rejected.
- Remaining: the thread never reaches its `Sleep`/write loop, or `Sleep` does not return. Next check: create the thread after the first hook call (inside the game), not in `DllMain`.
- Processes stopped; original game untouched.

## Step 10: readout thread started from a hook (result: no engine hook was called)

- The readout thread moved from `DllMain` to `EnsureReadoutThread()`, called from the `InitScreen_Menu`, `zCMenu::HandleFrame`, `zCMenu::Render` and `oCGame::RenderBlit` hooks.
- Spacer-free test: the `Gothic II - 2.6 (fix)` window runs and responds, but **the log has no hook line at all**, including `readout thread started from hook`. The thread never started because no hook fired.
- Conclusion (confirmed in process): in about 5 minutes the game did not call `CGameManager::InitScreen_Menu`, `zCMenu::HandleFrame`, `zCMenu::Render` or `oCGame::RenderBlit`. The earlier "blocked thread" hypothesis is void, since the thread never started.
- Possible causes: the gothic-api addresses may not match this exe despite the matching version bytes; the hooked functions are not called in this state; the game is stuck before the menu. Next check: whether Union reports hook application errors, and whether the hooked addresses start with the expected prologue bytes, read from the process memory (not the file).
- Processes stopped; original game untouched.

## Step 11: DevBridge control and the cause of missing log lines (correction of earlier conclusions)

### DevBridge control in the same environment (no ZenBridge, no Spacer.NET)

- Environment: the same test copy (`sandbox/engine-test/game`), `Gothic2.exe` (SHA-256 `0655B481…`) and `shw32.dll` (`78D9312F…`) identical to the DevBridge testbed. `ZenGinDevBridge.dll` (hash matches the testbed) and its config were copied into Autorun; the ZenBridge plugin was moved to `sandbox/zb-holding/`, not deleted. Testbed untouched.
- **Confirmed:** `plugin-heartbeat.json` with `hook_ready` and the game PID (the heartbeat is written by `pumpBridgeRuntime`, called from DevBridge's hooks).
- **Confirmed (bytes in the process):** in the running DevBridge process, `oCGame::RenderBlit` (`0x006CA910`), `zCMenu::HandleFrame` (`0x004DC1C0`) and `zCMenu::Render` (`0x004DDC20`) begin with `E9` (jumps written by Union). The original file has the prologue `8B 0D 08 2F 98 00 …` at RenderBlit.
- Build comparison: the `union-api` and `gothic-api` sources in DevBridge (`third_party/`) and ZenBridge (`reference/apis/`) are identical apart from `.git` metadata. Difference: DevBridge builds with `MultiThreaded` (static CRT), our plugin uses the default `/MD`. Not known to matter; to check if the problem returns.
- An independent window capture (`PrintWindow`, full content) is **black**: DirectX output does not reach this capture. It cannot confirm the menu or world state.

### Correction: the conclusions in steps 5–10 were wrong

- The cause of missing lines was the **log path**: the plugin wrote `zenbridge-native.log` relative to the process working directory. Gothic changes its working directory after load, so the lines went to `game\zenbridge-native.log`, while only `System\` was read.
- **Confirmed** in `game\zenbridge-native.log` (earlier runs): `first zCMenu::HandleFrame (menu stage)`, `first zCMenu::Render (menu stage)`, `first engine-thread call of CGameManager::Run`, `state gameMan=… ogame=…` lines with rising counters, and readout thread lines.
- **Confirmed** in a clean run with an absolute log path (next to the DLL, `System\zenbridge-native.log`): `HookSpace active=1`, `DLL_PROCESS_ATTACH`, `readout thread started from hook`, `first zCMenu::HandleFrame`, `first zCMenu::Render`, then state lines. `gameMan=0135FBE4`, `ogame` non-zero, `menuHandleFrame` rises by about 480 per 5 s, so the game runs its menu loop.
- **Confirmed** in the ZenBridge process: the bytes at `oCGame::RenderBlit`, `zCMenu::HandleFrame`, `zCMenu::Render` and `CGameManager::InitScreen_Menu` (`0x00426210`) are `E9` jumps, and their targets lie in `ZENBRIDGENATIVE.DLL` (range `0x72A70000`–`0x72A84000`). The hooks are installed correctly.
- Conclusion: **the hooks work.** Steps 5–10 (no calls, no thread, no state lines, CRT hypothesis) came from reading the wrong log file. Treat those earlier conclusions as superseded.
- Not yet known (hypothesis): whether the game is in the main menu or a world. `ogame` is non-zero and `renderBlit=0` in the clean run, so no world is being rendered. Confirming needs a read of `ogame->GetGameWorld()` from the plugin thread.
- Processes stopped; original game and DevBridge untouched.

## Step 12: engine-thread command queue (priorities 1–2, test)

- The helper thread was removed. Commands are polled from the `zCMenu::HandleFrame` and `oCGame::RenderBlit` hooks (the engine thread), at most every 200 ms. Command file: `System\zenbridge-command.txt`; response: `System\zenbridge-response.json`. x86 build: 0 errors in the plugin; warnings only from the Union headers.
- **Confirmed in a clean run** (test copy, no Spacer.NET, no DevBridge):
  - `ping` → `{"ok":true,"command":"ping","engine_thread":true}`
  - `state` → `gameMan=0135FBE4`, `ogame=14419C30`, `world=1444CE88` (non-zero), `menu_frames=314`, `render_frames=0`.
- Meaning: commands run on the engine thread. The world pointer is non-zero, but `render_frames=0`, so `RenderBlit` is not running in this state. Whether a world is actually loaded is not yet confirmed (would need the world name or VOb count read on the engine thread).
- Next: priority 2 (exact state: world name, load status), priority 3 (open and close worlds through the queue).
- Processes stopped; original game and DevBridge untouched.

## Step 13: programmatic world open through the queue (priority 3, test)

- Added the `open <file>` command, run on the engine thread: `zoptions->ChangeDir(DIR_WORLD)`, then `ogame->LoadGame(-2, name)`, the same sequence as `SpacerApp::LoadWorld` in `SpacerNET_Union/World.cpp` (lines 536–559). A re-entry guard was added, since loading a world calls `RenderBlit` again. The world name is read with `oCWorld::GetWorldName()`.
- **Confirmed in a clean run** (test copy, no Spacer.NET, no DevBridge):
  - before: `world_name=""`, world pointer `14475C90`, `render_frames=0`;
  - `open OLDWORLD_TEST_IN.ZEN` → `{"ok":true,"loaded_world":"OLDWORLD_TEST_IN"}`;
  - after: `world_name="OLDWORLD_TEST_IN"`, world pointer `14475C90` (the same object; the load reused the existing `zCWorld`).
- **Not confirmed:** `render_frames` stays `0` after the open, so `oCGame::RenderBlit` is not called in this menu/load phase. This blocks the render capture (priority 6) and needs its own investigation (for example, whether the game enters its game loop after the world load, and whether a render capture needs that).
- Not yet checked whether the loaded world has VObs (the VOb list is priority 4).
- Processes stopped; original game and DevBridge untouched. Test file: the copy `OLDWORLD_TEST_IN.ZEN` in `sandbox/engine-test/game/_WORK/DATA/Worlds`, not saved or changed.

## Step 14: render after opening a world (priority 6 blocker partly resolved)

- Cause of the missing `RenderBlit` (step 13): SpacerNET_Union (`Spacer_Loop.cpp`, around lines 110–125) calls `gameSession->Render()` and `RenderBlit()` only when there is a game session, a world, a **camera** (`ogame->GetCamera()`) and a compiled world. The camera was missing after `open`.
- Added the camera pointer to `state`, and a `render` command (same guard: world and camera; `Render()` and `RenderBlit()` on the engine thread).
- **Confirmed in a clean run:** `open OLDWORLD_TEST_IN.ZEN` → `world_name=OLDWORLD_TEST_IN`; `state` → `camera=1382B020` (non-zero); `render` → `{"ok":true,"rendered":true,"render_frames":1}`. The `oCGame::RenderBlit` hook counted the call, so rendering through the queue works.
- **Not confirmed:** the actual image. The `PrintWindow` capture after the render is black, as before. A black capture does not prove the world did not draw, because DirectX output does not reach that capture. A real image needs a DirectX-buffer capture (for example a hook on frame presentation, or a readback from the back buffer).
- Processes stopped; original game and DevBridge untouched.

## Step 15: a real DirectX-buffer capture (result: capture works; world view not confirmed)

- The `shot <file>` command (engine thread): `zrenderer->Vid_GetFrontBufferCopy()` → `ConvertToNewFormat(BGRA_8888)` → TGA. The same method as `capturePendingScreenshot` in DevBridge (`src/Diagnostics.ipp:2065`).
- **Confirmed (file from the game):** `zenbridge-shots\after-open-frame.tga` is 7,056,018 B = 18 B header + 1680×1050×4 B. Converted to PNG it shows the **game's main menu** ("Noc Kruka", "Union 1.0m"). The DirectX capture works; the plain `PrintWindow` capture was black because of DirectX.
- `close_menu` calls `Leave()` 8 times; the active menu pointer does not change (`27C7E9B8`), but the next frame shows the 3D scene without the menu overlay.
- **Not confirmed:** whether this scene is the loaded world `OLDWORLD_TEST_IN` or the menu backdrop. The backdrop matches the menu screenshot (same rock pillar, same three figures), so it is most likely the menu background, and the world is not drawn. Settling it needs a check of which camera and world the frame uses (for example, moving the camera or reading a known VOb from the file).
- Next: (1) find what hides the menu without changing the active menu (DevBridge has no ready mechanism here: `Lifecycle.ipp:100` only reads `GetActive`); (2) confirm the camera shows the world; (3) only then the VOb list and camera control.
- Processes stopped; original game and DevBridge untouched.

## Step 16: world image with the menu suppressed (result: world loaded and rendered, but the menu is still in the image)

- World load confirmed (`world_name=OLDWORLD_TEST_IN`, camera non-zero). The DirectX capture works (step 15).
- `drop_menu` (clears `zCMenu::activeList`, 1 entry): the menu is drawn again a moment later, because the game re-adds it.
- `suppress_menu on` (skips `zCMenu::HandleFrame` and `zCMenu::Render` in the hooks; the world is rendered from the hook with `Render()` + `RenderBlit()`, as in the SpacerNET_Union loop): `state` shows `render_frames=518` (the engine renders the world every frame). **The capture still shows the menu ("Noc Kruka").**
- Conclusion: the menu is not drawn only by `zCMenu::Render`. It is also part of the screen view (`screen`, a `zCView*` at `0x00AB6468`). Spacer.NET removes views from `screen` (`screen->RemoveItem(view)`, `Spacer_Loop.cpp` around line 1333). Next candidate: remove the menu's views from `screen`.
- Processes stopped; original game and DevBridge untouched.

## Step 17: removing the menu views from `screen` (result: the menu is gone from the image; the world not confirmed)

- Added the `remove_menu_views` command: for every registered `zCMenu` (`zCMenu::menuList`, here 5 menus), `screen->RemoveItem` is called on `m_pWindow`, `m_pInnerWindow` and `m_pViewInfo` (3 views removed), as Spacer.NET does with `screen->RemoveItem(view)`.
- Test (clean run): `open OLDWORLD_TEST_IN.ZEN` → world loaded; `remove_menu_views` → `menus=5, removed=3`; `suppress_menu on`; `state` → `render_frames=1807`, `camera` non-zero.
- **Confirmed:** in the DirectX capture (`after-views-removed.png`, 1680×1050) **the menu overlay is gone**; a 3D scene is shown.
- **Not confirmed:** whether this scene is the loaded world `OLDWORLD_TEST_IN` or the menu backdrop. The scene matches the menu backdrop exactly (same rock pillar, same three figures). To settle it: compare against the world geometry (move the camera, or read a known VOb from the file), or load a different world and compare the images.
- Processes stopped; original game and DevBridge untouched.

## Step 18: VOb list and camera move (result: list confirmed; camera move has no visible effect)

- Added `list_vobs`: walks `globalVobTree` (`firstChild`/`next` links) on the engine thread; writes the result to `System\zenbridge-vobs.txt` (index, preset name, world position).
- **Confirmed:** `list_vobs` → `total=8107` VObs in `OLDWORLD_TEST_IN`. First entries: `(-259.8, 397.6, 0)`, `(0, 247.7, 0)`, `(20365, 7824.3, -39650)`.
- Added `camera_move x y z`: `SetPositionWorld` on `zCCamera::connectedVob`. The first build returned `[f,f,f]` (`wsprintfA` does not support `%f`); fixed with `snprintf`.
- **Confirmed:** `camera_move` returns `ok:true`, but **the captures before and after the move are identical** (same SHA-256; zero pixels differing by more than 8). The camera move does not change the rendered image.
- Hypothesis (to check): the engine renders from the camera's transform (`zCCamera::SetTransform` / `Activate`), not from the position of `connectedVob` on this path; or the image is still the menu backdrop, which does not depend on the camera. Next step: call `Activate()` or set the view matrix after the move; compare with a capture without the menu and with another world.
- Processes stopped; original game and DevBridge untouched.

## Step 19: camera move with `Activate()` and a VOb move (result: the engine accepts the changes; the image does not change)

- `camera_move` calls `zCCamera::Activate()` after `SetPositionWorld` on `connectedVob`. Test: camera moved to `(20365, 7824, -39650)` (VOb 3), `before=(-259.8, 397.7, 0)`, `after=(20365, 7824, -39650)`. **Confirmed:** the camera VOb position changes in the engine.
- `vob_move 1 -259.8 2400 0`: **confirmed:** VOb 1 position changed in the engine (`after=(-259.8, 2400, 0)`).
- DirectX captures: `cam-a`, `cam-b` (after the camera move) and `vob-b` (after the VOb move) have **identical SHA-256 hashes (3ED34F95…)** and zero differing pixels. The same hash as `before-move` in step 18.
- Conclusion: with the menu suppressed, the captured image **does not depend on the camera or VOb positions**. The image is static. Hypothesis: it is the menu backdrop (a view in `screen` that `remove_menu_views` does not remove), and the world is not drawn into the buffer that `Vid_GetFrontBufferCopy` reads. Not confirmed.
- Next step: count and remove all views in `screen` (`zCView::GetItem`, `RemoveItem`), then capture. If the image disappears, find what draws the world (the order of `Render` / `RenderBlit`, the target buffer).
- Processes stopped; original game and DevBridge untouched.

## Step 20: screen views and the world image (result: **world loaded and rendered, confirmed in a capture**)

- Added `screen_views` (lists the children of `screen->childs`, written to `System\zenbridge-screen.txt`) and `screen_clear` (`screen->RemoveItem` on all children).
- Children before clearing: 4 views: two full-screen (8187×8184) and two small (98×94).
- **Confirmed:** after `screen_clear` (`removed=4, left=0`), the DirectX capture shows **the loaded world `OLDWORLD_TEST_IN`**: stone buildings, a street, the player character on a wooden platform. Difference from the previous image: about 1.4 million of 1.76 million pixels. This corrects steps 16–19: the static image was a **full-screen overlay of `screen` views**, not a world backdrop.
- Camera: `camera_move` with `Activate()` to `(20385.6, 1997.3, -24899)` (VOb 4). **Confirmed:** the camera VOb position changes. The image changes only slightly (118k pixels: clouds, smoke). The view stays on the player. Hypothesis: the game camera is attached to the player (game mode, not free editor camera); `connectedVob` does not drive the view in that mode. To check: the camera mode in `oCGame` / `zCCamera` and how Spacer.NET switches to the editor camera.
- Not done in this step: VOb add and remove (needs zCVob creation and tree removal APIs; a separate step).
- Processes stopped; original game and DevBridge untouched.

## Step 21: the active rendering camera (result: camera control affects the image; cause: a different camera object)

- `camera_pos` showed: before the move, `zCCamera::activeCam` is **not** `ogame->GetCamera()`; `activeCam->connectedVob` is at (0,0,0). That is why moving the game camera's VOb did not change the image: rendering used a different camera.
- After `camera_move` (which calls `Activate()`), `activeCam` **becomes** the game camera, and its position is the set one (`active_is_game_cam=true`, `active_pos=(20385.6, 1997.3, -24899)`). Read 2 s later: the position holds (the game does not reset it).
- The capture after this change (`cc-c.png`) **differs from the previous one by 1.33 million pixels**: the image is a **white field** (no visible geometry at that point). Confirmed: the camera controls the image. Not confirmed: whether the white is missing geometry at that point or a rendering fault; to check at a point with geometry (for example a VOb near the player).
- For the editor: camera control needs `Activate()` after setting the VOb position (as in `camera_move`). Spacer.NET works on `zCCamera::activeCam` (`AB_Debug.cpp`), which matches.
- Not done: VOb add and remove (a separate step).
- Processes stopped; original game and DevBridge untouched.

## Step 22: test at the start point with geometry, and VOb add and remove (result: VOb count confirmed; image white)

- A correction to step 21: after `camera_move` to the player's start point `(-200, 255.2, 0)` (where the town was visible before), the capture is **white**. So the white does not depend on the point; it depends on activating the game camera (`Activate()` → `activeCam` = game camera). The old camera (which rendered the town) stops being active. Hypothesis: the game camera has no valid view matrix or projection, or `Render` does not use it in this mode. Not confirmed.
- **Confirmed (engine state):** `vob_add 0 1500 0` → `total_before=8107, total_after=8108`. `list_vobs` → 8108. `vob_remove_added` → `total_before=8108, total_after=8107`. `list_vobs` → 8107. The added VOb has no visual, so it is not visible in a capture; only the change in the VOb count is confirmed.
- Add: `zCVob::_CreateNewInstance()` + `zCWorld::AddVob` + `SetPositionWorld`. Remove: `zCVob::RemoveVobFromWorld()` (only VObs added by the plugin).
- Not done: editing existing VObs beyond moving (rotation, removing others), saving the world, visibility of an added VOb (needs a visual).
- Processes stopped; original game and DevBridge untouched.

## Step 23: camera matrices (result: the game camera's view matrix is correct; the white image has another cause)

- The `camera_matrix` command writes `camMatrix` of the active camera and the game camera to `System\zenbridge-camera.txt`.
- Before the move (after clearing `screen`): `activeCam` = **null**; the game camera's `camMatrix` = identity (not yet computed).
- After `camera_move` (with `Activate()`): `activeCam` = the game camera (same pointer, `138A2018`); `camMatrix` = a view matrix: rotation (0 0 -1 / 0 1 0 / 1 0 0) and translation `(-24899, -1997.3, -20385.6)`, that is the negated camera position. **Confirmed:** the game camera's view matrix is updated after the VOb move.
- Conclusion: the white image is not caused by a wrong view matrix. What remains: the projection or viewport (`vpData`) of the game camera, or a rendering path that does not draw the world with this camera. Hypothesis, not confirmed.
- Comparison with Spacer.NET: its camera move (`Camera.cpp:82`) moves `ogame->GetCamera()->connectedVob` without calling `Activate()` (`Activate` is only in its debug drawing). Spacer.NET therefore assumes the game camera is already active. In our run the game camera is not active after loading (`activeCam` is null or another camera), so we must activate it, and that produces the white image.
- Not done in this step: VOb rotation, saving the world and reopening it (these need a backup, a checksum and a separate output file; a separate step).
- Processes stopped; original game and DevBridge untouched.

## Step 24: viewport, far plane, VOb rotation (result: rotation confirmed; the white image still unexplained)

- `camera_matrix` shows the game camera's viewport: `xmin=0 ymin=0 xdim=1680 ydim=1050`, correct. `vobFarClipZ` was **0** (which would clip all geometry).
- Test: `camera_farclip 20000` (before=0, after=20000); capture: **still white**. The far plane is not the only cause.
- **Confirmed:** `vob_rotate 1 0 0 1` changes the "at" vector of VOb 1 from (0.91, -0.41, 0) to (1, 0, 0).
- Conclusions: the game camera's viewport and view matrix are correct; a far plane of 0 was not the only cause of the white image. Remaining hypothesis: the world render path does not use this camera when it is active (check the order of `Render` / `RenderBlit` and the camera mode in `oCGame`), or another projection parameter. Not confirmed.
- Not done: saving the world and reopening it (needs a backup, a checksum and a separate output file), a VOb with a visual (needs a model source).
- Processes stopped; original game and DevBridge untouched.

## Step 25: saving to a separate file and reopening (result: save and reopen work; the VOb count is one higher than expected; structure not yet verified)

- Input backup: `sandbox\backups\OLDWORLD_TEST_IN.before-save.ZEN`, SHA-256 `618B1F7D…`, matching the original in the test copy. After the test the input has the same hash: **input unchanged**.
- Added `save_world <name>`: `zoptions->ChangeDir(DIR_WORLD)` and `oCGame::SaveWorld(name, zWLD_SAVE_EDITOR_UNCOMPILED, 0, 0)`, as SpacerNET_Union does (`World.cpp`, `SAVE_ZEN_UC`).
- Run (clean, test copy): `open OLDWORLD_TEST_IN` → `vob_add 1234.5 1500 -777` (8107 → 8108) → `save_world TEST_SAVE_CHK.ZEN` → file `_WORK\DATA\Worlds\TEST_SAVE_CHK.ZEN` (6,121,106 bytes, SHA-256 `141D3F63…`) → `open TEST_SAVE_CHK` (loads) → `list_vobs`.
- **Confirmed:** the file is written to a separate file; the world reopens; the marked VOb is in the list (`1234.5 1500.0 -777.0`).
- **Mismatch:** after reopening the VOb count is **8109**, expected 8108. Cause unknown (possibly the save or load adds one object, such as a camera or waypoint). To check: compare the lists before and after.
- **Size difference:** input 15,054,355 bytes, output 6,121,106 bytes. The output is uncompiled (no compiled BSP geometry); the input is probably compiled. The structure is not yet compared (header, VOb count in the file, WayNet).
- After reopening `render_frames=0` (the world was not rendered in this sequence), so the absence of an image is not a result here.
- Processes stopped; original game and DevBridge untouched.

## Step 26: the VOb count difference on save (result: saving unmodified adds one object; the cause is a swap of VObs near the start)

- Unmodified input `OLDWORLD_TEST_IN`: `list_vobs` = 8107. `save_world CMP_CHK.ZEN` → `open CMP_CHK.ZEN` → `list_vobs` = **8108**. So the save and reload alone add one object; it does not come from `vob_add`.
- Comparison of the lists (by position, without index): before the save there is a VOb at (0, 255.2, 0) that is missing after the reopen; after the reopen there are two new VObs at (-200, 150, 0) and (0, 150, 0). Net +1.
- Hypothesis: the save/reload replaces VObs near the player's start point (possibly the player object, the camera, or start points). Not confirmed; the classes of these VObs (zCVob / zCVobSpot / a start-point class) must be checked before and after the save.
- Conclusion: the native save is **not yet a round trip**: the number and kinds of VObs change on save. This must be explained before the save is considered correct.
- The output `TEST_SAVE_CHK.ZEN` is in `_WORK\DATA\Worlds` of the test copy. Output format: ASCII (`zCArchiverGeneric`); input: `BIN_SAFE`. The structure (WayNet, sectors) is not compared yet.
- Processes stopped; original game and DevBridge untouched.

## Step 27: removing the camera VOb before the save, as SpacerNET_Union does (result: the VOb count matches the input; two VObs at the start point still differ)

- As in `World.cpp` (`HandleWorldBeforeSave` / `HandleWorldAfterSave`), Spacer removes `camera->connectedVob` from the world before saving and adds it back after. This is now in `save_world` (`zCWorld::RemoveVob`, `AddVob`).
- Result: `open OLDWORLD_TEST_IN` → 8107; `save_world CAM2_CHK.ZEN` (`camera_vob_removed=true`) → `open CAM2_CHK` → `list_vobs` = **8107**. **Confirmed:** the VOb count matches the input (it was 8108 before).
- Position differences: before the save there are (-200, 255.2, 0) and (0, 255.2, 0); after the reopen there are (-200, 150, 0) and (0, 150, 0). The two VObs at the start point changed height by 105.2. Not confirmed which objects these are (hypothesis: the player-related objects that the engine places on the ground when loading).
- Next step: print the class name of each VOb before the save (via `GetClassDef()`), to confirm whether they are player or camera objects.
- Save state: **not finished** (two VObs change position). The save is not considered correct.
- Not done in this step: a VOb with a visual, and the white image.
- Processes stopped; original game and DevBridge untouched.

## Step 28: classes of the VObs at the start point (result: the classes are known; the changed objects are the camera and the player NPC)

- `list_vobs` now writes the class of each VOb (`_GetClassDef()->className`). Input `OLDWORLD_TEST_IN`, 8107 VObs. **Confirmed:**
  - no. 1: `(-200.0, 255.2, 0.0)` class **zCVob** (the game camera's VOb, `connectedVob`);
  - no. 2: `(0.0, 255.2, 0.0)` class **oCNpc** (most likely the player's character).
- After the save and reopen (step 27) objects appear at height 150 at the same x and z. Hypothesis: the `oCNpc` (player) is saved with a different position or placed on the ground when loaded; the camera VOb is added back at another position. Not confirmed.
- Difference from Spacer.NET: Spacer saves in editor mode without a game session, so there is no player NPC in the world. Our save runs inside the game session, where the player is in the world. Conclusion: before the save, the player object must be removed from the world (as the camera VOb is), or the save must run without the game session. This is not done yet; finding the player object (for example through `ogame`'s player pointer) is the next step.
- Save state: **not finished** (two start-point VObs change position).
- Not done in this step: a VOb with a visual, and the white image.
- Processes stopped; original game and DevBridge untouched.

## Step 29: the player-removal save test, a VOb with a visual, the white image (result: the player is not the cause; a VOb with a visual is set in the engine; the image is still white)

- `save_world_nohero NH3_CHK.ZEN` (removed: camera and `oCNpc::player`) → reopen → `list_vobs` 8107. The differences are **identical** to step 27 (two start-point VObs: (-200, 255.2, 0) and (0, 255.2, 0) → (-200, 150, 0) and (0, 150, 0)). **Conclusion:** removing the player does not change the result; the player object is not the cause of the height change.
- `vob_add_visual 1500 260 -800 6617` (the visual of VOb no. 6617, a door, `oCMobDoor`): **confirmed in the engine:** `visual_set=true`, `visual_shared=true` (the visual pointer is the same), VOb count 8108 → 8109. An attempt with VOb no. 1 (the camera `zCVob`) gave `visual_set=false`, since it has no visual.
- Capture: **white** (`vis-door.png`). Whether the added VOb is visible is **not confirmed**: the frame is white before the addition too.
- White image: after the game camera is activated (`camera_move` with `Activate()`), the frame is white (confirmed repeatedly, steps 21–24). Before activation the world was visible (step 20). Checked without changing the result: the view matrix (correct), the viewport 1680×1050 (correct), and the far plane 0 → 20000 (no change). What remains is the rendering path that does not draw the world with the active game camera. Not confirmed.
- Processes stopped; original game and DevBridge untouched.

## Step 30: moving the active camera without Activate() (result: the white image depends on which camera is active; the rendering camera could not be moved)

- Added `active_move x y z`: moves the `connectedVob` of `zCCamera::activeCam` without calling `Activate()` (as `CameraMoving` in SpacerNET_Union does, `Camera.cpp:82`).
- Test (clean run, after `screen_clear`): in this run `activeCam` **was already the game camera** (`active_is_game=true`), so the test does not separate the two cameras. `active_move` returned `after=(20385.6, 1997.3, -24899)`, but `camera_pos` shortly after showed **-259.8, 397.7, 0** (the move was reverted). The game resets the camera VOb's position in this mode.
- Captures `act-a` and `act-b`: **white** (the game camera is active).
- Comparison with earlier results: the town image (step 20, `scr-after`) was produced when `activeCam` was **not** the game camera (in that run `camera_pos` showed `active_is_game=false`, `active_pos=(0,0,0)`). Conclusion: the world is drawn by a camera other than the game camera; the game camera gives a white image. Confirmed only by comparing runs, not by a direct test.
- Next step: in a state where `activeCam` is not the game camera, set that camera's view matrix with `zCCamera::SetTransform` (instead of its VOb) and compare the captures.
- Processes stopped; original game and DevBridge untouched.

## Step 31: comparison with the input file (offline) and a copy of the camera matrix (result: heights cannot be compared without transforms; the white image does not depend on the active camera)

- **Offline (`sandbox/eq9gdp-fc8`, `zenbridge-offline.exe`, worker mode, confirmed):** `open_world` on `OLDWORLD_TEST_IN.ZEN` gives `vob_count=7971`, while the engine counts 8107. The difference of 136 suggests that some objects (including the start-point ones) are added by the game when the world loads, not stored in the file. **Hypothesis, not confirmed.**
- `find_vobs type=oCNpc`: 0 results in the input file. Expected if the hero is added at load.
- `find_near` / `find_vobs` return the **local** positions of children (relative to `parent_id`), while the engine reports **world** positions (`GetPositionWorld`). Without applying the parent transform, the heights 150 and 255.2 cannot be compared. The comparison needs a transform step or another source.
- Added `active_copy_matrix`: copies the game camera's `camMatrix` into `zCCamera::activeCam` via `SetTransform(zCAM_TRAFO_VIEW, ...)`, without `Activate()` and without moving any VOb.
- Run: `camera_pos` before the first capture: `active_is_game_cam=false`. Capture `mx-a`: **white**. Then `active_copy_matrix` returned `same_camera=true`, so the active camera became the game camera between the commands (probably by rendering during the capture). `camera_pos` afterwards: `active_is_game_cam=true`. Capture `mx-b`: **white**.
- **Conclusion:** the image is white **also when the active camera was not the game camera** (`mx-a`). The step 30 hypothesis (that the white depends only on which camera is active) is **not confirmed**. The cause is still open. Next: check whether the world is visible after `screen_clear` before the first capture (the town image of step 20 did not appear here); compare the order of `screen_clear` and the first capture.
- Processes stopped; original game and DevBridge untouched.

## Step 32: world positions from the offline backend (partial; result: no stored VOb sits at the start-point positions)

- Offline `get_object` returns the **world** `bbox` (confirmed for `vob:64`, a child of `vob:63`). The `position` is local to the parent. The root `vob:1` has an identity rotation and position (0,0,0).
- Computed the bboxes of **3915 of 7971** VObs (worker stopped; the full run would take over an hour at about one object per second). For (-200, 150, 0), (0, 150, 0), (-200, 255.2, 0), (0, 255.2, 0), the only matches are the level roots (`vob:1`, `vob:1278`) with very large bboxes. **Confirmed (partially):** no VOb in the collected part has a bbox covering the start-point positions.
- Conclusion: the two start-point VObs (the game camera's zCVob and the player's oCNpc) are not stored in the input file. This matches the difference 7971 (file) vs 8107 (engine). **Hypothesis:** the game adds them at load. Full confirmation needs the remaining 4056 VObs.
- Not done in this round: reproducing the step 20 capture order, ASCII_PROPS, VOb properties.
- Processes: offline worker stopped; the game was not running. Original game and DevBridge untouched.

## Step 33: text search for oCNpc and ASCII_PROPS (result: no oCNpc in the files; ASCII_PROPS is a different mode from world save)

- Text search for the string `oCNpc` (grep, binary files): **0 matches** in `OLDWORLD_TEST_IN.ZEN` (input, BIN_SAFE), `NH3_CHK.ZEN` and `TEST_SAVE_CHK.ZEN` (ASCII outputs). `zCVob` appears in all of them. **Confirmed by text search:** the NPC class is not stored in any of the files, so the player is not part of the save. This agrees with steps 31–32: the player is added at load. (The `zCVob` counts in the binary file are approximate and are not used for comparison.)
- `ASCII_PROPS` in SpacerNET_Union (`reference/SpacerNET_Union/SpacerNET_Union`: `Export.cpp`, `MatManager.cpp`, `Search.cpp`, `SpacerApp.cpp`): used for export, material saving and search, **not** for world save. Spacer's world save (`World.cpp`) uses the `zWLD_SAVE_EDITOR_UNCOMPILED` mode with the regular ASCII archiver. **Confirmed (static test):** the modes differ. Porting `ASCII_PROPS` is not needed for the world save; it would be needed for VOb properties and search, which were not done.
- Not done: reproducing the step 20 capture order (needs a game run).

## Step 34: reproducing the step 20 capture order (result: failed; the capture is white)

- Run: start the game, `open OLDWORLD_TEST_IN.ZEN` (ok), `screen_clear` (removed=5, left=0), `shot r20.png`. No camera commands. **Confirmed:** the capture is **white**.
- Conclusion: the order `open` → `screen_clear` → capture does not show the world. The town image of step 20 came from a different command order that could not be rebuilt from the records in this round. The command is not identified (probably `suppress_menu on` or `drop_menu` before `screen_clear`). **Not confirmed.**
- Porting `ASCII_PROPS` to read and write VOb properties: **not done** in this round. It needs its own implementation and a test on a copy of the world, with a backup and checksum.
- Game processes stopped; original game and DevBridge untouched.

## Step 35: reproducing the step 20 town image (result: **confirmed**; order: `open` → `suppress_menu on` → `screen_views` → `screen_clear` → capture)

- Run: `open OLDWORLD_TEST_IN.ZEN` (ok), `suppress_menu on` (ok), `screen_views` (children=5), `screen_clear` (removed=5, left=0), capture `r20b.png`.
- **Confirmed on the capture:** the world `OLDWORLD_TEST_IN` with stone buildings, a street and the **player character** on a wooden platform, matching step 20.
- Difference from step 34 (white): `suppress_menu on` before clearing. Without it the menu and views remain and `screen_clear` does not reveal the world. Confirmed by comparing the two runs.
- The white image after camera activation (steps 30–31) is a separate problem from the menu issue, since it also appears with this order.
- The player visible in the capture supports the finding that the player is added at load (steps 31–33).
- Game processes stopped; original game and DevBridge untouched.

## Step 36: camera move with the working order (result: **the world stays visible after the camera move**; the white image came from the menu order, not from the camera)

- Run: `open` → `suppress_menu on` → `screen_clear` → capture `cm-a` → `camera_move -200 300 -400` (before: -259.8, 397.7, 0) → capture `cm-b` → `vob_add_visual -200 270 -700 6617` → `list_vobs` (total=8108) → capture `cm-c`.
- **Confirmed on the captures:** `cm-a`, `cm-b` and `cm-c` show the world with the player. After `camera_move` with `Activate()` the image is **not white**; the view changes (`cm-b` and `cm-c` differ from `cm-a`).
- **Conclusion:** the white image in steps 21–34 came from the menu order (no `suppress_menu on`), not from activating the game camera. This corrects the conclusions of steps 30–31, which attributed the white to the camera. **Confirmed** for this order.
- **VOb added (8108) with the door visual**, but it is **not clearly visible** in `cm-c`. Its position (-200, 270, -700) may be outside the camera's view (the camera at (-200, 300, -400) looks in another direction). **Not confirmed**: visibility needs the camera aimed at its position.
- Game processes stopped; original game and DevBridge untouched.

## Step 37: camera matrix and placing a VOb in front of the camera (result: partial; view direction ambiguous; NEWWORLD.ZEN and ASCII_PROPS not done)

- After `open` → `suppress_menu on` → `screen_clear` → `camera_move -200 300 -400`: `camera_matrix` (active camera = the game camera). Matrix (rows): row0 (-0, -0, -1, -0.004), row1 (0.124, 0.992, -0, -362.481), row2 (0.992, -0.124, -0, 307.002). Viewport 1680×1050. **Confirmed** (read from the engine).
- **Ambiguous:** which row or column is the view direction. Candidates: (0,0,-1) or (0.992,-0.124,0). Not resolved without a test. Placing a VOb 400 units in front of the camera requires settling this.
- **Not done:** NEWWORLD.ZEN (only OLDWORLD_TEST_IN.ZEN is in the test copy, so the milestone scenario needs that file first), and the ASCII_PROPS port (not started).
- Game processes stopped; original game and DevBridge untouched.

## Step 38: VOb in front of the camera (result: **confirmed on the capture**; view direction = the at-vector of the game camera's zCVob)

- Added `vob_in_front <distance> <index>`: a VOb with the visual of VOb `<index>`, placed `<distance>` units along `zCVob::GetAtVectorWorld()` of the game camera (`reference/apis/gothic-api/ZenGin/Gothic_II_Addon/API/zVob.h:265`).
- Compilation: **confirmed** (DLL rebuilt at 18:02, 0 errors).
- Reading from the engine: at = (0.992, -0.124, 0). The VOb position (137.1, 348.2, 0) = the camera VOb position (-259.8, 397.7, 0) + 400 · at. So the `camera_move` to (-200, 300, -400) **did not persist**; the camera VOb went back to (-259.8, 397.7, 0) (as in step 30). Candidate (0, 0, -1) from step 37 is **rejected**: at is (0.992, -0.124, 0).
- Capture `front.png`: **confirmed**: a metal frame with the door visual (VOb 6617) is in front of the player, above the street, at the camera's world position.
- Not done: NEWWORLD.ZEN (the search of `sandbox/worlds/extracted-gothicvdfs` did not find the file), and the ASCII_PROPS port.
- Game processes stopped; original game and DevBridge untouched.
