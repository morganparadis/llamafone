import os as _os
_REPO = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
"""Sims who agree to come over: the hidden line, the list, and arriving,
through real texts, replies and calls in the stand-in game."""
import json, sys, types

sys.path[:0] = [_REPO + "/tools/dev", _REPO + "/src"]
sys.modules["llamafone_dev_world_test"] = types.ModuleType("x")
import simgame
fails = []


def chk(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else f"  -> {str(extra)[:900]}"))
    if not cond:
        fails.append(label)


E = lambda t, v=1: {"text": t, "value": v}
MIN, HOUR, DAY = 1500, 90000, 90000 * 24
NOW = 100 * DAY + 10 * HOUR


def sim(i, first, hh, age="YOUNGADULT", **k):
    d = {"id": i, "first_name": first, "last_name": "Test", "household_id": hh, "zone_id": 0, "is_dead": False, "is_ghost": False, "is_pregnant": False,
         "spouse_sim_id": None, "is_human": True, "is_male": False, "is_female": True, "age_progress": 1, "allow_fame": True, "age": E("Age." + age, 16),
         "gender": E("Gender.FEMALE", 4096), "species": E("Species.HUMAN"), "death_type": None, "has_household": hh == 100, "here": None, "mood": "Mood_Happy",
         "buffs": [], "fame": 0, "aspiration": None, "personality_traits": [], "traits": [], "skills": [], "careers": [],
         "family": {"mother": None, "father": None, "children": []}, "relationships": {}}
    d.update(k)
    return d


S = [sim(1, "Ada", 100, here=9), sim(2, "Ben", 100), sim(3, "Dot", 200), sim(4, "Tot", 200, "TODDLER"), sim(5, "Eli", 300), sim(6, "Fay", 200, here=9),
     sim(7, "Gus", 200, is_ghost=True, death_type=E("DeathType.FIRE", 2))]
for x in S:
    x["relationships"] = {str(y["id"]): {"bits": ["friendship-good_friends"], "tracks": [["LTR_Friendship_Main", 60], ["LTR_Romance_Main", 0]], "score": 60} for y in S if y is not x}
g = simgame.Game({"format": 1, "version": "test", "now": {"ticks": NOW}, "active_household": 100, "active_sim": 1, "zone": 9, "lot_name": "Home", "sims": {str(s["id"]): s for s in S},
                  "households": {str(h): {"name": str(h), "home_zone_id": z, "hidden": False, "funds": 5, "sims": [s["id"] for s in S if s["household_id"] == h]} for h, z in ((100, 9), (200, 10), (300, 11))},
                  "zones": {"9": {"region": "Region_Willowcreek", "lot": "Home"}, "10": {"region": "Region_Willowcreek", "lot": "B"}, "11": {"region": "Region_Oasissprings", "lot": "C"}},
                  "weather": None, "season": None, "clubs": [], "travel_group": None, "calendar": []})
v = g.visits
ada, ben, dot, tot, eli, fay, gus = (g.sim(n + " Test") for n in ("Ada", "Ben", "Dot", "Tot", "Eli", "Fay", "Gus"))
chk("the hook goes in", v.install_hook() and v.install_hook())
from zone import Zone
zone = Zone()


def tick(minutes):
    """The game runs for a while, a sim minute at a time."""
    for _ in range(minutes):
        g.ticks += MIN
        zone.update(g.ticks)


def waiting():
    return (v._load() or {}).get("visits")


def clear(start=NOW):
    v._save({"v": 1, "visits": []}); v._arriving.clear(); v._next_look[0] = 0
    for s in (dot, eli):
        s.raw["here"] = None
    ada.raw["here"], g.ticks = 9, start
    del g.summoned[:], g.requests[:], g.shown[:]


def answers(reply):
    g.ai = lambda r: reply

# --- 1. What the line can say ---
t = v.take_tag
for text, want in (("Sure!\nCOMING: soon", ("Sure!", ["soon"])), ("Sure!\n**COMING:** 7 PM\nMOOD: happy", ("Sure!\nMOOD: happy", ["** 7 PM"])), ("ok\nCOMING: no Friday\nCOMING: Saturday 6 PM", ("ok", ["no Friday", "Saturday 6 PM"])),
                   ("Coming: I hope so", ("Coming: I hope so", None)), ("I'm coming over", ("I'm coming over", None)), ("ok\nCOMING: whenever works", ("ok", ["whenever works"])), ("", ("", None))):
    chk(f"line: {text!r}", t(text) == want, t(text))
