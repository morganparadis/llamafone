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
        self.species, self.hh = "1", hh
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
REAL = ph.vision_problem, ph.image, ph.threading

TIMERS = []
social._timer = lambda d, fn: TIMERS.append(fn)
MET = set()
phone._have_clearly_met = lambda a, b: (int(a), int(b)) in MET or (int(b), int(a)) in MET
# As in the game: every viewer's network lists the whole PLAYED household,
# with empty fields for the ones they have no relationship with.
RELS = {(3, 1): "friend"}
def network(si):
    played = [{"sim_id": i, "in_household": True, "status": RELS.get((si.sim_id, i), ""), "friendship": None, "romance": None}
              for i in (1, 2, 7) if i != si.sim_id]
    return played + [{"sim_id": b, "in_household": False, "status": s, "friendship": 20, "romance": 0}
                     for (a, b), s in RELS.items() if a == si.sim_id and b not in (1, 2, 7)]
social._network = network
import llamafone.sim_context as sc
SEEN = set()
sc.has_met_in_person = lambda si, i: (si.sim_id, int(i)) in SEEN
BORN = [None]                                 # tick of Fran's latest birth
ms.days_since_milestone = lambda i, t: None if BORN[0] is None else (NOW[0] - BORN[0]) / float(ms._TICKS_PER_DAY)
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
real_offer, ph._offer = ph._offer, lambda si: OFFER.append((si, ph._new.pop((phone._load_epoch, si.sim_id), [])))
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
chk("crowd: who knows the baby, nobody knows Bea", "known by Aksel Hansen;" in c and "Bea" not in c and "a elderly" not in c
    and "elderly woman none of the commenters have met" in c, c)
f = ph.facts_for(T1, APOLLO, BEA)
chk("a sim from the played household isn't 'known' to a stranger", "Fran" not in f, f)
f = ph.facts_for(T2, AKS, APOLLO)
RELS[(3, 2)] = "coworker"; SIMS[2].age = "ADULT"
chk("played-household sim with a real relationship is known", ph.knows(APOLLO, 2) and not ph.knows(BEA, 2)); del RELS[(3, 2)]
RELS[(3, 7)] = "family"; chk("a relative who hasn't seen the baby hasn't met it", not ph.knows(APOLLO, 7))
SEEN.add((3, 7)); chk("...until they do", ph.knows(APOLLO, 7)); SEEN.clear(); del RELS[(3, 7)]
hide = ph.name_hider(T2, FRAN, [APOLLO])
h = hide("Fran's household:\n  - Miley Hansen (daughter, BABY)\nMiley was born. Miley Cyrus sang. Fran Hansen, Bea")
chk("unmet names come out of the rest of the prompt, other sims stay", h == "Fran's household:\n  - [the newborn baby in the photo] (daughter, BABY)\n"
    "[the newborn baby in the photo] was born. Miley Cyrus sang. Fran Hansen, [the elderly woman in the photo]", h)
chk("a name they've already been told stays", "Miley" in ph.name_hider(T2, FRAN, [APOLLO], heard="Fran: we named her Miley!")("Miley Hansen"))
chk("names someone knows stay", "Miley" in ph.name_hider(T2, FRAN, [APOLLO, AKS])("Miley Hansen"))
SIMS[7].age = "TODDLER"; chk("age as it was in the photo", "newborn baby" in ph.facts_for(T2, FRAN, AKS)); SIMS[7].age = "BABY"
NOW[0] += 3 * 1500 * 60 * 24; chk("old photo says when, by the game clock", "Taken 3 days ago" in ph.facts_for(T1, FRAN, APOLLO), ph.facts_for(T1, FRAN, APOLLO)); NOW[0] -= 3 * 1500 * 60 * 24

u = ph.unmet_names(T2, FRAN, [APOLLO, AKS])
chk("unmet names, for the dev checks", u.get("Apollo Woodruff") == ["Miley", "Bea"] and u.get("Aksel Hansen") == ["Bea"] and u["*"] == ["Miley", "Bea"], u)
chk("a name the sender said doesn't count", "Miley" not in ph.unmet_names(T2, FRAN, [APOLLO], heard="meet Miley!")["Apollo Woodruff"])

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
for e in ("No endpoints found that support image input", "this model is missing data required for image input",
          "image input is not supported - hint: if this is unexpected, you may need to provide the mmproj",
          "Invalid content type. image_url is only supported by certain models.", "unknown variant `image_url`, expected `text`"):
    chk("can't see: " + e[:40], "can't look at" in api._explain_no_vision(e, msg, "m"))
