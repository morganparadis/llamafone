import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Everyday moments: close sims doing something memorable together becomes a
core memory, from game facts only, rarely, and only for those who were
there. Real moments.py, core_memories.py, and interactions.py run; the game
is a stand-in."""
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
sid.data_dir = lambda: DATA
sid.get_current_save_id = lambda: SAVE[0]
sys.modules["llamafone.save_id"] = sid; pkg.save_id = sid
POP = []
nt = types.ModuleType("llamafone.notifications"); nt.show = lambda t, b, **k: POP.append(b)
sys.modules["llamafone.notifications"] = nt; pkg.notifications = nt
SET = {"on": True}
cfg = types.ModuleType("llamafone.config")
cfg.get_core_memories_enabled = lambda: SET["on"]
cfg.get_core_memory_popups = lambda: True
sys.modules["llamafone.config"] = cfg; pkg.config = cfg
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {extra!r}"))
    if not cond:
        fails.append(label)


class Pos:
    def __init__(self, x): self.x, self.y, self.z = x, 0, 0


class SI:
    def __init__(self, i, f, l, age="ADULT", hh=None, species="1"):       # what the real game says for a human
        self.sim_id, self.first_name, self.last_name, self.age, self.species = i, f, l, "Age." + age, species
        self.mood, self.household, self.is_dead = "Mood_Happy", hh, False
        self.sim = types.SimpleNamespace(sim_info=self, sim_id=i, is_sim=True, position=Pos(0), si_state=[])
    def get_mood(self): return type(self.mood, (), {}) if self.mood else None


HOME, WALTS = types.SimpleNamespace(home_zone_id=100), types.SimpleNamespace(home_zone_id=200)
WALT = SI(1, "Walt", "Hansen", "ELDER", WALTS); MILEY = SI(2, "Miley", "Hansen", "CHILD", HOME)
FRAN = SI(3, "Francesca", "Hansen", "YOUNGADULT", HOME); BEA = SI(4, "Bea", "Stranger"); BABY = SI(5, "Otto", "Hansen", "INFANT", HOME)
REX = SI(6, "Rex", "Hansen", "ADULT", HOME, species="Species.DOG"); MAX = SI(7, "Max", "Hansen", "TEEN", HOME)
SIMS = {s.sim_id: s for s in (WALT, MILEY, FRAN, BEA, BABY, REX, MAX)}
CAT = SI(8, "Tom", "Hansen", "ADULT", HOME, species="3"); CAT.is_human = False; MAX.is_human = True
ZONE = types.SimpleNamespace(id=300, is_zone_running=True)
svc = types.ModuleType("services")
svc.sim_info_manager = lambda: types.SimpleNamespace(get=SIMS.get, instanced_sims_gen=lambda: iter([s.sim for s in SIMS.values()]))
svc.active_household = lambda: types.SimpleNamespace(sim_info_gen=lambda: iter([MILEY, FRAN, BABY, REX, MAX]))
svc.current_zone = lambda: ZONE
svc.current_zone_id = lambda: ZONE.id
sys.modules["services"] = svc

import llamafone.core_memories as cm
import llamafone.moments as mo
import llamafone.trips as trips
chk("humans and pets, the way the game tells them apart", [mo._is_person(s) for s in (WALT, MILEY, MAX, BABY, REX, CAT)] == [True, True, True, False, False, False])
DAY = 1500 * 60 * 24
NOW = [100 * DAY + 14 * 1500 * 60]
cm._now_ticks = lambda: NOW[0]
STRANGERS = {4}
cm._is_close = lambda a, b: not ({a.sim_id, b.sim_id} & STRANGERS)
trips._lot_name = lambda z: "Lakeside"; trips._world_name = lambda z: "Granite Falls"
PATH = DATA + "/CoreMemories.json"


def busy(name, *sis, target=None):
    for s in SIMS.values(): s.sim.si_state = []
    for s in sis: s.sim.si_state = [type(name, (), {"target": target})()] if name else []


def go(minutes, step=10):
    for _ in range(minutes // step):
        NOW[0] += step * 1500; mo.poll()


def mems(): return json.load(open(PATH, encoding="utf-8"))["memories"] if os.path.exists(PATH) else []
def fresh():
    if os.path.exists(PATH): os.remove(PATH)
    mo._open.clear(); mo._feelings.clear(); mo._last_look = None; POP.clear(); NOW[0] = 100 * DAY + 14 * 1500 * 60; mo.poll()
    for s in SIMS.values(): s.mood = "Mood_Happy"; s.sim.position = Pos(0)
def play(name, *sis, minutes=90, **k):
    busy(name, *sis, **k); go(minutes); busy(None); go(80); return [m["text"] for m in mems()]


FISH = "super_Ponds_Fishing_GoFishing"
# --- the one that was asked for ---
fresh(); t = play(FISH, WALT, MILEY)
chk("grandpa took me fishing", t == ["Walt Hansen took Miley Hansen fishing at Lakeside in Granite Falls one afternoon. Both of them were happy."], t)
chk("both remember it, and a pop-up says so", set(mems()[0]["members"]) == {"1", "2"} and mems()[0]["kind"] == "moment" and POP == t)
fresh(); busy(FISH, WALT, MILEY); go(40); chk("not yet", not mems() and not POP); go(20); chk("pops up while they're still at it", len(mems()) == len(POP) == 1, POP)
go(120); chk("...once", len(mems()) == len(POP) == 1, POP)
fresh(); MILEY.mood = "Mood_Uncomfortable"; busy(FISH, WALT, MILEY); go(60); chk("hungry: waits", not mems()); MILEY.mood = "Mood_Happy"; go(10); chk("...until the mood lifts", len(mems()) == 1)
fresh(); busy(FISH, WALT, MILEY); go(10); busy(FISH, WALT, MILEY, MAX); go(60); chk("joined in later: in it too", len(mems()) == 1 and set(mems()[0]["members"]) == {"1", "2", "7"}, mems())
fresh(); busy(FISH, WALT, MILEY); go(60); cm.edit(mems()[0]["id"], "My own words."); mo.on_feeling(2, 1, "sentiment Bit Actor Close To Target S T generic"); busy(None); go(80)
chk("the player's own words stay", [m["text"] for m in mems()] == ["My own words."], mems())
fresh(); busy(FISH, WALT, MILEY); go(60)
mo.on_feeling(2, 1, "sentiment Bit Actor Close To Target S T quality Time"); busy(None); go(80); t = [m["text"] for m in mems()]
chk("the game's feeling is what's told", len(t) == 1 and len(POP) == 1 and t[0].endswith("one afternoon. Miley came away feeling close to Walt."), t)
fresh(); busy(FISH, WALT, MILEY); go(60); mo.on_feeling(2, 1, "sentiment Bit Actor Close To Target S T generic"); mo.on_feeling(1, 2, "sentiment Bit Actor Close To Target S T generic")
busy(None); go(80); chk("felt by both", mems()[0]["text"].endswith("came away feeling close to each other."), mems())

# --- wording ---
fresh(); chk("three", play(FISH, WALT, MILEY, MAX) == ["Walt took Max and Miley fishing at Lakeside in Granite Falls one afternoon. All of them were happy."] or
             [m["text"] for m in mems()] == ["Walt took Miley and Max fishing at Lakeside in Granite Falls one afternoon. All of them were happy."], mems())
fresh(); t = play("Chess_Social", WALT, FRAN); chk("two adults: together", t[0].startswith("Walt Hansen and Francesca Hansen played chess together at"), t)
fresh(); ZONE.id = 100; mo.poll(); t = play("campfire_RoastMarshmallows", FRAN, MILEY); chk("at home", "sat around a fire with Miley Hansen at home one" in t[0], t)
fresh(); ZONE.id = 200; mo.poll(); t = play("campfire_RoastMarshmallows", WALT, FRAN); chk("at their place", " at Walt's place one" in t[0], t); ZONE.id = 300
fresh(); t = play("book_social_read_to_children", WALT, target=MILEY.sim, minutes=40); chk("one reads, the other listens", t and t[0].startswith("Walt Hansen read Miley Hansen a story"), t)
fresh(); chk("two readers: nothing", play("book_social_read_to_children", WALT, FRAN, MILEY, minutes=40) == [])
fresh(); t = play("book_social_read_to_children_fromAutoPicker", MAX, target=MILEY.sim, minutes=40); chk("a teen reads to a child", t and t[0].startswith("Max Hansen read Miley Hansen a story"), t)
fresh(); t = play("Solo_Stargazing", WALT, MILEY); chk("by day: clouds", t and "watched the clouds with Miley Hansen" in t[0], t)
fresh(); NOW[0] += 8 * 60 * 1500; mo.poll(); t = play("Solo_Stargazing", WALT, MILEY); chk("by night: stars", t and "took Miley Hansen stargazing" in t[0], t)
fresh(); MILEY.sim.position, BEA.sim.position, MAX.sim.position = Pos(120), Pos(120), Pos(0)
STRANGERS.add(7); t = play(FISH, WALT, MAX, MILEY, BEA); STRANGERS.discard(7); chk("each beside somebody else, far apart: nothing", t == [], t)
fresh(); busy(FISH, WALT, FRAN); go(60); busy(FISH, FRAN, MILEY); go(90); busy(None); go(80)
chk("who left isn't with who came later", len(mems()) == 1 and set(mems()[0]["members"]) == {"1", "3"}, mems())
fresh(); busy(FISH, WALT, MILEY); go(80, step=40); busy(None); go(80); chk("seen only twice at top speed: not enough", mems() == [], mems())
fresh(); FRAN.mood, WALT.mood = "Mood_Happy", "Mood_Focused"; t = play(FISH, WALT, FRAN); chk("different moods: not claimed", t and t[0].endswith("one afternoon."), t)

# --- what isn't special ---
fresh(); chk("too short", play(FISH, WALT, MILEY, minutes=20) == [])
fresh(); chk("alone", play(FISH, MILEY) == [])
fresh(); chk("a stranger", play(FISH, MILEY, BEA) == [])
fresh(); chk("nobody from the played household", play(FISH, WALT, BEA) == [])
fresh(); BEA.sim.position = Pos(0); t = play(FISH, WALT, MILEY, BEA); chk("a stranger alongside is left out", t and "Bea" not in t[0] and "4" not in mems()[0]["members"], t)
fresh(); WALT.sim.position = Pos(80); chk("far apart", play(FISH, WALT, MILEY) == [])
fresh(); chk("babies and pets", play(FISH, MILEY, BABY, REX) == [])
fresh(); MILEY.mood = "Mood_Sad"; chk("a bad time", play(FISH, WALT, MILEY) == [])
fresh(); MILEY.mood = "Mood_Stressed"; chk("tense too", play(FISH, WALT, MILEY) == [])
fresh(); chk("not the activity", not any(mo.activity_of(n) for n in ("FishBowl_View", "mixer_DiscussFishing", "Swimwear_ChangeInto", "Sledgehammer_Use",
                                         "Counter_CuttingBoard_Chop_FishFillet", "Func_Swimwear", "generic_Clean_SwimmingPool", "Computer_Practice_Writing", "",
                                         "bowlingLane_WatchGame", "sI_HobbyClass_ListenToLecture_Fishing", "computer_BlogAboutSkiing", "pool_SwimmingWoohoo", "Book_Homework_Child")))
fresh(); SET["on"] = False; chk("core memories off", play(FISH, WALT, MILEY) == []); SET["on"] = True

# --- rare ---
fresh(); play(FISH, WALT, MILEY); NOW[0] += 3 * DAY; mo.poll(); chk("same two, same thing: once", len(play(FISH, WALT, MILEY)) == 1)
chk("...someone new: remembered", len(play(FISH, FRAN, MILEY)) == 2)
chk("one a day per sim", len(play("Chess_Social", WALT, MILEY)) == 2)
NOW[0] += 2 * DAY; mo.poll(); chk("...another day: yes", len(play("Chess_Social", WALT, MILEY)) == 3)
NIGHT = [("super_Ponds_Fishing_GoFishing", "fishing"), ("generic_SnowSportsSlope_SledTogether", "sledding"), ("climbingRoute_Novice_ClimbNormally", "climbing"),
         ("mentor_ChildHomework", "homework"), ("festivalFireworks_WatchFireworks", "fireworks"), ("KidsBike_Mentor", "biking"), ("generic_Treehouse", "treehouse"), ("sim-swim", "swimming")]
chk("real names", all(mo.activity_of(n) == k for n, k in NIGHT), [(n, mo.activity_of(n)) for n, k in NIGHT])
cm.remove(next(m for m in mems() if m["source"] == "moment:chess")["id"]); NOW[0] += 3 * DAY; mo.poll()
chk("removed stays removed", len(play("Chess_Social", WALT, MILEY)) == 3)

# --- saves and time ---
def late():                  # only becomes a memory when it's over, thanks to a feeling
    fresh(); MILEY.mood = "Mood_Sad"; busy(FISH, WALT, MILEY); go(60); busy(None); mo.on_feeling(2, 1, "sentiment Bit Actor Close To Target S T generic")
late(); go(80); chk("a feeling right after: told when it's over", len(mems()) == 1, mems())
late(); SAVE[0] = "Other"; go(80); chk("another save loaded: dropped", mems() == []); SAVE[0] = "Slot"
late(); NOW[0] -= DAY; go(80); chk("an earlier time loaded: dropped", mems() == [])
late(); ZONE.id = 100; go(10); chk("leaving the lot ends it, at the right place", mems() and "Lakeside" in mems()[0]["text"], mems()); ZONE.id = 300
fresh(); play(FISH, WALT, MILEY); NOW[0] -= 5 * DAY; mo.poll(); chk("undone by an older save: happens again, one memory", len(play(FISH, WALT, MILEY)) == 1 and mems()[0]["ticks"] < 96 * DAY, mems())
fresh(); busy(FISH, WALT, MILEY)
for _ in range(20): mo.poll()
busy(None); go(80); chk("paused time doesn't count", mems() == [])
fresh(); ZONE.is_zone_running = False; mo.on_feeling(1, 2, "sentiment Bit Actor Adoring To Target L T lifesaver"); chk("loading: ignored", mems() == [] and not mo._feelings); ZONE.is_zone_running = True

# --- feelings that are a memory themselves, through the real hook ---
rel = types.ModuleType("relationships"); rel.__path__ = []
ro = types.ModuleType("relationships.relationship_objects"); ro.__path__ = []
rr = types.ModuleType("relationships.relationship_objects.relationship")
class Relationship:
    is_object_rel = False
    def add_relationship_bit(self, actor_sim_id, target_sim_id, bit_to_add, notify_client=True, pending_bits=(), force_add=False, from_load=False, send_rel_change_event=True): return "ok"
rr.Relationship = Relationship
sys.modules.update({"relationships": rel, "relationships.relationship_objects": ro, "relationships.relationship_objects.relationship": rr})
import llamafone.interactions as inter
inter._is_in_active_household = lambda i: int(i) in (2, 3, 5, 7)
inter.install_hook()
bit = lambda n: type(n, (), {})
fresh(); R = Relationship()
# As the game does it: the sim the feeling is about comes first.
R.add_relationship_bit(1, 3, bit("sentimentBit_Actor_AdoringTo_Target_LT_lifesaver"), True, (), False, True)
chk("a feeling the game restores on load isn't news", mems() == [])
got = R.add_relationship_bit(1, 3, bit("sentimentBit_Actor_AdoringTo_Target_LT_lifesaver"))
chk("saved a life: the right way around", got == "ok" and [m["text"] for m in mems()] == ["Walt Hansen saved Francesca Hansen's life."], mems())
R.add_relationship_bit(1, 3, bit("sentimentBit_Actor_AdoringTo_Target_ST_consoleDeath")); chk("comfort after a death, same day too", len(mems()) == 2, mems())
R.add_relationship_bit(1, 3, bit("sentimentBit_Actor_CloseTo_Target_ST_generic")); chk("an ordinary feeling alone: nothing", len(mems()) == 2)
p = cm.format_for_prompt(WALT, FRAN)
chk("it reaches the prompt", "saved Francesca Hansen's life" in p and "comforted each other" in p, p)


# --- rarely a topic ---
fresh(); play(FISH, WALT, FRAN); ask = lambda **k: cm.format_for_prompt(WALT, FRAN, **k)
class Dice:
    roll = 0.0
    random = lambda self: self.roll
    choice = lambda self, x: x[0]
cm.random = Dice()
chk("fresh: not in a text they start", ask(unprompted=True) == "", ask(unprompted=True))
chk("...known in an answer, left alone", "fishing" in ask() and "doesn't bring them up unless Francesca does" in ask(), ask())
NOW[0] += 8 * DAY; Dice.roll = 0.5; chk("a week on, most texts: not there", ask(unprompted=True) == "")
Dice.roll = 0.05; p = ask(unprompted=True); chk("...a rare one looks back", "think back" in p and "fishing" in p, p)
chk("...then not again for a while", ask(unprompted=True) == ""); NOW[0] += 13 * DAY; chk("...two weeks", ask(unprompted=True) == "")
NOW[0] += 2 * DAY; chk("...then maybe", "think back" in ask(unprompted=True))
NOW[0] -= 5 * DAY; chk("went back to an older save: a time that hasn't come yet doesn't count", "think back" in ask(unprompted=True))
cm.set_pinned(mems()[0]["id"], True); chk("pinned by the player: always in mind", "fishing" in ask(unprompted=True) and "in this message" in ask(unprompted=True))
import random as _r; cm.random = _r; _r.seed(5); fresh(); play(FISH, WALT, FRAN); n = 0
for _ in range(100 * 5):          # five texts a day for a hundred days
    NOW[0] += DAY // 5; n += "think back" in ask(unprompted=True)
print("looked back", n, "times in 500 texts over 100 days"); chk("rare over the long run", 2 <= n <= 7, n)

print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
