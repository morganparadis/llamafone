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


class SI:
    def __init__(self, i, f, l, dead=False, age="ADULT"):
        self.sim_id, self.first_name, self.last_name, self.is_dead, self.age = i, f, l, dead, age
        self.relationship_tracker = types.SimpleNamespace(target_sim_gen=lambda: iter(SIMS))


FRAN, AKS, APOLLO = SI(1, "Francesca", "Hansen"), SI(2, "Aksel", "Hansen"), SI(3, "Apollo", "Woodruff")
LUCA, MARY, BEA = SI(4, "Luca", "Woodruff"), SI(5, "Marylou", "Woodruff"), SI(6, "Bea", "Stranger")
MILEY = SI(7, "Miley", "Hansen", age="BABY")
SIMS = {s.sim_id: s for s in (FRAN, AKS, APOLLO, LUCA, MARY, BEA, MILEY)}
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
ms._young_child_ids = lambda si: {7}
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
chk("8 at most, pinned included", p.count("\n  - ") == 8 and mine[-1]["text"] in p, p)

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

print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