for e in ("image exceeds 5 MB maximum", "Rate limit: images per min", "Provisioned throughput isn't supported here",
          "Could not process image", "Unsupported image format", "failed to decode image"):
    chk("not about seeing: " + e[:40], api._explain_no_vision(e, msg, "m") == e)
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
real_add_entry = journal.add_entry
journal.add_entry = lambda kind, text, **k: J.append((kind, text, k))
phone._calculate_reply_delay = lambda c: 0
phone._show_phone_dialog = lambda si, t, b, **k: POP.append(b) or True
phone._refresh_milestones_for = lambda *a: None
phone._describe_relationship = lambda *a, **k: "REL"
phone._describe_recipient = lambda *a, **k: "Fran's household:\n  - Miley Hansen (daughter, BABY)"
phone._apply_mood_from_text = lambda text, **k: phone.moodlets.extract_mood_tag(text)[0]
phone._get_mutual_contacts = lambda c, **k: []
REPLY[0] = "omg you had a BABY?\nMOOD: happy\nPHOTO: A newborn asleep next to an elderly woman."
ph.send(FRAN, {"name": "Apollo Woodruff", "sim_info": APOLLO}, T2, JPG, "look who's here")
m, system = REQ[-1]
chk("picture and facts go with the text", m[0]["images"] == [JPG] and "Fran's own child" in m[0]["content"] and "attached photo, with this message: \"look who's here\"" in m[0]["content"], m[0]["content"])
chk("no unmet name anywhere in the prompt", "Bea" not in m[0]["content"] and "Miley" not in m[0]["content"], m[0]["content"])
chk("asked for the PHOTO line", "PHOTO: <one neutral" in system)
chk("reply shown without tags", POP[-1] == "omg you had a BABY?", POP[-1])
chk("history keeps the description", J[-1][1] == "Text conversation with Apollo Woodruff:\nFran: [photo: A newborn asleep next to an elderly woman] look who's here\nApollo Woodruff: omg you had a BABY?", J[-1][1])
chk("history knows which photo it was", J[-1][2]["photo"] == ph._hex(T2), J[-1][2])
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
social._sim_brief = lambda si, with_kids=False: "adult; kids: Miley Hansen" if with_kids else "adult"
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
social._audience_candidates = lambda si, aud: [(APOLLO, "friend; has NOT met Miley in person yet", False)]
r.ResourceLoader = lambda k: types.SimpleNamespace(load_raw=lambda silent_fail: JPG)
REPLY[0] = "[]"; p = ph.post(FRAN, T2, JPG, "meet Miley!", "friends"); TIMERS.pop()()
c = REQ[-1][0][0]["content"]
chk("post: only the player's own caption names the baby", c.count("Miley") == 1 and "POST:\nmeet Miley!" in c, c)
REPLY[0] = (None, ph.no_vision_message("m1")); POP.clear(); TIMERS.clear()
p = ph.post(FRAN, T2, JPG, "", "friends"); TIMERS.pop()()
chk("model can't see: said once, not retried", not TIMERS and "can't look at pictures" in POP[-1] and "next time you load" in POP[-1], (TIMERS, POP))
REPLY[0] = (None, "Overloaded"); p = ph.post(FRAN, T2, JPG, "", "friends"); TIMERS.pop()()
chk("busy: still retried", len(TIMERS) == 1); TIMERS.clear()
r.ResourceLoader = lambda k: types.SimpleNamespace(load_raw=lambda silent_fail: None)


# --- 7. Pop-ups and the tile --------------------------------------------------
PICK = []
social._picker = lambda a, title, text, rows, on_pick, ok="", cancel="", **k: PICK.append((title, [x[0] for x in rows], cancel, on_pick))
import threading
class Now:
    def __init__(self, target, **k): self.t = target
    def start(self): self.t()
ph.threading = types.SimpleNamespace(Thread=Now, RLock=threading.RLock, Event=threading.Event)
BOX = []
real_input = social._text_input
def box(a, title, ok, icon, on_submit, text="", initial="", on_cancel=None, allow_empty=False, cancel="Cancel", extra=()):
    BOX.append(types.SimpleNamespace(title=title, ok=ok, icon=icon, submit=on_submit, text=text, initial=initial, empty=allow_empty,
                                     cancel=cancel, extra=dict(extra), names=[x for x, _f in extra]))
    return True
social._text_input = box
ph.image = lambda t: JPG; ph.vision_problem = lambda: None
OUT = []
real_send, real_post = ph.send, ph.post
ph.send = lambda si, c, tex, d, words: OUT.append(("text", c["name"], tex, d, words))
ph.post = lambda si, tex, d, words, aud: OUT.append(("post", aud, tex, d, words))
ui = types.ModuleType("llamafone.phone_ui_interactions"); WHO = []
ui._show_recipient_picker = lambda kind, si, picked, on_cancel=None: WHO.append((picked, on_cancel))
sys.modules["llamafone.phone_ui_interactions"] = ui; pkg.phone_ui_interactions = ui
H1 = ph._hex(T1)
ph._new[(phone._load_epoch, 1)] = [H1]; n = len(PICK); real_offer(FRAN); b = BOX[-1]
chk("after a snap: straight to one box, no menu", len(PICK) == n and b.title == "Selfie with Apollo"
    and (b.ok, b.names, b.cancel) == ("Text it", ["Post to friends", "Post publicly"], "Not now") and b.empty)
chk("no instructions about the caption", "caption" not in b.text.lower() and "empty" not in b.text.lower(), b.text)
b.extra["Post publicly"]("hi all"); b.extra["Post to friends"]("")
chk("post: one press", OUT == [("post", "public", H1, JPG, "hi all"), ("post", "friends", H1, JPG, "")], OUT)
OUT.clear(); b.submit("look"); chk("text: then who", len(WHO) == 1 and not OUT)
WHO[-1][1](); chk("backing out of who: the box again, words kept", BOX[-1].initial == "look" and BOX[-1].title == b.title)
WHO[-1][0]({"name": "Apollo Woodruff", "sim_info": APOLLO}); chk("text goes out", OUT == [("text", "Apollo Woodruff", H1, JPG, "look")], OUT)
real_enabled, social.enabled = social.enabled, lambda: False
ph._ready(FRAN, T1); chk("Llamagram off: only Text it", BOX[-1].names == []); social.enabled = real_enabled

