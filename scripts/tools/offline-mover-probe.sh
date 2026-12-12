#!/bin/bash
set -u
# Stage 6 helper: open a world and list the find/properties of one mover VOb. Args: SRC OUT_JSON.
cd /c/Users/Zengine/Desktop/ZenBridge
B=build/integration-x64/src/offline/Release/zenbridge-offline.exe
SRC="$1"; OUT="$2"
coproc OFF { "$B"; }
ask() { echo "$1" >&${OFF[1]}; read -r R <&${OFF[0]}; echo "$R"; }
R1=$(ask "{\"id\":1,\"command\":\"open_world\",\"params\":{\"path\":\"$SRC\"}}")
S=$(echo "$R1" | sed -E 's/.*"session":"([^"]+)".*/\1/')
ask "{\"id\":2,\"command\":\"find_vobs\",\"params\":{\"session\":\"$S\",\"name_contains\":\"EVT_OC_MAINGATE\",\"limit\":5}}" > "$OUT"
ask "{\"id\":3,\"command\":\"list_properties\",\"params\":{\"session\":\"$S\",\"id\":\"vob:751\"}}" >> "$OUT"
exec {OFF[1]}>&-
