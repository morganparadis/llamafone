import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Core memories: made from recorded events (weddings, births, trips, deaths,
marriages ending) and from life-changing conversations; only the sims who
were there have them; duplicates from replayed sessions collapse; Remove
sticks; prompts get at most 8, pinned first. Real core_memories.py,
milestones._diff, trips, and moodlets run; the game is a stand-in."""
import json, os, sys, tempfile, types

sys.path.insert(0, _REPO + "/src")
tmp = tempfile.mkdtemp()
os.environ["USERPROFILE"] = os.environ["HOME"] = tmp
os.makedirs(tmp + "/Documents")
pkg = types.ModuleType("llamafone"); pkg.__path__ = [_REPO + "/src/llamafone"]; sys.modules["llamafone"] = pkg
DATA = tmp + "/Slot"; os.makedirs(DATA)
SAVE = ["Slot"]
sid = types.ModuleType("llamafone.save_id")
sid.data_path = lambda n: os.path.join(DATA, n) if SAVE[0] else None
sid.get_current_save_id = lambda: SAVE[0]
sid.off_notice = lambda: "Llamafone is off for this save until you save it once."
sys.modules["llamafone.save_id"] = sid; pkg.save_id = sid
POP = []
nt = types.ModuleType("llamafone.notifications"); nt.show = lambda t, b, **k: POP.append((t, b))
sys.modules["llamafone.notifications"] = nt; pkg.notifications = nt
SET = {"core_memories_enabled": True, "core_memory_popups": True}
cfg = types.ModuleType("llamafone.config")
cfg.get_core_memories_enabled = lambda: SET["core_memories_enabled"]
cfg.get_core_memory_popups = lambda: SET["core_memory_popups"]
sys.modules["llamafone.config"] = cfg; pkg.config = cfg

fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {extra!r}"))
    if not cond:
        fails.append(label)


HOME = types.SimpleNamespace(sim_info_gen=lambda: iter([FRAN, AKS, MILEY, OTTO]))


class SI:
    def __init__(self, i, f, l, dead=False, age="ADULT"):
        self.sim_id, self.first_name, self.last_name, self.is_dead, self.age = i, f, l, dead, age
        self.household, self.age_progress = HOME, 0.2
        self.relationship_tracker = types.SimpleNamespace(target_sim_gen=lambda: iter(SIMS))


FRAN, AKS, APOLLO = SI(1, "Francesca", "Hansen"), SI(2, "Aksel", "Hansen"), SI(3, "Apollo", "Woodruff")
LUCA, MARY, BEA = SI(4, "Luca", "Woodruff"), SI(5, "Marylou", "Woodruff"), SI(6, "Bea", "Stranger")
MILEY = SI(7, "Miley", "Hansen", age="BABY")
OTTO = SI(8, "Otto", "Hansen", age="BABY"); OTTO.age_progress = 6.0   # an older sibling, still a baby
SIMS = {s.sim_id: s for s in (FRAN, AKS, APOLLO, LUCA, MARY, BEA, MILEY, OTTO)}
svc = types.ModuleType("services")
svc.sim_info_manager = lambda: types.SimpleNamespace(get=SIMS.get)
svc.active_household = lambda: types.SimpleNamespace(sim_info_gen=lambda: iter([FRAN, AKS]))
svc.client_manager = lambda: None
sys.modules["services"] = svc

import llamafone.milestones as ms
import llamafone.trips as trips
import llamafone.moodlets as moodlets
import llamafone.core_memories as cm

DAY = 1500 * 60 * 24
NOW = [100 * DAY + DAY // 2]
cm._now_ticks = lambda: NOW[0]
CLOSE = {(1, 5), (4, 5)}
cm._is_close = lambda si, o: (si.sim_id, o.sim_id) in CLOSE


def put(events=(), snaps=None, trip=()):
    json.dump(list(events), open(ms._milestones_path(), "w")); json.dump({"schema_version": 1, "snapshots": snaps or {}}, open(ms._snapshots_path(), "w"))
    json.dump({"trips": list(trip)}, open(DATA + "/Trips.json", "w"))


def stored(): return json.load(open(DATA + "/CoreMemories.json", encoding="utf-8"))
def texts(): return [m["text"] for m in stored()["memories"] if not m["removed"]]
def ev(kind, sid, ticks=None, stamp="t", **k): return dict({"type": kind, "sim_id": str(sid), "sim_ticks": ticks, "timestamp": stamp, "sim_name": SIMS[sid].first_name}, **k)


# 1. First run on an existing save: old weddings (undated, no spouse recorded), births, trips. No old deaths.
SNAP = {"1": {"spouse_id": 2}, "2": {"spouse_id": 1}}
OLD = [ev("marriage", 2), ev("marriage", 1, stamp="t2"),
       ev("death", 5, 20 * DAY), ev("divorce_or_widowed", 5),
       ev("pregnancy_end", 1, 90 * DAY, "b1", told=[{"to": "3", "how": "present"}, {"to": "4", "how": "text"}]),
       ev("pregnancy_end", 2, 90 * DAY, "b1", mirror_of="1"),
       ev("pregnancy_end", 1, 90 * DAY + 5000, "b2"), ev("pregnancy_end", 2, 90 * DAY + 5000, "b2", mirror_of="1"),
       ev("marriage", 6)]
TRIPS = [{"id": "9", "kind": "vacation", "world": "Sulani", "lot": None, "start_ticks": 91 * DAY, "end_ticks": 94 * DAY,
          "members": {"1": "Francesca Hansen", "2": "Aksel Hansen", "3": "Apollo Woodruff"}},
         {"id": "10", "kind": "vacation", "world": "Selvadorada", "start_ticks": 99 * DAY, "end_ticks": None,
          "members": {"1": "Francesca Hansen", "2": "Aksel Hansen"}}]
MARY.is_dead = True
put(OLD, SNAP, TRIPS)
cm.sync()
chk("first run: one wedding, one birth, one finished trip", sorted(m["kind"] for m in stored()["memories"]) == ["birth", "trip", "wedding"], stored())
chk("wedding names both", "Francesca Hansen and Aksel Hansen got married." in texts(), texts())
chk("birth: who was there, not who was texted", any(t == "Francesca Hansen and Aksel Hansen had a baby. Apollo Woodruff was there." for t in texts()), texts())
chk("one summary pop-up, not three", len(POP) == 1 and "3 big moments" in POP[0][1], POP)
before = open(DATA + "/CoreMemories.json").read(); cm.sync(); cm.sync()
chk("syncing again changes nothing", open(DATA + "/CoreMemories.json").read() == before and len(POP) == 1)
src = open(ms._milestones_path()).read()
chk("recorded events untouched", json.loads(src) == json.loads(json.dumps(OLD)))

# 2. Only the sims who were there.
chk("spouses share it", "got married" in cm.format_for_prompt(AKS, FRAN))
p = cm.format_for_prompt(APOLLO, FRAN)
chk("Apollo: birth and trip, not the wedding", "had a baby" in p and "Sulani" in p and "married" not in p, p)
chk("Luca was only told: nothing", cm.format_for_prompt(LUCA, FRAN) == "")
chk("game-clock time label", "last week" in p or "days ago" in p, p)

# 3. New events, live.
POP.clear()
new = [ev("death", 5, NOW[0], "d"), ev("divorce_or_widowed", 5, NOW[0], "d", ex_id="4")]
put(OLD + new, SNAP, TRIPS); cm.sync()
chk("death: the close ones share it", any(m["kind"] == "death" and set(m["members"]) == {"1", "4"} for m in stored()["memories"]), stored())
chk("widowed isn't a breakup", not any(m["kind"] == "marriage_ended" for m in stored()["memories"]))
chk("pop-up for a new one", POP == [("New core memory", "Marylou Woodruff passed away.")] or POP == [("New core memory", "Marylou passed away.")], POP)
NOW[0] += DAY
new += [ev("pregnancy_end", 1, NOW[0], "b3"), ev("pregnancy_end", 2, NOW[0], "b3", mirror_of="1"), ev("divorce_or_widowed", 1, NOW[0], "x", ex_id="2"), ev("divorce_or_widowed", 2, NOW[0], "x", ex_id="1")]
put(OLD + new, SNAP, TRIPS); cm.sync()
chk("a later birth is a new memory, with the baby's name", any("had a baby, Miley." in t for t in texts()), texts())
chk("divorce once, for both", sum("marriage ended" in t for t in texts()) == 1, texts())
NOW[0] -= DAY
chk("rolled back: later events aren't in the prompt", "marriage ended" not in cm.format_for_prompt(AKS, FRAN))
NOW[0] += DAY

# 4. milestones records who.
base = {"spouse_known": True, "spouse_id": None}
d = ms._diff(dict(base), dict(base, spouse_id=2), "Francesca Hansen")
chk("marriage event records the spouse", d and d[0]["spouse_id"] == "2", d)
d = ms._diff(dict(base, spouse_id=2), dict(base), "Francesca Hansen")
chk("ended marriage records the ex", d and d[0]["ex_id"] == "2", d)

# 5. The conversation tag.
T = "I can't do this anymore.\nWe're done.\nMOOD: sad\nCORE_MEMORY: Apollo told Francesca he never wanted to see her again."
for label, t in (("tag last", T), ("tag before mood", "ok\nCORE_MEMORY: X happened to Y.\nMOOD: sad"), ("bold tag", "ok\n**CORE MEMORY:** X happened.\nMOOD: sad")):
    clean, s = cm.take_tag(t); body, mood = moodlets.extract_mood_tag(clean)
    chk(f"{label}: stripped, mood kept", s and "MEMORY" not in body.upper() and mood == "sad", (body, mood, s))
chk("'none' isn't a memory", cm.take_tag("hi\nCORE_MEMORY: none")[1] is None)
chk("never shown even where it isn't collected", moodlets.extract_mood_tag(T)[0] == "I can't do this anymore.\nWe're done.")
_, s = cm.take_tag(T); POP.clear()
chk("stored for the pair", cm.record_conversation(s, APOLLO, FRAN) and s in cm.format_for_prompt(APOLLO, FRAN) and s not in cm.format_for_prompt(AKS, FRAN))
chk("one a day per pair", not cm.record_conversation("Another big thing.", APOLLO, FRAN) and cm.record_conversation("Luca forgave Francesca.", LUCA, FRAN))
NOW[0] += DAY
chk("next day is fine", cm.record_conversation("Apollo apologized to Francesca.", APOLLO, FRAN))
chk("no tag, nothing stored", not cm.record_conversation(None, APOLLO, FRAN))

# 6. Player edits.
wed = next(m for m in cm.for_pair(1, 2) if m["kind"] == "wedding")
chk("edit", cm.edit(wed["id"], "Francesca and Aksel eloped.") and "eloped" in cm.format_for_prompt(AKS, FRAN))
cm.sync(); chk("sync keeps the edit, adds no copy", sum(m["kind"] == "wedding" for m in stored()["memories"]) == 1)
chk("empty edit refused", not cm.edit(wed["id"], "  "))
cm.remove(wed["id"]); cm.sync()
chk("removed stays removed, but is kept in the file", "eloped" not in cm.format_for_prompt(AKS, FRAN) and any(m["id"] == wed["id"] for m in stored()["memories"]))
for i in range(12): cm.add_by_player(FRAN, AKS, f"Written memory {i}.")
mine = [m for m in cm.for_pair(1, 2) if m["source"] == "player"]
cm.set_pinned(mine[-1]["id"], True)
p = cm.format_for_prompt(AKS, FRAN)
chk("8 of the player's own at most, pinned included", p.count("Written memory") == 8 and mine[-1]["text"] in p, p)
big = [m for m in cm.for_pair(1, 2) if m["kind"] in ("wedding", "birth", "death", "marriage_ended", "trip")]
chk("weddings, births, and trips are never crowded out", len(big) >= 3 and any(m["kind"] == "trip" for m in big)
    and all(m["text"] in p for m in big), p)
PICKS = []
real_picker, soc = None, sys.modules.get("llamafone.social") or __import__("llamafone.social", fromlist=["x"])
real_picker, soc._picker = getattr(soc, "_picker", None), lambda a, title, text, rows, pick, **k: PICKS.append((title, text)) or True
soc._clip = getattr(soc, "_clip", lambda t, n: t[:n])
cm.open_list(FRAN, AKS); chk("list: a title that fits on one line, names in the text", PICKS[-1][0] == "Core memories" and "Francesca and Aksel" in PICKS[-1][1], PICKS)
trip = next(m for m in big if m["kind"] == "trip")
cm._open_one(FRAN, AKS, trip, None); chk("trip: no second list of who went", "Everyone on the trip remembers it" in PICKS[-1][1] and "Also" not in PICKS[-1][1], PICKS[-1])
soc._picker = real_picker

# 7. Off / no save / bad file.
SET["core_memories_enabled"] = False
chk("off: no prompt, no rule, nothing recorded", cm.format_for_prompt(AKS, FRAN) == "" == cm.conversation_rule("A", "B") and not cm.record_conversation("Zed.", BEA, FRAN))
SET["core_memories_enabled"] = True
SAVE[0] = None
chk("no save identified: quiet", cm.sync() == 0 and cm.format_for_prompt(AKS, FRAN) == "" and cm.conversation_rule("A", "B") == "")
SAVE[0] = "Slot"
open(DATA + "/CoreMemories.json", "w").write("{broken")
cm.sync(); cm.add_by_player(FRAN, AKS, "x")
chk("unreadable file is never overwritten", open(DATA + "/CoreMemories.json").read() == "{broken")


# 8. Fixes from the 2026-12-22 review. Each starts from an empty save.
def fresh(since=None):
    if os.path.exists(DATA + "/CoreMemories.json"): os.remove(DATA + "/CoreMemories.json")
    POP.clear(); MARY.is_dead = False
    if since is not None:
        json.dump({"v": 1, "since_ticks": since, "memories": []}, open(DATA + "/CoreMemories.json", "w"))
def kinds(k): return [m for m in stored()["memories"] if m["kind"] == k]
T0 = 200 * DAY; NOW[0] = T0

# Seen in the real save: people at the second birth were also listed on the first, 8 days older.
fresh()
here = lambda t, *who: [{"to": str(w), "how": "present", "ticks": t} for w in who]
put([ev("pregnancy_end", 1, T0 - 10 * DAY, "b1", told=here(T0 - 2 * DAY, 3)), ev("pregnancy_end", 2, T0 - 10 * DAY, "b1", mirror_of="1"),
     ev("pregnancy_end", 1, T0 - 2 * DAY, "b2", told=here(T0 - 2 * DAY, 3)), ev("pregnancy_end", 2, T0 - 2 * DAY, "b2", mirror_of="1")])
cm.sync()
chk("witness of the next birth isn't put at the earlier one", [sorted(m["members"]) for m in kinds("birth")] == [["1", "2"], ["1", "2", "3"]], kinds("birth"))
chk("an old birth isn't given today's baby's name", not any("Miley" in t for t in texts()), texts())

# Witnesses are written a few seconds after the birth.
fresh(T0 - DAY)
birth = [ev("pregnancy_end", 1, T0, "b1"), ev("pregnancy_end", 2, T0, "b1", mirror_of="1")]
put(birth); cm.sync()
chk("newborn named, older baby sibling not", texts() == ["Francesca Hansen and Aksel Hansen had a baby, Miley."], texts())
birth[0]["told"] = here(T0 + 900, 3); put(birth); cm.sync()
chk("late witness joins the same memory", texts() == ["Francesca Hansen and Aksel Hansen had a baby, Miley. Apollo Woodruff was there."] and "Miley" in cm.format_for_prompt(APOLLO, FRAN), texts())
birth[0]["told"] += here(T0 + 950, 4); put(birth); cm.sync(); cm.sync()
chk("a second one too, one sentence, one pop-up", texts()[0].endswith("Miley. Apollo Woodruff, Luca Woodruff were there.") and len(POP) == 1, (texts(), POP))
cm.edit(kinds("birth")[0]["id"], "Miley arrived in a thunderstorm."); birth[0]["told"] += here(T0 + 960, 6); put(birth); cm.sync()
chk("the player's wording survives a late witness", texts() == ["Miley arrived in a thunderstorm."] and "6" in kinds("birth")[0]["members"], stored())

# Spouses are scanned separately, sometimes days apart.
fresh()
wed = [ev("marriage", 1, T0 - 50 * DAY, spouse_id="2"), ev("marriage", 2, T0 - 40 * DAY, spouse_id="1")]
put(wed); cm.sync()
chk("one wedding though the spouses were scanned 10 days apart", len(kinds("wedding")) == 1, texts())
data = stored(); data["since_ticks"] = T0 - 35 * DAY; json.dump(data, open(DATA + "/CoreMemories.json", "w"))
wed += [ev("divorce_or_widowed", 1, T0 - 30 * DAY, ex_id="2"), ev("divorce_or_widowed", 2, T0 - 20 * DAY, ex_id="1")]
put(wed); cm.sync()
chk("one divorce too", len(kinds("marriage_ended")) == 1, texts())
wed += [ev("marriage", 1, T0 - 10 * DAY, spouse_id="2"), ev("marriage", 2, T0 - 5 * DAY, spouse_id="1")]
put(wed); cm.sync(); cm.sync()
chk("marrying each other again is a second wedding", len(kinds("wedding")) == 2 and len(kinds("marriage_ended")) == 1, texts())

# Old events don't say who; the snapshot's spouse goes with the latest wedding only.
fresh(); put([ev("marriage", 1, T0 - 90 * DAY), ev("divorce_or_widowed", 1, T0 - 60 * DAY), ev("marriage", 1, T0 - 30 * DAY)], SNAP); cm.sync()
chk("an earlier marriage isn't pinned on the current spouse", [m["ticks"] for m in kinds("wedding")] == [T0 - 30 * DAY], kinds("wedding"))

# Going back to an older save.
fresh(T0 - DAY); MARY.is_dead = True
put([ev("death", 5, T0, "d"), ev("marriage", 1, T0, "m", spouse_id="2")]); cm.sync()
chk("death remembered", "passed away" in cm.format_for_prompt(LUCA, FRAN))
MARY.is_dead = False
chk("not once that sim is alive again; still in the file", cm.format_for_prompt(LUCA, FRAN) == "" and len(kinds("death")) == 1)
NOW[0] = T0 - DAY // 2
put([ev("marriage", 1, T0, "m", spouse_id="2"), ev("marriage", 1, NOW[0], "m2", spouse_id="2")]); cm.sync()
chk("replayed a little earlier: remembered right away, once", "got married" in cm.format_for_prompt(AKS, FRAN) and len(kinds("wedding")) == 1, stored())
NOW[0] = T0 - 20 * DAY; cm.sync(); NOW[0] += DAY; MARY.is_dead = True
put([ev("death", 5, NOW[0], "d2")]); cm.sync()
chk("older save: new deaths count again", stored()["since_ticks"] == T0 - 20 * DAY and any(m["ticks"] == NOW[0] for m in kinds("death")), stored())
MARY.is_dead = False; NOW[0] = T0

# A trip closed too early, then reopened with someone new.
fresh()
trip = {"id": "9", "kind": "getaway", "world": "Sulani", "end_ticks": T0 - 3 * DAY, "members": {"1": "Francesca Hansen", "2": "Aksel Hansen"}}
put(trip=[trip]); cm.sync()
trip["end_ticks"] = None; put(trip=[trip]); cm.sync()
trip["end_ticks"] = T0; trip["members"]["3"] = "Apollo Woodruff"; put(trip=[trip]); cm.sync()
chk("reopened trip: one memory, everyone, the real end", [(m["ticks"], len(m["members"]), m["text"]) for m in kinds("trip")]
    == [(T0, 3, "Francesca, Aksel and Apollo went on a getaway together to Sulani.")], kinds("trip"))

# The tag in the shapes models write it.
for label, t, want in (
        ("colon outside the bold", "ok\n**CORE_MEMORY**: X happened.\nMOOD: sad", "X happened."),
        ("brackets", "ok\n[CORE_MEMORY: X happened.]", "X happened."),
        ("full-width colon", "ok\nCORE_MEMORY：X happened.", "X happened."),
        ("end of a sentence", "ok CORE_MEMORY: X happened.", "X happened."),
        ("sentence on the next line", "ok\nCORE_MEMORY:\nX happened.\nMOOD: sad", "X happened."),
        ("placeholder nothing", "ok\nCORE_MEMORY: (none)", None), ("nothing, explained", "ok\nCORE_MEMORY: None this time.", None),
        ("empty, then mood", "ok\nCORE_MEMORY:\nMOOD: sad", None),
        ("quote at the end", 'ok\nCORE_MEMORY: Luca told Francesca "I love you."', 'Luca told Francesca "I love you."'),
        ("quoted whole", 'ok\nCORE_MEMORY: "X happened."', "X happened.")):
    clean, got = cm.take_tag(t)
    chk(f"tag, {label}", got == want and moodlets.extract_mood_tag(clean)[0] == "ok", (clean, got))
chk("ordinary talk about core memories is left alone", cm.take_tag("this is a core memory: us, the beach")[0] == "this is a core memory: us, the beach")
chk("mood kept after an empty tag", moodlets.extract_mood_tag("ok\nCORE_MEMORY:\nMOOD: sad") == ("ok", "sad"))

# The AI answers after another save was loaded.
fresh(); put(); sent_from = cm.current_save(); SAVE[0] = "Other"
chk("reply from the previous save isn't stored in this one", not cm.record_conversation("Luca proposed.", LUCA, FRAN, save=sent_from) and not os.path.exists(DATA + "/CoreMemories.json"))
SAVE[0] = "Slot"
chk("same save: stored", cm.record_conversation("Luca proposed.", LUCA, FRAN, save=sent_from))

# On Windows a file being read can't be replaced, so reads must wait for writes.
import threading
errs, stop = [], []
def reader():
    while not stop: cm.for_pair(1, 2)
real_log, cm._log = cm._log, lambda m: errs.append(m) if "failed" in m else None
ts = [threading.Thread(target=reader) for _ in range(3)]
for t in ts: t.start()
ok = all(cm.add_by_player(FRAN, AKS, f"Busy {i}.") for i in range(60))
stop.append(1)
for t in ts: t.join()
cm._log = real_log
chk("nothing lost while prompts read the file", ok and not errs and len(kinds("written")) == 60, (errs[:2], len(kinds("written"))))

# Something else (antivirus) holds the file for a moment.
real_replace, held = os.replace, [4]
def busy(a, b):
    if held[0]:
        held[0] -= 1
        raise PermissionError("in use")
    real_replace(a, b)
os.replace = busy
chk("file busy for a moment: still saved", cm.add_by_player(FRAN, AKS, "Kept.") and any(m["text"] == "Kept." for m in kinds("written")))
held[0] = 999
chk("file busy for good: reports it, keeps what was there", not cm.add_by_player(FRAN, AKS, "Lost.") and len(kinds("written")) == 61)
os.replace = real_replace

# Screens always lead somewhere.
soc = types.ModuleType("llamafone.social"); soc._clip = lambda t, n: t[:n]; UI = []
soc._picker = lambda a, title, text, rows, pick, ok=None, cancel=None, on_cancel=None: UI.append((title, rows, pick, on_cancel)) or True
soc._text_input = lambda *a, **k: False
sys.modules["llamafone.social"] = soc; pkg.social = soc
fresh(); cm.add_by_player(FRAN, AKS, "One."); POP.clear(); back = []
cm.open_list(FRAN, AKS, lambda: back.append(1)); UI[-1][2](0)
chk("text box won't open: says so, list comes back", len(UI) == 2 and any("text box" in b for _, b in POP), (len(UI), POP))
UI[-1][2](1); UI[-1][2](1)
chk("pin from the list, list comes back", UI[-1][0].startswith("Core memories") and cm.for_pair(1, 2)[0]["pinned"])
UI[-1][2](1); UI[-1][2](2)
chk("remove from the list, list comes back", len(UI[-1][1]) == 1 and cm.for_pair(1, 2) == [])
SAVE[0] = None; cm.open_list(FRAN, AKS, lambda: back.append(1)); SAVE[0] = "Slot"
chk("no save identified: explains, goes back", back == [1] and "save it once" in POP[-1][1], (back, POP[-1:]))
open(DATA + "/CoreMemories.json", "w").write("{broken"); cm.open_list(FRAN, AKS, lambda: back.append(1))
chk("unreadable file: a different message, goes back", back == [1, 1] and "Couldn't read" in POP[-1][1])
soc._picker = lambda *a, **k: False
fresh(); cm.open_list(FRAN, AKS, lambda: back.append(1))
chk("list won't open: goes back", len(back) == 3)

# Memories stay between the two: never in what other sims read.
import re as _re
ph = open(_REPO + "/src/llamafone/phone.py", encoding="utf-8").read(); so = open(_REPO + "/src/llamafone/social.py", encoding="utf-8").read()
grp = ph[ph.index("def _build_group_briefing_prompt"):ph.index("def _build_participant_cross_relations")]
calls = _re.findall(r"_describe_relationship\(contact[^)]*\)", grp + so)
chk("group texts and Llamagram leave core memories out", len(calls) == 3 and all("private=False" in c for c in calls)
    and "if private and si is not None and recipient is not None:\n        try:\n            mem_block" in ph, calls)
chk("every reply passes the save it was sent from", ph.count("record_conversation(") == 3 == ph.count("save=memory_save") == ph.count("memory_save = core_memories.current_save()"))

print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