# A picture the game hasn't written down yet waits for the next save.
ph.image = lambda t: None; OUT.clear(); POP.clear(); TIMERS.clear()
ph._ready(FRAN, T1); chk("unreadable: the box still opens", BOX[-1].title == "Selfie with Apollo" and not POP)
BOX[-1].extra["Post to friends"]("later")
chk("...and says when it goes", not OUT and len(POP) == 1 and "next time you save" in POP[0] and len(TIMERS) == 1, POP)
tries = []; ph.image = lambda t: tries.append(t) or JPG
WAIT = lambda: (ph._load() or {}).get("waiting") or []
chk("...and it is kept with the save", len(WAIT()) == 1 and WAIT()[0]["words"] == "later")
TIMERS.pop()(); chk("no save since: not read again", not tries and not OUT and len(TIMERS) == 1)
open(SAVES + "/Slot_00000009.save", "wb").write(b"new"); TIMERS.pop()()
chk("not read while the game may still be writing", not tries and not OUT)
TIMERS.pop()()
chk("the game saved: it goes, once", OUT == [("post", "friends", H1, JPG, "later")] and not WAIT() and len(POP) == 1, OUT)
TIMERS.pop()(); chk("nothing left to wait for: stops looking", not TIMERS)
os.remove(SAVES + "/Slot_00000009.save")
ph.image = lambda t: None; ph._ready(FRAN, T1); BOX[-1].extra["Post to friends"]("x"); OUT.clear()
ph.image = lambda t: JPG; open(SAVES + "/Slot_00000009.save", "wb").write(b"exit"); SAVE[0] = None
for _ in range(3): TIMERS.pop()()
chk("saved on the way out: nothing sent on the loading screen", not OUT and len(TIMERS) == 1)
SAVE[0] = "Slot_00000001"; TIMERS.clear(); ph.resume_waiting(); chk("...and picked up when the save is back", len(TIMERS) == 1)
TIMERS.pop()(); TIMERS.pop()(); chk("...sent once", OUT == [("post", "friends", H1, JPG, "x")] and not WAIT(), OUT); TIMERS.clear()
real_contact, phone.contact_for_sim_info = phone.contact_for_sim_info, lambda si, o: {"name": o.first_name, "sim_info": o}
def hold(words):
    ph.image = lambda t: None; ph._ready(FRAN, T1); BOX[-1].submit(words); WHO[-1][0]({"name": "Apollo", "sim_info": APOLLO}); OUT.clear(); POP.clear()