D = lambda said, now=NOW: (lambda m: None if m is None or m[0] == "no" else v._due(m, now))(v._means(said))
WED = 101 * DAY + 10 * HOUR           # day 101 is a Wednesday (0 is a Sunday)
F = 103 * DAY
for said, now, want in (("soon", NOW, NOW + 25 * MIN), ("** 7 PM", NOW, 100 * DAY + 19 * HOUR), ("7", NOW, 100 * DAY + 19 * HOUR), ("11", NOW, 100 * DAY + 11 * HOUR),
                        ("19:30", NOW, 100 * DAY + 19.5 * HOUR), ("1 AM", 100 * DAY + 22 * HOUR, 101 * DAY + HOUR), ("9 AM", NOW, None), ("tonight", NOW, 100 * DAY + 19 * HOUR),
                        ("tonight", 100 * DAY + 20 * HOUR, 100 * DAY + 20 * HOUR + 25 * MIN), ("in 20 minutes", NOW, NOW + 20 * MIN), ("in an hour", NOW, NOW + HOUR),
                        ("10 AM", NOW + 10 * MIN, NOW + 15 * MIN), ("25", NOW, None), ("no", NOW, None), ("whenever", NOW, None),
                        ("Friday 6 PM", WED, F + 18 * HOUR), ("Friday at 6", WED, F + 18 * HOUR), ("Friday", WED, F + 18 * HOUR), ("fri 18:30", WED, F + 18.5 * HOUR),
                        ("on Friday evening", WED, F + 19 * HOUR), ("Friday morning at 9", WED, F + 9 * HOUR), ("Friday at noon", WED, F + 12 * HOUR), ("Friday, 6 p.m.", WED, F + 18 * HOUR),
                        ("tomorrow 2 PM", WED, 102 * DAY + 14 * HOUR), ("tomorrow", WED, 102 * DAY + 18 * HOUR), ("in 3 days", WED, 104 * DAY + 18 * HOUR), ("in 9 days", WED, None),
                        ("Wednesday 7 PM", WED, 101 * DAY + 19 * HOUR), ("Wednesday 8 AM", WED, 108 * DAY + 8 * HOUR), ("Tuesday 6 PM", WED, 107 * DAY + 18 * HOUR),
                        ("today at 7", WED, 101 * DAY + 19 * HOUR), ("tonight at 11", WED, 101 * DAY + 23 * HOUR), ("tonight 1 AM", 101 * DAY + 22 * HOUR, 102 * DAY + HOUR),
                        ("later", 101 * DAY + 22 * HOUR, 101 * DAY + 22 * HOUR + 25 * MIN), ("midnight", 101 * DAY + 22 * HOUR, 102 * DAY), ("Friday if I can", WED, None)):
    chk(f"when: {said!r} at {now % DAY / HOUR:g}h", D(said, now) == want, (D(said, now), want))

# --- 2. Who can come ---
chk("who can come over", [v.can_come(s, ada) for s in (dot, eli, tot, fay, gus, ben, ada, None)] == [True, True] + [False] * 6, [v.can_come(s, ada) for s in (dot, eli, tot, fay, gus, ben, ada, None)])
chk("someone already here: other days only", "already at the same place" in v.rule(fay, ada) and "COMING: soon" not in v.rule(fay, ada) and "COMING: Friday" in v.rule(fay, ada) and "COMING: soon" in v.rule(dot, ada))
chk("the day of the week is told", "Today is Tuesday" in v.rule(dot, ada), v.rule(dot, ada))
g.config.get_world_distance = lambda: "far"
chk("too far: not today, but planned is fine", "too far away to come today" in v.rule(eli, ada) and "COMING: soon" not in v.rule(eli, ada) and "COMING: Friday" in v.rule(eli, ada) and "COMING: soon" in v.rule(dot, ada), v.rule(eli, ada))
clear(); v.note(["soon"], eli, ada, "Slot_00000001")
chk("...today never goes on the list", waiting() == [])
v.note(["Friday 6 PM"], eli, ada, "Slot_00000001")
chk("...Friday does", len(waiting()) == 1)
g.config.get_world_distance = lambda: "near"

