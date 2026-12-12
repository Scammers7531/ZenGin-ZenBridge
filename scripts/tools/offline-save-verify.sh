#!/bin/bash
# Stage 6 diagnostics: open an original copy and save with keep_failed=true (one process, one session).
# Stage 6 helper: one offline process, open + save_experimental(keep_failed=true). Args: SRC OUT BACKUP_DIR RESULT_JSON (repo-relative).
set -u
cd /c/Users/Zengine/Desktop/ZenBridge
B=build/integration-x64/src/offline/Release/zenbridge-offline.exe
SRC="$1"; OUT="$2"; BK="$3"; RES="$4"
coproc OFF { "$B"; }
echo "{\"id\":1,\"command\":\"open_world\",\"params\":{\"path\":\"$SRC\"}}" >&${OFF[1]}
read -r L1 <&${OFF[0]}
echo "$L1" > "$RES.open.json"
S=$(echo "$L1" | sed -E 's/.*"session":"([^"]+)".*/\1/')
echo "{\"id\":2,\"command\":\"save_experimental\",\"params\":{\"session\":\"$S\",\"output\":\"$OUT\",\"enabled\":true,\"backup_dir\":\"$BK\",\"keep_failed\":true}}" >&${OFF[1]}
read -r L2 <&${OFF[0]}
echo "$L2" > "$RES"
exec {OFF[1]}>&-
echo done > "$RES.done"
