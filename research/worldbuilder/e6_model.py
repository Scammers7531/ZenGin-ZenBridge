#!/usr/bin/env python3
"""E6: czy proceduralny model może być zwykłym obiektem świata (.MRM)?

Hipoteza: oryginalny silnik sam konwertuje luźny plik 3DS z _work/Data/Meshes do _compiled/NAZWA.MRM przy pierwszym użyciu wizualizacji.
Kontrola: ten sam obiekt z nazwą bez pliku jest pusty; po konwersji MRM działa bez pliku 3DS.
"""
import json
import shutil
import sys
import time

from e2_island import GAME, Run, shot
from wb import props
from wb.client import ROOT, ApiError, ZenBridge
from pathlib import Path

MESHES = Path(GAME) / "_work/Data/Meshes"
WORLD = Path(GAME).parents[2] / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
NAME = "ZBWB_WELL"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e6")
    exports = ROOT / "sandbox/zenbridge/exports"
    loose, compiled = MESHES / f"{NAME}.3DS", MESHES / "_compiled" / f"{NAME}.MRM"
    if loose.exists() or compiled.exists():
        sys.exit("pozostałość po przerwanym przebiegu; sprawdź i usuń")
    before = {p.name for p in (MESHES / "_compiled").iterdir()}
    made = exports / "wb-well.3ds"
    made.unlink(missing_ok=True)
    try:
        with ZenBridge() as zb:
            mesh = props.well(5)
            obj = exports / "wb-well.obj"
            mesh.write_obj(obj)
            zb.call("open_world", path=str(WORLD), discard=True)
            zb.call("geometry_open", empty=True)
            zb.call("geometry_import_obj", path=str(obj))
            run.data["export"] = zb.call("geometry_export_3ds", output=made.name)
            zb.call("geometry_discard")
            wp = next(w for w in zb.call("list_waypoints", limit=5000)["waypoints"] if w["name"].startswith("OC"))
            x, y, z = wp["position"]
            ground = zb.call("raycast", origin=[x, y + 200, z], direction=[0, -1, 0])["point"][1]
            run.data["place"] = [wp["name"], x, ground, z]
            eye, target = [x - 420, ground + 330, z - 420], [x, ground + 130, z]

            def ray():
                """Kolizja w silniku: promień z góry w cembrowinę (90 cm od osi)."""
                zb.call("engine_hero_teleport", position=[x + 90, ground + 420, z])
                zb.call("engine_world_time", frozen=False)
                time.sleep(3)
                pos = zb.call("engine_hero_position")["pos"]
                zb.call("engine_world_time", frozen=True)
                return round(pos[1] - ground)
            run.step("kontrola: obiekt bez pliku modelu")
            vob = zb.call("add_object", type="zCVob", name="ZBWB_PROBE", visual=f"{NAME}.3DS", position=[x, ground, z], properties={"cd_static": True, "cd_dynamic": True, "show_visual": True})
            zb.call("refresh_preview", full=True)
            shot(run, zb, "1_no_file", eye, target)
            empty = zb.call("engine_object", id=vob["id"])
            run.data["no_file"] = {"engine": empty, "hero_height": ray()}
            zb.call("set_resolution", width=1280, height=720)  # kończy proces gry: nieudane wczytanie wizualizacji mogło zostać zapamiętane

            run.step("ten sam obiekt z luźnym plikiem 3DS")
            shutil.copyfile(made, loose)
            zb.call("refresh_preview", full=True)
            shot(run, zb, "2_loose_3ds", eye, target)
            run.data["loose"] = {"engine": zb.call("engine_object", id=vob["id"]), "hero_height": ray()}
            new = sorted(p.name for p in (MESHES / "_compiled").iterdir() if p.name not in before)
            run.data["files_created_by_engine"] = new
            run.check("engine_converted_3ds_to_mrm", compiled.is_file(), new)
            if compiled.is_file():
                keep = run.dir / compiled.name
                shutil.copyfile(compiled, keep)
                zb.call("set_resolution", width=1280, height=720)
                loose.unlink()
                zb.call("refresh_preview", full=True)
                shot(run, zb, "3_mrm_only", eye, target)
                run.data["mrm_only"] = {"engine": zb.call("engine_object", id=vob["id"]), "hero_height": ray(), "size": keep.stat().st_size}
                run.check("mrm_works_without_source", run.data["mrm_only"]["hero_height"] == run.data["loose"]["hero_height"] != run.data["no_file"]["hero_height"],
                          {k: run.data[k]["hero_height"] for k in ("no_file", "loose", "mrm_only")})
    except ApiError as e:
        run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:1200]}")
    finally:
        time.sleep(3)
        for p in [loose, *(q for q in (MESHES / "_compiled").iterdir() if q.name not in before), made, exports / "wb-well.obj", exports / "wb-well.mtl"]:
            p.unlink(missing_ok=True)
    run.check("game_copy_clean", {p.name for p in (MESHES / "_compiled").iterdir()} == before and not loose.exists())
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