def saved(n): open(SAVES + "/Slot_00000009.save", "wb").write(b"z" * n); TIMERS.pop()(); TIMERS.pop()()
hold("for Apollo"); ph.image = lambda t: JPG; saved(3); chk("a waiting text", OUT == [("text", "Apollo", H1, JPG, "for Apollo")], OUT); TIMERS.clear()
hold("lost"); ph._held.clear(); TIMERS.clear(); ph.resume_waiting(); TIMERS.pop()(); TIMERS.pop()()
chk("not in the save after a restart: waits for one more save", len(WAIT()) == 1 and not POP)
saved(5); chk("...then says it can't, with the words", not WAIT() and not OUT and len(POP) == 1 and "lost" in POP[0], POP); TIMERS.clear()
hold("old words"); d = ph._load(); d["waiting"][0]["tex"] = "ff"; d["photos"]["ff"] = {}; ph._set_aside(d, "ff"); chk("its id now belongs to a new picture: never sent with that", d["waiting"] == [] and "old words" in POP[-1], POP)
ph._save(dict(ph._load(), waiting=[])); TIMERS.clear(); phone.contact_for_sim_info = real_contact; os.remove(SAVES + "/Slot_00000009.save")
ui._show_recipient_picker = lambda *a, **k: False
ph.image = lambda t: JPG; ph._ready(FRAN, T1); n = len(BOX); BOX[-1].submit("keep me"); chk("the list of people didn't open: words kept", len(BOX) == n + 1 and BOX[-1].initial == "keep me")
ui._show_recipient_picker = lambda kind, si, picked, on_cancel=None: WHO.append((picked, on_cancel))
chk("brackets in a description can't leak it", ph.clean_desc("a [SALE] sign") == "a (SALE) sign")
ph._new[(phone._load_epoch, 1)] = [ph._hex(T1), ph._hex(T2)]; real_offer(FRAN)
chk("several photos: pick one, newest first", PICK[-1][1] == ["Photo of Miley and Bea", "Selfie with Apollo"], PICK[-1])
PICK[-1][3](1); chk("...then the same box", BOX[-1].title == "Selfie with Apollo")
n, nb = len(PICK), len(BOX); CFG["popup"] = False; ph._new[(phone._load_epoch, 1)] = [ph._hex(T1)]; real_offer(FRAN); CFG["popup"] = True
chk("pop-up off: quiet", (len(PICK), len(BOX)) == (n, nb))
ph._new[(phone._load_epoch, 7)] = [ph._hex(T1)]; real_offer(MILEY); chk("too young to text: quiet", (len(PICK), len(BOX)) == (n, nb))
def obj(tex, d): return types.SimpleNamespace(canvas_component=types.SimpleNamespace(get_canvas_texture_id=lambda: tex), definition=types.SimpleNamespace(id=d))
Photography.SMALL_PORTRAIT_OBJ_DEF = types.SimpleNamespace(id=555)
FRAN.objs = [obj(0x55, 555), obj(0x66, 999), obj(T1, 555), types.SimpleNamespace()]
ph.open_photos(FRAN)
chk("tile: known photos first, old ones too, paintings not", PICK[-1][1] == ["Take a selfie", "Take a photo", "Selfie with Apollo", "Photo"], PICK[-1])
PICK[-1][3](2); chk("tile: a photo opens the box", BOX[-1].title == "Selfie with Apollo")
with_desc = dict(ph.get(T1)); ph.set_desc(T1, "A blonde woman singing")
named = obj(T1, 555); named.custom_name, named.custom_description = "Tour 98", "best night ever"
FRAN.objs = [obj(T1, 555)]; plain = ph._label(H1, FRAN.objs[0])
chk("the AI's description never stands in for a caption", "blonde" not in " ".join(plain), plain)
chk("the player's own name and description on the photo are shown", ph._label(H1, named)[0] == "Tour 98" and "best night ever" in ph._label(H1, named)[1], ph._label(H1, named))
ph._ready(FRAN, H1, named); chk("...in the box too, and the photo is untouched", BOX[-1].title == "Tour 98" and (named.custom_name, named.custom_description) == ("Tour 98", "best night ever"))
ph.set_desc(T1, with_desc.get("desc") or "x")
blank = {"text": "", "photo": {"tex": H1, "desc": "A blonde woman singing"}}
chk("a post without a caption stays without one", social._own_words(blank) == "[photo]" and "blonde" in social._shown(blank))
import llamafone.messages as msgs
chk("Messages: same, and typed words stay", msgs._hide_desc("[photo: A blonde woman singing] look!") == "[photo] look!" and msgs._hide_desc("[photo]") == "[photo]")
FRAN.objs = []; ph.open_photos(FRAN); chk("no photos: the camera", PICK[-1][1] == ["Take a selfie", "Take a photo"])
PUSHED = []
ic = types.ModuleType("interactions.context"); ic.InteractionContext = type("IC", (), {"SOURCE_SCRIPT_WITH_USER_INTENT": 10, "__init__": lambda s, *a: None})
ip = types.ModuleType("interactions.priority"); ip.Priority = types.SimpleNamespace(High=2)
ii = types.ModuleType("interactions"); ii.__path__ = []
sys.modules.update({"interactions": ii, "interactions.context": ic, "interactions.priority": ip})
selfie = type("photography_TakeSelfie_CellPhone", (), {})
body = types.SimpleNamespace(inventory_component=[], _phone_affordances=(int, selfie), push_super_affordance=lambda a, t, c: PUSHED.append((a, t)) or True)
FRAN.get_sim_instance = lambda **k: body
CFG["popup"] = False; PICK[-1][3](0)
chk("Take a selfie opens the phone's own camera", PUSHED == [(selfie, body)], PUSHED)
nb = len(BOX); ph._new[(phone._load_epoch, 1)] = [H1]; real_offer(FRAN)
chk("...and its photo gets the box even with pop-ups off", len(BOX) == nb + 1)
ph._new[(phone._load_epoch, 1)] = [H1]; real_offer(FRAN); chk("...only that once", len(BOX) == nb + 1); CFG["popup"] = True
# Send Picture: one sim, camera, message, sent.
real_contact, phone.contact_for_sim_info = phone.contact_for_sim_info, lambda si, o: {"name": o.first_name, "sim_info": o}
ph.send_picture(FRAN, APOLLO); chk("Send Picture: the camera first", PICK[-1][0] == "Picture for Apollo" and PICK[-1][1][:2] == ["Take a selfie", "Take a photo"], PICK[-1])
OUT.clear(); PICK[-1][3](0); ph._new[(phone._load_epoch, 1)] = [H1]; nw = len(WHO); real_offer(FRAN); b = BOX[-1]
chk("...then a box with just Send", (b.title, b.ok, b.names) == ("To Apollo: Selfie with Apollo", "Send", []) and b.empty, (b.title, b.ok, b.names))
b.submit("look at us"); chk("...straight to them, no list of people", OUT == [("text", "Apollo", H1, JPG, "look at us")] and len(WHO) == nw, OUT)
ph._new[(phone._load_epoch, 1)] = [H1]; real_offer(FRAN); chk("the next ordinary photo isn't for them", BOX[-1].ok == "Text it")
phone.contact_for_sim_info = real_contact
body.push_super_affordance = lambda *a: 1 / 0; POP.clear(); PICK[-1][3](0)
chk("camera won't open: says what to do", len(POP) == 1 and "phone's own camera" in POP[0], POP)
ph.image = lambda t: JPG; ph.vision_problem = lambda: "blind"
nb = len(BOX); ph._ready(FRAN, T1); chk("blind model: told before writing anything", POP[-1] == "blind" and len(BOX) == nb)
ph.send, ph.post = real_send, real_post

# The real text box with extra buttons.
class Dlg:
    made = []
    def __init__(self, si, **k): self.text_input_responses, self.on, self.buttons = {}, [], (); Dlg.made.append(self)
    class TunableFactory:
        def default(self, si, **k): return Dlg(si, **k)
    def set_responses(self, r): self.buttons = r
    def add_listener(self, f): self.on.append(f)
    def show_dialog(self, **k): pass
