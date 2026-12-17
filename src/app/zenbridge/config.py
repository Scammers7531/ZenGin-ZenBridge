"""Ścieżki programu. Kolejność: argument > zmienna środowiskowa > config/local.zenbridge.json > domyślne w repozytorium."""
import json
import os
from dataclasses import dataclass
from pathlib import Path

from .errors import ZbError


def repository_root():
    return Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Config:
    root: Path
    offline_exe: Path
    game_dir: Path
    plugin_dll: Path
    work_dir: Path

    @property
    def original_game_dir(self):
        return self.root / "game"


# Układ przenośny (pakiet z Install-ZenBridge.ps1) ma pliki w bin/, kopię gry w game-copy/ i dane w work/; układ repozytorium w build/ i sandbox/.
_OFFLINE_CANDIDATES = (
    "bin/zenbridge-offline.exe",
    "build/integration-x64/src/offline/Release/zenbridge-offline.exe",
    "build/src/offline/Release/zenbridge-offline.exe",
    "build/src/offline/zenbridge-offline",
)


def load(root=None, **overrides):
    root = Path(root) if root else repository_root()
    local = {}
    local_file = root / "config" / "local.zenbridge.json"
    if local_file.is_file():
        try:
            local = json.loads(local_file.read_text(encoding="utf-8-sig"))  # także z BOM (PowerShell 5.1)
        except ValueError as e:
            raise ZbError("invalid_config", f"config/local.zenbridge.json nie jest poprawnym JSON: {e}")

    def pick(key, env, default):
        value = overrides.get(key) or os.environ.get(env) or local.get(key)
        if value:
            path = Path(value)
            return path if path.is_absolute() else root / path
        return default

    default_offline = next((root / c for c in _OFFLINE_CANDIDATES if (root / c).is_file()), root / _OFFLINE_CANDIDATES[1])
    portable = (root / "bin" / "zenbridge-offline.exe").is_file()
    default_plugin = root / "bin" / "ZenBridgeNative.dll" if portable else root / "build" / "integration-native-x86" / "Release" / "ZenBridgeNative.dll"
    default_game = root / "game-copy" if portable else root / "sandbox" / "native-regression" / "game"
    default_work = root / "work" if portable else root / "sandbox" / "zenbridge"
    return Config(
        root=root,
        offline_exe=pick("offline_exe", "ZENBRIDGE_OFFLINE_EXE", default_offline),
        game_dir=pick("game_dir", "ZENBRIDGE_GAME_DIR", default_game),
        plugin_dll=pick("plugin_dll", "ZENBRIDGE_PLUGIN_DLL", default_plugin),
        work_dir=pick("work_dir", "ZENBRIDGE_WORK_DIR", default_work),
    )