# --- 3. Text, reply, call ---
clear(); answers("Yes! Leaving in a sec\nCOMING: soon\nMOOD: happy")
g.phone.send_text(g.contact(ada, dot), "come over!"); g.run()
chk("the text asks for the line", "# Coming over" in g.requests[-1]["system"])
shown = str([d.__dict__ for d in g.screen]) + open(g.data + "/Journal.json", encoding="utf-8").read() if _os.path.exists(g.data + "/Journal.json") else str([d.__dict__ for d in g.screen])
chk("the line is never shown or kept", "COMING" not in shown and "Leaving in a sec" in shown, shown[-600:])
chk("on the list", [(x["who"], x["to"], x["due"] - NOW) for x in waiting()] == [("3", "1", 25 * MIN)], waiting())
tick(20); chk("not early", not g.summoned)
tick(15); chk("then they come, once, for the sim who asked", g.summoned == [([3], 0, 1)], g.summoned)
tick(10); chk("arrived: off the list", waiting() == [], waiting())
clear(); answers("ok\nCOMING: 7 PM")
g.phone.send_call(g.contact(ada, dot), "dinner at mine tonight?"); g.run()
chk("a call, for later today", [x["due"] for x in waiting()] == [100 * DAY + 19 * HOUR], waiting())
answers("ugh, can't make it\nCOMING: no")
g.phone.send_text(g.contact(ada, dot), "still good?"); g.run()
chk("called off", waiting() == [], waiting())
answers("Can I come over?\nCOMING: soon"); g.phone.generate_text_for(ada, g.contact(ada, dot)); g.run()
chk("a sim's own first text brings nobody, and hides the line", waiting() == [] and "waits for an answer" in g.requests[-1]["system"] and "COMING" not in str([d.__dict__ for d in g.screen]), waiting())
g.phone._mark_reply_intent(ada, dot); answers("yay\nCOMING: soon"); g.phone.generate_reply("yes come over"); g.run()
chk("your yes does", len(waiting()) == 1 and "# Coming over" in g.requests[-1]["system"], waiting())
answers("sounds fun, some other day"); clear()
g.phone.send_text(g.contact(ada, dot), "dinner Friday?"); g.run()
chk("a maybe brings nobody", waiting() == [])

# --- 4. Waiting for the right moment ---
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); ada.raw["here"] = None
tick(60); chk("the player's sim is out: they wait", not g.summoned and len(waiting()) == 1)
ada.raw["here"] = 9; tick(10); chk("...and come once the player's sim is there", len(g.summoned) == 1)
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); dot.career_tracker.currently_at_work = True
tick(60); chk("at work: later", not g.summoned)
dot.career_tracker.currently_at_work = False; tick(10); chk("...after work", len(g.summoned) == 1)
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); dot.lives_here = True
tick(60); chk("never asked for someone who lives on this lot", not g.summoned and len(waiting()) == 1)
dot.lives_here, dot.is_npc = False, False
tick(10); chk("...or for a sim being played", not g.summoned and waiting() == [])
dot.is_npc = True
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); Zone.is_zone_running = False
tick(60); chk("nothing while the lot loads", not g.summoned)
Zone.is_zone_running = True
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); ada.raw["here"] = None; tick(7 * 60)
chk("much too late: forgotten", not g.summoned and waiting() == [])
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); g.guests_arrive = False; tick(150)
chk("the game doesn't bring them: asked once, then dropped", len(g.summoned) == 1 and waiting() == [], (g.summoned, waiting()))
g.guests_arrive = True
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); v.note(["7 PM"], dot, ada, "Slot_00000001")
chk("a new time replaces the old one", [x["due"] for x in waiting()] == [100 * DAY + 19 * HOUR], waiting())

