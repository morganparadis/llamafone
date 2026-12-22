"""Dev-only Sims 4 script: finds out how soon a phone photo's pixels can be
read. NOT part of the Llamafone release. Changes nothing in the game.

Use:
  1. python tools/dev/make_dev_mod.py photo
  2. In game, take a selfie with the phone, then a photo of someone else.
     Look at the two test pop-ups: does either show the picture?
  3. Save the game, quit, delete Mods/llamafone_dev_photo.ts4script
  -> results are in Documents/Llamafone_PhotoProbe/

Verified in the game's code: server_commands/photo_commands.get_photo_list
calls Photography.create_photo_from_photo_data(camera_mode, camera_quality,
photographer_sim_id, target_obj_id, target_sim_ids, res_key, ...) once per
photo kept, all positional. In a save file the photo is a JPEG resource
(type 0xE88DB35F, group 0x800000) whose instance id is the photo's texture id.
"""
import datetime
import os
import threading
import time

import sims4.resources
from crafting.photography import Photography

_OUT = os.path.join(os.path.expanduser("~"), "Documents", "Llamafone_PhotoProbe")
_GAME = os.path.join(os.path.expanduser("~"), "Documents", "Electronic Arts", "The Sims 4")
_SAVE_TYPE, _SAVE_GROUP = 0xE88DB35F, 0x00800000


def _log(msg):
    try:
        os.makedirs(_OUT, exist_ok=True)
        with open(os.path.join(_OUT, "probe.log"), "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3], msg))
    except Exception:
        pass


def _try_load(label, key):
    """Ask the game's resource loader for the photo and save what comes back."""
    keys = [("as given", key),
            ("save type", sims4.resources.Key(_SAVE_TYPE, key.instance, _SAVE_GROUP))]
    for name, k in keys:
        try:
            data = bytes(sims4.resources.ResourceLoader(k).load_raw(silent_fail=True) or b"")
            _log("{} / {} {}: {} bytes, starts {!r}".format(label, name, k, len(data), data[:12]))
            if data:
                fn = "{:016x}_{}_{}.bin".format(key.instance, label, name.replace(" ", "-"))
                with open(os.path.join(_OUT, fn), "wb") as f:
                    f.write(data)
        except Exception as e:
            _log("{} / {} {}: {}: {}".format(label, name, k, type(e).__name__, e))


def _recent_files(label, since):
    """Which files in the game's user folder changed since the photo?"""
    try:
        for root, dirs, files in os.walk(_GAME):
            dirs[:] = [d for d in dirs if d.lower() not in ("mods", "tray", "saves_backup_2026-10-12")]
            for fn in files:
                p = os.path.join(root, fn)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_mtime >= since:
                    _log("{} / changed file: {} ({} bytes)".format(label, os.path.relpath(p, _GAME), st.st_size))
    except Exception as e:
        _log("{} / file scan: {}: {}".format(label, type(e).__name__, e))


def _popup(photographer_info, key, photo_obj):
    from distributor.shared_messages import IconInfoData
    from sims4.localization import LocalizationHelperTuning
    from ui.ui_dialog_notification import UiDialogNotification

    def raw(s):
        return LocalizationHelperTuning.get_raw_text(s)
    tests = [("A: photo object", IconInfoData(obj_instance=photo_obj) if photo_obj is not None else None),
             ("B: texture key", IconInfoData(icon_resource=key))]
    for name, icon in tests:
        try:
            if icon is None:
                _log("popup {}: no photo object found".format(name))
                continue
            d = UiDialogNotification.TunableFactory().default(
                photographer_info, text=lambda *_, **__: raw("Can you see the photo in this pop-up?"),
                title=lambda *_, **__, : raw("Photo test " + name))
            d.show_dialog(icon_override=icon)
            _log("popup {}: shown".format(name))
        except Exception as e:
            _log("popup {}: {}: {}".format(name, type(e).__name__, e))


_original = Photography.create_photo_from_photo_data.__func__


def _patched(cls, *args, **kwargs):
    t0 = time.time()
    result = _original(cls, *args, **kwargs)
    try:
        names = ("camera_mode", "camera_quality", "photographer_sim_id", "target_obj_id", "target_sim_ids",
                 "res_key", "second_res_key", "photo_style", "photo_size", "photo_orientation",
                 "photographer_sim_info", "photographer_sim", "time_stamp", "selected_mood_param")
        got = dict(zip(names, args))
        got.update(kwargs)
        _log("==== PHOTO " + ", ".join("{}={!r}".format(n, got.get(n)) for n in names))
        key, info, sim = got.get("res_key"), got.get("photographer_sim_info"), got.get("photographer_sim")
        photo_obj = None
        for o in (getattr(sim, "inventory_component", None) or ()):
            c = getattr(o, "canvas_component", None)
            if c is not None and c.get_canvas_texture_id() == key.instance:
                photo_obj = o
        _log("photo object in inventory: {!r}".format(photo_obj))
        _try_load("now", key)
        _popup(info, key, photo_obj)

        def later():
            for wait in (2, 8, 30):
                time.sleep(wait)
                _try_load("plus{}s".format(int(time.time() - t0)), key)
            _recent_files("plus40s", t0 - 180)
        threading.Thread(target=later, daemon=True).start()
    except Exception as e:
        _log("probe failed: {}: {}".format(type(e).__name__, e))
    return result


Photography.create_photo_from_photo_data = classmethod(_patched)
_log("probe loaded")
