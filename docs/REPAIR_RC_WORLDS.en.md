# Repairing worlds edited with RC1 and RC2

[Polska wersja](REPAIR_RC_WORLDS.md)

ZenBridge 1.0.0-rc.1 and 1.0.0-rc.2 stored the visual class `zCMesh` for new objects with a `.3DS` model. The engine expects `zCProgMeshProto`. Version 1.0.0-rc.3 finds such objects and repairs them.

## Does this concern your world

Yes, if any of these was done in RC1 or RC2 and the world was saved:

- an object with a `.3DS` model was created (`add_object`, also in `batch`, `scatter_objects`, `populate_region`, `changeset_apply`);
- the visual of an object was changed to a `.3DS` model;
- an object created in this way was copied. The copy inherited the defect.

Objects that come from the original world, and their copies, are correct. Saving a world without such changes did no harm either.

## Symptoms

They depend on how the game is started:

| Start | What you see |
|---|---|
| without the engine log | the world loads, the error leaves no trace |
| `-zlog:5,s` and similar | the game stops at an "Error-Message" window on the first such object |

The text of the error: `class from file does not match class from 'objectUseThis', file: zCMesh, obj: zCProgMeshProto`.

## Repair

Work on a copy. The program never overwrites the source file, but a copy makes comparing easier.

1. Install RC3 in a **new folder** and open the world:

   ```json
   {"command": "open_world", "params": {"path": "D:/mod/MYWORLD.ZEN"}}
   ```

   The field `visual_class_mismatches` gives the number of defective objects. If it is missing, the world is fine in this respect and there is nothing to do.
2. Optionally see which objects they are:

   ```json
   {"command": "diagnose_world", "params": {"limit": 1000}}
   ```

   Look for the code `visual_class_mismatch`.
3. Repair all of them at once. It is one change, and `undo` reverts it:

   ```json
   {"command": "repair_world", "params": {"codes": ["visual_class_mismatch"]}}
   ```

   Only the visual class changes. The model name, position and other fields stay.
4. Save under a new name. The answer should have no `visual_class_mismatches` field, and `verified` should be `true`:

   ```json
   {"command": "save_world", "params": {"name": "MYWORLD_REPAIRED"}}
   ```

5. Check the world in the game. This needs a [copy of the game with the plugin](INSTALLATION.en.md):

   ```json
   {"command": "engine_load_check"}
   ```

   The command loads in the game exactly the file that was just saved. Point to another file with `path`. The checked file and the game saves stay unchanged.

   | `status` | Meaning |
   |---|---|
   | `passed` | the only good result (`"ok": true`): the world loaded, the engine log was working and it has no errors |
   | `failed` | the engine reported an error, showed an error window or did not load the world; see `engine_errors`, `dialogs` and `reason` |
   | `unverified` | evidence is missing, e.g. the log did not work; `unverified` gives the cause. It does not mean that the world is fine. Close other zSpy programs and repeat |

   Before you put the file into a mod, compare its SHA-256 with the field `file.sha256`. The original Gothic II worlds report no errors at all, so every entry is worth explaining.

Without a copy of the game, do steps 1–4 and then load the world in your own game started with `-zlog:5,s`.

## If you stay with RC2

Create new objects by copying a similar object from an **original** world (`duplicate_object` or `copy_from_world`), and do not change the model of the copy. Do not copy objects created in RC1 or RC2.

## If something does not add up

Open an [issue on GitHub](https://github.com/Scammers7531/ZenGin-ZenBridge/issues) with the result of `engine_load_check`, the ZenBridge version and the parameters the game was started with. Do not attach game files or other people's worlds.
