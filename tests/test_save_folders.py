"""One save never takes another save's Llamafone folder, and text typed while
Llamafone can't tell which save it's in is refused up front, not thrown away.
Usage: test_save_folders.py [another copy of the repo, to test its code]"""
import json, os, shutil, sys, tempfile, types

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else REPO
T = tempfile.mkdtemp()
root = os.path.join(T, "Llamafone")
os.makedirs(root)
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {str(extra)[:300]}"))
    if not cond:
        fails.append(label)


def mod(name, **attrs):
    m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m; return m


SHOWN, NOTES = [], []


class Dialog:
    def __init__(self, sim, *a, title=None, text=None, **k):
        self.title, self.text, self.rows, self.listeners, self.text_input_responses = title(), text(), [], [], {}
        self.accepted = True
    def add_row(self, r): self.rows.append(r)
    def add_listener(self, f): self.listeners.append(f)
    def show_dialog(self, **k): SHOWN.append(self)
    def build_msg(self, **k): return None
    @classmethod
    def TunableFactory(cls): return types.SimpleNamespace(default=lambda *a, **k: cls(*a, **k))


class SI:
    def __init__(self, sim): self.sim = sim


mod("sims4"); mod("sims4.commands"); mod("sims4.log"); mod("services", current_zone=lambda: None)
mod("sims4.localization", LocalizationHelperTuning=types.SimpleNamespace(get_raw_text=lambda t: t))
mod("interactions"); mod("interactions.base"); mod("interactions.base.super_interaction", SuperInteraction=SI)
mod("ui"); mod("ui.ui_dialog_picker", UiItemPicker=Dialog, BasePickerRow=lambda **k: types.SimpleNamespace(**k))
mod("ui.ui_dialog_generic", UiDialogTextInputOkCancel=Dialog)
pkg = mod("llamafone", MOD_VERSION="test", _log=lambda m: None); pkg.__path__ = [CODE + "/src/llamafone"]
for n in ("phone", "sim_context", "dating"):
    setattr(pkg, n, mod("llamafone." + n, get_sim_player_bio=lambda i: ""))
pkg.notifications = mod("llamafone.notifications", show=lambda t, m, *a, **k: NOTES.append(m),
                        show_error=lambda m, *a, **k: NOTES.append(m))

from llamafone import save_id as sid, save_notes, sim_bios, contact_prefs
import llamafone.phone_ui_interactions as ui
sid._saves_folder = lambda: T
sid._log = contact_prefs._log = ui._log = lambda *a, **k: None
cur = {"slot": None}
sid.get_current_save_id = lambda: None if cur["slot"] is None else "Slot_%08x" % cur["slot"]
sid.dormant_reason = lambda: "blank" if cur["slot"] is None else None   # a new game, not saved yet


def text():
    return save_notes.get_notes(), sim_bios.get_bio(7), contact_prefs.get_note(7, 8)


WROTE = ("Mundo mágico, você não é daqui", "Coração partido", "irmã dela")
EMPTY = ("", "", "")

# 1. Every pair of slots where one's decimal number is the other's hex name.
for low in (10, 16, 19, 25):
    high = int(str(low), 16)
    for d in os.listdir(root):
        shutil.rmtree(os.path.join(root, d))   # each pair starts clean
    cur["slot"] = high
    save_notes.set_notes(WROTE[0]); sim_bios.set_bio(7, WROTE[1]); contact_prefs.set_note(7, 8, WROTE[2])
    cur["slot"] = low
    chk(f"slot {low} starts empty", text() == EMPTY, text())
    cur["slot"] = high
    chk(f"slot {high} keeps its text after slot {low} was opened", text() == WROTE, text())

# 2. A v3.1.3 folder (number and name) still comes along.
old = os.path.join(root, "Slot_00004373__My Save")
os.makedirs(old)
json.dump({"v": 1, "notes": "from v3.1.3"}, open(os.path.join(old, "SaveNotes.json"), "w"))
cur["slot"] = 4373
chk("a v3.1.3 folder is still picked up", save_notes.get_notes() == "from v3.1.3" and not os.path.exists(old), os.listdir(root))

# 3. A new game that hasn't been saved: say so before anything is typed.
sim = types.SimpleNamespace(first_name="Fran")
for key, name in (("save_notes", "Save Notes"), ("sim_bios", "Sim bios"), ("manage_contacts", "Manage Contacts")):
    cur["slot"] = None; SHOWN.clear(); NOTES.clear()
    ui._on_setting_picked(sim, {"kind": "action", "key": key})
    chk(f"unsaved game: {name} doesn't open, and says to save once", not SHOWN and len(NOTES) == 1 and "Save it once" in NOTES[0], (SHOWN, NOTES))
cur["slot"] = None; SHOWN.clear(); NOTES.clear()
ui._show_bio_edit_dialog(sim, 7)
chk("unsaved game: the Llamadate bio too", not SHOWN and len(NOTES) == 1, (SHOWN, NOTES))

# 4. In a saved game, Save Notes opens and keeps what's typed.
cur["slot"] = 22; SHOWN.clear(); NOTES.clear()
ui._on_setting_picked(sim, {"kind": "action", "key": "save_notes"})
chk("saved game: Save Notes opens", len(SHOWN) == 1 and not NOTES, (SHOWN, NOTES))
ui._show_settings_picker = lambda *a: None
d = SHOWN[0]; d.text_input_responses = {"save_notes": "Novas regras"}
d.listeners[0](d)
chk("saved game: the text is kept", save_notes.get_notes() == "Novas regras" and not NOTES, (save_notes.get_notes(), NOTES))

# 5. If the write fails, the typed text is shown instead of lost.
save_notes.set_notes = lambda t: False
d.text_input_responses = {"save_notes": "Texto longo"}
d.listeners[0](d)
chk("failed write: the player gets the text back", len(NOTES) == 1 and "Texto longo" in NOTES[0], NOTES)

shutil.rmtree(T)
print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} FAIL: {fails}")