class Resp:
    UiDialogUiRequest = types.SimpleNamespace(NO_REQUEST=0)
    def __init__(self, dialog_response_id, text, ui_request): self.id, self.text = dialog_response_id, text()
class TextDlg(Dlg):
    TunableFactory = classmethod(lambda cls: types.SimpleNamespace(default=lambda si, **k: Dlg(si, **k)))
ug = types.ModuleType("ui.ui_dialog_generic"); ug.UiDialogTextInputOkCancel = TextDlg
ud = types.ModuleType("ui.ui_dialog"); ud.UiDialogResponse = Resp
uu = types.ModuleType("ui"); uu.__path__ = []
sys.modules.update({"ui": uu, "ui.ui_dialog_generic": ug, "ui.ui_dialog": ud})
real_raw, social._raw = social._raw, lambda s: s
real_ui, social._ui = social._ui, lambda s: s
GOT = []
real_input(FRAN, "t", "Text it", FRAN, lambda w: GOT.append(("ok", w)), allow_empty=True,
           extra=[("A", lambda w: GOT.append(("A", w))), ("B", lambda w: GOT.append(("B", w)))])
d = Dlg.made[-1]; chk("extra buttons are drawn in order", [x.text for x in d.buttons] == ["A", "B"])
def hit(d, accepted, response, typed):
    for f in d.on: f(types.SimpleNamespace(accepted=accepted, response=response, text_input_responses={} if typed is None else {"message": typed}))
hit(d, True, 1, " x "); hit(d, False, d.buttons[1].id, " y "); hit(d, False, 2, "z")
chk("each button does its own thing, Cancel nothing", GOT == [("ok", "x"), ("B", "y")], GOT)
BOX.clear(); hit(d, False, d.buttons[0].id, None)
chk("typed words missing: asks again with an OK box instead of losing them", len(GOT) == 2 and BOX[-1].ok == "A" and BOX[-1].names == [])
BOX[-1].submit("w"); chk("...which does the same thing", GOT[-1] == ("A", "w")); social._raw, social._ui = real_raw, real_ui

ph._offer = lambda si: OFFER.append((si, ph._new.pop((phone._load_epoch, si.sim_id), [])))
ph.vision_problem, ph.image, ph.threading = REAL
social._text_input = real_input; TIMERS.clear()

# --- 8. Baby news lands on the right birth ----------------------------------
DAY = ms._TICKS_PER_DAY
SIMS[8] = SI(8, "Max", "Hansen", "BABY", True, "H")
YOUNG = {7}
ms._young_child_ids = lambda si: set(YOUNG) if si.sim_id in (1, 2) else set()
def told(tex, sender=FRAN):
    TOLD.clear(); ph.note_seen(tex, sender, APOLLO); return bool(TOLD)
BORN[0] = NOW[0] - DAY; chk("photo after the birth: told", told(T2))
chk("the other parent's photo counts too", told(T2, AKS) and TOLD[0][0] == 2)
BORN[0] = NOW[0] + DAY // 12; chk("birth noted two hours after the photo: told", told(T2))
NOW[0] += 40 * DAY; BORN[0] = NOW[0] - DAY
chk("old photo, new birth since: not told", not told(T2)); NOW[0] -= 40 * DAY
YOUNG.add(8); BORN[0] = NOW[0] - DAY; SIMS[7].age = "INFANT"
chk("photo of the older baby: not told", not told(T2))
SIMS[8].age = "INFANT"; SIMS[7].age_progress, SIMS[8].age_progress = 5.0, 1.0; chk("two infants, the older one: not told", not told(T2))
SIMS[7].age_progress = 1.0; chk("twins: told", told(T2)); SIMS[7].age = "BABY"; YOUNG.discard(8)

# --- 9. The game reuses ids after quitting without saving --------------------
OLD, NEWPIC = JPG, b"\xff\xd8\xff\xe0" + b"another" * 40
p = ph.post(FRAN, T1, OLD, "first", "friends"); TIMERS.clear()
r.ResourceLoader = lambda k: types.SimpleNamespace(load_raw=lambda silent_fail: NEWPIC)
snap(T1, CameraMode.SIM_PHOTO, [6]); TIMERS.clear()
chk("same id, new photo: the new picture and people", ph.image(T1) == NEWPIC and set(ph.get(T1)["subjects"]) == {"6"})
ref = social.get_post(p["id"])["photo"]["tex"]
chk("the old post keeps its own picture and people", ref == ph._hex(T1) + "~1" and ph.image(ref) == OLD and set(ph.get(ref)["subjects"]) == {"1", "3"}, ref)
snap(T1, CameraMode.PAINT_BY_REFERENCE, [])
chk("a painting took the id: the photo steps aside", ph.get(T1) is None and set(ph.get(ph._hex(T1) + "~2")["subjects"]) == {"6"})
KEYS = []; r.ResourceLoader = lambda k: types.SimpleNamespace(load_raw=lambda silent_fail: KEYS.append(k))
snap(T1, CameraMode.SIM_PHOTO, []); ph.image(T1); TIMERS.clear()
chk("the game's own key is asked first, then the save-file kind", len(KEYS) == 2 and KEYS[0].instance == T1 and KEYS[1][0] == 0xE88DB35F, KEYS)

