import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Photos: the hook, reading the JPEG (game loader or .save file), what each
viewer may know, the request each provider gets, and texts / Llamagram posts
that carry a photo. Real photos.py, api_client, phone.send_text, and
social.player_post run; the game and the network are stand-ins."""
import base64, enum, json, os, struct, sys, tempfile, types, zlib

sys.path.insert(0, _REPO + "/src")
tmp = tempfile.mkdtemp()
os.environ["USERPROFILE"] = os.environ["HOME"] = tmp
SAVES = tmp + "/Documents/Electronic Arts/The Sims 4/saves"; DATA = SAVES + "/Llamafone/Slot_00000001"
os.makedirs(DATA)
pkg = types.ModuleType("llamafone"); pkg.__path__ = [_REPO + "/src/llamafone"]; sys.modules["llamafone"] = pkg
sid = types.ModuleType("llamafone.save_id")
SAVE = ["Slot_00000001"]
sid.data_path = lambda n: os.path.join(DATA, n) if SAVE[0] else None
sid.data_dir = lambda: DATA if SAVE[0] else None
sid.get_current_save_id = lambda: SAVE[0]
sid._saves_folder = lambda: SAVES
sys.modules["llamafone.save_id"] = sid; pkg.save_id = sid
POP = []
nt = types.ModuleType("llamafone.notifications"); nt.show = lambda t, b, **k: POP.append(b); nt.show_error = lambda e, **k: POP.append("ERR " + str(e))
sys.modules["llamafone.notifications"] = nt; pkg.notifications = nt
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {extra!r}"))
    if not cond:
        fails.append(label)


class SI:
    def __init__(self, i, f, l, age="YOUNGADULT", male=False, hh=None):
        self.sim_id, self.first_name, self.last_name, self.age, self.is_male = i, f, l, age, male
        self.species, self.hh = "Species.HUMAN", hh
        self.household = types.SimpleNamespace(sim_info_gen=lambda: iter([s for s in SIMS.values() if s.hh == self.hh]))
        self.objs = []
    def get_sim_instance(self, **k): return types.SimpleNamespace(inventory_component=self.objs)


SIMS = {}
for a in ((1, "Fran", "Hansen", "YOUNGADULT", False, "H"), (2, "Aksel", "Hansen", "ADULT", True, "H"),
          (7, "Miley", "Hansen", "BABY", False, "H"), (3, "Apollo", "Woodruff", "YOUNGADULT", True, "W"),
          (6, "Bea", "Stranger", "ELDER", False, "S")):
    SIMS[a[0]] = SI(*a)
FRAN, AKS, MILEY, APOLLO, BEA = (SIMS[i] for i in (1, 2, 7, 3, 6))
svc = types.ModuleType("services")
svc.sim_info_manager = lambda: types.SimpleNamespace(get=SIMS.get)
svc.active_household = lambda: types.SimpleNamespace(sim_info_gen=lambda: iter([FRAN, AKS, MILEY]))
svc.client_manager = lambda: None
sys.modules["services"] = svc
ob = types.ModuleType("objects"); ob.ALL_HIDDEN_REASONS = 3; sys.modules["objects"] = ob

import llamafone.config as cfg
CFG = {"provider": "claude", "model": "claude-haiku-5-5", "popup": True}
cfg.is_configured = lambda: True
cfg.get_provider = lambda: CFG["provider"]
cfg.get_model = lambda: CFG["model"]
cfg.get_photo_popup = lambda: CFG["popup"]
cfg.get_api_key = lambda: "k"
import llamafone.api_client as api
import llamafone.milestones as ms
import llamafone.social as social
import llamafone.phone as phone
import llamafone.photos as ph
import llamafone.journal as journal

TIMERS = []
social._timer = lambda d, fn: TIMERS.append(fn)
MET = set()
phone._have_clearly_met = lambda a, b: (int(a), int(b)) in MET or (int(b), int(a)) in MET
social._network_ids = lambda si: {"1", "2", "3"} - {str(si.sim_id)}
social._children_ids = lambda si: {7} if si.sim_id in (1, 2) else set()
ms._young_child_ids = lambda si: {7} if si.sim_id in (1, 2) else set()
TOLD = []
ms.record_told = lambda *a, how="text": TOLD.append(a + (how,))
NOW = [50 * 1500 * 60 * 24 + 1500 * 60 * 60 * 0 + 1500 * 60 * 14]
ms._now_sim_ticks = lambda: NOW[0]

JPG = b"\xff\xd8\xff\xe0" + b"photo-bytes" * 40


def dbpf(path, entries):
    """entries: [(type, group, instance, bytes, zlib?)]"""
    body, idx, off = b"", b"", 96
    for t, g, i, b, z in entries:
        raw = zlib.compress(b) if z else b
        idx += struct.pack("<IIIIIII", t, g, i >> 32, i & 0xFFFFFFFF, off, len(raw) | 0x80000000, len(b)) + struct.pack("<HH", 0x5A42 if z else 0, 1)
        body += raw; off += len(raw)
    head = bytearray(96); head[:4] = b"DBPF"
    struct.pack_into("<I", head, 36, len(entries)); struct.pack_into("<Q", head, 64, off)
    open(path, "wb").write(bytes(head) + body + struct.pack("<I", 0) + idx)


# --- 1. The hook -----------------------------------------------------------
class CameraMode(enum.IntEnum):
    FREE_FORM_PHOTO = 0; SIM_PHOTO = 1; SELFIE_PHOTO = 2; TWO_SIM_SELFIE_PHOTO = 3; PAINT_BY_REFERENCE = 5
    @classmethod
    def is_for_reference(cls, m): return m == cls.PAINT_BY_REFERENCE
CALLS = []
class Photography:
    @classmethod
    def create_photo_from_photo_data(cls, camera_mode, camera_quality, photographer_sim_id, target_obj_id, target_sim_ids, res_key,
                                     second_res_key, photo_style, photo_size, photo_orientation, photographer_sim_info,
                                     photographer_sim, time_stamp, selected_mood_param):
        CALLS.append((cls, res_key)); return "made"
cr = types.ModuleType("crafting"); cr.__path__ = []
m1 = types.ModuleType("crafting.photography"); m1.Photography = Photography
m2 = types.ModuleType("crafting.photography_enums"); m2.CameraMode = CameraMode
sys.modules.update({"crafting": cr, "crafting.photography": m1, "crafting.photography_enums": m2})
chk("hook installs, twice is once", ph.install_hook() and ph.install_hook())


def snap(tex, mode, targets, si=FRAN):
    return Photography.create_photo_from_photo_data(mode, 0, si.sim_id, 0, targets, types.SimpleNamespace(instance=tex), None, 0, 0, 0, si, None, 0, None)


OFFER = []
real_offer, ph._offer = ph._offer, lambda si: OFFER.append((si, ph._new.pop(si.sim_id, [])))
T1, T2, T3 = 0xC0000000000006CC, 0xC0000000000006CD, 0xC0000000000006CE
chk("the game's own result comes back", snap(T1, CameraMode.SELFIE_PHOTO, [3]) == "made" and CALLS == [(Photography, CALLS[0][1])])
snap(T2, CameraMode.SIM_PHOTO, [7, 6])
snap(0x99, CameraMode.PAINT_BY_REFERENCE, [3])
chk("one pop-up for the whole session", len(TIMERS) == 1); TIMERS.pop()()
chk("both photos offered, painting reference ignored", OFFER[0][1] == [ph._hex(T1), ph._hex(T2)], OFFER)
chk("selfie includes the photographer", set(ph.get(T1)["subjects"]) == {"1", "3"} and set(ph.get(T2)["subjects"]) == {"7", "6"})
broken = ph._on_photo; ph._on_photo = lambda a: 1 / 0
chk("our error never breaks the game's photo", snap(T3, CameraMode.SELFIE_PHOTO, []) == "made"); ph._on_photo = broken

# --- 2. Reading the picture -----------------------------------------------
chk("not saved yet: None", ph.image(T1) is None)
dbpf(SAVES + "/Slot_00000001.save", [(0xD, 0, 5, b"x" * 9, False), (0xE88DB35F, 0x800000, T2, b"\x89PNG", False), (0xE88DB35F, 0x800000, T1, JPG, True)])
chk("read from the save by exact id, compressed", ph.image(T1) == JPG)
chk("not a JPEG: refused", ph.image(T2) is None)
dbpf(SAVES + "/Slot_00000009.save", [(0xE88DB35F, 0x800000, 0xABC, JPG, False)])
chk("another save's file isn't used for an old photo", ph.image(0xABC) is None)
open(SAVES + "/Slot_00000001.save", "wb").write(b"DBPF" + b"\0" * 10)
chk("a damaged save file: None, no crash", ph.image(T1) is None)
r = types.ModuleType("sims4.resources"); r.Key = lambda *a: a
r.ResourceLoader = lambda k: types.SimpleNamespace(load_raw=lambda silent_fail: JPG if k == (0xE88DB35F, T1, 0x800000) else None)
s4 = sys.modules.setdefault("sims4", types.ModuleType("sims4")); s4.resources = r; sys.modules["sims4.resources"] = r
chk("the game's loader is tried first", ph.image(T1) == JPG)

# --- 3. Who may know what ---------------------------------------------------
f = ph.facts_for(T1, FRAN, APOLLO)
chk("selfie: sender named, viewer sees themselves", "Fran Hansen, who sent it (young adult woman)" in f and "Apollo, in it themselves" in f, f)
f = ph.facts_for(T2, FRAN, APOLLO)
chk("unmet sim never named", "Bea" not in f and "elderly woman Apollo has never met" in f, f)
chk("sender's baby: theirs, but unnamed", "Fran's own child" in f and "Miley" not in f, f)
f = ph.facts_for(T2, FRAN, AKS)
chk("the other parent knows the baby", "Miley Hansen (newborn baby), who Aksel knows" in f and "Bea" not in f, f)
MET.add((3, 6)); chk("met once: named", "Bea Stranger" in ph.facts_for(T2, FRAN, APOLLO)); MET.clear()
chk("older photo: don't guess", "Don't guess names" in ph.facts_for(0x77, FRAN, APOLLO))
c = ph.facts_for_crowd(T2, FRAN, [APOLLO, AKS])
chk("crowd: who knows the baby, nobody knows Bea", "known by Aksel Hansen;" in c and "none of the commenters have met them" in c, c)
SIMS[7].age = "TODDLER"; chk("age as it was in the photo", "newborn baby" in ph.facts_for(T2, FRAN, AKS)); SIMS[7].age = "BABY"
NOW[0] += 3 * 1500 * 60 * 24; chk("old photo says when, by the game clock", "Taken 3 days ago" in ph.facts_for(T1, FRAN, APOLLO), ph.facts_for(T1, FRAN, APOLLO)); NOW[0] -= 3 * 1500 * 60 * 24

# --- 4. The request, per provider -------------------------------------------
B = base64.b64encode(JPG).decode()
msg = [{"role": "user", "content": "hi", "images": [JPG]}]
a = api._attach_images(msg, "claude")[0]
chk("claude", a == {"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": B}}, {"type": "text", "text": "hi"}]}, a)
for p in ("openai", "openrouter", "lmstudio"):
    a = api._attach_images(msg, p)[0]
    chk(p, a["content"][1]["image_url"]["url"] == "data:image/jpeg;base64," + B and "images" not in a)
chk("ollama", api._attach_images(msg, "ollama")[0] == {"role": "user", "content": "hi", "images": [B]})
plain = [{"role": "user", "content": "hi"}]
chk("no photo: request untouched", api._attach_images(plain, "claude") is plain)
chk("original message untouched", msg[0]["images"] == [JPG])
SENT = []
real_curl = api._curl
api._curl = lambda url, h, body, **k: (SENT.append((url, body)) or ('{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}', None, 0))
api._call_gemini("k", "gemini-2.5-flash", 100, "s", api._attach_images(msg, "gemini"))
g = json.loads(SENT[-1][1])["contents"][0]
chk("gemini", g == {"role": "user", "parts": [{"inline_data": {"mime_type": "image/jpeg", "data": B}}, {"text": "hi"}]}, g)
api._last_prompt_path = lambda: tmp + "/LastPrompt.txt"   # never the real Mods folder
api._log_prompt("s", msg, "m", "claude")
chk("prompt log notes the photo, not its bytes", "[photo attached:" in open(api._last_prompt_path(), encoding="utf-8").read())
chk("'can't see' error explained", "can't look at pictures" in api._explain_no_vision("model does not support image input", msg, "m1"))
chk("other errors, and texts without photos, unchanged", api._explain_no_vision("Overloaded", msg, "m") == "Overloaded" and api._explain_no_vision("bad image", plain, "m") == "bad image")

ANS = {}
def vis(provider, model, reply):
    CFG.update(provider=provider, model=model); ph._vision_cache.clear()
    api._curl = lambda *a, **k: reply
    return ph.vision_problem()
OR = json.dumps({"data": [{"id": "a/see", "architecture": {"input_modalities": ["text", "image"]}}, {"id": "a/blind", "architecture": {"input_modalities": ["text"]}}]})
chk("openrouter sees / blind", vis("openrouter", "a/see", (OR, None, 0)) is None and "a/blind can't look" in vis("openrouter", "a/blind", (OR, None, 0)))
chk("ollama sees / blind / old version", vis("ollama", "llava", ('{"capabilities":["completion","vision"]}', None, 0)) is None and vis("ollama", "llama3", ('{"capabilities":["completion"]}', None, 0)) and vis("ollama", "x", ("{}", None, 0)) is None)
LM = json.dumps({"data": [{"id": "v", "type": "vlm"}, {"id": "t", "type": "llm"}]})
chk("lmstudio sees / blind / offline", vis("lmstudio", "v", (LM, None, 0)) is None and vis("lmstudio", "t", (LM, None, 0)) and vis("lmstudio", "t", ("", "down", 7)) is None)
CFG.update(provider="claude", model="claude-haiku-5-5"); api._curl = real_curl

# --- 5. Texting a photo -----------------------------------------------------
REQ, REPLY = [], [None]
def fake_ai(messages, system=None, callback=None, **k):
    REQ.append((messages, system)); callback(*(REPLY[0] if isinstance(REPLY[0], tuple) else (REPLY[0], None)))
api.call_ai_async = fake_ai
J = []
journal.add_entry = lambda kind, text, **k: J.append((kind, text, k))
phone._calculate_reply_delay = lambda c: 0
phone._show_phone_dialog = lambda si, t, b, **k: POP.append(b) or True
phone._refresh_milestones_for = lambda *a: None
phone._describe_relationship = lambda *a, **k: "REL"
phone._describe_recipient = lambda *a, **k: "RECIP"
phone._apply_mood_from_text = lambda text, **k: phone.moodlets.extract_mood_tag(text)[0]
phone._get_mutual_contacts = lambda c, **k: []
REPLY[0] = "omg you had a BABY?\nMOOD: happy\nPHOTO: A newborn asleep next to an elderly woman."
ph.send(FRAN, {"name": "Apollo Woodruff", "sim_info": APOLLO}, T2, JPG, "look who's here")
m, system = REQ[-1]
chk("picture and facts go with the text", m[0]["images"] == [JPG] and "Fran's own child" in m[0]["content"] and "attached photo, with this message: \"look who's here\"" in m[0]["content"], m[0]["content"])
chk("Bea's name isn't in the prompt", "Bea" not in m[0]["content"])
chk("asked for the PHOTO line", "PHOTO: <one neutral" in system)
chk("reply shown without tags", POP[-1] == "omg you had a BABY?", POP[-1])
chk("history keeps the description", J[-1][1] == "Text conversation with Apollo Woodruff:\nFran: [photo: A newborn asleep next to an elderly woman] look who's here\nApollo Woodruff: omg you had a BABY?", J[-1][1])
chk("Apollo now knows about the baby", TOLD == [(1, 1, 3, "photo")], TOLD)
chk("description kept with the photo", ph.get(T2)["desc"].startswith("A newborn"))
TOLD.clear(); ph.send(FRAN, {"name": "Apollo Woodruff", "sim_info": APOLLO}, T1, JPG, "")
chk("no caption works; no baby news from a selfie", "with no message." in REQ[-1][0][0]["content"] and not TOLD)
n = len(J); REPLY[0] = (None, "no images please"); ph.send(FRAN, {"name": "Apollo Woodruff", "sim_info": APOLLO}, T1, JPG, "x")
chk("failed send: error shown, nothing recorded", len(J) == n and POP[-1].startswith("ERR"))
REPLY[0] = "sure"; phone.send_text({"name": "Apollo Woodruff", "sim_info": APOLLO}, "dinner?", sender_si=FRAN)
chk("ordinary text unchanged", "images" not in REQ[-1][0][0] and "PHOTO" not in REQ[-1][1] and 'Fran just texted Apollo Woodruff: "dinner?"' in REQ[-1][0][0]["content"] and "\nFran: dinner?\n" in J[-1][1], REQ[-1][0][0]["content"])

# --- 6. Posting a photo -----------------------------------------------------
social.enabled = lambda: True
social._audience_candidates = lambda si, aud: [(APOLLO, "friend", False), (AKS, "husband", False), (BEA, "stranger", True)]
social._provisional_projection = lambda *a: None
for fn in ("_partner_line", "_context_line", "_poster_life_block"): setattr(social, fn, lambda *a: "")
social._pair_history = lambda *a, **k: []
social._sim_brief = lambda si, **k: "adult"
social.followers_of = lambda si: 50
social._schedule_batches = lambda *a: ANS.setdefault("picked", a[2])
social._project = lambda *a, **k: ANS.__setitem__("projected", a[2])
TIMERS.clear(); TOLD.clear()
REPLY[0] = json.dumps([{"verdict": "good", "why": "cute", "photo": "Fran's kitchen with a baby in a crib."}, {"name": "Apollo Woodruff", "comment": "tiny!!", "mood": "happy"}, {"name": "Bea Stranger", "comment": "aw", "mood": "none"}])
p = ph.post(FRAN, T2, JPG, "", "friends")
chk("photo-only post is allowed", p and p["photo"]["tex"] == ph._hex(T2) and social._shown(p) == "[photo]", p)
TIMERS.pop()()
m, system = REQ[-1]
chk("comment pass sees the picture", m[0]["images"] == [JPG] and "THE POST HAS A PHOTO" in m[0]["content"] and '"photo" in the verdict' in system)
chk("comments still parsed", [c[1] for c in ANS["picked"]] == ["tiny!!", "aw"], ANS)
got = social.get_post(p["id"])
chk("description stored and shown", social._shown(got) == "[photo: Fran's kitchen with a baby in a crib]", got)
chk("friend who commented knows; stranger isn't recorded", TOLD == [(1, 1, 3, "photo")], TOLD)
chk("still an empty post without a photo", social.player_post(FRAN, "  ") is None)
os.remove(DATA + f"/Photos/{ph._hex(T2)}.jpg"); r.ResourceLoader = lambda k: types.SimpleNamespace(load_raw=lambda silent_fail: None)
n = len(REQ); social._generate_comments(p["id"])
chk("picture gone: no made-up comments, no request", len(REQ) == n and ANS["projected"] == [])
REPLY[0] = "[]"; p = social.player_post(FRAN, "hello"); TIMERS.pop()()
chk("ordinary post unchanged", "images" not in REQ[-1][0][0] and "photo" not in REQ[-1][1].split("Output ONLY")[1] and "photo" not in p)

# --- 7. Pop-ups and the tile --------------------------------------------------
PICK = []
social._picker = lambda a, title, text, rows, on_pick, ok="", cancel="", **k: PICK.append((title, [x[0] for x in rows], cancel, on_pick))
ph._new[1] = [ph._hex(T1)]; real_offer(FRAN)
chk("Text it / Post it / Not now", PICK[-1][:3] == ("Selfie with Apollo", ["Text it", "Post it"], "Not now"), PICK[-1])
ph._new[1] = [ph._hex(T1), ph._hex(T2)]; real_offer(FRAN)
chk("several photos: pick one, newest first", PICK[-1][1] == ["Photo of Miley and Bea", "Selfie with Apollo"], PICK[-1])
n = len(PICK); CFG["popup"] = False; ph._new[1] = [ph._hex(T1)]; real_offer(FRAN); CFG["popup"] = True
chk("pop-up off: quiet", len(PICK) == n)
ph._new[7] = [ph._hex(T1)]; real_offer(MILEY); chk("too young to text: quiet", len(PICK) == n)
def obj(tex, d): return types.SimpleNamespace(canvas_component=types.SimpleNamespace(get_canvas_texture_id=lambda: tex), definition=types.SimpleNamespace(id=d))
Photography.SMALL_PORTRAIT_OBJ_DEF = types.SimpleNamespace(id=555)
FRAN.objs = [obj(0x55, 555), obj(0x66, 999), obj(T1, 555), types.SimpleNamespace()]
ph.open_photos(FRAN)
chk("tile: known photos first, old ones too, paintings not", PICK[-1][1] == ["Selfie with Apollo", "Photo"], PICK[-1])
FRAN.objs = []; ph.open_photos(FRAN); chk("no photos: says so", "no photos" in POP[-1])
import threading
class Now:
    def __init__(self, target, **k): self.t = target
    def start(self): self.t()
ph.threading = types.SimpleNamespace(Thread=Now, RLock=threading.RLock)
THEN = []
ph._ready(FRAN, 0x123, lambda *a: THEN.append(a)); chk("unreadable: asks to save first", "Save your game" in POP[-1] and not THEN)
ph.image = lambda t: JPG; ph.vision_problem = lambda: "blind"
ph._ready(FRAN, T1, lambda *a: THEN.append(a)); chk("blind model: told before writing anything", POP[-1] == "blind" and not THEN)
ph.vision_problem = lambda: None
ph._ready(FRAN, T1, lambda *a: THEN.append(a)); chk("ready: goes on", THEN == [(FRAN, T1, JPG)])

print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