# --- 5. Another day ---
clear(WED); answers("Friday it is! I'll bring wine\nCOMING: Friday 6 PM")
g.phone.send_text(g.contact(ada, dot), "dinner Friday?"); g.run()
chk("dinner Friday is on the list", [x["due"] for x in waiting()] == [F + 18 * HOUR], waiting())
answers("lol yes"); g.phone.send_text(g.contact(ada, dot), "how's work?"); g.run()
s = g.requests[-1]["system"]
chk("the next text knows the plan", "Dot is coming to see Ada Friday at 6 PM (in 2 days)" in s, s[-500:])
g.phone.generate_text_for(ada, g.contact(ada, dot)); g.run()
chk("...and so do their own texts", "to see Ada Friday at 6 PM" in g.requests[-1]["system"])
g.phone.send_text(g.contact(ben, dot), "hey", sender_si=ben); g.run()
chk("...and texts with someone else, so they don't double-book", "to see Ada Friday at 6 PM" in g.requests[-1]["system"])
v.note(["soon"], dot, ada, "Slot_00000001")
chk("coming over today leaves Friday alone", len(waiting()) == 2, waiting())
v.note(["no today"], dot, ada, "Slot_00000001")
chk("today off, Friday still on", [x["due"] for x in waiting()] == [F + 18 * HOUR], waiting())
v.note(["soon"], dot, ada, "Slot_00000001"); v.note(["no Friday", "Saturday 7 PM"], dot, ada, "Slot_00000001")
chk("moved to Saturday, today still on", sorted(x["due"] for x in waiting()) == [WED + 25 * MIN, 104 * DAY + 19 * HOUR], waiting())
v.note(["Sunday 1 PM"], dot, ada, "Slot_00000001")
chk("a new day replaces the old even without the 'no' line", sorted(x["due"] for x in waiting()) == [WED + 25 * MIN, 105 * DAY + 13 * HOUR], waiting())
clear(WED); v.note(["Friday 6 PM"], dot, ada, "Slot_00000001"); g.ticks = F + 9 * HOUR; v.note(["no Friday", "8 PM"], dot, ada, "Slot_00000001")
chk("moved on the day itself", [x["due"] for x in waiting()] == [F + 20 * HOUR], waiting())
clear(WED); v.note(["Friday 6 PM"], dot, ada, "Slot_00000001"); v.note(["no Friday", "tonight"], dot, ada, "Slot_00000001")
chk("moved to tonight", [x["due"] for x in waiting()] == [101 * DAY + 19 * HOUR], waiting())
clear(WED); v.note(["Friday 6 PM"], dot, ada, "Slot_00000001"); v._waiting.clear(); g.ticks = F + 17 * HOUR; v._next_look[0] = 0
tick(50); chk("days later: not early", not g.summoned and len(waiting()) == 1)
tick(20); chk("...they come on Friday at 6", g.summoned == [([3], 0, 1)] and waiting() == [], (g.summoned, waiting()))
clear(WED); v.note(["Friday 6 PM"], dot, ada, "Slot_00000001"); g.ticks = F + 17 * HOUR; dot.raw["here"] = 9; tick(70)
chk("already there on the day: nothing to do", not g.summoned and waiting() == [])
clear(WED); v.note(["gibberish"], dot, ada, "Slot_00000001"); chk("nonsense is logged, not acted on", waiting() == [] and "can't use 'gibberish'" in g.log())

# --- 6. Saves ---
clear(); v.note(["soon"], dot, ada, "Slot_00000002")
chk("an answer to another save's message brings nobody", waiting() == [])
v.note(["soon"], dot, ada, "Slot_00000001"); v._waiting.clear(); v._arriving.clear(); v._next_look[0] = 0
tick(40); chk("still comes after quitting and loading", len(g.summoned) == 1)
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); v._waiting.clear(); g.ticks -= 5 * HOUR; v._next_look[0] = 0; tick(10)
chk("agreed in time that was never saved: forgotten", waiting() == [] and not g.summoned)
open(g.data + "/Visits.json", "w").write("{broken"); v.note(["soon"], dot, ada, "Slot_00000001")
chk("an unreadable list is left alone", open(g.data + "/Visits.json").read() == "{broken")
_os.remove(g.data + "/Visits.json")
real = v._bring
v._bring = lambda *a: 1 / 0
clear(); v.note(["soon"], dot, ada, "Slot_00000001"); tick(40)
chk("the game refusing is survived and logged", waiting() == [] and "ZeroDivisionError" in g.log(), waiting())
v._bring = real
chk("nothing crashed", not g.crashes, g.crashes)
chk("no hook errors", "update hook" not in g.log())
print("RESULT: ALL PASS" if not fails else f"RESULT: {len(fails)} FAIL: {fails}")