# --- 10. Another save loaded while a request is on its way --------------------
other = DATA.replace("00000001", "00000002"); os.makedirs(other)
sid.data_path = lambda n: os.path.join(DATA if SAVE[0].endswith("1") else other, n) if SAVE[0] else None
def switch_save(): SAVE[0] = "Slot_00000002"; sid._last_handled_save_id = SAVE[0]; phone._cancel_all_timers()
def back(): SAVE[0] = "Slot_00000001"; sid._last_handled_save_id = SAVE[0]
def late(then):
    def go(messages, system=None, callback=None, **k): then(); callback(*(REPLY[0] if isinstance(REPLY[0], tuple) else (REPLY[0], None)))
    api.call_ai_async = go
back(); late(switch_save); n = len(J); TOLD.clear(); POP.clear(); REPLY[0] = "aw\nPHOTO: A baby."
ph.send(FRAN, {"name": "Apollo Woodruff", "sim_info": APOLLO}, T2, JPG, "")
chk("text: nothing shown or written in the other save", len(J) == n and not TOLD and not POP and not os.listdir(other), (J[n:], TOLD, POP, os.listdir(other)))
back(); social._cache = None; api.call_ai_async = fake_ai; REPLY[0] = "[]"
p = ph.post(FRAN, T2, JPG, "hi", "friends"); go = TIMERS.pop(); late(switch_save); TOLD.clear()
REPLY[0] = json.dumps([{"verdict": "good", "photo": "A baby"}, {"name": "Apollo Woodruff", "comment": "aw"}]); go()
chk("post: nothing written in the other save", not TOLD and not os.path.exists(other + "/Photos.json"), os.listdir(other))
back(); social._cache = None
chk("post: its comments still come when that save loads", not social.get_post(p["id"]).get("pass_done"))
def save_as(): SAVE[0] = "Slot_00000002"; sid._last_handled_save_id = SAVE[0]
late(save_as); n = len(J); REPLY[0] = "aw"
ph.send(FRAN, {"name": "Apollo Woodruff", "sim_info": APOLLO}, T2, JPG, "")
chk("Save As isn't a switch: the reply still comes", len(J) == n + 1); back()
snap(T3, CameraMode.SELFIE_PHOTO, []); phone._cancel_all_timers(); TIMERS.clear()
snap(T3 + 1, CameraMode.SELFIE_PHOTO, [])
chk("a pop-up lost to a save switch doesn't silence the next one", len(TIMERS) == 1); OFFER.clear(); TIMERS.pop()()
chk("...and only offers this save's photo", OFFER[0][1] == [ph._hex(T3 + 1)], OFFER)
import threading as _th
opened = []; ph.vision_problem = lambda: switch_save(); ph.image = lambda t: JPG
ph._compose = lambda *a: opened.append(a); ph._ready(FRAN, T2); [t.join(5) for t in _th.enumerate() if t.name == "Llamafone-Photo"]
chk("save switched during the model check: no dialog", not opened); back()
svc.get_photography_service = lambda: types.SimpleNamespace(get_loots_for_photo=lambda: [types.SimpleNamespace(
    _AUTO_FACTORY=types.SimpleNamespace(FACTORY_TYPE=type("RotateTargetPhotoLoot", (), {})), photographer=types.SimpleNamespace(sim_info=AKS))])
snap(T3 + 2, CameraMode.SIM_PHOTO, [1]); chk("photo belongs to the sim the game gives it to", ph.get(T3 + 2)["by"] == "2")

# --- Sending before any save: the game's own copy in Screenshots --------------
import llamafone.shots as shots, random, time as _t
def png(path, w, h, px, stamp, filt=None, bpp=3):
    rows, prev = b"", bytes(w * bpp)
    for y in range(h):
        row = b"".join(bytes(px(x, y)) + b"\xff" * (bpp - 3) for x in range(w)); f = y % 5 if filt is None else filt; out = bytearray()
        for i, v in enumerate(row):
            a, b, c = row[i - bpp] if i >= bpp else 0, prev[i], prev[i - bpp] if i >= bpp else 0
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            out.append((v - (0, a, b, (a + b) >> 1, a if pa <= pb and pa <= pc else b if pb <= pc else c)[f]) & 255)
        rows += bytes([f]) + bytes(out); prev = row
    ck = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    s = stamp.encode(); prop = b"\x01\0\0\0\x0a\0\0\0time_stamp" + struct.pack("<I", len(s)) + s
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2 if bpp == 3 else 6, 0, 0, 0)) + ck(b"IDAT", zlib.compress(rows)) + ck(b"prOP", prop) + ck(b"IEND", b""))
def pixels(b):
    c = dict(shots._chunks(b)); w, h = struct.unpack(">II", c[b"IHDR"][:8]); r = zlib.decompress(c[b"IDAT"]); n = 1 + w * 3
    return w, h, [[tuple(r[y * n + 1 + x * 3:y * n + 4 + x * 3]) for x in range(w)] for y in range(h)]
random.seed(4); NOISE = [[tuple(random.randrange(256) for _ in "rgb") for _ in range(64)] for _ in range(30)]
at = lambda x, y: NOISE[y][x]
SHOTS = os.path.dirname(SAVES) + "/Captures d'\u00e9cran"          # the folder's name depends on the language
for bpp in (3, 4):
    png(SHOTS + "/a.png", 64, 30, at, "x", bpp=bpp); chk(f"every row type decodes ({bpp} bytes)", pixels(shots.picture(SHOTS + "/a.png")) == (64, 30, NOISE))
png(SHOTS + "/a.png", 1440, 1080, lambda x, y: (x & 255, y & 255, 7), "x", 0); w, h, got = pixels(shots.picture(SHOTS + "/a.png"))
chk("a big one is shrunk", (w, h) == (720, 540) and got[3][5] == (10, 6, 7), (w, h))
open(SHOTS + "/a.png", "wb").write(b"nope"); chk("not a PNG: nothing", shots.picture(SHOTS + "/a.png") is None and not shots.finished(SHOTS + "/a.png"))

svc.get_photography_service = lambda: None
tp = types.ModuleType("crafting.take_photo")
class _BasePhotoMode:
    def _populate_take_photo_op(self, sims, interaction, take_photo_proto): take_photo_proto.num_photos_per_session = 5
class _Selfie(_BasePhotoMode):
    def _populate_take_photo_op(self, sims, interaction, take_photo_proto): super()._populate_take_photo_op(sims, interaction, take_photo_proto)
tp._BasePhotoMode = _BasePhotoMode; sys.modules["crafting.take_photo"] = tp
ph._hook_camera(); ph._hook_camera()
def open_camera(si=FRAN):
    op = types.SimpleNamespace(single_shot_mode=False); _Selfie()._populate_take_photo_op([types.SimpleNamespace(sim_id=si.sim_id)], None, op)
    return op.num_photos_per_session, op.single_shot_mode
KEY = (ph._load_number(), 1)
ph._from_tile.clear(); chk("the phone's own camera: still five", open_camera() == (5, False))
ph._from_tile[KEY] = (_t.monotonic(), None); chk("Photos tile: still five", open_camera() == (5, False))
ph._from_tile[KEY] = (_t.monotonic(), APOLLO); chk("Send Picture: one", open_camera() == (1, True))
chk("closed without a photo, then the phone's camera: five, and not for Apollo", open_camera() == (5, False) and KEY not in ph._from_tile)

import importlib, threading
ASKED = []
class Ask:
    def __init__(self): self.sim_ids = []
pb = types.ModuleType("protocolbuffers"); pb.DistributorOps_pb2 = types.SimpleNamespace(MakeMemoryFromPhoto=Ask, Operation=types.SimpleNamespace(MAKE_MEMORY_FROM_PHOTO=77))
dpk = types.ModuleType("distributor"); dpk.__path__ = []; ops = types.ModuleType("distributor.ops"); ops.GenericProtocolBufferOp = lambda kind, m: (kind, m)
dsys = types.ModuleType("distributor.system"); GAME = [lambda: None]
dsys.Distributor = types.SimpleNamespace(instance=lambda: types.SimpleNamespace(add_op=lambda sim, op: (ASKED.append((sim, op)), GAME[0]())))
sys.modules.update({"protocolbuffers": pb, "distributor": dpk, "distributor.ops": ops, "distributor.system": dsys})
class SimWithHouse:
    sim_id, household_id, first_name = 1, 88, "Fran"
    def get_sim_instance(self, **k): return "FRAN-SIM"
photo = types.SimpleNamespace(canvas_component=types.SimpleNamespace(painting_state=types.SimpleNamespace(texture_id=0xAB00), painting_effect=3, time_stamp="now"))
ph._COPY_WAIT = 0.7
GAME[0] = lambda: png(SHOTS + "/new.png", 8, 6, lambda x, y: (5, 6, 7), "x"); got = ph._make_copy(SimWithHouse(), 0xAB00, photo)
chk("not saved yet: the game draws it, no save needed", got and pixels(got)[2][0][0] == (5, 6, 7), got)
sim, (kind, m) = ASKED[-1]; chk("...asked the way Make Memory asks", (sim, kind, m.household_id, m.sim_ids, m.texture_id, m.filter_style, m.time_stamp) == ("FRAN-SIM", 77, 88, [1], 0xAB00, 3, "now"), vars(m))
GAME[0] = lambda: None; chk("nothing comes: it waits for a save, an old picture is never used", ph._make_copy(SimWithHouse(), 0xAB00, photo) is None)
GAME[0] = lambda: open(SHOTS + "/half.png", "wb").write(open(SHOTS + "/new.png", "rb").read()[:60]); chk("half-written: not used", ph._make_copy(SimWithHouse(), 0xAB00, photo) is None)
GAME[0] = lambda: [png(f"{SHOTS}/two{i}.png", 8, 6, lambda x, y: (i, i, i), "x") for i in (1, 2)]; chk("two at once: not sure, not used", ph._make_copy(SimWithHouse(), 0xAB00, photo) is None)
PK = {"a": 1}; real = ph._make_copy; ph._make_copy = lambda *a: PK.update(got=a) or b"\x89PNGcopy"; ph.image = lambda t: None; ph.vision_problem = lambda: None; ph.switched = lambda b: False
sent = []; ph._compose = lambda si, tex, data, obj, to=None, **k: sent.append(data.wait())
ph._ready(FRAN, T1, photo, APOLLO); _t.sleep(0.3); chk("Send Picture uses it", sent == [b"\x89PNGcopy"], sent)
PNG = shots.picture(SHOTS + "/new.png"); PB = base64.b64encode(PNG).decode()
kinds = [str(api._attach_images([{"role": "user", "content": "hi", "images": [PNG]}], p)) for p in ("claude", "gemini", "openai")]
chk("sent as what it is", all("image/png" in k and "jpeg" not in k and PB in k for k in kinds), kinds)
ph.keep("ab00", PNG); chk("kept, and read back", ph._is_picture(open(ph._kept_path("ab00"), "rb").read()))
import llamafone.messages as msgs
ph._save(dict(ph._load(), waiting=[{"id": "q", "tex": "ab01", "by": "1", "words": "maddox says hi!", "audience": None, "to": "3"}]))
msgs._sending.clear(); th = {}; msgs._add_sending(th, 1, "Fran")
chk("a photo waiting for a save shows in Messages", list(th) == ["d:3"] and msgs.preview(th["d:3"]) == "Fran: [photo] maddox says hi! (goes out when you save)", th)
ph.set_desc("8ab00", "a boy on a rug"); d = ph._load(); d["photos"]["8800000000000d3"] = {"desc": "a girl", "key": [5, 6]}; ph._save(d)
chk("each photo's own picture, by the address the game's screens use", ph.tag(FRAN, "[photo: a boy on a rug] look") == f'<img src="img://photo/{0x8ab00}_g{0x800000}_t{0xE88DB35F}" width="108" height="144">', ph.tag(FRAN, "[photo: a boy on a rug] look"))
chk("...with the key the game gave", "_g6_t5" in ph.tag(FRAN, "[photo: a girl]") and ph.tag(FRAN, "[photo: another]") == "" and ph.tag(FRAN, "hi") == "")
chk("landscape, as the real ids have it", 'width="160"' in ph.tag(FRAN, th["d:3"]["messages"][-1][2]) or ph.find(FRAN, th["d:3"]["messages"][-1][2]) == "ab01")
now = msgs.sending(1, 3, "Apollo", "[photo] here's this cutie too", tex="88e612f37d8506d3")
chk("a photo not answered yet has its picture too", 'width="160"' in ph.tag(FRAN, "[photo] here's this cutie too")); msgs.sent(now)
chk("in the page, by its message", msgs.render([(None, "Fran", "[photo: a boy on a rug] look")], "Fran", names=False, picture=lambda x: ph.tag(FRAN, x)).endswith('height="144"><br>look</p>'))
slow = threading.Event(); ph.threading = threading; ph.image = lambda t: slow.wait(5) and PNG; ph.switched = lambda b: False; went = []
ph._deliver = lambda *a: went.append(a[2:4]); ph._from_tile[KEY] = (_t.monotonic(), APOLLO)
f = ph._Fetch(FRAN, "ab07", None); ph._go(FRAN, "ab07", f, "quick", contact={"name": "Apollo", "sim_info": APOLLO}); early = list(went); slow.set(); _t.sleep(0.4)
chk("Send before the picture is there: goes by itself when it is", early == [] and went == [(PNG, "quick")], (early, went))
ph._save(dict(ph._load(), waiting=[]))

# --- Each text keeps its own photo ------------------------------------------
BOOK = []
journal._load = lambda: BOOK
journal._save = lambda entries: None
journal._now_ingame_ticks = lambda: None
def texted(to, tex, desc, words):
    ph.set_desc(tex, desc)
    real_add_entry("text", f"Text conversation with {to.first_name} {to.last_name}:\nFran: {ph.with_caption(desc, words)}\n{to.first_name} {to.last_name}: [photo] nice",
                   sim_name=f"{to.first_name} {to.last_name}", recipient_name="Fran Hansen", sim_id=to.sim_id, recipient_id=1, photo=ph._hex(tex))
def drawn(to):
    t = msgs.direct_thread(FRAN, to.sim_id)
    page = msgs.render([m for p in reversed(msgs.pages(t)) for m in p], "Fran", names=False, picture=lambda x: ph.tag(FRAN, x))
    return re.findall(r"img://photo/(\d+)_", page)
import re
A, B = 0x88e612f37d8506e1, 0x88e612f37d8506e2
texted(APOLLO, A, "a cat on a chair", "look"); texted(BEA, A, "a striped cat asleep", "my cat")
chk("same photo to two people: both chats keep it", drawn(APOLLO) == [str(A)] and drawn(BEA) == [str(A)], (drawn(APOLLO), drawn(BEA)))
texted(APOLLO, B, None, "here")
chk("no description from the AI: still has its picture", drawn(APOLLO) == [str(A), str(B)], drawn(APOLLO))
chk("their own words are never taken for the photo", all(not getattr(m[2], "tex", None) for m in msgs.direct_thread(FRAN, 3)["messages"] if m[1] != "Fran"))
for e_ in BOOK: e_.pop("photo")
chk("texts from before: found by any description the photo has had", drawn(APOLLO) == [str(A)] and drawn(BEA) == [str(A)], (drawn(APOLLO), drawn(BEA)))
BOOK[0]["photo"] = ph._hex(A); d = ph._load(); ph._set_aside(d, ph._hex(A)); ph._save(d)
chk("its id goes to a new picture: the old text doesn't show that one", BOOK[0]["photo"] == ph._hex(A) + "~1" and drawn(APOLLO) == [], (BOOK[0], drawn(APOLLO)))

print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
